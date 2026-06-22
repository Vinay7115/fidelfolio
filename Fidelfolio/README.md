# AI-Driven Investor Communication Workflow

An automated pipeline that reads investor datasets, validates messages, runs AI-powered compliance checks, schedules approved messages, and sends them via SMS (Twilio) — with a Streamlit dashboard for management.

---

## Project Structure

```
Assign/
├── src/
│   ├── main.py              # Entry point — orchestrates the full pipeline
│   ├── workflow.py          # LangGraph workflow (Validation → Compliance → Decision)
│   ├── validator.py         # Validates mobile, message, schedule, category
│   ├── compliance_agent.py  # Gemini 2.5 Flash compliance guardrail
│   ├── scheduler.py         # Schedules and dispatches SMS via threading.Timer
│   ├── sender.py            # Twilio SMS sender
│   ├── sheet_manager.py     # CSV read/write (dataset.csv)
│   └── logger.py            # Event logger → logs/workflow.log
├── dashboard/
│   └── dashboard.py         # Streamlit dashboard UI
├── dataset/
│   └── dataset.csv          # Active dataset (upload here or via dashboard)
├── logs/
│   └── workflow.log         # Auto-generated workflow logs
├── requirements.txt
└── .env                     # API keys (not committed)
```

---

## Setup

### 1. Clone and create virtual environment
```bash
python -m venv venv
venv\Scripts\activate        # Windows
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure `.env`
```env
GOOGLE_API_KEY=your_google_gemini_api_key

# Twilio SMS (optional — required for actual SMS delivery)
TWILIO_ACCOUNT_SID=your_account_sid
TWILIO_AUTH_TOKEN=your_auth_token
TWILIO_FROM_NUMBER=+1XXXXXXXXXX
```

---

## Dataset Format

Upload a CSV with these columns:

| Column | Description |
|--------|-------------|
| `Name` | Recipient name |
| `Mobile` | 10-digit Indian mobile number |
| `Message` | Message content |
| `Schedule` | Datetime — `YYYY-MM-DD HH:MM` (24-hour) |
| `Category` | `Performance Update` / `Research Insight` / `Product Communication` / `Marketing` / `Stock Tip` |
| `Status` | System-updated: `Pending` → `Scheduled` / `Sent` / `Failed` / `Invalid` / `Blocked` |
| `Compliance_flag` | System-updated: `Approved` / `Requires Review` / `Rejected` |

---

## Pipeline Steps

```
Step 1 — Data Reading      Read only rows where Status = Pending/empty
Step 2 — Validation        Mobile format, message, datetime, past schedule, category
Step 3 — Compliance        Rule-based banned phrases → Gemini 2.5 Flash LLM
Step 4 — Scheduling        Queue Approved messages via threading.Timer
Step 5 — Sending           Twilio SMS at scheduled time → Sent / Failed
```

### Compliance Rules
- **Approved** → proceed to scheduling
- **Requires Review** / **Rejected** → `Status = Blocked`, not sent
- Banned phrases (instant reject, no API cost): `guaranteed returns`, `risk-free`, `double your money`, `assured profits`, etc.

---

## Running

### Option A — Streamlit Dashboard (recommended)
```bash
cd dashboard
streamlit run dashboard.py
```
1. Upload your CSV in **Step 1**
2. Click **🚀 Run Compliance Workflow** in **Step 2**
3. Results appear live in **Step 3** with auto-refresh

### Option B — Terminal only
```bash
cd src
python main.py
```

---

## API Quotas (Free Tier)

| Model | Requests/min | Requests/day |
|-------|-------------|-------------|
| `gemini-2.5-flash` | 5 | 20 |
| `gemini-1.5-flash` | 15 | 1,500 |

The compliance agent enforces a **13-second gap** between API calls to stay within the free rate limit.

---

## Notes

- The workflow only processes rows with `Status = Pending` or empty — already-sent rows are skipped on re-runs
- Duplicate mobile numbers in the same run are marked `Blocked`
- All events are logged to `logs/workflow.log`
- Twilio credentials are required for actual SMS delivery; without them the system schedules but cannot send
