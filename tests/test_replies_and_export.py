import pytest
from config.settings import INTENTS
from src.classifier import classify_all
from src.exporter import build_sheet, write_files
from src.reply_generator import ReplyError, generate_replies, select_for_replies
from src.validator import ValidationError, validate_final_sheet, validate_replies
from tests.conftest import FakeLLM, GOOD_REPLIES


def classified(msgs):
    res, _ = classify_all(msgs, FakeLLM(), "sys")
    df = msgs.assign(intent=msgs.message_id.map(lambda i: res[i]["intent"]),
                     confidence=msgs.message_id.map(lambda i: res[i]["confidence"]))
    return df, res


def test_selects_exactly_ten_covering_all_intents(msgs):
    df, _ = classified(msgs)
    sel, notes = select_for_replies(df, 10)
    assert len(sel) == 10 and sel.message_id.is_unique
    assert set(sel.intent) == set(INTENTS) and notes == []


def test_missing_intent_is_reported_not_invented(msgs):
    df, _ = classified(msgs)
    df = df[df.intent != "price_question"]
    sel, notes = select_for_replies(df, 10)
    assert "price_question" not in set(sel.intent)
    assert any("price_question" in n for n in notes)


def test_generates_and_validates_ten_replies(msgs):
    df, _ = classified(msgs)
    sel, _ = select_for_replies(df, 10)
    replies, _ = generate_replies(sel, FakeLLM(), "policy: {policy}", "POLICY")
    assert len(replies) == 10
    validate_replies(sel.assign(draft_reply=sel.message_id.map(replies)), 10)


def test_bad_reply_is_regenerated_with_fix_notes(msgs):
    df, _ = classified(msgs)
    sel, _ = select_for_replies(df, 10)
    target = sel[sel.intent == "job_guarantee_question"].message_id.iloc[0]
    llm = FakeLLM(bad_replies={target: "You will get a job guaranteed, great skills and certificate."})
    replies, _ = generate_replies(sel, llm, "{policy}", "P")
    assert "cannot" in replies[target]
    assert any(c[2] for c in llm.calls)              # a retry happened


def test_persistently_bad_reply_raises(msgs):
    df, _ = classified(msgs)
    sel, _ = select_for_replies(df, 10)

    class Stubborn(FakeLLM):
        def call_tool(self, stage, system, user, tool, is_retry=False):
            out = super().call_tool(stage, system, user, tool, is_retry)
            out["replies"][0]["reply"] = "ok \U0001F600"
            return out
    with pytest.raises(ReplyError):
        generate_replies(sel, Stubborn(), "{policy}", "P", max_attempts=2)


def test_final_sheet_has_exactly_three_columns_and_ten_replies(msgs, tmp_path):
    df, res = classified(msgs)
    sel, _ = select_for_replies(df, 10)
    replies, _ = generate_replies(sel, FakeLLM(), "{policy}", "P")
    sheet = build_sheet(msgs, res, replies)
    validate_final_sheet(sheet, len(msgs), 10)
    assert list(sheet.columns) == ["message_id", "intent", "draft_reply"]
    assert (sheet.draft_reply != "").sum() == 10
    csv_path, xlsx_path = write_files(sheet, tmp_path)
    assert csv_path.exists() and xlsx_path.exists()


def test_final_sheet_validation_failures(msgs):
    df, res = classified(msgs)
    sheet = build_sheet(msgs, res, {})
    with pytest.raises(ValidationError, match="non-empty"):
        validate_final_sheet(sheet, len(msgs), 10)
    with pytest.raises(ValidationError, match="columns"):
        validate_final_sheet(sheet.assign(extra=1), len(msgs), 0)
