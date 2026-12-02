"""Application configuration loaded safely from environment variables."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=True)


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str
    app_env: str
    host: str
    port: int
    # AI / LLM (supports Groq or Google Gemini)
    groq_api_key: str
    groq_model: str
    gemini_api_key: str
    gemini_model: str
    allow_demo_fallback: bool
    # Database
    database_url: str
    sqlite_path: Path
    # Admin authentication
    admin_password: str
    session_secret: str
    # Automation (HTTPS Email APIs + SMTP + optional webhook)
    resend_api_key: str
    brevo_api_key: str
    smtp_host: str
    smtp_port: int
    smtp_username: str
    smtp_password: str
    smtp_from_email: str
    admin_notify_email: str
    smtp_use_tls: bool
    automation_webhook_url: str

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith(("postgres://", "postgresql://"))

    @property
    def active_ai_provider(self) -> str:
        if self.groq_api_key.strip():
            return "groq"
        if self.gemini_api_key.strip().startswith("gsk_"):
            return "groq"
        if self.gemini_api_key.strip():
            return "gemini"
        return "none"

    @property
    def ai_configured(self) -> bool:
        return self.active_ai_provider != "none"

    @property
    def active_model_name(self) -> str:
        return self.groq_model if self.active_ai_provider == "groq" else self.gemini_model

    @property
    def smtp_configured(self) -> bool:
        has_https_email = bool((self.resend_api_key or self.brevo_api_key) and self.admin_notify_email.strip())
        has_smtp = bool(
            self.smtp_host.strip()
            and self.smtp_username.strip()
            and self.smtp_password.strip()
            and self.admin_notify_email.strip()
        )
        return has_https_email or has_smtp


def load_settings() -> Settings:
    default_sqlite = BASE_DIR / "data" / "codenixia.db"
    sqlite_path_str = os.getenv("SQLITE_DB_PATH", str(default_sqlite))
    sqlite_path = Path(sqlite_path_str)
    if not sqlite_path.is_absolute():
        sqlite_path = BASE_DIR / sqlite_path

    session_secret = os.getenv("SESSION_SECRET", "").strip() or secrets.token_hex(32)

    raw_groq = os.getenv("GROQ_API_KEY", "").strip()
    raw_gemini = os.getenv("GEMINI_API_KEY", "").strip()
    if not raw_groq and raw_gemini.startswith("gsk_"):
        raw_groq = raw_gemini
        raw_gemini = ""

    return Settings(
        app_name=os.getenv("APP_NAME", "Codenixia AI Business Assistant"),
        app_env=os.getenv("APP_ENV", "development"),
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        groq_api_key=raw_groq,
        groq_model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip(),
        gemini_api_key=raw_gemini,
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
        allow_demo_fallback=_as_bool(os.getenv("ALLOW_DEMO_FALLBACK", "true"), True),
        database_url=os.getenv("DATABASE_URL", "").strip(),
        sqlite_path=sqlite_path,
        admin_password=os.getenv("ADMIN_PASSWORD", "codenixia-demo-admin").strip(),
        session_secret=session_secret,
        resend_api_key=os.getenv("RESEND_API_KEY", "").strip(),
        brevo_api_key=os.getenv("BREVO_API_KEY", "").strip(),
        smtp_host=os.getenv("SMTP_HOST", "").strip(),
        smtp_port=int(os.getenv("SMTP_PORT", "587")),
        smtp_username=os.getenv("SMTP_USERNAME", "").strip(),
        smtp_password=os.getenv("SMTP_PASSWORD", "").strip(),
        smtp_from_email=os.getenv("SMTP_FROM_EMAIL", "").strip(),
        admin_notify_email=os.getenv("ADMIN_NOTIFY_EMAIL", "").strip(),
        smtp_use_tls=_as_bool(os.getenv("SMTP_USE_TLS", "true"), True),
        automation_webhook_url=os.getenv("AUTOMATION_WEBHOOK_URL", "").strip(),
    )


settings = load_settings()