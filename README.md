# Pehla Kadam support automation (Beep Gen AI Tools & Automation assignment)

Classifies the 200 WhatsApp support messages in `data/support_messages_200.csv` into the 8 intents from `reply_policy.txt`,
drafts 10 policy-checked replies, writes the 3-column sheet (`message_id, intent, draft_reply`), and reports the cost per
1,000 messages from **measured token usage**.

## Status - read this first
| Item | State |
|---|---|
| Code, prompts, validators, exporters, UI | Written. 106 automated tests pass (mocked API, no credits). |
| Offline validation (`python offline_check.py`) | Passes: inputs unchanged, 200 unique records, 8 labels, schemas, model/pricing registry, request construction, output-schema structure. |
| **Live run against the Google Gemini API** | **Not yet run.** No API key was available when this was packaged. Classification accuracy, token usage, cost and the Google Sheet do not exist until you run it. |
| Google Sheets export | Code written, **untested** (needs your service account). CSV/XLSX fallback is tested. |

Nothing in this repo contains measured accuracy, cost or a Sheet URL; those are produced by your run (`output/`).

## 1. Install (Python 3.10+)
Windows (PowerShell):
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```
macOS/Linux: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
Optional UI: `pip install -r requirements-ui.txt`

## 2. Configure
1. Create an API key at https://aistudio.google.com/app/api-keys.
2. `copy .env.example .env` (Windows) / `cp .env.example .env`, then set `GEMINI_API_KEY=...`. `.env` is git-ignored; never commit it.
3. Optional overrides: `BEEP_MODEL`, `BEEP_QA_MODEL`, `BEEP_BATCH_SIZE` (positive integer). Models must be listed in `config/pricing.json`.
4. Inputs are already in `data/` (originals, unchanged; hashes in `data/SHA256SUMS.txt`).

## 3. Run
```
python offline_check.py        # free: validates everything that can be validated without the API
python main.py                 # full run: classify 200, draft 10 replies, export, cost report
python main.py --qa-sample 40  # same + independent second-opinion check of 40 messages (extra cost, reported separately)
python make_submission_summary.py   # writes docs/SUBMISSION_SUMMARY.md from the real run's report
```
Outputs in `output/`:
| File | Content |
|---|---|
| `beep_support_automation.csv` / `.xlsx` | **The submission sheet**: exactly 3 columns, 200 rows, 10 non-empty `draft_reply` |
| `classified_messages.csv` | Intent, confidence, review flag, language heuristic per message |
| `selected_replies_review.csv` | The 10 chosen messages with their drafts |
| `review_sample.csv` | All non-high-confidence rows + 30 random rows, with an empty `reviewer_intent` column for your manual check |
| `qa_disagreements.csv` | Only with `--qa-sample`: where the second model disagreed |
| `cost_report.csv`, `execution_report.json` | Tokens, requests, retries, prices, A/B cost per 1,000, validation notes, Sheet status |

If any message cannot be classified or any reply fails policy checks after retries, the run stops with an error; it never substitutes a guessed value.

### Simple test interface
`streamlit run app.py` - paste one message, see intent, confidence, draft reply, word count and policy-check result, plus the tokens used by that test. It makes real (tiny) API calls.

## 4. Google Sheet
- With credentials: enable the Google Sheets + Drive APIs, create a service account, download its JSON key (outside the repo), set `GOOGLE_SERVICE_ACCOUNT_JSON` to its path and `GOOGLE_SHARE_WITH_EMAIL` to your address. `main.py` then creates the sheet and prints the URL (stored in `execution_report.json`). Set `GOOGLE_SHARE_ANYONE=true` only if you want a public view link.
- Without credentials (default): Google Sheets -> File -> Import -> Upload `output/beep_support_automation.csv` -> "Replace spreadsheet", then Share -> anyone with the link can view. The report says `NOT CREATED` until a real sheet exists.

## 5. Tests
```
pytest -q
```
Covers: input loading and validation, label validation, structured-output parsing, retries of only failed records, API error mapping, missing credentials, invalid model/batch-size configuration, API request construction, reply rules (length, emoji, per-intent policy, one-line unsubscribe), cost maths, the exact 3-column/200-row/10-reply output on the real CSV (stubbed LLM), and the UI. The migration validation run in this workspace: **79 passed, 1 skipped**. These tests do not call Google Gemini and do not measure accuracy.

## 6. Design
`data_loader` -> `classifier` (batches of 25, Gemini JSON structured-output schema, only failed ids retried, max 3 rounds) -> `validator` -> `reply_generator` (deterministic selection: 1 per intent + 2 extras; replies regenerated if they break a rule) -> `exporter` -> `cost_calculator`. Prompts: `prompts/classification_prompt.txt`, `prompts/reply_generation_prompt.txt`.
Policy handling: refund, certificate, price, job-guarantee, payment and unsubscribe rules come only from `reply_policy.txt`; login/course-access replies ask for details and invent no steps or timelines.

### Models, IDs, pricing (verified 2026-12-09 against Google Gemini's official docs)
| Model ID | Input / Output per MTok | Structured output | Source |
|---|---|---|---|
| `gemini-3.5-flash-lite` (default, all classification + replies) | $0.30 / $2.50 (paid tier; free tier available subject to eligibility and quota) | JSON response schema | ai.google.dev/gemini-api/docs/pricing |
| `gemini-3.5-flash-lite` (QA second opinion only) | same model; no separate QA model | JSON response schema | ai.google.dev/gemini-api/docs/pricing |

Gemini returns actual token usage in `usage_metadata`; the cost calculator uses those counts and the paid-tier list price. Free-tier usage may incur $0 API charges while eligible quotas remain. The report keeps the paid-tier equivalent as a comparable estimate. Prices and model availability can change; re-check the Google pricing page.

### Cost per 1,000 messages
A (classification only) = `(classification_cost_usd / messages_classified) * 1000`. B = A + `(reply_cost_usd / replies_generated) * (1000 * 0.05)`; the 5% reply rate mirrors 10-of-200 and is an assumption, not Beep's real rate. Retries are included in the measured cost.

### What "validated" means
The pipeline guarantees coverage (every id once, only the 8 labels) - not correctness. Real accuracy is unmeasured because Beep's labels are hidden. Use `review_sample.csv` and `--qa-sample` (model-vs-model agreement, not accuracy) to judge quality. Known judgement calls (prompt rules): money debited but not unlocked -> `payment_failed`; name corrections -> `certificate_not_received`; paid-but-cannot-open -> `course_access`. Check these against your review before submitting.

## 7. Submission checklist
1. `pip install -r requirements.txt`, create `.env` with your key.
2. `python offline_check.py` (all PASS), `pytest -q` (all pass).
3. `python main.py --qa-sample 40`; read the console summary and `output/execution_report.json`.
4. Open `output/review_sample.csv`; fill `reviewer_intent` for the flagged rows; fix `prompts/classification_prompt.txt` if you disagree with a pattern, re-run.
5. Read the 10 drafts in `selected_replies_review.csv` against `reply_policy.txt`.
6. Create the Google Sheet (section 4) and confirm: 3 columns, 200 rows, 10 replies; share the link.
7. `python make_submission_summary.py`; send Beep the Sheet link, the repo link (or this ZIP), `docs/SUBMISSION_SUMMARY.md` and `prompts/`.
8. Push to GitHub with `.env` and credentials excluded (`.gitignore` already does this; CI runs the offline tests).

## Layout
`main.py` (workflow) - `app.py` (UI) - `offline_check.py` - `make_submission_summary.py` - `config/` (settings, pricing.json) - `src/` - `prompts/` - `data/` - `tests/` - `output/` - `.github/workflows/tests.yml`
