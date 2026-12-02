"""FastAPI entry point serving the public portal, API endpoints, and Admin Dashboard."""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import auth
from app import database as db
from app.config import settings
from app.schemas import (
    ALLOWED_STATUSES,
    AdminLoginRequest,
    ChatRequest,
    LeadCreateRequest,
    LeadStatusUpdateRequest,
    validate_lead_payload,
)
from app.services.ai_service import generate_chat_reply
from app.services.automation_service import (
    run_lead_automation_workflow,
    score_and_classify_lead,
)

APP_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Codenixia Round-1 AI-Powered Business Automation Assistant",
)

app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))


@app.on_event("startup")
def on_startup() -> None:
    db.init_db()


# Ensure database tables exist even when imported directly in test harnesses
db.init_db()


# ---------------------------------------------------------------------------
# Public Web Views & Health Check
# ---------------------------------------------------------------------------


@app.get("/", response_class=HTMLResponse)
def public_home(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "app_name": settings.app_name,
            "ai_configured": settings.ai_configured,
            "gemini_model": settings.gemini_model,
        },
    )


@app.get("/health")
def health_check() -> dict[str, Any]:
    """Health check endpoint for hosting providers (Render, Railway, Docker)."""
    metrics = db.get_dashboard_metrics()
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.app_env,
        "ai_configured": settings.ai_configured,
        "gemini_model": settings.gemini_model,
        "smtp_configured": settings.smtp_configured,
        "storage_engine": metrics["storage_engine"],
    }


# ---------------------------------------------------------------------------
# Public API: AI Chatbot & Lead Capture + Automation
# ---------------------------------------------------------------------------


@app.post("/api/chat")
def chat_endpoint(payload: ChatRequest) -> dict[str, Any]:
    message = payload.message.strip()
    if not message:
        raise HTTPException(
            status_code=422,
            detail="Please enter a message before sending.",
        )

    history = [{"role": h.role, "content": h.content} for h in payload.history]
    result = generate_chat_reply(message, history)

    db.create_chat_log(
        session_id=payload.session_id,
        user_message=message,
        assistant_reply=result["reply"],
        provider_mode=result["provider_mode"],
        model_name=result["model_name"],
        latency_ms=result["latency_ms"],
    )
    return result


@app.post("/api/leads", status_code=status.HTTP_201_CREATED)
def create_lead_endpoint(payload: LeadCreateRequest) -> dict[str, Any]:
    errors = validate_lead_payload(payload)
    if errors:
        raise HTTPException(
            status_code=422,
            detail={"message": "Please correct the highlighted fields.", "fields": errors},
        )

    existing = db.find_lead_by_email(payload.email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": (
                    "An inquiry with this email is already registered in our system. "
                    "Our team will follow up shortly, or you may use a different email."
                )
            },
        )

    score, priority = score_and_classify_lead(
        service_interest=payload.service_interest,
        budget_range=payload.budget_range or "Not specified",
        company=payload.company or "",
        message=payload.message,
    )

    lead = db.create_lead(
        {
            "full_name": payload.full_name.strip(),
            "email": payload.email.strip().lower(),
            "phone": (payload.phone or "").strip(),
            "company": (payload.company or "").strip(),
            "service_interest": payload.service_interest.strip(),
            "budget_range": (payload.budget_range or "Not specified").strip(),
            "message": payload.message.strip(),
            "source": (payload.source or "web_form").strip(),
            "status": "new",
            "priority": priority,
            "lead_score": score,
        }
    )

    automation_result = run_lead_automation_workflow(lead, trigger_event="lead_submitted")

    return {
        "message": "Lead captured and automation workflow executed.",
        "lead": {
            "id": lead["id"],
            "full_name": lead["full_name"],
            "service_interest": lead["service_interest"],
            "priority": lead["priority"],
            "lead_score": lead["lead_score"],
            "created_at": lead["created_at"],
        },
        "automation": {
            "welcome_message": automation_result["welcome_message"],
            "welcome_source": automation_result["welcome_source"],
            "steps_executed": [
                {
                    "workflow_name": step["workflow_name"],
                    "channel": step["channel"],
                    "status": step["status"],
                    "summary": step["summary"],
                }
                for step in automation_result["steps"]
            ],
        },
    }


# ---------------------------------------------------------------------------
# Admin Authentication Views & Endpoints
# ---------------------------------------------------------------------------


