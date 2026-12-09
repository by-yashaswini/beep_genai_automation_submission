
import importlib
import re
from pathlib import Path

import pytest

from config import settings
from config.settings import SettingsError, parse_batch_size
from src.cost_calculator import load_pricing

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("25", 25),
        (" 7 ", 7),
        ("1", 1),
        (None, 25),
        ("", 25),
        ("  ", 25),
    ],
)
def test_valid_or_blank_batch_size(raw, expected):
    assert parse_batch_size(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["0", "-3", "abc", "25.5", "1e2", "True", "10 20"],
)
def test_invalid_batch_size_rejected(raw):
    with pytest.raises(SettingsError, match="BEEP_BATCH_SIZE"):
        parse_batch_size(raw)


def test_settings_reads_env_at_import_and_rejects_bad_value(monkeypatch):
    monkeypatch.setenv("BEEP_BATCH_SIZE", "7")
    monkeypatch.setenv("BEEP_MODEL", "gemini-2.5-flash")

    try:
        assert importlib.reload(settings).BATCH_SIZE == 7

        monkeypatch.setenv("BEEP_BATCH_SIZE", "0")

        # reload recreates the SettingsError class, so match on its base class + message
        with pytest.raises(ValueError, match="BEEP_BATCH_SIZE"):
            importlib.reload(settings)
    finally:
        monkeypatch.delenv("BEEP_BATCH_SIZE", raising=False)
        monkeypatch.delenv("BEEP_MODEL", raising=False)
        importlib.reload(settings)


def test_blank_model_env_falls_back_to_default(monkeypatch):
    monkeypatch.setenv("BEEP_MODEL", "")

    try:
        assert importlib.reload(settings).MODEL == "gemini-3.5-flash-lite"
    finally:
        monkeypatch.delenv("BEEP_MODEL", raising=False)
        importlib.reload(settings)


def test_dotenv_values_are_picked_up_when_loaded_before_settings(
    tmp_path, monkeypatch
):
    from dotenv import load_dotenv

    env = tmp_path / ".env"
    env.write_text(
        "BEEP_BATCH_SIZE=9\n"
        "BEEP_MODEL=gemini-2.5-flash\n"
    )

    monkeypatch.delenv("BEEP_BATCH_SIZE", raising=False)
    monkeypatch.delenv("BEEP_MODEL", raising=False)

    try:
        load_dotenv(env)
        reloaded = importlib.reload(settings)

        assert (reloaded.BATCH_SIZE, reloaded.MODEL) == (
            9,
            "gemini-2.5-flash",
        )
    finally:
        monkeypatch.delenv("BEEP_BATCH_SIZE", raising=False)
        monkeypatch.delenv("BEEP_MODEL", raising=False)
        importlib.reload(settings)


def test_main_loads_dotenv_before_importing_settings():
    src = (ROOT / "main.py").read_text()

    assert src.index("load_dotenv(") < src.index("from config import settings")
    assert not re.search(
        r"^from (config|src)\b",
        src[: src.index("load_dotenv(")],
        re.M,
    )


def test_default_models_have_matching_pricing_entries():
    for model in (settings.MODEL, settings.QA_MODEL):
        assert load_pricing(
            settings.PRICING_FILE, model
        )["input_per_mtok"] > 0
