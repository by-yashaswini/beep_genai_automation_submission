import pytest
from config.settings import INTENTS
from src.classifier import ClassificationError, classify_all, parse_items
from src.validator import ValidationError, validate_classification
from tests.conftest import FakeLLM


def test_parse_rejects_invalid_label_and_unknown_and_duplicate_ids():
    payload = {"items": [
        {"id": "1", "intent": "payment_failed", "confidence": "high"},
        {"id": "1", "intent": "login_issue", "confidence": "high"},        # duplicate
        {"id": "2", "intent": "Payment_Failed", "confidence": "high"},     # wrong case
        {"id": "9", "intent": "login_issue", "confidence": "high"},        # not requested
        {"id": "3", "intent": "login_issue", "confidence": "sure"},        # bad confidence
    ]}
    ok, problems = parse_items(payload, {"1", "2", "3"})
    assert ok == {"1": {"intent": "payment_failed", "confidence": "high"}}
    assert len(problems) == 4


def test_parse_malformed_payload():
    assert parse_items({"nope": 1}, {"1"})[0] == {}
    assert parse_items("text", {"1"})[0] == {}


def test_all_messages_classified_with_batches(msgs):
    llm = FakeLLM()
    res, issues = classify_all(msgs, llm, "sys", batch_size=10)
    validate_classification(msgs, res)
    assert len(res) == 24 and all(r["intent"] in INTENTS for r in res.values())
    assert [c[1] for c in llm.calls] == [10, 10, 4]


def test_only_failed_records_are_retried(msgs):
    llm = FakeLLM(drop={"M001", "M002"}, bad={"M003"})
    res, issues = classify_all(msgs, llm, "sys", batch_size=30)
    assert len(res) == 24
    retries = [c for c in llm.calls if c[2]]
    assert sum(c[1] for c in retries) == 3          # just the 3 failed ids, not all 24
    assert any("invalid intent" in i for i in issues)


def test_persistent_failure_raises_instead_of_guessing(msgs):
    class Broken(FakeLLM):
        def call_tool(self, *a, **k):
            return {"items": []}
    with pytest.raises(ClassificationError):
        classify_all(msgs, Broken(), "sys", batch_size=30, max_rounds=2)


def test_validate_classification_catches_problems(msgs):
    res, _ = classify_all(msgs, FakeLLM(), "sys")
    res.pop("M001")
    with pytest.raises(ValidationError, match="missing"):
        validate_classification(msgs, res)
    res["M001"] = {"intent": "bogus", "confidence": "high"}
    with pytest.raises(ValidationError, match="invalid"):
        validate_classification(msgs, res)
    res["M001"] = {"intent": "login_issue", "confidence": "high"}
    res["EXTRA"] = {"intent": "login_issue", "confidence": "high"}
    with pytest.raises(ValidationError, match="extra"):
        validate_classification(msgs, res)
