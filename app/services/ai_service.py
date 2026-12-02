"""Real LLM integration (Groq or Google Gemini) with graceful error handling and honest demo fallback."""

from __future__ import annotations

import time
from typing import Any

import requests

from app.config import settings
from app.knowledge_base import SYSTEM_INSTRUCTION, demo_fallback_reply

try:
    from google import genai
    from google.genai import types as genai_types
except ImportError:
    genai = None
    genai_types = None


def _build_conversation_prompt(user_message: str, history: list[dict[str, str]]) -> str:
    recent = history[-6:] if history else []
    if not recent:
        return user_message
    lines = ["Recent conversation context:"]
    for item in recent:
        role = "Visitor" if item.get("role") == "user" else "Assistant"
        lines.append(f"{role}: {item.get('content', '').strip()}")
    lines.append(f"Visitor: {user_message}")
    lines.append("Assistant:")
    return "\n".join(lines)


def _call_groq_api(user_message: str, history: list[dict[str, str]]) -> str:
    """Invoke Groq Chat Completions API (OpenAI-compatible REST endpoint)."""
    messages = [{"role": "system", "content": SYSTEM_INSTRUCTION}]
    for item in (history or [])[-6:]:
        role = "user" if item.get("role") == "user" else "assistant"
        messages.append({"role": role, "content": item.get("content", "").strip()})
    messages.append({"role": "user", "content": user_message})

    resp = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.groq_api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": settings.groq_model,
            "messages": messages,
            "temperature": 0.4,
            "max_tokens": 500,
        },
        timeout=20,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Groq API error ({resp.status_code}): {resp.text[:250]}")
    data = resp.json()
    choices = data.get("choices") or []
    text = ((choices[0].get("message") or {}).get("content") or "").strip() if choices else ""
    if not text:
        raise RuntimeError("Groq API returned an empty response.")
    return text


def _call_gemini_sdk(prompt: str) -> str:
    client = genai.Client(api_key=settings.gemini_api_key)
    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=genai_types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.4,
            max_output_tokens=500,
        ),
    )
    text = (response.text or "").strip()
    if not text:
        raise RuntimeError("Gemini API returned an empty response.")
    return text


def _call_gemini_rest(prompt: str) -> str:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent"
    )
    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 500},
    }
    resp = requests.post(
        url,
        params={"key": settings.gemini_api_key},
        json=payload,
        timeout=20,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Gemini REST API error ({resp.status_code}): {resp.text[:200]}")
    data = resp.json()
    candidates = data.get("candidates") or []
    parts = (candidates[0].get("content") or {}).get("parts") or [] if candidates else []
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        raise RuntimeError("Gemini REST API returned an empty response.")
    return text


def generate_chat_reply(
    user_message: str,
    history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Return a structured reply dictionary with provider mode, model, latency, and notice."""
    started = time.perf_counter()
    provider = settings.active_ai_provider
    model_name = settings.active_model_name

    if provider == "none":
        latency_ms = int((time.perf_counter() - started) * 1000)
        if settings.allow_demo_fallback:
            return {
                "reply": demo_fallback_reply(user_message),
                "provider_mode": "demo_fallback",
                "model_name": "local-rule-fallback",
                "latency_ms": latency_ms,
                "notice": "No GROQ_API_KEY or GEMINI_API_KEY configured. Showing labeled local fallback.",
            }
        return {
            "reply": "AI assistant is unavailable because no LLM API key is configured.",
            "provider_mode": "error",
            "model_name": model_name,
            "latency_ms": latency_ms,
            "notice": "Missing API key.",
        }

    try:
        if provider == "groq":
            text = _call_groq_api(user_message.strip(), history or [])
        else:
            prompt = _build_conversation_prompt(user_message.strip(), history or [])
            text = _call_gemini_sdk(prompt) if genai is not None else _call_gemini_rest(prompt)

        latency_ms = int((time.perf_counter() - started) * 1000)
        return {
            "reply": text,
            "provider_mode": "gemini_live",
            "model_name": f"{provider}:{model_name}",
            "latency_ms": latency_ms,
            "notice": "",
        }
    except Exception as exc:
        latency_ms = int((time.perf_counter() - started) * 1000)
        if settings.allow_demo_fallback:
            return {
                "reply": demo_fallback_reply(user_message),
                "provider_mode": "demo_fallback",
                "model_name": f"fallback-after-error ({model_name})",
                "latency_ms": latency_ms,
                "notice": f"Live {provider.upper()} call failed: {str(exc)[:180]}",
            }
        return {
            "reply": "I could not reach the AI service right now. Please try again in a moment.",
            "provider_mode": "error",
            "model_name": model_name,
            "latency_ms": latency_ms,
            "notice": str(exc)[:180],
        }


def generate_lead_welcome_message(lead: dict[str, Any]) -> dict[str, str]:
    """Generate a personalized confirmation message for a newly captured lead."""
    prompt = (
        f"Write a warm, concise 2-sentence confirmation message to {lead['full_name']} "
        f"who just submitted an inquiry for '{lead['service_interest']}' "
        f"(budget: {lead.get('budget_range', 'Not specified')}). "
        f"Their message: \"{lead['message']}\". "
        "Mention that the Codenixia team has logged their inquiry and will follow up within 1 business day."
    )
    provider = settings.active_ai_provider
    if provider != "none":
        try:
            if provider == "groq":
                text = _call_groq_api(prompt, [])
                return {"message": text, "source": "groq_live"}
            text = _call_gemini_sdk(prompt) if genai is not None else _call_gemini_rest(prompt)
            return {"message": text, "source": "gemini_live"}
        except Exception:
            pass

    return {
        "message": (
            f"Thank you, {lead['full_name']}! Your inquiry regarding {lead['service_interest']} "
            f"(Priority: {lead.get('priority', 'Standard')}) has been logged in our system. "
            "A Codenixia specialist will reach out within one business day to schedule your free 20-minute discovery call."
        ),
        "source": "template_fallback",
    }