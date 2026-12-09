from src.validator import check_reply
from tests.conftest import GOOD_REPLIES


def errs(reply, intent, msg=""):
    return check_reply(reply, intent, msg)[0]


def test_all_reference_replies_pass():
    for intent, text in GOOD_REPLIES.items():
        assert errs(text, intent) == [], intent


def test_word_limit():
    assert any("too long" in e for e in errs(" ".join(["word"] * 60), "login_issue"))
    assert not any("too long" in e for e in errs(" ".join(["word"] * 59), "login_issue"))


def test_emoji_rejected():
    assert "contains emoji" in errs(GOOD_REPLIES["price_question"] + " \U0001F600", "price_question")


def test_payment_needs_5_7_and_upi_and_no_instant():
    assert errs("We will check.", "payment_failed")
    assert any("instant" in e for e in errs("Instant refund in 5-7 days, send UPI ID.", "payment_failed"))


def test_refund_requires_conditions():
    assert errs("Refund approved.", "refund_request")


def test_job_promise_rejected():
    assert errs("You will get a job after this course, with skills and certificate.", "job_guarantee_question")


def test_unsubscribe_must_be_one_short_line():
    assert errs("You are unsubscribed.\nLet us know if you need help.", "stop_messages")
    assert errs("You are unsubscribed. We are sorry to see you go. Hope to see you again!", "stop_messages")
    assert errs("Aap unsubscribe ho gaye hain.", "stop_messages") == []


def test_login_and_access_cannot_invent_steps_or_timelines():
    assert errs("Please reset your password, fixed in 2 hours.", "login_issue")
    assert errs("We will fix this within 24 hours.", "course_access")


def test_price_cannot_imply_discount_or_emi():
    assert errs("Rs 249. Use code SAVE10 and EMI is available.", "price_question")


def test_name_correction_needs_48h():
    assert errs("Certificate comes within 24 hours of passing.", "certificate_not_received", "mera naam galat hai")


def test_language_mismatch_is_soft_warning():
    e, w = check_reply(GOOD_REPLIES["login_issue"], "login_issue", "mera login nahi ho raha hai")
    assert e == [] and w
