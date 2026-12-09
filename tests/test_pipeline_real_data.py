import json
from pathlib import Path

import pandas as pd
import pytest

import main as M
from config.settings import INTENTS
from make_submission_summary import build_summary
from tests.conftest import WiredFake

DATA = Path(__file__).resolve().parents[1] / "data" / "support_messages_200.csv"


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    out = tmp_path_factory.mktemp("out")
    mp = pytest.MonkeyPatch()
    mp.setattr(M, "LLMClient", WiredFake)
    mp.setattr(M.S, "OUTPUT_DIR", out)
    mp.delenv("GOOGLE_SERVICE_ACCOUNT_JSON", raising=False)
    try:
        M.main(["--input", str(DATA), "--qa-sample", "20"])
    finally:
        mp.undo()
    return out


def test_sheet_has_exactly_three_columns_and_200_records(run):
    sheet = pd.read_csv(run / "beep_support_automation.csv", dtype=str, keep_default_na=False)
    src = pd.read_csv(DATA, dtype=str, keep_default_na=False)
    assert list(sheet.columns) == ["message_id", "intent", "draft_reply"]
    assert len(sheet) == 200 and list(sheet.message_id) == list(src.message_id)
    assert sheet.message_id.is_unique


def test_every_row_has_one_valid_intent_and_all_eight_are_present(run):
    sheet = pd.read_csv(run / "beep_support_automation.csv", dtype=str, keep_default_na=False)
    assert sheet.intent.isin(INTENTS).all()
    assert set(sheet.intent) == set(INTENTS)


def test_exactly_ten_non_empty_replies_and_190_empty(run):
    sheet = pd.read_csv(run / "beep_support_automation.csv", dtype=str, keep_default_na=False)
    filled = sheet[sheet.draft_reply.str.strip() != ""]
    assert len(filled) == 10 and (sheet.draft_reply.str.strip() == "").sum() == 190
    assert set(filled.intent) == set(INTENTS)             # at least one reply per intent
    assert filled.draft_reply.map(lambda r: len(r.split()) < 60).all()


def test_xlsx_matches_csv(run):
    x = pd.read_excel(run / "beep_support_automation.xlsx", dtype=str).fillna("")
    c = pd.read_csv(run / "beep_support_automation.csv", dtype=str, keep_default_na=False)
    assert list(x.columns) == ["message_id", "intent", "draft_reply"] and x.equals(c)


def test_diagnostics_stay_out_of_the_submission_sheet_but_exist_separately(run):
    for name in ["classified_messages.csv", "cost_report.csv", "execution_report.json", "review_sample.csv",
                 "selected_replies_review.csv", "qa_disagreements.csv"]:
        assert (run / name).exists(), name
    rep = json.loads((run / "execution_report.json").read_text())
    assert "NOT measured" in rep["classification_validation"]["note"]
    assert rep["google_sheet_url"].startswith("NOT CREATED")      # never pretends a sheet exists
    assert "Model-vs-model agreement" in rep["qa_second_opinion"]["note"]


def test_submission_summary_is_built_only_from_the_report(run):
    rep = json.loads((run / "execution_report.json").read_text())
    text = build_summary(rep)
    assert "per 1,000 messages" in text and "NOT CREATED" in text and "Accuracy against Beep" not in text
