"""Gemini API wrapper using Google's official google-genai SDK and JSON-schema output."""
import json
import os

from config.settings import get_model_spec
from src.cost_calculator import UsageTracker


class LLMError(Exception):
    """Retryable API or response failure."""


class LLMFatalError(LLMError):
    """Configuration, credentials, permission, or invalid-request failure."""


class LLMClient:
    def __init__(self, model: str, tracker: UsageTracker, api_key: str | None = None,
                 max_tokens: int = 8192, client=None):
        self.spec = get_model_spec(model)
        self.model, self.tracker, self.max_tokens = model, tracker, max_tokens
        if client is None:
            key = (api_key or os.getenv("GEMINI_API_KEY") or "").strip()
            if not key:
                raise LLMFatalError("GEMINI_API_KEY is not set. Add your Google AI Studio key to the local .env file.")
            try:
                from google import genai
            except ImportError as e:
                raise LLMFatalError("The google-genai package is missing. Run: pip install -r requirements.txt") from e
            client = genai.Client(api_key=key)
        self.client = client

    @staticmethod
    def _json_schema(tool):
        # Gemini structured output supports a JSON Schema subset; remove the strict-tool-only
        # additionalProperties keyword. Local validators still enforce exact fields and labels.
        schema = json.loads(json.dumps(tool["input_schema"]))
        def clean(node):
            if isinstance(node, dict):
                node.pop("additionalProperties", None)
                for value in node.values(): clean(value)
            elif isinstance(node, list):
                for value in node: clean(value)
        clean(schema)
        return schema

    def build_request(self, system, user, tool):
        return {
            "model": self.model,
            "contents": user,
            "config": {
                "system_instruction": system,
                "response_mime_type": "application/json",
                "response_schema": self._json_schema(tool),
                "max_output_tokens": self.max_tokens,
            },
        }

    def call_tool(self, stage, system, user, tool, is_retry=False):
        req = self.build_request(system, user, tool)
        try:
            resp = self.client.models.generate_content(**req)
        except Exception as e:  # SDK error classes vary across google-genai versions
            status = getattr(e, "code", None) or getattr(e, "status_code", None)
            message = f"{type(e).__name__}: {e}"
            if status in (400, 401, 403, 404) or any(x in message.lower() for x in
                    ("api key not valid", "permission denied", "invalid argument", "model not found")):
                raise LLMFatalError(message) from e
            raise LLMError(message) from e

        usage = getattr(resp, "usage_metadata", None)
        if usage is not None:
            self.tracker.add(
                stage=stage, model=self.model,
                input_tokens=getattr(usage, "prompt_token_count", 0) or 0,
                output_tokens=getattr(usage, "candidates_token_count", 0) or 0,
                cache_read=getattr(usage, "cached_content_token_count", 0) or 0,
                is_retry=is_retry,
            )
        raw = getattr(resp, "text", None)
        if not raw:
            raise LLMError("Gemini returned an empty structured response.")
        try:
            data = json.loads(raw)
        except (TypeError, json.JSONDecodeError) as e:
            raise LLMError(f"Gemini returned invalid JSON: {raw[:300]}") from e
        if not isinstance(data, dict):
            raise LLMError("Gemini response must be a JSON object.")
        return data
