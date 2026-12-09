import argparse
import json
import logging
import random
import sys
from collections import Counter
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

# .env must be loaded BEFORE config.settings is imported: settings reads BEEP_MODEL,
# BEEP_BATCH_SIZE etc. from the environment at import time. Real environment variables win over .env.
load_dotenv(Path(__file__).resolve().parent / ".env")

from config import settings as S  # noqa: E402
from src.classifier import classify_all  # noqa: E402
from src.cost_calculator import UsageTracker, build_cost_report, load_pricing, record_cost, report_rows  # noqa: E402
from src.data_loader import load_messages  # noqa: E402
from src.exporter import build_sheet, export_to_google_sheets, write_files  # noqa: E402
from src.data_loader import DataError  # noqa: E402
from src.classifier import ClassificationError  # noqa: E402
from src.llm_client import LLMClient, LLMError  # noqa: E402
from src.reply_generator import ReplyError  # noqa: E402
from src.validator import ValidationError  # noqa: E402
from src.reply_generator import generate_replies, select_for_replies  # noqa: E402
from src.text_utils import is_hinglish  # noqa: E402
from src.validator import validate_classification, validate_final_sheet, validate_replies  # noqa: E402


def _batch_size_arg(value):
    try:
        return S.parse_batch_size(value, name="--batch-size")
    except S.SettingsError as e:
        raise argparse.ArgumentTypeError(str(e)) from None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=str(S.DATA_DIR / "support_messages_200.csv"))
    ap.add_argument("--policy", default=str(S.DATA_DIR / "reply_policy.txt"))
    ap.add_argument("--model", default=S.MODEL)
    ap.add_argument("--batch-size", type=_batch_size_arg, default=S.BATCH_SIZE)
    ap.add_argument("--qa-sample", type=int, default=0,
                    help="Re-classify N random messages with QA_MODEL and report agreement (extra cost, excluded from the per-1000 figure).")
    ap.add_argument("--google-title", default="Pehla Kadam support automation")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    S.OUTPUT_DIR.mkdir(exist_ok=True)

    # Fail before spending anything: models must be known/priced and the key must exist.
    S.get_model_spec(args.model)
    price = load_pricing(S.PRICING_FILE, args.model)
    if args.qa_sample:
        S.get_model_spec(S.QA_MODEL)
        load_pricing(S.PRICING_FILE, S.QA_MODEL)
    df, profile = load_messages(args.input)
    policy = open(args.policy, encoding="utf-8").read()
    cls_prompt = (S.PROMPTS_DIR / "classification_prompt.txt").read_text(encoding="utf-8")
    rep_prompt = (S.PROMPTS_DIR / "reply_generation_prompt.txt").read_text(encoding="utf-8")
    print(f"Loaded {profile['row_count']} messages; Hinglish share (heuristic): {profile['hinglish_share_heuristic']}")

    tracker = UsageTracker()
    llm = LLMClient(args.model, tracker)

    # 1. classify
    results, issues = classify_all(df, llm, cls_prompt, batch_size=args.batch_size, max_rounds=S.MAX_ROUNDS)
    validate_classification(df, results)
    cdf = df.assign(intent=df.message_id.map(lambda i: results[i]["intent"]),
                    confidence=df.message_id.map(lambda i: results[i]["confidence"]))
    cdf["review_flag"] = cdf.confidence.ne("high")
    cdf["language_heuristic"] = cdf.message_text.map(lambda t: "hinglish" if is_hinglish(t) else "english")
    cdf.to_csv(S.OUTPUT_DIR / "classified_messages.csv", index=False)

    # 2. replies
    selected, notes = select_for_replies(cdf, S.REPLY_COUNT)
    replies, reply_warnings = generate_replies(selected, llm, rep_prompt, policy)
    rdf = selected.assign(draft_reply=selected.message_id.map(replies))
    validate_replies(rdf, S.REPLY_COUNT)
    rdf.to_csv(S.OUTPUT_DIR / "selected_replies_review.csv", index=False)

    # 3. final sheet
    sheet = build_sheet(df, results, replies)
    validate_final_sheet(sheet, len(df), S.REPLY_COUNT)
    csv_path, xlsx_path = write_files(sheet, S.OUTPUT_DIR)
    sheet_url = export_to_google_sheets(sheet, args.google_title)

    # 4. optional independent second opinion (agreement is NOT accuracy)
    qa = None
    if args.qa_sample:
        qa_tracker = UsageTracker()
        qa_llm = LLMClient(S.QA_MODEL, qa_tracker)
        ids = random.Random(42).sample(list(df.message_id), min(args.qa_sample, len(df)))
        sample = df[df.message_id.isin(ids)]
        qa_res, _ = classify_all(sample, qa_llm, cls_prompt, args.batch_size, S.MAX_ROUNDS, stage="qa")
        dis = [dict(message_id=i, message_text=df.set_index("message_id").message_text[i],
                    primary=results[i]["intent"], second_opinion=qa_res[i]["intent"])
               for i in ids if qa_res[i]["intent"] != results[i]["intent"]]
        pd.DataFrame(dis, columns=["message_id", "message_text", "primary", "second_opinion"]).to_csv(
            S.OUTPUT_DIR / "qa_disagreements.csv", index=False)
        qa = dict(model=S.QA_MODEL, sample_size=len(ids), disagreements=len(dis),
                  agreement_rate=round(1 - len(dis) / len(ids), 3),
                  note="Model-vs-model agreement; not measured accuracy against Beep's labels.",
                  qa_cost_usd=sum(record_cost(r, load_pricing(S.PRICING_FILE, S.QA_MODEL)) for r in qa_tracker.records))

    # 5. human-review sample (fill reviewer_intent yourself, then compare)
    lows = list(cdf[cdf.review_flag].message_id)
    rest = [i for i in df.message_id if i not in set(lows)]
    sample_ids = lows + random.Random(7).sample(rest, min(30, len(rest)))
    cdf[cdf.message_id.isin(sample_ids)].assign(reviewer_intent="").to_csv(
        S.OUTPUT_DIR / "review_sample.csv", index=False)

    # 6. cost
    cost = build_cost_report(tracker, price, args.model, len(df), S.REPLY_COUNT,
                             S.REPLY_RATE_ASSUMPTION, S.PROJECTION_VOLUME)
    pd.DataFrame(report_rows(cost), columns=["metric", "value"]).to_csv(S.OUTPUT_DIR / "cost_report.csv", index=False)

    report = {
        "input_profile": profile,
        "classification_validation": {"input_count": len(df), "output_count": len(results),
                                      "all_ids_present_once": True, "all_intents_valid": True,
                                      "note": "Coverage check only; accuracy is NOT measured without ground-truth labels."},
        "intent_distribution": dict(Counter(cdf.intent)),
        "confidence_distribution": dict(Counter(cdf.confidence)),
        "low_or_medium_confidence_ids": lows,
        "retry_and_error_log": issues,
        "reply_selection_notes": notes,
        "reply_soft_warnings": reply_warnings,
        "qa_second_opinion": qa,
        "google_sheet_url": sheet_url or "NOT CREATED (no GOOGLE_SERVICE_ACCOUNT_JSON); import the CSV/XLSX manually",
        "files": [str(csv_path), str(xlsx_path)],
        "cost": cost,
    }
    (S.OUTPUT_DIR / "execution_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    p = cost["projection"]
    print(json.dumps(report["intent_distribution"], indent=2))
    print(f"Review-flagged (medium/low confidence): {len(lows)}")
    print(f"Cost per 1,000 messages  A (classification only): ${p['A_classification_only_per_1000_usd']:.4f}   "
          f"B (+replies @ {p['assumed_reply_rate']:.0%}): ${p['B_classification_plus_replies_per_1000_usd']:.4f}")
    print("Google Sheet:", report["google_sheet_url"])


def cli(argv=None):
    """Console entry point: friendly one-line errors and a non-zero exit code instead of a traceback."""
    try:
        main(argv)
        return 0
    except (S.SettingsError, LLMError, DataError, ClassificationError, ReplyError, ValidationError,
            FileNotFoundError) as e:
        print(f"\nERROR ({type(e).__name__}): {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(cli())
