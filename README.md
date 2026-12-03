# Codenixia AI-Powered Business Automation Assistant

A full-stack AI assistant, lead capture, automated qualification/notification workflow, and protected SaaS Admin Dashboard built for the **Codenixia Round-1 AI/LLM/Automation Internship Assessment**.

**Check it live: [Click here](https://leadpulse-ai-27e2.onrender.com/)**

## Features (All 6 Mandatory Modules)

1. **AI Business & Course Assistant (`/api/chat`)**: Powered by the official Google GenAI Python SDK (`google-genai`) using `gemini-2.5-flash` (configurable via `GEMINI_MODEL`), grounded on Codenixia's services, courses, and pricing. Includes graceful error handling and an explicitly labeled local Demo Fallback when `GEMINI_API_KEY` is absent.
2. **Lead Capture Portal (`/`, `/api/leads`)**: Responsive form with server-side validation, duplicate-email protection (`409 Conflict`), and instant feedback.
3. **Dual-Backend Data Storage (`app/database.py`)**: Zero-config **SQLite** for local development (`data/codenixia.db`) and seamless **PostgreSQL** (`DATABASE_URL`) for persistent cloud deployment.
4. **Functional Automation Workflow (`app/services/automation_service.py`)**: Every lead submission automatically triggers:
   - Deterministic **Lead Qualification & Priority Scoring** (`0–100`, `High` / `Medium` / `Standard`)
   - **Instant AI Welcome Reply** returned to the user and mirrored into the chat interface
   - **Admin Email Alert** via real SMTP (when `SMTP_*` variables are configured) or a clearly logged `simulated` delivery in local/demo mode, plus optional **Webhook** dispatch
   - Persistent **Automation Activity Logs** visible in the Admin Dashboard, plus one-click manual re-triggering
5. **Protected Admin Dashboard (`/admin`)**: Signed HTTP-only cookie authentication (`HMAC-SHA256` + constant-time password check), KPI cards, searchable/filterable CRM pipeline table, inline status updates, lead detail modal, CSV export, Automation Logs viewer, and AI Chat History inspector.
6. **Production-Ready Deployment**: Includes `/health` check, `render.yaml`, `Dockerfile`, and step-by-step Render + free PostgreSQL deployment instructions.

---

## Architecture & Data Flow

![Project Architecture Diagram](docs/architecture.png)

*(Editable Mermaid source: [`docs/architecture.mmd`](docs/architecture.mmd))*

1. **Visitor Chat Flow:** Visitor submits a question on `/` → `POST /api/chat` → `ai_service.py` sends a grounded prompt to Google Gemini API → reply + latency + provider mode are saved to `chat_logs` and returned to the UI.
2. **Lead Capture & Automation Flow:** Visitor submits the inquiry form → `POST /api/leads` validates input and checks duplicates → `automation_service.py` scores the lead → `database.py` persists the record → workflow generates a personalized welcome reply, sends SMTP/webhook alerts (or logs a simulation), records every step in `automation_logs`, and returns live status to the visitor.
3. **Admin Management Flow:** Admin signs in at `/admin/login` → server verifies `ADMIN_PASSWORD` and issues a signed HTTP-only cookie → `/admin` loads live KPIs, leads, automation logs, and chat history from `/api/admin/overview`, allowing stage updates, CSV exports, and manual workflow re-triggers.

---

## Tech Stack

| Layer | Technology | Why It Fits This Assessment |
| :--- | :--- | :--- |
| Backend & API | Python 3.11, FastAPI, Uvicorn | Fast, clean modular code, Pydantic validation, built-in Swagger docs (`/docs`), single-service deployment. |
| Frontend UI | Jinja2, Tailwind CSS (CDN), Vanilla ES6 JS | Professional responsive SaaS dashboard with zero Node/webpack build overhead. |
| AI / LLM | Google Gemini API (`google-genai` SDK) | Official, current Google SDK with generous developer access and fast `gemini-2.5-flash` responses. |
| Persistence | SQLite (local) / PostgreSQL (cloud) | Zero friction locally; durable cloud persistence via free PostgreSQL (`DATABASE_URL`) on ephemeral free web hosts. |
| Automation | Python `smtplib` + `requests` + DB Audit Log | Real, observable multi-step automation with zero paid third-party lock-in. |

---

## Local Setup (Step by Step)

Run all commands from the project root (`codenixia-ai-assistant/`) in **Terminal / PowerShell / Git Bash**:

### 1. Create and activate a virtual environment
```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate

# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure environment variables
```bash
cp .env.example .env
```
Open `.env` and set at least:
- `GEMINI_API_KEY` — Get a key from [Google AI Studio](https://aistudio.google.com/apikey)
- `ADMIN_PASSWORD` — Choose a strong admin password (default local fallback is `codenixia-demo-admin`)
- `SESSION_SECRET` — Any long random string (e.g., `python -c "import secrets; print(secrets.token_hex(32))"`)

*(Optional)* Add `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `ADMIN_NOTIFY_EMAIL` for live email alerts (e.g., Gmail with an App Password). Leave them blank to use the logged local simulation mode.

### 4. Run the application
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open:
- **Public Portal:** `http://localhost:8000/`
- **Admin Dashboard:** `http://localhost:8000/admin`
- **API Docs (Swagger):** `http://localhost:8000/docs`
- **Health Check:** `http://localhost:8000/health`

### 5. Run automated verification tests
```bash
python -m unittest discover -s tests -v
```

---

## Deployment Guide (Render Free Tier + Persistent PostgreSQL)

> **Important Persistence Caveat:** Render's Free Web Service tier uses an **ephemeral filesystem** (local SQLite files reset on redeploy or restart) and spins down after 15 minutes of inactivity (causing a 30–50s cold start on the first request). To guarantee your leads persist across redeploys for free, attach an external free PostgreSQL database (such as **Neon** or **Supabase**) via `DATABASE_URL`.

1. **Push to GitHub:** Ensure `.env` and `data/` are excluded by `.gitignore`.
2. **Create a free PostgreSQL database** on [Neon](https://neon.tech/) or [Supabase](https://supabase.com/) and copy the `postgresql://...` connection string.
3. **Create a Web Service on [Render](https://render.com/):**
   - Connect your GitHub repository.
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/health`
4. **Add Environment Variables in Render:**
   - `APP_ENV=production`
   - `GEMINI_API_KEY=<your key>`
   - `GEMINI_MODEL=gemini-2.5-flash`
   - `ADMIN_PASSWORD=<strong password>`
   - `SESSION_SECRET=<random 64-char hex>`
   - `DATABASE_URL=<your Neon/Supabase postgresql:// URL>`
   - *(Optional)* `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `ADMIN_NOTIFY_EMAIL`
5. **Verify Live Deployment:**
   - Visit `https://<your-app>.onrender.com/health` and confirm `"status": "ok"`, `"ai_configured": true`, and `"storage_engine": "PostgreSQL"`.
   - Submit a test lead on `/` and verify it appears in `/admin`.

---

## Troubleshooting

- **Chatbot shows "Demo Fallback (Not LLM)"**: Check that `GEMINI_API_KEY` is set in `.env` (locally) or Render Environment Variables, then restart the server.
- **Admin login redirects back to `/admin/login` on HTTP**: Ensure `APP_ENV=development` locally (in `production`, cookies set `Secure=True`, which requires HTTPS).
- **SMTP email shows `failed` in Automation Logs**: For Gmail, enable 2-Step Verification and generate an **App Password** instead of using your account password.
- **Render slow first load**: Free-tier instances sleep after 15 minutes of inactivity; open the live URL 1 minute before recording your demo or presenting.

---

## Demo & Submission Guide

See [`docs/demo-script.md`](docs/demo-script.md) for the timed 5–7 minute walkthrough and final submission checklist.
