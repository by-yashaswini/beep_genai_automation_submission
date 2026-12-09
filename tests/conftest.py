import pandas as pd
import pytest

from config.settings import INTENTS
from src.cost_calculator import UsageTracker

KEYWORDS = [("stop", "stop_messages"), ("upi", "payment_failed"), ("refund", "refund_request"),
            ("certificate", "certificate_not_received"), ("login", "login_issue"),
            ("open", "course_access"), ("price", "price_question"), ("job", "job_guarantee_question")]

GOOD_REPLIES = {
    "payment_failed": "Sorry for the trouble. Debited amount is auto-reversed in 5-7 working days. Please share your UPI transaction ID.",
    "refund_request": "Full refund is possible within 7 days of purchase if under 30% is watched. Otherwise no refund, but we can offer a course switch.",
    "certificate_not_received": "Certificates are issued within 24 hours of passing the final test. Name corrections take 48 hours.",
    "job_guarantee_question": "We cannot promise any job or placement. The course gives you skills, a certificate and practice.",
    "price_question": "Each course is Rs 249 and Data Analytics Pro is Rs 1,499. There are no discount codes right now and EMI is not available.",
    "stop_messages": "You are unsubscribed and will receive no further messages.",
    "login_issue": "Sorry about this. Please share your registered phone number or email and the exact error so our support team can check.",
    "course_access": "Sorry about this. Please share your registered phone number or email and a screenshot so our support team can check.",
}


def classify_text(text):
    t = text.lower()
    return next((lab for k, lab in KEYWORDS if k in t), "login_issue")


def classify_real(text):
    """Keyword STUB for tests on the real CSV (structure checks only; NOT a measure of model accuracy)."""
    t = text.lower()
    rules = [("stop_messages", ["stop", "unsubscribe", "remove my number", "mat bhejo"]),
             ("job_guarantee_question", ["job", "placement", "internship", "companies"]),
             ("price_question", ["price", "discount", "emi", "mehenga", "code"]),
             ("refund_request", ["refund", "cancel my order"]),
             ("payment_failed", ["debited", "deducted", "kat gaya", "failed", "amount gone", "payment pending"]),
             ("certificate_not_received", ["certificate"]),
             ("login_issue", ["otp", "login", "password", "user not found"])]
    return next((lab for lab, kws in rules if any(k in t for k in kws)), "course_access")


class FakeLLM:
    """Mimics LLMClient.call_tool. `drop`/`bad` simulate malformed API output on first attempt."""
    def __init__(self, drop=(), bad=(), bad_replies=None, classify_fn=None, fail_first=None):
        self.tracker = UsageTracker()
        self.classify_fn = classify_fn or classify_text
        self.fail_first = fail_first          # exception instance raised on the very first call
        self.drop, self.bad, self.bad_replies = set(drop), set(bad), bad_replies or {}
        self.calls = []

    def call_tool(self, stage, system, user, tool, is_retry=False):
        import json
        if self.fail_first is not None and not self.calls:
            self.calls.append((stage, 0, is_retry))
            raise self.fail_first
        items = json.loads(user)
        self.calls.append((stage, len(items), is_retry))
        self.tracker.add(stage, "gemini-2.5-flash", 1000, 100, is_retry=is_retry)
        if stage in ("classification", "qa"):
            out = []
            for it in items:
                if it["id"] in self.drop and not is_retry:
                    continue
                intent = "NOT_A_LABEL" if (it["id"] in self.bad and not is_retry) else self.classify_fn(it["text"])
                out.append({"id": it["id"], "intent": intent, "confidence": "high"})
            return {"items": out}
        reps = []
        for it in items:
            text = GOOD_REPLIES[it["intent"]]
            if it["id"] in self.bad_replies and "fix" not in it:
                text = self.bad_replies[it["id"]]
            reps.append({"id": it["id"], "reply": text})
        return {"replies": reps}


@pytest.fixture
def msgs():
    rows = []
    texts = ["I want to stop messages", "money debited upi failed", "need refund please", "certificate nahi aaya mera",
             "cannot login", "course nahi open ho raha", "what is the price", "do you give job after course"]
    n = 0
    for rep in range(3):
        for t in texts:
            n += 1
            rows.append((f"M{n:03d}", f"{t} #{rep}" if rep else t))
    return pd.DataFrame(rows, columns=["message_id", "message_text"])


class WiredFake(FakeLLM):
    """Drop-in for LLMClient(model, tracker): same constructor, shares main's tracker."""
    def __init__(self, model, tracker, *a, **k):
        super().__init__(classify_fn=classify_real)
        self.tracker = tracker
