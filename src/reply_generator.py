"""Pick 10 messages (>=1 per intent when available) and draft policy-checked replies."""
import json
import logging

import pandas as pd

from config.settings import INTENTS
from src.llm_client import LLMError, LLMFatalError
from src.text_utils import count_words, is_hinglish
from src.validator import check_reply

log = logging.getLogger("replies")

TOOL = {
    "name": "record_replies",
    "description": "Record one draft reply per input id.",
    "input_schema": {
        "type": "object",
        "properties": {"replies": {"type": "array", "items": {
            "type": "object",
            "properties": {"id": {"type": "string"}, "reply": {"type": "string"}},
            "required": ["id", "reply"],
            "additionalProperties": False,
        }}},
        "required": ["replies"],
        "additionalProperties": False,
    },
}


class ReplyError(Exception):
    pass


def select_for_replies(df, n=10):
    """df: message_id, message_text, intent, confidence. Deterministic. Returns (selected_df, notes)."""
    df = df.copy()
    df["_hing"] = df.message_text.map(is_hinglish)
    df["_words"] = df.message_text.map(count_words)
    chosen, notes = [], []
    for k, intent in enumerate(INTENTS):
        sub = df[(df.intent == intent) & (~df.message_id.isin(chosen))]
        if sub.empty:
            notes.append(f"No message classified as '{intent}'; no reply drafted for it (none invented).")
            continue
        pool = sub[sub.confidence == "high"]
        pool = pool if len(pool) else sub
        if intent != "stop_messages" and (pool._words >= 4).any():
            pool = pool[pool._words >= 4]
        want = (k % 2 == 0)  # alternate Hinglish / English where both exist
        pool = pool[pool._hing == want] if (pool._hing == want).any() else pool
        chosen.append(pool.iloc[0].message_id)
    counts = df.intent.value_counts()
    for intent in counts.index:  # extras from the most frequent intents
        if len(chosen) >= n:
            break
        hing_so_far = df[df.message_id.isin(chosen)]._hing.mean() if chosen else 0.5
        sub = df[(df.intent == intent) & (~df.message_id.isin(chosen)) & (df.confidence == "high") & (df._words >= 4)]
        if sub.empty:
            continue
        want = hing_so_far < 0.5
        sub = sub[sub._hing == want] if (sub._hing == want).any() else sub
        chosen.append(sub.iloc[0].message_id)
    sel = df[df.message_id.isin(chosen)].drop(columns=["_hing", "_words"])
    order = {m: i for i, m in enumerate(chosen)}
    sel = sel.sort_values("message_id", key=lambda s: s.map(order)).reset_index(drop=True)
    if len(sel) < n:
        notes.append(f"Only {len(sel)} suitable messages found for {n} replies.")
    return sel, notes


def generate_replies(selected, llm, system_template, policy_text, max_attempts=3):
    """Returns ({id: reply}, {id: [warnings]}); raises ReplyError if any reply still violates policy."""
    system = system_template.replace("{policy}", policy_text.strip())
    final, warns, fixes = {}, {}, {}
    rows = {r.message_id: r for r in selected.itertuples()}
    for attempt in range(max_attempts):
        pending = [i for i in rows if i not in final]
        if not pending:
            break
        items = []
        for i in pending:
            item = {"id": i, "intent": rows[i].intent, "text": rows[i].message_text}
            if i in fixes:
                item["fix"] = fixes[i]
            items.append(item)
        try:
            payload = llm.call_tool("reply_generation", system, json.dumps(items, ensure_ascii=False),
                                    TOOL, is_retry=attempt > 0)
        except LLMFatalError:
            raise
        except LLMError as e:
            log.warning("reply API error: %s", e)
            continue
        for rep in (payload.get("replies") or []) if isinstance(payload, dict) else []:
            i, text = str(rep.get("id", "")), str(rep.get("reply", "")).strip()
            if i not in pending or i in final:
                continue
            errs, w = check_reply(text, rows[i].intent, rows[i].message_text)
            if errs:
                fixes[i] = errs
                log.warning("reply %s rejected: %s", i, errs)
            else:
                final[i], warns[i] = text, w
    missing = [i for i in rows if i not in final]
    if missing:
        raise ReplyError(f"Replies for {missing} failed policy checks after {max_attempts} attempts: "
                         f"{ {i: fixes.get(i) for i in missing} }")
    return final, warns
