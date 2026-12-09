"""Functional automation workflow: lead scoring, welcome reply, HTTPS/SMTP email, webhook, and activity logging."""

from __future__ import annotations

import html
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


def _email_result(
    *, status: str, channel: str, summary: str, payload: dict[str, Any]
) -> dict[str, Any]:
    return {"status": status, "channel": channel, "summary": summary, "payload": payload}


def _send_via_configured_provider(
    recipient: str,
    subject: str,
    text_body: str,
    html_body: str | None = None,
    *,
    simulated_label: str = "email",
) -> dict[str, Any]:
    """Send one message to an arbitrary recipient, preferring Resend, Brevo, then SMTP."""
    recipient = (recipient or "").strip()
    if not recipient:
        return _email_result(
            status="failed",
            channel="email",
            summary="Email recipient is missing.",
            payload={"error": "missing_recipient"},
        )

    display_name = recipient
    from_email = settings.smtp_from_email or settings.smtp_username or "onboarding@resend.dev"

    # Resend takes priority when configured.
    if settings.resend_api_key:
        try:
            content: dict[str, Any] = {"text": text_body}
            if html_body:
                content["html"] = html_body
            resp = requests.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {settings.resend_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": "Codenixia Assistant <onboarding@resend.dev>",
                    "to": [recipient],
                    "subject": subject,
                    **content,
                },
                timeout=15,
            )
            if resp.status_code < 300:
                return _email_result(
                    status="success",
                    channel="email_resend",
                    summary=f"Sent Resend email to {recipient}.",
                    payload={"recipient": recipient, "subject": subject},
                )
            return _email_result(
                status="failed",
                channel="email_resend",
                summary=f"Resend API failed (HTTP {resp.status_code}) for {recipient}.",
                payload={"error": resp.text[:250]},
            )
        except Exception as exc:
            return _email_result(
                status="failed",
                channel="email_resend",
                summary=f"Resend request failed for {recipient}: {type(exc).__name__}.",
                payload={"error": str(exc)[:250]},
            )

    # Brevo is the second choice.
    if settings.brevo_api_key:
        sender_email = settings.smtp_from_email or settings.smtp_username or settings.admin_notify_email
        if not sender_email:
            return _email_result(
                status="failed",
                channel="email_brevo",
                summary=f"Brevo sender address is missing for {recipient}.",
                payload={"error": "missing_sender"},
            )
        try:
            message: dict[str, Any] = {"textContent": text_body}
            if html_body:
                message["htmlContent"] = html_body
            resp = requests.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={
                    "api-key": settings.brevo_api_key,
                    "Content-Type": "application/json",
                },
                json={
                    "sender": {"name": "Codenixia Assistant", "email": sender_email},
                    "to": [{"email": recipient}],
                    "subject": subject,
                    **message,
                },
                timeout=15,
            )
            if resp.status_code < 300:
                return _email_result(
                    status="success",
                    channel="email_brevo",
                    summary=f"Sent Brevo email to {recipient}.",
                    payload={"recipient": recipient, "subject": subject},
                )
            return _email_result(
                status="failed",
                channel="email_brevo",
                summary=f"Brevo API failed (HTTP {resp.status_code}) for {recipient}.",
                payload={"error": resp.text[:250]},
            )
        except Exception as exc:
            return _email_result(
                status="failed",
                channel="email_brevo",
                summary=f"Brevo request failed for {recipient}: {type(exc).__name__}.",
                payload={"error": str(exc)[:250]},
            )

    # SMTP is the final configured provider. Credentials absent means dry-run simulation.
    smtp_host = (settings.smtp_host or "").strip()
    smtp_username = (settings.smtp_username or "").strip()
    smtp_password = (settings.smtp_password or "").strip()
    if not (smtp_host and smtp_username and smtp_password):
        return _email_result(
            status="simulated",
            channel="email_smtp",
            summary=f"Simulated {simulated_label} email (no email credentials set) to {recipient}.",
            payload={"recipient": recipient, "subject": subject, "preview": text_body[:240]},
        )

    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from_email or smtp_username
        msg["To"] = recipient
        msg.set_content(text_body)
        if html_body:
            msg.add_alternative(html_body, subtype="html")

        with smtplib.SMTP(smtp_host, settings.smtp_port, timeout=15) as server:
            if settings.smtp_use_tls:
                server.starttls()
            server.login(smtp_username, smtp_password)
            server.send_message(msg)

        return _email_result(
            status="success",
            channel="email_smtp",
            summary=f"Sent SMTP email to {recipient}.",
            payload={"recipient": recipient, "subject": subject},
        )
    except Exception as exc:
        return _email_result(
            status="failed",
            channel="email_smtp",
            summary=f"SMTP delivery failed for {recipient}: {type(exc).__name__}.",
            payload={"error": str(exc)[:250]},
        )


