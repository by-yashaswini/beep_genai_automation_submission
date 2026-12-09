import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from config import settings as S  # noqa: E402
from src.classifier import TOOL as CLS_TOOL  # noqa: E402
from src.cost_calculator import UsageTracker  # noqa: E402
from src.data_loader import load_messages  # noqa: E402
from src.llm_client import LLMClient  # noqa: E402
from src.reply_generator import TOOL as REP_TOOL  # noqa: E402

results = []


def check(name, fn):
    try:
        detail = fn()
        results.append((True, name, detail or ""))
    except Exception as e:  # noqa: BLE001
        results.append((False, name, f"{type(e).__name__}: {e}"))


def inputs_unchanged():
    for line in (ROOT / "data" / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split()
        assert hashlib.sha256((ROOT / "data" / name).read_bytes()).hexdigest() == digest, f"{name} differs from original"
    return "original CSV and policy are byte-identical to the uploaded files"


def csv_ok():
    df, prof = load_messages(ROOT / "data" / "support_messages_200.csv")
    assert len(df) == 200 and df.message_id.is_unique
    return f"200 records, unique IDs, columns {prof['source_columns']}"


def policy_ok():
    text = (ROOT / "data" / "reply_policy.txt").read_text(encoding="utf-8")
    assert all(i in text for i in S.INTENTS) and len(S.INTENTS) == 8
    return "policy lists all 8 intents"


def prompts_ok():
    cls = (ROOT / "prompts" / "classification_prompt.txt").read_text(encoding="utf-8")
    assert all(i in cls for i in S.INTENTS)
    assert "{policy}" in (ROOT / "prompts" / "reply_generation_prompt.txt").read_text(encoding="utf-8")
    return "classification prompt names all 8 labels; reply prompt has {policy} slot"


def schemas_ok():
    enum = CLS_TOOL["input_schema"]["properties"]["items"]["items"]["properties"]["intent"]["enum"]
    assert enum == S.INTENTS and len(set(enum)) == 8
    for t in (CLS_TOOL, REP_TOOL):
        assert t["input_schema"]["additionalProperties"] is False
    return "intent enum == the 8 required labels; schemas are strict-compatible"


def models_ok():
    out = []
    for m in {S.MODEL, S.QA_MODEL}:
        spec = S.get_model_spec(m)
        assert spec["input_per_mtok"] > 0 and spec["output_per_mtok"] > 0 and spec["source_urls"]
        llm = LLMClient(m, UsageTracker(), client=object())
        req = llm.build_request("sys", "user", CLS_TOOL)
        assert req["config"]["response_mime_type"] == "application/json"
        assert req["config"]["response_schema"]["required"] == CLS_TOOL["input_schema"]["required"]
        assert "additionalProperties" not in req["config"]["response_schema"]
        out.append(f"{m} (Gemini JSON schema response)")
    return "; ".join(out)


def sheet_schema_ok():
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_pipeline_real_data.py"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-800:]
    return "mocked-LLM run on the real 200-row CSV: 3 columns, 200 rows, valid intents, exactly 10 replies, 190 empty"


for n, f in [("input files unchanged", inputs_unchanged), ("CSV has 200 unique records", csv_ok),
             ("policy file", policy_ok), ("prompts", prompts_ok), ("tool schemas", schemas_ok),
             ("models, pricing, request construction", models_ok),
             ("output schema (structure only, mocked LLM)", sheet_schema_ok)]:
    check(n, f)

for ok, n, d in results:
    print(f"[{'PASS' if ok else 'FAIL'}] {n}: {d}")
failed = [n for ok, n, _ in results if not ok]
print("\nAll offline checks passed. (No live API call was made; accuracy and cost are NOT measured here.)"
      if not failed else f"\n{len(failed)} check(s) failed.")
sys.exit(1 if failed else 0)
