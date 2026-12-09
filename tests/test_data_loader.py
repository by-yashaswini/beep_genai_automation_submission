import pytest
from src.data_loader import DataError, load_messages


def write(tmp_path, body):
    p = tmp_path / "m.csv"
    p.write_text(body, encoding="utf-8")
    return p


def test_loads_and_preserves_ids_and_text(tmp_path):
    df, prof = load_messages(write(tmp_path, "message_id,message\n001,Mera paisa kat gaya\n002,  STOP \n"))
    assert list(df.message_id) == ["001", "002"]           # leading zeros preserved
    assert df.message_text[1] == "  STOP "                  # original text untouched
    assert prof["row_count"] == 2


def test_alternative_column_names(tmp_path):
    df, _ = load_messages(write(tmp_path, "id,text,lang\nA1,hello,en\n"))
    assert list(df.columns) == ["message_id", "message_text"]


def test_duplicate_ids_rejected(tmp_path):
    with pytest.raises(DataError, match="Duplicate"):
        load_messages(write(tmp_path, "message_id,message\n1,a\n1,b\n"))


def test_missing_id_rejected(tmp_path):
    with pytest.raises(DataError, match="empty message ID"):
        load_messages(write(tmp_path, "message_id,message\n,a\n2,b\n"))


def test_unknown_columns_error_lists_columns(tmp_path):
    with pytest.raises(DataError, match="foo"):
        load_messages(write(tmp_path, "foo,bar\n1,2\n"))


def test_missing_text_and_duplicate_text_reported_not_dropped(tmp_path):
    df, prof = load_messages(write(tmp_path, "message_id,message\n1,\n2,same\n3,same\n"))
    assert len(df) == 3 and prof["empty_text_rows"] == ["1"] and prof["duplicate_text_rows"] == 1
