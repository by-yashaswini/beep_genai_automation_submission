"""All quality gates: classification coverage, reply policy checks, final-sheet shape."""
import re

from config.settings import INTENTS, MAX_REPLY_WORDS
from src.text_utils import count_words, has_emoji, hinglish_hits, is_hinglish

SHEET_COLUMNS = ["message_id", "intent", "draft_reply"]


class ValidationError(Exception):
    pass


def validate_classification(input_df, results):
    """Coverage check (NOT an accuracy check): every id once, one valid intent each, nothing extra."""
    in_ids = list(input_df.message_id)
    problems = []
    if len(in_ids) != len(set(in_ids)):
        problems.append("duplicate input ids")
    missing = [i for i in in_ids if i not in results]
    extra = [i for i in results if i not in set(in_ids)]
    if missing:
        problems.append(f"missing ids: {missing[:10]}")
    if extra:
        problems.append(f"extra ids: {extra[:10]}")
    bad = [i for i, r in results.items() if r.get("intent") not in INTENTS]
    if bad:
        problems.append(f"invalid intents for ids: {bad[:10]}")
    if len(results) != len(in_ids):
        problems.append(f"count mismatch: input {len(in_ids)} vs output {len(results)}")
    if problems:
        raise ValidationError("; ".join(problems))


_NUM = r"(?:\d+\s*(?:-|–|to|se)\s*\d+|\d+)"
_TIMELINE = re.compile(rf"{_NUM}\s*(?:working\s+)?(?:minutes?|mins?|hours?|hrs?|days?|din|ghant\w*)", re.I)
_FIVE_SEVEN = re.compile(r"5\s*(?:-|–|to|se)\s*7", re.I)
_NEGATION = re.compile(r"\b(not|no|cannot|can't|nahi|nahin|nhi|never|na)\b", re.I)


def check_reply(reply, intent, message_text=""):
    """Return (errors, warnings). Errors block a reply; warnings go to the human reviewer."""
    errors, warnings = [], []
    r = (reply or "").strip()
    low = r.lower()
    if not r:
        return ["empty reply"], warnings
    if count_words(r) > MAX_REPLY_WORDS:
        errors.append(f"too long: {count_words(r)} words (must be under 60)")
    if has_emoji(r):
        errors.append("contains emoji")
    if re.search(r"\binstant(ly)?\b|\bturant\b", low) and intent in ("payment_failed", "refund_request"):
        errors.append("mentions instant refund wording")

    if intent == "payment_failed":
        if not _FIVE_SEVEN.search(r): errors.append("missing 5-7 working days reversal")
        if "upi" not in low: errors.append("does not ask for UPI transaction ID")
    elif intent == "refund_request":
        if not re.search(r"\b7\b|seven|saat", low): errors.append("missing 7-day condition")
        if "30" not in low: errors.append("missing 30% watched condition")
        if not re.search(r"switch|badal|change", low): errors.append("missing course-switch offer")
        if re.search(r"refund\s+(has been|is)\s+(approved|processed|initiated)", low):
            errors.append("claims refund approved/processed")
    elif intent == "certificate_not_received":
        if not re.search(r"\b24\b", low): errors.append("missing 24-hour issue time")
        if re.search(r"name|naam", message_text.lower()) and not re.search(r"\b48\b", low):
            errors.append("message mentions name but reply lacks 48-hour name correction")
    elif intent == "job_guarantee_question":
        if re.search(r"will\s+(get|receive)\s+(a\s+)?(job|placement|internship)|100%\s*(job|placement)|pakka|definitely", low):
            errors.append("promises job/placement")
        if not _NEGATION.search(r): errors.append("does not clearly decline to promise a job")
        if not re.search(r"skill|certificate|practice|abhyas|prakti", low): errors.append("does not state skills/certificate/practice")
    elif intent == "price_question":
        if "249" not in r and "1,499" not in r and "1499" not in r: errors.append("missing price")
        if re.search(r"(use|apply)\s+(the\s+)?(code|coupon)|emi\s+(is\s+)?available", low):
            errors.append("implies discount code or EMI exists")
    elif intent == "stop_messages":
        if "\n" in r: errors.append("unsubscribe reply must be one line")
        if count_words(r) > 20: errors.append("unsubscribe reply too long for one short line")
        if not re.search(r"unsubscrib|stop|band|opt", low): errors.append("does not confirm unsubscription")
        if len(re.findall(r"[.!?](?:\s|$)", r)) > 1: errors.append("more than one sentence")
    elif intent in ("login_issue", "course_access"):
        if _TIMELINE.search(r): errors.append("invents a timeline")
        if re.search(r"reset|clear (your )?(cache|cookies)|reinstall|re-install|update the app|try again", low):
            errors.append("invents troubleshooting steps")

    # language (soft): heuristic only
    if message_text:
        if is_hinglish(message_text) and not is_hinglish(r) and intent != "stop_messages":
            warnings.append("customer wrote Hinglish; reply may be English-only")
        if not is_hinglish(message_text) and hinglish_hits(r) >= 3:
            warnings.append("customer wrote English; reply looks Hinglish")
    return errors, warnings


def validate_replies(replies_df, expected_count):
    """replies_df: message_id, intent, draft_reply (+ message_text)."""
    problems = []
    if len(replies_df) != expected_count:
        problems.append(f"expected {expected_count} replies, got {len(replies_df)}")
    for row in replies_df.itertuples():
        errs, _ = check_reply(row.draft_reply, row.intent, getattr(row, "message_text", ""))
        problems += [f"{row.message_id}: {e}" for e in errs]
    if problems:
        raise ValidationError("; ".join(problems))


def validate_final_sheet(sheet_df, n_messages, n_replies):
    problems = []
    if list(sheet_df.columns) != SHEET_COLUMNS:
        problems.append(f"columns must be exactly {SHEET_COLUMNS}, got {list(sheet_df.columns)}")
    if len(sheet_df) != n_messages:
        problems.append(f"expected {n_messages} rows, got {len(sheet_df)}")
    if not sheet_df.intent.isin(INTENTS).all():
        problems.append("row(s) with invalid intent")
    filled = int((sheet_df.draft_reply.fillna("").str.strip() != "").sum())
    if filled != n_replies:
        problems.append(f"expected {n_replies} non-empty draft_reply cells, got {filled}")
    if sheet_df.message_id.duplicated().any():
        problems.append("duplicate message_id rows")
    if problems:
        raise ValidationError("; ".join(problems))