@app.get("/admin/login", response_class=HTMLResponse)
def admin_login_page(request: Request) -> Any:
    if auth.is_admin_authenticated(request):
        return RedirectResponse(url="/admin", status_code=status.HTTP_302_FOUND)
    return templates.TemplateResponse(
        request=request,
        name="admin_login.html",
        context={
            "app_name": settings.app_name,
            "using_default_password": settings.admin_password == "codenixia-demo-admin",
        },
    )


@app.post("/api/admin/login")
def admin_login(payload: AdminLoginRequest) -> JSONResponse:
    if not auth.verify_admin_password(payload.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin password.",
        )
    token = auth.create_session_token()
    response = JSONResponse({"status": "authenticated"})
    response.set_cookie(
        key=auth.ADMIN_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.app_env == "production",
        max_age=auth.SESSION_TTL_SECONDS,
    )
    return response


@app.post("/api/admin/logout")
def admin_logout() -> JSONResponse:
    response = JSONResponse({"status": "logged_out"})
    response.delete_cookie(auth.ADMIN_COOKIE_NAME)
    return response


# ---------------------------------------------------------------------------
# Protected Admin Dashboard & Management APIs
# ---------------------------------------------------------------------------


@app.get("/admin", response_class=HTMLResponse)
def admin_dashboard_page(request: Request) -> Any:
    if not auth.is_admin_authenticated(request):
        return RedirectResponse(url="/admin/login", status_code=status.HTTP_302_FOUND)
    return templates.TemplateResponse(
        request=request,
        name="admin_dashboard.html",
        context={
            "app_name": settings.app_name,
            "ai_configured": settings.ai_configured,
            "gemini_model": settings.gemini_model,
            "smtp_configured": settings.smtp_configured,
            "storage_engine": "PostgreSQL" if settings.is_postgres else "SQLite",
        },
    )


@app.get("/api/admin/overview", dependencies=[Depends(auth.require_admin)])
def admin_overview(
    status_filter: str = Query(default="all", alias="status"),
    search: str = Query(default=""),
) -> dict[str, Any]:
    return {
        "metrics": db.get_dashboard_metrics(),
        "leads": db.list_leads(status=status_filter, search=search),
        "automation_logs": db.list_automation_logs(limit=40),
        "chat_logs": db.list_chat_logs(limit=30),
        "system": {
            "ai_configured": settings.ai_configured,
            "gemini_model": settings.gemini_model,
            "smtp_configured": settings.smtp_configured,
            "webhook_configured": bool(settings.automation_webhook_url),
            "storage_engine": "PostgreSQL" if settings.is_postgres else "SQLite",
        },
    }


@app.patch("/api/admin/leads/{lead_id}/status", dependencies=[Depends(auth.require_admin)])
def admin_update_lead_status(lead_id: int, payload: LeadStatusUpdateRequest) -> dict[str, Any]:
    new_status = payload.status.strip().lower()
    if new_status not in ALLOWED_STATUSES:
        raise HTTPException(
            status_code=422,
            detail=f"Status must be one of: {', '.join(sorted(ALLOWED_STATUSES))}.",
        )
    updated = db.update_lead_status(lead_id, new_status)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")

    db.create_automation_log(
        lead_id=lead_id,
        trigger_event="status_updated",
        workflow_name="CRM Pipeline Update",
        channel="admin_dashboard",
        status="success",
        summary=f"Updated {updated['full_name']} pipeline status to '{new_status}'.",
        payload={"new_status": new_status},
    )
    return {"lead": updated}


@app.post("/api/admin/leads/{lead_id}/trigger-automation", dependencies=[Depends(auth.require_admin)])
def admin_retrigger_automation(lead_id: int) -> dict[str, Any]:
    lead = db.get_lead_by_id(lead_id)
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")
    result = run_lead_automation_workflow(lead, trigger_event="manual_admin_trigger")
    return {
        "message": f"Follow-up automation executed for {lead['full_name']}.",
        "steps_count": len(result["steps"]),
        "welcome_message": result["welcome_message"],
    }


@app.get("/api/admin/leads/export.csv", dependencies=[Depends(auth.require_admin)])
def admin_export_leads_csv() -> StreamingResponse:
    leads = db.list_leads()
    output = io.StringIO()
    fieldnames = [
        "id",
        "full_name",
        "email",
        "phone",
        "company",
        "service_interest",
        "budget_range",
        "priority",
        "lead_score",
        "status",
        "message",
        "created_at",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for lead in leads:
        writer.writerow({k: lead.get(k, "") for k in fieldnames})
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=codenixia-leads.csv"},
    )