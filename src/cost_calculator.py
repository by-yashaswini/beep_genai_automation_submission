"""Token accounting and reproducible cost maths. All prices come from config/pricing.json."""
import json
from dataclasses import dataclass, field


class UsageTracker:
    def __init__(self):
        self.records = []

    def add(self, stage, model, input_tokens, output_tokens, cache_read=0, cache_write=0, is_retry=False):
        self.records.append(dict(stage=stage, model=model, input_tokens=int(input_tokens),
                                 output_tokens=int(output_tokens), cache_read=int(cache_read),
                                 cache_write=int(cache_write), is_retry=bool(is_retry)))

    def select(self, stage=None, retry=None):
        return [r for r in self.records
                if (stage is None or r["stage"] == stage) and (retry is None or r["is_retry"] == retry)]

    def totals(self, stage=None, retry=None):
        rs = self.select(stage, retry)
        return dict(requests=len(rs), input_tokens=sum(r["input_tokens"] for r in rs),
                    output_tokens=sum(r["output_tokens"] for r in rs),
                    cache_read=sum(r["cache_read"] for r in rs), cache_write=sum(r["cache_write"] for r in rs))


def load_pricing(path, model):
    prices = json.load(open(path, encoding="utf-8"))
    if model not in prices["models"]:
        raise KeyError(f"No verified pricing for model '{model}' in {path}. Add it (with source) before running.")
    return {"verified_on": prices["verified_on"], "retrieved_on": prices["verified_on"], "currency": prices["currency"], **prices["models"][model]}


def record_cost(rec, price):
    """USD cost of one request; applies the long-prompt tier when the prompt exceeds the threshold."""
    thr = price.get("long_prompt_threshold_tokens")
    prompt_tokens = rec["input_tokens"] + rec["cache_read"] + rec["cache_write"]
    long = bool(thr) and prompt_tokens > thr
    p_in = price["long_input_per_mtok"] if long else price["input_per_mtok"]
    p_out = price["long_output_per_mtok"] if long else price["output_per_mtok"]
    p_cr = price.get("long_cache_read_per_mtok" if long else "cache_read_per_mtok", price.get("cache_read_per_mtok", 0))
    p_cw = price.get("long_cache_write_per_mtok" if long else "cache_write_per_mtok", price.get("cache_write_per_mtok", 0))
    return (rec["input_tokens"] * p_in + rec["output_tokens"] * p_out
            + rec["cache_read"] * p_cr + rec["cache_write"] * p_cw) / 1_000_000


def stage_cost(tracker, stage, price, retry=None):
    return sum(record_cost(r, price) for r in tracker.select(stage, retry))


def build_cost_report(tracker, price, model, n_messages, n_replies, reply_rate, per=1000):
    cls, rep = tracker.totals("classification"), tracker.totals("reply_generation")
    cls_retry = tracker.totals("classification", retry=True)
    cls_cost = stage_cost(tracker, "classification", price)
    rep_cost = stage_cost(tracker, "reply_generation", price)
    cls_per_msg = cls_cost / n_messages
    rep_per_reply = rep_cost / n_replies if n_replies else 0.0
    replies_per_1000 = per * reply_rate
    a = cls_per_msg * per
    b = a + rep_per_reply * replies_per_1000
    return {
        "provider": "Google Gemini API", "model": model,
        "free_tier_note": "If this run is covered by an eligible Gemini API free tier, actual billed API cost may be $0; listed paid-tier equivalent is still calculated from usage.",
        "pricing_per_mtok": {k: price[k] for k in ("input_per_mtok", "output_per_mtok")},
        "pricing_verified_on": price.get("verified_on", price["retrieved_on"]), "pricing_sources": price.get("source_urls"),
        "currency": price["currency"],
        "classification": {**cls, "retry_requests": cls_retry["requests"],
                           "retry_input_tokens": cls_retry["input_tokens"],
                           "retry_output_tokens": cls_retry["output_tokens"],
                           "cost_usd": cls_cost, "messages": n_messages, "cost_per_message_usd": cls_per_msg},
        "reply_generation": {**rep, "cost_usd": rep_cost, "replies": n_replies, "cost_per_reply_usd": rep_per_reply},
        "projection": {
            "volume": per, "assumed_reply_rate": reply_rate, "replies_per_volume": replies_per_1000,
            "A_classification_only_per_1000_usd": a,
            "B_classification_plus_replies_per_1000_usd": b,
            "formula_A": "(classification_cost_usd / messages_classified) * 1000",
            "formula_B": "A + (reply_cost_usd / replies_generated) * (1000 * reply_rate)",
            "caveat": ("Reply rate 5% mirrors 10-of-200 in this assignment; it is an illustrative assumption, "
                       "not Beep's real future reply rate. Cost per message is measured from this run's real token "
                       "usage, including retries; larger batches or prompt caching would lower it."),
        },
    }


def report_rows(rep):
    rows = [("model", rep["model"]), ("pricing_verified_on", rep["pricing_verified_on"]),
            ("input_usd_per_mtok", rep["pricing_per_mtok"]["input_per_mtok"]),
            ("output_usd_per_mtok", rep["pricing_per_mtok"]["output_per_mtok"])]
    for sect in ("classification", "reply_generation"):
        for k, v in rep[sect].items():
            rows.append((f"{sect}.{k}", v))
    for k, v in rep["projection"].items():
        rows.append((f"projection.{k}", v))
    return rows
