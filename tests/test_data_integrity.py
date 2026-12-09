import hashlib
from pathlib import Path

from config.settings import INTENTS
from src.data_loader import load_messages

DATA = Path(__file__).resolve().parents[1] / "data"


def test_original_input_files_are_unchanged():
    lines = (DATA / "SHA256SUMS.txt").read_text().splitlines()
    assert len(lines) == 2
    for line in lines:
        digest, name = line.split()
        assert hashlib.sha256((DATA / name).read_bytes()).hexdigest() == digest, name


def test_real_csv_has_200_unique_records():
    df, prof = load_messages(DATA / "support_messages_200.csv")
    assert len(df) == 200 and df.message_id.is_unique and prof["empty_text_rows"] == []
    assert prof["source_columns"] == ["message_id", "received_at", "message"]


def test_policy_names_all_eight_intents():
    text = (DATA / "reply_policy.txt").read_text(encoding="utf-8")
    assert len(INTENTS) == 8 and all(i in text for i in INTENTS)
