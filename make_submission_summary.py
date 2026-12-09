import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def build_summary(report: dict) -> str:
    c, p = report["cost"], report["cost"]["projection"]
    cls, rep = c["classification"], c["reply_generation"]
    dist = "\n".join(f"- {k}: {v}" for k, v in sorted(report["intent_distribution"].items()))
    qa = report.get("qa_second_opinion")
    qa_txt = (f"Second-opinion check ({qa['model']}) on {qa['sample_size']} messages: {qa['disagreements']} disagreements "
              f"(agreement {qa['agreement_rate']:.1%}). {qa['note']}") if qa else \
        "No second-opinion run was made. Accuracy against Beep's labels has not been measured."
    return f"""# Submission summary - Pehla Kadam support automation

**Workflow:** Python pipeline (`python main.py`) using `{c['model']}` via the Google Gemini API; prompts in `prompts/`.

**Output:** `output/beep_support_automation.csv` / `.xlsx` (message_id, intent, draft_reply) - {report['classification_validation']['output_count']} rows, 10 drafted replies.
Google Sheet: {report['google_sheet_url']}

## Intent distribution (model output, not verified accuracy)
{dist}

Low/medium-confidence messages flagged for review: {len(report['low_or_medium_confidence_ids'])}.
{qa_txt}

## Cost per 1,000 messages (from measured token usage)
- Pricing: ${c['pricing_per_mtok']['input_per_mtok']}/MTok input, ${c['pricing_per_mtok']['output_per_mtok']}/MTok output; verified {c['pricing_verified_on']} ({', '.join(c['pricing_sources'] or [])}).
- Classification run: {cls['requests']} requests, {cls['input_tokens']} input / {cls['output_tokens']} output tokens ({cls['retry_requests']} retry requests) = ${cls['cost_usd']:.6f} for {cls['messages']} messages.
- Reply run: {rep['requests']} requests, {rep['input_tokens']} input / {rep['output_tokens']} output tokens = ${rep['cost_usd']:.6f} for {rep['replies']} replies.
- **A. Classification only: ${p['A_classification_only_per_1000_usd']:.4f} per 1,000 messages**
- **B. Classification + replies at {p['assumed_reply_rate']:.0%} reply rate: ${p['B_classification_plus_replies_per_1000_usd']:.4f} per 1,000 messages**
- Formulas: A = {p['formula_A']}; B = {p['formula_B']}.
- {p['caveat']}

## Rerun
`pip install -r requirements.txt`, set `GEMINI_API_KEY` in `.env`, place the CSV in `data/`, run `python main.py`.
"""


def main():
    rp = ROOT / "output" / "execution_report.json"
    if not rp.exists():
        print("output/execution_report.json not found - run `python main.py` first.", file=sys.stderr)
        return 1
    out = ROOT / "docs" / "SUBMISSION_SUMMARY.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(build_summary(json.loads(rp.read_text(encoding="utf-8"))), encoding="utf-8")
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
