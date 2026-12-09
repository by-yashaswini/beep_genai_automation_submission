"""Single-message test helper used by the Streamlit UI (app.py): classify one message, optionally draft a reply."""
import pandas as pd

from src.classifier import classify_all
from src.reply_generator import ReplyError, generate_replies
from src.text_utils import count_words, is_hinglish
from src.validator import check_reply

TEST_ID = "TEST-1"


def classify_and_draft(text, llm, cls_prompt, rep_prompt, policy, draft_reply=True):
    """Runs the same classifier / reply generator / validator as the batch workflow on one message.
    Returns a dict; reply is None (with reply_errors) if the reply could not pass the policy checks."""
    text = (text or "").strip()
    if not text:
        raise ValueError("Enter a message to classify.")
    df = pd.DataFrame({"message_id": [TEST_ID], "message_text": [text]})
    results, issues = classify_all(df, llm, cls_prompt, batch_size=1)
    intent, confidence = results[TEST_ID]["intent"], results[TEST_ID]["confidence"]
    out = {"intent": intent, "confidence": confidence, "issues": issues,
           "language_heuristic": "hinglish" if is_hinglish(text) else "english",
           "reply": None, "reply_errors": [], "reply_warnings": [], "reply_words": None}
    if draft_reply:
        sel = df.assign(intent=intent, confidence=confidence)
        try:
            replies, warns = generate_replies(sel, llm, rep_prompt, policy)
            out["reply"], out["reply_warnings"] = replies[TEST_ID], warns[TEST_ID]
            out["reply_words"] = count_words(out["reply"])
        except ReplyError as e:
            out["reply_errors"] = [str(e)]
    return out


def recheck(reply, intent, text):
    """Policy-check an edited reply (used by the UI)."""
    return check_reply(reply, intent, text)
