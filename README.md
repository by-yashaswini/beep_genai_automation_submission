# Pehla Kadam – Support Message Triage & Automation

A Gemini-powered support message classification and reply-generation workflow built for the Beep Gen AI Tools & Automation assignment.

The project processes 200 WhatsApp support messages, classifies them into eight predefined intents, generates 10 policy-compliant draft replies, and exports the results in CSV and Excel formats. It also calculates processing costs using Gemini API token usage.

## Links

- **Live application:** [Pehla Kadam – Support Triage](https://pehla-kadam-support-triage.streamlit.app/)
- **GitHub repository:** [beep_genai_automation_submission](https://github.com/by-yashaswini/beep_genai_automation_submission)
- **Google Sheet:** [View classified messages and draft replies](https://docs.google.com/spreadsheets/d/1QvWhuSxs561x-WflBZCjRIqoh0nmddpKPVmYHW_VWSA/edit?usp=sharing)

## Project overview

The workflow handles three main tasks:

1. Classifies each of the 200 support messages into one of the eight policy-defined intents.
2. Generates exactly 10 draft replies, with at least one reply for every intent.
3. Exports the results and calculates the estimated cost per 1,000 messages.

The application also provides a Streamlit interface for testing individual messages.

## Supported intents

| Intent | Description |
|---|---|
| `payment_failed` | Payment completed or deducted, but the course was not unlocked |
| `refund_request` | Requests for refunds or cancellations |
| `certificate_not_received` | Certificate-related queries |
| `login_issue` | Login and account-access problems |
| `course_access` | Problems accessing course content |
| `price_question` | Course pricing and discount queries |
| `job_guarantee_question` | Questions about jobs, internships, or placement guarantees |
| `stop_messages` | Requests to stop receiving messages |

## Technology stack

- **Language:** Python
- **LLM:** Google Gemini API (`gemini-3.5-flash-lite`)
- **Interface:** Streamlit
- **Data processing:** Pandas
- **Validation and testing:** Pytest
- **Output:** CSV and XLSX

## Project structure

```text
beep_genai_automation_submission/
│
├── app.py
├── main.py
├── offline_check.py
├── make_submission_summary.py
│
├── config/
│   ├── settings.py
│   └── pricing.json
│
├── data/
│   ├── support_messages_200.csv
│   ├── reply_policy.txt
│   └── SHA256SUMS.txt
│
├── prompts/
│   ├── classification_prompt.txt
│   └── reply_generation_prompt.txt
│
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
│
├── tests/
├── output/
├── requirements.txt
├── requirements-ui.txt
├── .env.example
└── README.md
```

## Setup

**Requirements:** Python 3.10 or newer and a Google Gemini API key.

### 1. Clone the repository

```powershell
git clone https://github.com/by-yashaswini/beep_genai_automation_submission.git
cd beep_genai_automation_submission
```

### 2. Create and activate a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-ui.txt
```

### 4. Configure the Gemini API key

Create an API key through [Google AI Studio](https://aistudio.google.com/app/api-keys).

Copy `.env.example` to `.env` and configure:

```env
GEMINI_API_KEY=your_api_key_here
BEEP_MODEL=gemini-3.5-flash-lite
BEEP_QA_MODEL=gemini-3.5-flash-lite
BEEP_BATCH_SIZE=25
```

Keep `.env` private. It is excluded from Git.

## Running the workflow

### Offline validation

```powershell
python offline_check.py
```

This checks the input files, intent definitions, prompts, schemas, configuration, and output structure without making API calls.

### Run the complete workflow

```powershell
python main.py
```

The workflow:

1. Loads and validates the input messages.
2. Processes messages in batches using Gemini.
3. Validates the returned intent labels.
4. Retries failed records where necessary.
5. Selects 10 messages for reply generation.
6. Generates and validates draft replies against the supplied policy.
7. Exports the results and calculates token-based costs.

### Run the optional Streamlit interface locally

```powershell
python -m streamlit run app.py
```

The interface lets users enter a support message and view its predicted intent, confidence, detected language, draft reply, word count, policy checks, and token usage.

## Live deployment

The Streamlit application is deployed using **Streamlit Community Cloud**.

**Live URL:** https://pehla-kadam-support-triage.streamlit.app/

Evaluators can open the application and test individual English or Hinglish support messages without setting up the project locally.

Deployment details:

- Hosting: Streamlit Community Cloud
- Repository: GitHub
- Application entry point: `app.py`
- Model: `gemini-3.5-flash-lite`
- API credentials: Configured through Streamlit Cloud Secrets

The deployed application uses Gemini API calls. Its availability depends on API quota and service availability.

The interface generates draft replies only. It does not send messages to customers.

## Output files

The workflow writes its results to the `output/` directory.

| File | Description |
|---|---|
| `beep_support_automation.csv` | Final submission spreadsheet |
| `beep_support_automation.xlsx` | Excel version of the final spreadsheet |
| `classified_messages.csv` | Classification results and confidence information |
| `selected_replies_review.csv` | The 10 selected messages and their draft replies |
| `review_sample.csv` | Messages selected for additional review |
| `cost_report.csv` | Token usage and cost calculations |
| `execution_report.json` | Execution details, metrics, and validation results |

### Final output validation

The final spreadsheet was checked for:

- 200 data rows and 200 unique message IDs.
- Exactly three columns: `message_id`, `intent`, `draft_reply`.
- Only the eight allowed intent labels.
- Exactly 10 non-empty draft replies.
- 190 blank draft-reply cells.
- At least one draft reply for every intent.
- All replies under 60 words.
- Matching CSV and XLSX contents.

All these structural checks passed.

## Reply generation and policy checks

The 10 selected replies were manually reviewed against the original messages and `data/reply_policy.txt`.

The validation covers:

- Maximum 60 words per reply.
- No emojis.
- Polite and relevant wording.
- Hinglish replies for Hinglish messages.
- Refund eligibility and course-switch conditions.
- Certificate timelines.
- Payment reversal guidance.
- No unsupported job or placement guarantees.
- Correct handling of unsubscribe requests.

Two language mismatches identified during manual review were corrected in the final output.

All replies are drafts and require human review before being sent.

## Cost calculation

The cost calculation uses token counts returned by Gemini API usage metadata.

The configured paid-tier pricing is:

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

**Classification only**

```text
($0.0192081 / 200) × 1,000
= $0.0960405
```

**Classification and reply generation**

Assuming a 5% reply-generation rate, equivalent to 50 replies per 1,000 messages:

```text
$0.0960405 + ($0.001984 / 10 × 50)
= $0.1059605
```

**Estimated cost: approximately $0.106 per 1,000 messages.**

This is a paid-tier equivalent estimate based on the measured token usage and configured pricing. It is not a verified billing amount. Actual charges may differ depending on free-tier eligibility, usage quotas, pricing changes, and API availability.

The 5% reply-generation rate is an assumption based on the assignment sample, not a measured production rate.

## Testing

Run the automated test suite:

```powershell
python -m pytest -q
```

**Latest result: 80 passed.**

Run offline validation:

```powershell
python offline_check.py
```

**Result: All offline checks passed.**

The tests cover input validation, intent labels, structured output, API request construction, retries, reply-policy checks, cost calculations, and output generation.

## Limitations

- Ground-truth intent labels were not provided, so independent classification accuracy has not been measured.
- High confidence does not necessarily mean a classification is correct.
- Cost projections depend on configured pricing and the assumed reply-generation rate.
- Google Sheets was created through manual XLSX import; automated service-account publishing was not used.
- Draft replies should be reviewed by a human before being sent.

## Submission

The main deliverables are available through the links below:

- [Live Streamlit application](https://pehla-kadam-support-triage.streamlit.app/)
- [GitHub source code](https://github.com/by-yashaswini/beep_genai_automation_submission)
- [Final Google Sheet](https://docs.google.com/spreadsheets/d/1QvWhuSxs561x-WflBZCjRIqoh0nmddpKPVmYHW_VWSA/edit?usp=sharing)

