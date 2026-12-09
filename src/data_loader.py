"""Load and profile the input CSV. Nothing is dropped or rewritten."""
import pandas as pd

from src.text_utils import is_hinglish

ID_CANDIDATES = ["message_id", "id", "msg_id", "messageid", "message id"]
TEXT_CANDIDATES = ["message", "message_text", "text", "body", "content",
                   "customer_message", "student_message", "query", "msg"]


class DataError(Exception):
    pass


def load_messages(path):
    """Return (df[message_id, message_text], profile). IDs/text are kept as original strings."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    cols = {c.strip().lower(): c for c in df.columns}
    id_col = next((cols[c] for c in ID_CANDIDATES if c in cols), None)
    text_col = next((cols[c] for c in TEXT_CANDIDATES if c in cols), None)
    if id_col is None or text_col is None:
        raise DataError(f"Could not find id/text columns. Columns present: {list(df.columns)}")

    out = pd.DataFrame({"message_id": df[id_col].str.strip(), "message_text": df[text_col]})

    missing_ids = int((out.message_id == "").sum())
    if missing_ids:
        raise DataError(f"{missing_ids} rows have an empty message ID; fix the input rather than guess.")
    dup_ids = out.message_id[out.message_id.duplicated(keep=False)].unique().tolist()
    if dup_ids:
        raise DataError(f"Duplicate message IDs: {dup_ids[:20]}")

    stripped = out.message_text.str.strip()
    profile = {
        "source_columns": list(df.columns),
        "id_column": id_col,
        "text_column": text_col,
        "row_count": len(out),
        "empty_text_rows": out.message_id[stripped == ""].tolist(),
        "duplicate_text_rows": int(stripped.duplicated(keep="first").sum()),
        "very_short_messages(<3 chars)": out.message_id[stripped.str.len() < 3].tolist(),
        "very_long_messages(>500 chars)": out.message_id[stripped.str.len() > 500].tolist(),
        "hinglish_share_heuristic": round(float(out.message_text.map(is_hinglish).mean()), 3) if len(out) else 0.0,
    }
    return out, profile
