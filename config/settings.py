"""Central configuration. Secrets come from environment / .env only."""
import json
import os
import re
from pathlib import Path



class SettingsError(ValueError):
    """Raised when an environment setting has an invalid value."""


def parse_batch_size(raw, default=25, name="BEEP_BATCH_SIZE"):
    """Return a positive whole number. Blank/None -> default. Anything else invalid -> SettingsError."""
    if raw is None or str(raw).strip() == "":
        return default
    try:
        value = int(str(raw).strip())
    except ValueError:
        raise SettingsError(f"{name} must be a positive whole number, got {raw!r}.") from None
    if value < 1:
        raise SettingsError(f"{name} must be a positive whole number (1 or more), got {raw!r}.")
    return value


def load_model_registry(path=None):
    """Models we are allowed to call = entries in config/pricing.json (IDs verified against Gemini API pricing documentation)."""
    with open(path or PRICING_FILE, encoding="utf-8") as f:
        return json.load(f)["models"]


def get_model_spec(model, path=None):
    """Return the registry entry for `model`, or raise SettingsError. Never guesses a model or its price."""
    registry = load_model_registry(path)
    if not isinstance(model, str) or not re.fullmatch(r"gemini-[a-z0-9.]+(?:-[a-z0-9]+)*", model):
        raise SettingsError(f"Invalid model ID {model!r}. Expected a Gemini model ID such as 'gemini-2.5-flash'.")
    if model not in registry:
        raise SettingsError(
            f"Model '{model}' is not in config/pricing.json (known: {', '.join(sorted(registry))}). "
            "Only add a model after verifying its ID and pricing in Google's Gemini API docs."
        )
    return {"id": model, **registry[model]}


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
PROMPTS_DIR = ROOT / "prompts"
OUTPUT_DIR = ROOT / "output"
PRICING_FILE = ROOT / "config" / "pricing.json"

INTENTS = [
    "payment_failed",
    "refund_request",
    "certificate_not_received",
    "login_issue",
    "course_access",
    "price_question",
    "job_guarantee_question",
    "stop_messages",
]
CONFIDENCE_LEVELS = ["high", "medium", "low"]

MODEL = os.getenv("BEEP_MODEL") or "gemini-3.5-flash-lite"
QA_MODEL = os.getenv("BEEP_QA_MODEL") or "gemini-3.5-flash-lite"
BATCH_SIZE = parse_batch_size(os.getenv("BEEP_BATCH_SIZE"))
MAX_ROUNDS = 3            # initial attempt + 2 retries of only the failed records
REPLY_COUNT = 10
MAX_REPLY_WORDS = 59      # "fewer than 60 words"
REPLY_RATE_ASSUMPTION = 0.05   # 10 of 200 -> illustrative scaling only
PROJECTION_VOLUME = 1000
