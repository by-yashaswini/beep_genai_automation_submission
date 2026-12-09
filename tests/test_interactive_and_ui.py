from pathlib import Path

import pytest

from src.interactive import classify_and_draft
from tests.conftest import FakeLLM

CLS, REP, POLICY = "cls", "{policy}", "policy text"


def test_classify_and_draft_returns_intent_and_valid_reply():
    r = classify_and_draft("UPI payment failed, money debited", FakeLLM(), CLS, REP, POLICY)
    assert r["intent"] == "payment_failed" and r["confidence"] == "high"
    assert r["reply"] and r["reply_words"] < 60 and r["reply_errors"] == []


def test_classification_only_mode_makes_no_reply_call():
    llm = FakeLLM()
    r = classify_and_draft("do you give job guarantee", llm, CLS, REP, POLICY, draft_reply=False)
    assert r["intent"] == "job_guarantee_question" and r["reply"] is None
    assert all(c[0] == "classification" for c in llm.calls)


def test_empty_message_is_rejected():
    with pytest.raises(ValueError):
        classify_and_draft("   ", FakeLLM(), CLS, REP, POLICY)


def test_reply_that_breaks_policy_is_reported_not_returned():
    class Bad(FakeLLM):
        def call_tool(self, stage, system, user, tool, is_retry=False):
            out = super().call_tool(stage, system, user, tool, is_retry)
            if stage == "reply_generation":
                out["replies"][0]["reply"] = "ok \U0001F600"
            return out
    r = classify_and_draft("stop messages", Bad(), CLS, REP, POLICY)
    assert r["reply"] is None and r["reply_errors"]


def test_streamlit_app_end_to_end_with_fake_llm():
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30)
    at.session_state["_llm_override"] = FakeLLM()
    at.run()
    assert not at.exception
    at.text_area[0].set_value("UPI payment failed, money debited")
    at.button[0].click().run()
    assert not at.exception
    assert at.subheader[0].value == "payment_failed"
