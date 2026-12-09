
# Pehla Kadam – Support Message Triage & Automation

A Gemini-powered support automation workflow built for the Beep Gen AI Tools & Automation assignment.

The workflow classifies 200 WhatsApp support messages into the 8 intents defined in `data/reply_policy.txt`, generates 10 policy-compliant draft replies, exports the required three-column spreadsheet, and calculates estimated processing costs from actual Gemini token usage.

## Project status

| Component | Status |
|---|---|
| Classification workflow | Completed; live Gemini API run successful |
| Input validation | Passed: 200 unique messages |
| Intent coverage | All 8 required intents represented |
| Draft replies | Exactly 10, manually reviewed against the policy |
| Output spreadsheet | CSV and XLSX generated and validated |
| Cost calculation | Calculated from measured API token usage |
| Streamlit testing interface | Implemented and live-tested |
| Automated tests | 80 passed |
| Offline validation | All checks passed |
| Google Sheet | Created through manual XLSX import |

**Important:** All 200 messages received valid classifications, but actual classification accuracy has not been independently measured because ground-truth labels were not provided.

## 1. Project structure

```text
beep_genai_automation_submission/
├── app.py
├── main.py
├── offline_check.py
├── make_submission_summary.py
├── config/
│   ├── settings.py
│   └── pricing.json
├── data/
│   ├── support_messages_200.csv
│   ├── reply_policy.txt
│   └── SHA256SUMS.txt
├── prompts/
│   ├── classification_prompt.txt
│   └── reply_generation_prompt.txt
├── src/
│   ├── classifier.py
│   ├── cost_calculator.py
│   ├── data_loader.py
│   ├── exporter.py
│   ├── interactive.py
│   ├── llm_client.py
│   ├── reply_generator.py
│   ├── text_utils.py
│   └── validator.py
├── tests/
├── output/
├── requirements.txt
├── requirements-ui.txt
├── .env.example
└── README.md
```

## 2. Supported intents

The classifier uses exactly these eight policy-defined labels:

1. `payment_failed`
2. `refund_request`
3. `certificate_not_received`
4. `login_issue`
5. `course_access`
6. `price_question`
7. `job_guarantee_question`
8. `stop_messages`

## 3. Setup

Requirements: Python 3.10 or newer.

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Install the optional Streamlit interface dependencies:

```powershell
python -m pip install -r requirements-ui.txt
```

### Configure Gemini API

1. Create an API key at https://aistudio.google.com/app/api-keys
2. Copy `.env.example` to `.env`.
3. Add your key:

```env
GEMINI_API_KEY=your_api_key_here
```

The `.env` file is excluded from Git. Never commit API keys or credentials.

The default model is `gemini-3.5-flash-lite`. Model and batch-size overrides can be configured through environment variables, subject to the model registry in `config/pricing.json`.

## 4. Run the workflow

Run offline validation:

```powershell
python offline_check.py
```

Run the complete live workflow:

```powershell
python main.py
```

The workflow performs classification, reply generation, validation, export, and cost reporting.

The classification pipeline processes messages in batches, uses structured JSON output, and retries failed records rather than silently assigning guessed labels.

## 5. Output files

The `output/` directory contains:

| File | Purpose |
|---|---|
| `beep_support_automation.csv` | Final submission spreadsheet |
| `beep_support_automation.xlsx` | Excel version of the final spreadsheet |
| `classified_messages.csv` | Classification details and confidence information |
| `selected_replies_review.csv` | The 10 selected messages and draft replies |
| `review_sample.csv` | Messages selected for additional manual review |
| `cost_report.csv` | Token usage and cost calculations |
| `execution_report.json` | Execution metrics, validation results, and run details |

### Final spreadsheet validation

The final submission spreadsheet was checked for:

- Exactly 200 data rows.
- Exactly 3 columns: `message_id`, `intent`, `draft_reply`.
- 200 unique message IDs.
- Only the 8 allowed intent labels.
- Exactly 10 non-empty draft replies.
- 190 blank draft-reply cells.
- At least one draft reply for every intent.
- All draft replies under 60 words.
- Matching CSV and XLSX contents.

