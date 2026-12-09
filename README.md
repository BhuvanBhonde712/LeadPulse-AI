# Codenixia AI-Powered Business Automation Assistant

A full-stack AI assistant, lead capture and qualification workflow, and protected admin dashboard built for the **Codenixia Round-1 AI/LLM/Automation Internship Assessment**.

**Live app:** [LeadPulse-AI](https://leadpulse-ai-27e2.onrender.com/)

## Features

1. **AI Business & Course Assistant** (`/api/chat`): Uses Groq Chat Completions as the primary LLM provider. Google Gemini is also supported. If no provider is configured, or a live request fails while fallback is enabled, the app can use a clearly labeled local demo response.
2. **Lead Capture** (`/`, `/api/leads`): Responsive form, server-side validation, duplicate-email protection, and immediate feedback.
3. **Storage** (`app/database.py`): SQLite for local development and PostgreSQL via `DATABASE_URL` for persistent deployment.
4. **Lead Automation** (`app/services/automation_service.py`): Rule-based scoring and priority classification, personalized AI welcome text, separate admin and customer email sends, optional webhook, and persistent activity logs. Admin email contains lead details; customer email goes to the lead's submitted email. Email providers are tried in order: Resend, Brevo, then SMTP. Missing email credentials result in logged simulated sends.
5. **Admin Dashboard** (`/admin`): Protected sign-in, lead pipeline, KPIs, CSV export, automation logs, and AI chat history.
6. **Deployment support**: `/health`, `render.yaml`, `Dockerfile`, and Render/PostgreSQL instructions.

## Architecture

![Project Architecture Diagram](docs/architecture.png)

Editable Mermaid source: [`docs/architecture.mmd`](docs/architecture.mmd).

- **Chat:** Browser → `POST /api/chat` → Groq when `GROQ_API_KEY` is set; otherwise Gemini when `GEMINI_API_KEY` is set → response and provider details are logged.
- **Lead:** Browser → `POST /api/leads` → validation and duplicate check → scoring and storage → AI welcome text → independent admin and customer email steps → optional webhook → automation logs.
- **Admin:** Sign in at `/admin/login`; the dashboard reads leads, metrics, automation logs, and chat history from the admin API.

## Technology

| Area | Technology |
| --- | --- |
| Backend | Python 3.11, FastAPI, Uvicorn |
| Frontend | Jinja2, Tailwind CSS CDN, Vanilla JavaScript |
| AI | Groq Chat Completions API (primary); Google Gemini (optional) |
| Storage | SQLite locally; PostgreSQL in deployment |
| Email and automation | Resend/Brevo HTTPS APIs, SMTP, `requests`, webhook, database audit logs |

## Local setup

Run commands from the repository root.

### 1. Create a virtual environment

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate

# Windows PowerShell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 2. Install packages and configure settings

```bash
pip install -r requirements.txt
cp .env.example .env
```

Set these in `.env`:

- `GROQ_API_KEY` — primary AI provider key from [Groq Console](https://console.groq.com/keys).
- `GROQ_MODEL` — optional; current code default is `openai/gpt-oss-120b`.
- `ADMIN_PASSWORD` — choose a strong admin password.
- `SESSION_SECRET` — long random value.

Gemini is an optional alternative: set `GEMINI_API_KEY` and optionally `GEMINI_MODEL`. Groq is selected when `GROQ_API_KEY` is present; otherwise the app uses Gemini if its key is configured. `ALLOW_DEMO_FALLBACK` controls local fallback behavior (defaults to `true`).

For live email, configure one of the following:

- `RESEND_API_KEY`, or
- `BREVO_API_KEY`, or
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, and `SMTP_PASSWORD`.

Set `SMTP_FROM_EMAIL` as appropriate. Set `ADMIN_NOTIFY_EMAIL` for admin notifications. Customer welcome messages are addressed to the submitted lead email. Without provider credentials, sends are simulated and logged.

### 3. Start the server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Visit `http://localhost:8000/`, `/admin`, `/docs`, or `/health`.

## Deployment: Render and PostgreSQL

Render's free web service has an ephemeral filesystem, so use PostgreSQL through `DATABASE_URL` if lead data must persist across restarts. Neon and Supabase offer PostgreSQL options.

1. Ensure `.env` and local `data/` are excluded from Git.
2. Create a PostgreSQL database and copy its connection string.
3. Create a Render Web Service connected to this repository:
   - Build: `pip install -r requirements.txt`
   - Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Health check: `/health`
4. Set deployment environment variables:
   - `APP_ENV=production`
   - `GROQ_API_KEY` and optionally `GROQ_MODEL`
   - `ADMIN_PASSWORD` and `SESSION_SECRET`
   - `DATABASE_URL`
   - Optional Gemini: `GEMINI_API_KEY`, `GEMINI_MODEL` (used when Groq key is absent)
   - Optional email provider credentials and `ADMIN_NOTIFY_EMAIL`
5. Confirm `/health` reports healthy status and PostgreSQL storage. Submit a test lead, then confirm the lead and the separate email statuses appear in the admin dashboard/logs.

## Troubleshooting

- **Demo fallback appears:** Check `GROQ_API_KEY` and `GROQ_MODEL`; for Gemini, check `GEMINI_API_KEY`. Restart/redeploy after changing variables.
- **Admin login loops on local HTTP:** Use `APP_ENV=development`; production cookies require HTTPS.
- **Email status is `simulated`:** Configure Resend, Brevo, or complete SMTP credentials. Admin notification also requires `ADMIN_NOTIFY_EMAIL`; customer email uses the lead's address.
- **Gmail SMTP fails:** Use a Gmail App Password with 2-Step Verification enabled.
- **Slow first Render request:** Free instances can sleep when idle and take time to wake.

## Demo and submission

See [`docs/demo-script.md`](docs/demo-script.md) for the walkthrough and submission checklist.
