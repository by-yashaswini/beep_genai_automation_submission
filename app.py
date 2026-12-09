from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from config import settings as S  # noqa: E402
from src.cost_calculator import UsageTracker, build_cost_report, load_pricing  # noqa: E402
from src.interactive import classify_and_draft  # noqa: E402
from src.llm_client import LLMClient, LLMError  # noqa: E402

st.set_page_config(page_title="Pehla Kadam support triage", page_icon=None)
st.title("Pehla Kadam - support message triage")
st.caption("Classifies one WhatsApp message into the 8 policy intents and drafts a policy-checked reply. Drafts only; nothing is sent.")

model = st.sidebar.selectbox("Model", sorted(S.load_model_registry()), index=sorted(S.load_model_registry()).index(S.MODEL)
                             if S.MODEL in S.load_model_registry() else 0)
want_reply = st.sidebar.checkbox("Also draft a reply", value=True)

text = st.text_area("Customer message", placeholder="e.g. paisa kat gaya but course nahi khula", height=100)

if st.button("Classify", type="primary"):
    try:
        tracker = UsageTracker()
        llm = st.session_state.get("_llm_override")          # test hook (tests inject a fake LLM)
        if llm is None:
            llm = LLMClient(model, tracker)
        else:
            tracker = llm.tracker
        res = classify_and_draft(
            text, llm,
            (S.PROMPTS_DIR / "classification_prompt.txt").read_text(encoding="utf-8"),
            (S.PROMPTS_DIR / "reply_generation_prompt.txt").read_text(encoding="utf-8"),
            (S.DATA_DIR / "reply_policy.txt").read_text(encoding="utf-8"),
            draft_reply=want_reply,
        )
    except (S.SettingsError, LLMError, ValueError) as e:
        st.error(str(e))
    else:
        st.subheader(res["intent"])
        st.write(f"Confidence: **{res['confidence']}**  |  language (heuristic): {res['language_heuristic']}")
        if res["confidence"] != "high":
            st.warning("Not high confidence: route to human review.")
        if res["reply"]:
            st.text_area("Draft reply", res["reply"], height=120)
            st.write(f"{res['reply_words']} words (limit: fewer than 60). Policy checks passed.")
            for w in res["reply_warnings"]:
                st.info(w)
        for e in res["reply_errors"]:
            st.error(f"Reply failed policy checks: {e}")
        used = tracker.totals()
        st.caption(f"Tokens this test: {used['input_tokens']} in / {used['output_tokens']} out across {used['requests']} request(s).")

out = S.OUTPUT_DIR / "beep_support_automation.csv"
with st.expander("Last batch run (output/beep_support_automation.csv)"):
    if out.exists():
        df = pd.read_csv(out, dtype=str, keep_default_na=False)
        st.write(f"{len(df)} rows; {int((df.draft_reply != '').sum())} drafted replies")
        st.bar_chart(df.intent.value_counts())
        st.dataframe(df, use_container_width=True)
    else:
        st.write("No batch run yet. Run `python main.py` first.")
