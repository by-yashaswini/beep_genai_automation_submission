"""Final 3-column sheet: CSV + XLSX always; Google Sheets only when credentials are configured."""
import os

import pandas as pd

from src.validator import SHEET_COLUMNS


def build_sheet(input_df, results, replies):
    return pd.DataFrame({
        "message_id": list(input_df.message_id),
        "intent": [results[i]["intent"] for i in input_df.message_id],
        "draft_reply": [replies.get(i, "") for i in input_df.message_id],
    })[SHEET_COLUMNS]


def write_files(sheet_df, out_dir):
    csv_path, xlsx_path = out_dir / "beep_support_automation.csv", out_dir / "beep_support_automation.xlsx"
    sheet_df.to_csv(csv_path, index=False, encoding="utf-8")
    sheet_df.to_excel(xlsx_path, index=False, sheet_name="support_automation")
    return csv_path, xlsx_path


def export_to_google_sheets(sheet_df, title):
    """Needs GOOGLE_SERVICE_ACCOUNT_JSON (path). Returns URL, or None when not configured.
    The sheet is private unless GOOGLE_SHARE_WITH_EMAIL / GOOGLE_SHARE_ANYONE=true are set."""
    cred = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")
    if not cred or not os.path.exists(cred):
        return None
    import gspread

    gc = gspread.service_account(filename=cred)
    sh = gc.create(title)
    ws = sh.sheet1
    ws.update([SHEET_COLUMNS] + sheet_df.astype(str).values.tolist(), value_input_option="RAW")
    email = os.getenv("GOOGLE_SHARE_WITH_EMAIL")
    if email:
        sh.share(email, perm_type="user", role="writer")
    if os.getenv("GOOGLE_SHARE_ANYONE", "").lower() == "true":
        sh.share(None, perm_type="anyone", role="reader")
    return sh.url
