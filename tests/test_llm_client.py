import json
from types import SimpleNamespace
import pytest
from config.settings import SettingsError
from src.classifier import TOOL as CLS_TOOL
from src.cost_calculator import UsageTracker
from src.llm_client import LLMClient, LLMError, LLMFatalError

MODEL = "gemini-2.5-flash"

class FakeModels:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.requests = response, error, []
    def generate_content(self, **kw):
        self.requests.append(kw)
        if self.error: raise self.error
        return self.response
class FakeClient:
    def __init__(self, response=None, error=None):
        self.models = FakeModels(response, error)

def fake_response(data=None, inp=120, out=30):
    return SimpleNamespace(text=json.dumps(data or {"items": []}), usage_metadata=SimpleNamespace(
        prompt_token_count=inp, candidates_token_count=out, cached_content_token_count=0))

def make(response=None, error=None):
    f=FakeClient(response, error)
    return LLMClient(MODEL, UsageTracker(), client=f), f

def test_structured_json_request_contains_system_schema_and_no_sampling_params():
    llm,_=make(fake_response())
    req=llm.build_request("system", "user", CLS_TOOL)
    assert req["model"] == MODEL and req["contents"] == "user"
    assert req["config"]["system_instruction"] == "system"
    assert req["config"]["response_mime_type"] == "application/json"
    assert req["config"]["response_schema"]["required"] == CLS_TOOL["input_schema"]["required"]
    assert "additionalProperties" not in req["config"]["response_schema"]
    assert not ({"temperature", "top_p", "top_k"} & set(req["config"]))

def test_returns_json_and_records_actual_usage():
    payload={"items":[{"id":"M1","intent":"login_issue","confidence":"high"}]}
    llm,f=make(fake_response(payload,120,30))
    assert llm.call_tool("classification","s","u",CLS_TOOL,is_retry=True)==payload
    assert llm.tracker.records == [dict(stage="classification",model=MODEL,input_tokens=120,output_tokens=30,
        cache_read=0,cache_write=0,is_retry=True)]
    assert len(f.models.requests)==1

def test_invalid_json_is_retryable():
    llm,_=make(SimpleNamespace(text="not-json",usage_metadata=None))
    with pytest.raises(LLMError,match="invalid JSON"):
        llm.call_tool("classification","s","u",CLS_TOOL)

def test_api_key_required(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    with pytest.raises(LLMFatalError,match="GEMINI_API_KEY"):
        LLMClient(MODEL,UsageTracker())

def test_fatal_api_error_classification():
    class E(Exception): code=403
    llm,_=make(error=E("permission denied"))
    with pytest.raises(LLMFatalError): llm.call_tool("classification","s","u",CLS_TOOL)

def test_transient_api_error_is_retryable():
    class E(Exception): code=503
    llm,_=make(error=E("overloaded"))
    with pytest.raises(LLMError): llm.call_tool("classification","s","u",CLS_TOOL)

def test_unknown_model_rejected():
    with pytest.raises(SettingsError): LLMClient("gemini-not-a-real-model",UsageTracker(),client=object())
