"""Functional automation workflow: lead scoring, welcome reply, HTTPS/SMTP email, webhook, and activity logging."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage
from typing import Any

import requests

from app import database as db
from app.config import settings
from app.services.ai_service import generate_lead_welcome_message


def score_and_classify_lead(
    service_interest: str,
    budget_range: str,
    company: str,
    message: str,
) -> tuple[int, str]:
    """Deterministic business rules for automatic lead qualification scoring (0–100)."""
    score = 45
    interest_lower = service_interest.lower()
    budget_lower = (budget_range or "").lower()
    msg_lower = message.lower()

    if any(k in interest_lower for k in ("custom llm", "rag", "ai assistant", "automation")):
        score += 15
    if any(k in budget_lower for k in ("1,000", "2,500", "5,000", "1l+", "enterprise", "₹1,00,000")):
        score += 20
    elif any(k in budget_lower for k in ("500", "50,000", "₹50,000")):
        score += 10
    if company.strip():
        score += 10
    if any(k in msg_lower for k in ("urgent", "asap", "this month", "deploy", "production", "team")):
        score += 10

    score = min(score, 100)
    if score >= 75:
        priority = "High"
    elif score >= 55:
        priority = "Medium"
    else:
        priority = "Standard"
    return score, priority


def _send_email_notification(lead: dict[str, Any], welcome_text: str) -> dict[str, Any]:
    """Send email via Resend/Brevo HTTPS API (cloud-friendly), SMTP (local), or logged simulation."""
    subject = f"[Codenixia Lead - {lead['priority']}] {lead['full_name']} ({lead['service_interest']})"
    body = (
        f"New lead captured in Codenixia AI Business Assistant\n"
        f"--------------------------------------------------\n"
        f"Name: {lead['full_name']}\n"
        f"Email: {lead['email']}\n"
        f"Phone: {lead.get('phone') or 'N/A'}\n"
        f"Company: {lead.get('company') or 'N/A'}\n"
        f"Interest: {lead['service_interest']}\n"
        f"Budget: {lead.get('budget_range') or 'Not specified'}\n"
        f"Lead Score: {lead['lead_score']}/100 ({lead['priority']} Priority)\n"
        f"Message:\n{lead['message']}\n\n"
        f"Auto-generated Welcome Reply Sent to User:\n{welcome_text}\n"
    )

    # 1. Resend HTTPS API (works on Render Free Tier)
    if settings.resend_api_key and settings.admin_notify_email:
        try:
            resp = requests.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {settings.resend_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": "Codenixia Assistant <onboarding@resend.dev>",
                    "to": [settings.admin_notify_email],
                    "subject": subject,
                    "text": body,
                },
                timeout=15,
            )
            if resp.status_code < 300:
                return {
                    "status": "success",
                    "channel": "email_resend",
                    "summary": f"Sent Resend email alert to {settings.admin_notify_email} for {lead['full_name']}.",
                    "payload": {"recipient": settings.admin_notify_email, "subject": subject},
                }
            return {
                "status": "failed",
                "channel": "email_resend",
                "summary": f"Resend API failed (HTTP {resp.status_code}) for {lead['full_name']}.",
                "payload": {"error": resp.text[:250]},
            }
        except Exception as exc:
            return {
                "status": "failed",
                "channel": "email_resend",
                "summary": f"Resend request failed for {lead['full_name']}: {type(exc).__name__}",
                "payload": {"error": str(exc)[:250]},
            }

    # 2. Brevo HTTPS API (works on Render Free Tier)
    if settings.brevo_api_key and settings.admin_notify_email:
        sender_email = settings.smtp_from_email or settings.smtp_username or settings.admin_notify_email
        try:
            resp = requests.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={
                    "api-key": settings.brevo_api_key,
                    "Content-Type": "application/json",
                },
                json={
                    "sender": {"name": "Codenixia Assistant", "email": sender_email},
                    "to": [{"email": settings.admin_notify_email}],
                    "subject": subject,
                    "textContent": body,
                },
                timeout=15,
            )
            if resp.status_code < 300:
                return {
                    "status": "success",
                    "channel": "email_brevo",
                    "summary": f"Sent Brevo email alert to {settings.admin_notify_email} for {lead['full_name']}.",
                    "payload": {"recipient": settings.admin_notify_email, "subject": subject},
                }
            return {
                "status": "failed",
                "channel": "email_brevo",
                "summary": f"Brevo API failed (HTTP {resp.status_code}) for {lead['full_name']}.",
                "payload": {"error": resp.text[:250]},
            }
        except Exception as exc:
            return {
                "status": "failed",
                "channel": "email_brevo",
                "summary": f"Brevo request failed for {lead['full_name']}: {type(exc).__name__}",
                "payload": {"error": str(exc)[:250]},
            }

    # 3. Standard SMTP (for local development or paid servers)
    if not (
        settings.smtp_host.strip()
        and settings.smtp_username.strip()
        and settings.smtp_password.strip()
        and settings.admin_notify_email.strip()
    ):
        return {
            "status": "simulated",
            "channel": "email_smtp",
            "summary": (
                f"Simulated admin email notification (no email credentials set) "
                f"for {lead['full_name']} [{lead['priority']} priority, score {lead['lead_score']}]."
            ),
            "payload": {
                "recipient": settings.admin_notify_email or "admin@codenixia.local (not configured)",
                "subject": subject,
                "preview": body[:240],
            },
        }

    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from_email or settings.smtp_username
        msg["To"] = settings.admin_notify_email
        msg.set_content(body)

        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
            if settings.smtp_use_tls:
                server.starttls()
            server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(msg)

        return {
            "status": "success",
            "channel": "email_smtp",
            "summary": f"Sent SMTP lead alert to {settings.admin_notify_email} for {lead['full_name']}.",
            "payload": {"recipient": settings.admin_notify_email, "subject": subject},
        }
    except Exception as exc:
        return {
            "status": "failed",
            "channel": "email_smtp",
            "summary": f"SMTP delivery failed for {lead['full_name']}: {type(exc).__name__}",
            "payload": {"error": str(exc)[:250]},
        }


def _send_webhook_notification(lead: dict[str, Any]) -> dict[str, Any] | None:
    if not settings.automation_webhook_url:
        return None
    payload = {
        "event": "lead.created",
        "lead_id": lead["id"],
        "full_name": lead["full_name"],
        "email": lead["email"],
        "service_interest": lead["service_interest"],
        "priority": lead["priority"],
        "lead_score": lead["lead_score"],
    }
    try:
        resp = requests.post(settings.automation_webhook_url, json=payload, timeout=10)
        if resp.status_code < 300:
            return {
                "status": "success",
                "channel": "webhook",
                "summary": f"Webhook POST succeeded (HTTP {resp.status_code}) for lead #{lead['id']}.",
                "payload": payload,
            }
        return {
            "status": "failed",
            "channel": "webhook",
            "summary": f"Webhook returned HTTP {resp.status_code} for lead #{lead['id']}.",
            "payload": payload,
        }
    except Exception as exc:
        return {
            "status": "failed",
            "channel": "webhook",
            "summary": f"Webhook request failed: {type(exc).__name__}",
            "payload": {"error": str(exc)[:200]},
        }


def run_lead_automation_workflow(
    lead: dict[str, Any],
    trigger_event: str = "lead_submitted",
) -> dict[str, Any]:
    """Execute the multi-step lead onboarding automation and persist observable logs."""
    executed_steps: list[dict[str, Any]] = []

    qual_log = db.create_automation_log(
        lead_id=lead["id"],
        trigger_event=trigger_event,
        workflow_name="Lead Qualification & Routing",
        channel="crm_engine",
        status="success",
        summary=(
            f"Scored {lead['full_name']} at {lead['lead_score']}/100 "
            f"and routed to {lead['priority']} priority queue."
        ),
        payload={
            "lead_score": lead["lead_score"],
            "priority": lead["priority"],
            "service_interest": lead["service_interest"],
        },
    )
    executed_steps.append(qual_log)

    welcome = generate_lead_welcome_message(lead)
    welcome_log = db.create_automation_log(
        lead_id=lead["id"],
        trigger_event=trigger_event,
        workflow_name="Instant AI Welcome Response",
        channel="assistant_reply",
        status="success",
        summary=f"Generated personalized confirmation message ({welcome['source']}) for {lead['full_name']}.",
        payload={"source": welcome["source"], "message_preview": welcome["message"][:220]},
    )
    executed_steps.append(welcome_log)

    email_result = _send_email_notification(lead, welcome["message"])
    email_log = db.create_automation_log(
        lead_id=lead["id"],
        trigger_event=trigger_event,
        workflow_name="Admin Email Alert",
        channel=email_result["channel"],
        status=email_result["status"],
        summary=email_result["summary"],
        payload=email_result["payload"],
    )
    executed_steps.append(email_log)

    webhook_result = _send_webhook_notification(lead)
    if webhook_result:
        webhook_log = db.create_automation_log(
            lead_id=lead["id"],
            trigger_event=trigger_event,
            workflow_name="External Webhook Dispatch",
            channel=webhook_result["channel"],
            status=webhook_result["status"],
            summary=webhook_result["summary"],
            payload=webhook_result["payload"],
        )
        executed_steps.append(webhook_log)

    return {
        "welcome_message": welcome["message"],
        "welcome_source": welcome["source"],
        "steps": executed_steps,
    }