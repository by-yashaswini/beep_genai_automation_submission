import json
import pytest
from src.cost_calculator import UsageTracker, build_cost_report, load_pricing, record_cost
from config.settings import PRICING_FILE

PRICE = {"retrieved_on": "d", "currency": "USD", "input_per_mtok": 0.10, "output_per_mtok": 0.50,
         "cache_read_per_mtok": 0.01, "cache_write_per_mtok": 0.125, "long_prompt_threshold_tokens": 100000,
         "long_input_per_mtok": 0.50, "long_output_per_mtok": 2.50}


def rec(i, o, **k):
    return dict(stage="classification", model="m", input_tokens=i, output_tokens=o, cache_read=0, cache_write=0,
                is_retry=False, **k)


def test_record_cost_basic():
    assert record_cost(rec(50_000, 20_000), PRICE) == pytest.approx(50_000*0.10/1e6 + 20_000*0.50/1e6)


def test_long_prompt_tier_applies():
    assert record_cost(rec(200_000, 1_000_000), PRICE) == pytest.approx(0.2 * 0.5 + 2.5)


def test_report_projection_math():
    t = UsageTracker()
    for _ in range(8):                                    # 8 classification requests: 200 msgs
        t.add("classification", "m", 5000, 500)
    t.add("classification", "m", 1000, 100, is_retry=True)
    t.add("reply_generation", "m", 3000, 600)
    r = build_cost_report(t, PRICE, "m", n_messages=200, n_replies=10, reply_rate=0.05)
    cls_cost = (8 * 5000 + 1000) * 0.10 / 1e6 + (8 * 500 + 100) * 0.50 / 1e6
    assert r["classification"]["cost_usd"] == pytest.approx(cls_cost)
    assert r["classification"]["retry_requests"] == 1
    a = cls_cost / 200 * 1000
    rep_per = (3000 * 0.10 + 600 * 0.50) / 1e6 / 10
    assert r["projection"]["A_classification_only_per_1000_usd"] == pytest.approx(a)
    assert r["projection"]["B_classification_plus_replies_per_1000_usd"] == pytest.approx(a + rep_per * 50)


def test_pricing_file_has_verified_gemini_rates():
    p = load_pricing(PRICING_FILE, "gemini-2.5-flash")
    assert (p["input_per_mtok"], p["output_per_mtok"]) == (0.30, 2.50)


def test_unknown_model_refuses_to_guess_price():
    with pytest.raises(KeyError):
        load_pricing(PRICING_FILE, "some-other-model")


def test_long_prompt_tier_also_applies_to_cache_rates():
    r = dict(stage="classification", model="m", input_tokens=0, output_tokens=0,
             cache_read=150_000, cache_write=10_000, is_retry=False)
    assert record_cost(r, PRICE | {"long_cache_read_per_mtok": 0.05, "long_cache_write_per_mtok": 0.625}) == \
        pytest.approx((150_000 * 0.05 + 10_000 * 0.625) / 1e6)


def test_pricing_matches_values_verified_in_google_docs_on_2026_12_09():
    p = load_pricing(PRICING_FILE, "gemini-2.5-flash")
    assert (p["input_per_mtok"], p["output_per_mtok"]) == (0.30, 2.50)
    assert p["verified_on"] == "2026-12-09"