The output passed these checks.

## 6. Reply generation and policy validation

The workflow generates 10 draft replies, with at least one reply for each intent.

Replies are checked against the supplied policy, including:

- Maximum 60 words.
- No emojis.
- Polite and relevant wording.
- Hinglish replies for Hinglish customer messages.
- Refund eligibility and course-switch conditions.
- Certificate timelines.
- Payment reversal guidance.
- No unsupported job or placement guarantees.
- Appropriate handling of unsubscribe requests.

The 10 selected replies were manually reviewed against the source messages and `reply_policy.txt`. Two language mismatches were corrected during review.

The workflow only creates drafts. It does not send messages to customers.

## 7. Cost calculation

The live workflow was executed using Gemini API token-usage metadata.

Configured paid-tier pricing:

| Token type | Price per million tokens |
|---|---:|
| Input | $0.30 |
| Output | $2.50 |

### Measured classification usage

| Metric | Result |
|---|---:|
| Messages classified | 200 |
| API requests | 11 |
| Input tokens | 12,952 |
| Output tokens | 6,129 |
| Retry requests | 5 |
| Classification cost | $0.0192081 |

### Measured reply-generation usage

| Metric | Result |
|---|---:|
| Replies generated | 10 |
| API requests | 2 |
| Input tokens | 2,030 |
| Output tokens | 550 |
| Reply-generation cost | $0.001984 |

### Estimated cost per 1,000 messages

**A. Classification only**

```text
($0.0192081 / 200) × 1,000
= $0.0960405
```

**B. Classification + reply generation**

Assuming a 5% reply-generation rate (10 replies for 200 messages):

```text
Classification cost per 1,000 messages
+ (cost per reply × 50 replies)

= $0.0960405 + ($0.001984 / 10 × 50)
= $0.1059605
```

**Estimated total: approximately $0.106 per 1,000 messages.**

This is a paid-tier equivalent estimate based on the configured pricing and measured token usage. It is not a verified invoice amount. Eligible free-tier usage may have a different actual charge. The 5% reply rate is an assumption based on this assignment's sample, not a measured Beep production rate.

## 8. Streamlit testing interface

Run:

```powershell
python -m streamlit run app.py
```

The interface allows a user to:

1. Enter an individual customer message.
2. Classify it into one of the 8 intents.
3. View the confidence and detected language.
4. Generate a draft reply.
5. Check the reply's word count and policy validation.
6. View token usage for the test.

The interface was live-tested with payment, refund, unsubscribe, certificate, and mixed Hinglish messages.

It generates drafts only; no customer messages are sent.

## 9. Automated testing

Run:

```powershell
python -m pytest -q
```

Latest test result:

```text
80 passed
```

Offline validation:

```powershell
python offline_check.py
```

All offline checks passed, including input integrity, unique records, intent definitions, prompt and schema checks, and mocked output validation.

Automated tests and structural validation do not establish real-world classification accuracy.

## 10. Google Sheet

The final XLSX output was manually imported into Google Sheets.

[Open the final Google Sheet](https://docs.google.com/spreadsheets/d/1QvWhuSxs561x-WflBZCjRIqoh0nmddpKPVmYHW_VWSA/edit?usp=sharing)

Before submission, verify that the hiring team has access. If using a public link, set sharing to **Anyone with the link – Viewer**.

## 11. Important limitations

- Classification confidence is not the same as measured accuracy.
- Ground-truth labels were not supplied, so independent accuracy cannot be reported.
- The cost projection assumes the configured paid-tier pricing and a 5% reply-generation rate.
- Google Sheets was created through manual XLSX import; automated service-account publishing was not used.
- Draft replies require human review before being sent to customers.

## 12. Submission links

- **GitHub repository:** https://github.com/by-yashaswini/beep_genai_automation_submission
- **Google Sheet:** https://docs.google.com/spreadsheets/d/1QvWhuSxs561x-WflBZCjRIqoh0nmddpKPVmYHW_VWSA/edit?usp=sharing

