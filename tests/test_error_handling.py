import pytest

from src.classifier import classify_all
from src.llm_client import LLMError, LLMFatalError
from src.reply_generator import generate_replies, select_for_replies
from tests.conftest import FakeLLM


def test_transient_api_error_is_retried_and_all_records_end_up_classified(msgs):
    llm = FakeLLM(fail_first=LLMError("503 overloaded"))
    res, issues = classify_all(msgs, llm, "sys", batch_size=30)
    assert len(res) == 24
    assert any("API error" in i for i in issues)
    assert llm.calls[0][2] is False and all(c[2] for c in llm.calls[1:])   # later calls are flagged as retries
    assert sum(c[1] for c in llm.calls[1:]) == 24                          # all failed records re-sent, in smaller batches


def test_fatal_error_stops_immediately_without_extra_calls(msgs):
    llm = FakeLLM(fail_first=LLMFatalError("401 invalid x-api-key"))
    with pytest.raises(LLMFatalError):
        classify_all(msgs, llm, "sys", batch_size=10)
    assert len(llm.calls) == 1


def test_reply_generation_fatal_error_propagates(msgs):
    res, _ = classify_all(msgs, FakeLLM(), "sys")
    df = msgs.assign(intent=msgs.message_id.map(lambda i: res[i]["intent"]),
                     confidence=msgs.message_id.map(lambda i: res[i]["confidence"]))
    sel, _ = select_for_replies(df, 10)
    with pytest.raises(LLMFatalError):
        generate_replies(sel, FakeLLM(fail_first=LLMFatalError("bad request")), "{policy}", "P")


def test_reply_generation_recovers_from_transient_error(msgs):
    res, _ = classify_all(msgs, FakeLLM(), "sys")
    df = msgs.assign(intent=msgs.message_id.map(lambda i: res[i]["intent"]),
                     confidence=msgs.message_id.map(lambda i: res[i]["confidence"]))
    sel, _ = select_for_replies(df, 10)
    replies, _ = generate_replies(sel, FakeLLM(fail_first=LLMError("timeout")), "{policy}", "P")
    assert len(replies) == 10