def _send_admin_email_notification(
    lead: dict[str, Any], welcome_text: str
) -> dict[str, Any]:
    """Send the detailed lead notification to the configured administrator."""
    recipient = (settings.admin_notify_email or "").strip()
    subject = f"[Codenixia Lead - {lead['priority']}] {lead['full_name']} ({lead['service_interest']})"
    body = (
        "New lead captured in Codenixia AI Business Assistant\n"
        "--------------------------------------------------\n"
        f"Name: {lead['full_name']}\n"
        f"Email: {lead['email']}\n"
        f"Phone: {lead.get('phone') or 'N/A'}\n"
        f"Company: {lead.get('company') or 'N/A'}\n"
        f"Interest: {lead['service_interest']}\n"
        f"Budget: {lead.get('budget_range') or 'Not specified'}\n"
        f"Lead Score: {lead['lead_score']}/100 ({lead['priority']} Priority)\n"
        f"Message:\n{lead['message']}\n\n"
        f"Auto-generated Welcome Reply:\n{welcome_text}\n"
    )
    if not recipient:
        return _email_result(
            status="simulated",
            channel="email_smtp",
            summary=(
                f"Simulated admin email notification (no admin recipient configured) "
                f"for {lead['full_name']} [{lead['priority']} priority, score {lead['lead_score']}]."
            ),
            payload={
                "recipient": "admin@codenixia.local (not configured)",
                "subject": subject,
                "preview": body[:240],
            },
        )
    result = _send_via_configured_provider(
        recipient, subject, body, simulated_label="admin notification"
    )
    if result["status"] == "success":
        result["summary"] = f"Sent {result['channel']} lead alert to {recipient} for {lead['full_name']}."
    return result


def _build_customer_welcome_email(
    lead: dict[str, Any], welcome_text: str
) -> tuple[str, str, str]:
    """Return subject, plain-text and branded HTML customer email content."""
    name = str(lead.get("full_name") or "there")
    service = str(lead.get("service_interest") or "our services")
    safe_name = html.escape(name, quote=True)
    safe_service = html.escape(service, quote=True)
    safe_welcome = html.escape(str(welcome_text or ""), quote=True)
    safe_welcome = safe_welcome.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>\n")

    subject = "Thank you for contacting Codenixia"
    text_body = (
        f"Hi {name},\n\n"
        f"Thank you for your interest in Codenixia and {service}.\n\n"
        f"{welcome_text}\n\n"
        "Our team has received your inquiry and will review your requirements. "
        "A member of our team will follow up with you.\n\n"
        "Best regards,\nCodenixia Team"
    )
    html_body = f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0;padding:0;background-color:#f3f5f9;font-family:Arial,Helvetica,sans-serif;color:#172033;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color:#f3f5f9;padding:32px 12px;">
    <tr><td align="center">
      <table role="presentation" width="600" cellspacing="0" cellpadding="0" style="width:100%;max-width:600px;background:#ffffff;border-radius:12px;overflow:hidden;">
        <tr><td style="background:#13294b;padding:24px 32px;color:#ffffff;font-size:20px;font-weight:bold;">Codenixia</td></tr>
        <tr><td style="padding:32px;line-height:1.6;">
          <h1 style="margin:0 0 18px;font-size:24px;color:#13294b;">Thank you for reaching out</h1>
          <p style="margin:0 0 16px;">Hi {safe_name},</p>
          <p style="margin:0 0 16px;">Thank you for your interest in Codenixia and <strong>{safe_service}</strong>. We have received your inquiry.</p>
          <div style="margin:20px 0;padding:18px;background:#f3f6fb;border-left:4px solid #3973c6;border-radius:4px;">{safe_welcome}</div>
          <h2 style="font-size:17px;color:#13294b;margin:24px 0 8px;">What happens next?</h2>
          <p style="margin:0 0 16px;">Our team will review your requirements and a team member will follow up with you.</p>
          <p style="margin:24px 0 0;">Best regards,<br><strong>Codenixia Team</strong></p>
        </td></tr>
        <tr><td style="padding:16px 32px;background:#f8f9fc;color:#647086;font-size:12px;">This is an automated confirmation of your inquiry to Codenixia.</td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""
    return subject, text_body, html_body


def _send_customer_welcome_email(
    lead: dict[str, Any], welcome_text: str
) -> dict[str, Any]:
    """Send a customer-facing confirmation independently of the admin notification."""
    recipient = (lead.get("email") or "").strip()
    subject, text_body, html_body = _build_customer_welcome_email(lead, welcome_text)
    return _send_via_configured_provider(
        recipient,
        subject,
        text_body,
        html_body,
        simulated_label="customer welcome",
    )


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

    admin_email_result = _send_admin_email_notification(lead, welcome["message"])
    admin_email_log = db.create_automation_log(
        lead_id=lead["id"],
        trigger_event=trigger_event,
        workflow_name="Admin Email Alert",
        channel=admin_email_result["channel"],
        status=admin_email_result["status"],
        summary=admin_email_result["summary"],
        payload=admin_email_result["payload"],
    )
    executed_steps.append(admin_email_log)

    customer_email_result = _send_customer_welcome_email(lead, welcome["message"])
    customer_email_log = db.create_automation_log(
        lead_id=lead["id"],
        trigger_event=trigger_event,
        workflow_name="Customer Welcome Email",
        channel=customer_email_result["channel"],
        status=customer_email_result["status"],
        summary=customer_email_result["summary"],
        payload=customer_email_result["payload"],
    )
    executed_steps.append(customer_email_log)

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
