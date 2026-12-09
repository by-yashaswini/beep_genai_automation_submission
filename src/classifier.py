"""Batch classification with strict validation; only failed records are retried."""
import json
import logging

from config.settings import CONFIDENCE_LEVELS, INTENTS
from src.llm_client import LLMError, LLMFatalError

log = logging.getLogger("classifier")

TOOL = {
    "name": "record_classifications",
    "description": "Record exactly one intent per input message id.",
    "input_schema": {
        "type": "object",
        "properties": {"items": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "intent": {"type": "string", "enum": INTENTS},
                "confidence": {"type": "string", "enum": CONFIDENCE_LEVELS},
            },
            "required": ["id", "intent", "confidence"],
            "additionalProperties": False,
        }}},
        "required": ["items"],
        "additionalProperties": False,
    },
}


class ClassificationError(Exception):
    pass


def _chunks(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def parse_items(payload, expected_ids):
    """Return ({id: {intent, confidence}}, [problems]). Invalid entries are rejected, never repaired."""
    accepted, problems = {}, []
    items = payload.get("items") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        return accepted, ["payload has no 'items' list"]
    for it in items:
        if not isinstance(it, dict):
            problems.append(f"non-object item: {it!r}")
            continue
        mid, intent, conf = str(it.get("id", "")), it.get("intent"), it.get("confidence")
        if mid not in expected_ids:
            problems.append(f"unexpected id {mid!r}")
        elif mid in accepted:
            problems.append(f"duplicate id {mid!r} in response (kept first)")
        elif intent not in INTENTS:
            problems.append(f"id {mid!r}: invalid intent {intent!r}")
        elif conf not in CONFIDENCE_LEVELS:
            problems.append(f"id {mid!r}: invalid confidence {conf!r}")
        else:
            accepted[mid] = {"intent": intent, "confidence": conf}
    return accepted, problems


def classify_all(df, llm, system_prompt, batch_size=25, max_rounds=3, stage="classification"):
    """df has message_id, message_text. Returns ({id: {intent, confidence}}, issues) covering every id, or raises."""
    results, issues = {}, []
    pending = list(zip(df.message_id, df.message_text))
    for round_no in range(max_rounds):
        if not pending:
            break
        is_retry = round_no > 0
        size = batch_size if not is_retry else max(1, batch_size // 2)
        for chunk in _chunks(pending, size):
            ids = {i for i, _ in chunk}
            user = json.dumps([{"id": i, "text": t} for i, t in chunk], ensure_ascii=False)
            try:
                payload = llm.call_tool(stage, system_prompt, user, TOOL, is_retry=is_retry)
            except LLMFatalError:
                raise                      # bad key / bad request: retrying cannot help
            except LLMError as e:
                issues.append(f"round {round_no + 1}: API error: {e}")
                log.warning(issues[-1])
                continue
            accepted, problems = parse_items(payload, ids)
            results.update(accepted)
            for p in problems:
                issues.append(f"round {round_no + 1}: {p}")
                log.warning(issues[-1])
        pending = [(i, t) for i, t in pending if i not in results]
    if pending:
        raise ClassificationError(
            f"{len(pending)} messages unclassified after {max_rounds} rounds: {[i for i, _ in pending][:20]}. "
            "No guessed labels were substituted; re-run to retry."
        )
    return results, issues
