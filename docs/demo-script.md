# Demo Script & Final Submission Checklist

**Assessment Deadline:** 3 Dec 2026 at 6:00 PM IST

## Timed 5–7 Minute Demo Outline

| Time | Section | What to Show on Screen | Key Talking Points |
| :--- | :--- | :--- | :--- |
| **0:00 – 0:45** | Intro & Architecture | Open `README.md` and `docs/architecture.png` (or GitHub repo) | Introduce the 6-module MVP: FastAPI backend, Google Gemini AI integration, SQLite/PostgreSQL dual storage, automated lead pipeline, protected Admin Dashboard, and live deployment. |
| **0:45 – 2:00** | Public AI Business Assistant | Open the live deployed URL (`/`) and click 1–2 quick prompts + ask a custom question (e.g., *"Can you build an AI chatbot for my clinic and how long does it take?"*) | Point out the live `Gemini Live` badge (or transparent fallback if testing offline), response latency, and how answers stay grounded in `app/knowledge_base.py`. |
| **2:00 – 3:30** | Lead Capture & Live Automation | Fill out the Lead Capture form with a synthetic test lead (e.g., `Riya Patel`, `riya.demo@example.com`, High budget) and submit. Also briefly test invalid/duplicate input to show validation. | Show the immediate green **Automation Executed** panel: automatic priority score (e.g., High Priority · 80/100), personalized AI welcome reply mirrored in chat, and the logged workflow steps (Qualification, Welcome Reply, Admin Email Alert). |
| **3:30 – 5:15** | Protected Admin Dashboard | Navigate to `/admin` → show redirect to `/admin/login` → sign in → walk through **KPI Cards**, **Leads Pipeline**, **Automation Logs**, and **AI Chat History**. | Update the new lead's status from `New` to `Qualified`, click **Inspect**, click **Re-run Follow-up Automation**, and open **Automation Logs** to prove every run is persisted and auditable. Click **Export CSV** to show CRM export. |
| **5:15 – 6:15** | Code Structure & Deployment | Show `/health`, `/docs` (Swagger UI), `.env.example`, and Render environment settings (without revealing secret values). | Highlight clean modular separation (`services/`, `database.py`, `auth.py`), secret hygiene (`.env` gitignored), and how PostgreSQL (`DATABASE_URL`) solves free-tier ephemeral disk caveats. |

---

## Final Submission Checklist (Before 3 Dec 2026, 6:00 PM IST)

- [ ] **1. GitHub Repository:** Public repo pushed with clean folder structure, `.gitignore` active, zero `.env` or `.db` files committed.
- [ ] **2. Public Live Project Link:** Deployed on Render (or Railway/Fly.io), `/health` returns `{"status": "ok"}`, `GEMINI_API_KEY` and strong `ADMIN_PASSWORD` configured in host environment variables, and persistent `DATABASE_URL` connected so leads survive restarts.
- [ ] **3. 5–7 Minute Demo Video:** Recorded in 1080p with clear audio showing all 6 modules working end-to-end on the live URL.
- [ ] **4. Architecture Diagram:** `docs/architecture.mmd` and `docs/architecture.png` committed and embedded in `README.md`.
- [ ] **5. Complete README:** Verified that setup commands, environment variables, and live URL in `README.md` match the deployed project.
