"""Database layer supporting local SQLite and cloud PostgreSQL (DATABASE_URL)."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from app.config import settings

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # Optional unless DATABASE_URL points to PostgreSQL
    psycopg = None
    dict_row = None


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _convert_placeholders(sql: str) -> str:
    """Convert SQLite '?' placeholders to PostgreSQL '%s' when using Postgres."""
    return sql.replace("?", "%s") if settings.is_postgres else sql


@contextmanager
def get_connection() -> Iterator[Any]:
    if settings.is_postgres:
        if psycopg is None:
            raise RuntimeError(
                "DATABASE_URL is set to PostgreSQL, but 'psycopg' is not installed. "
                "Install it with: pip install 'psycopg[binary]'"
            )
        conn = psycopg.connect(settings.database_url, row_factory=dict_row)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    else:
        settings.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(settings.sqlite_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def init_db() -> None:
    """Create tables if they do not exist (idempotent)."""
    id_col = "SERIAL PRIMARY KEY" if settings.is_postgres else "INTEGER PRIMARY KEY AUTOINCREMENT"
    statements = [
        f"""
        CREATE TABLE IF NOT EXISTS leads (
            id {id_col},
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            phone TEXT DEFAULT '',
            company TEXT DEFAULT '',
            service_interest TEXT NOT NULL,
            budget_range TEXT DEFAULT 'Not specified',
            message TEXT NOT NULL,
            source TEXT DEFAULT 'web_form',
            status TEXT DEFAULT 'new',
            priority TEXT DEFAULT 'Standard',
            lead_score INTEGER DEFAULT 50,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """,
        f"""
        CREATE TABLE IF NOT EXISTS automation_logs (
            id {id_col},
            lead_id INTEGER REFERENCES leads(id) ON DELETE CASCADE,
            trigger_event TEXT NOT NULL,
            workflow_name TEXT NOT NULL,
            channel TEXT NOT NULL,
            status TEXT NOT NULL,
            summary TEXT NOT NULL,
            payload_json TEXT DEFAULT '{{}}',
            created_at TEXT NOT NULL
        );
        """,
        f"""
        CREATE TABLE IF NOT EXISTS chat_logs (
            id {id_col},
            session_id TEXT NOT NULL,
            user_message TEXT NOT NULL,
            assistant_reply TEXT NOT NULL,
            provider_mode TEXT NOT NULL,
            model_name TEXT NOT NULL,
            latency_ms INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        );
        """,
    ]
    with get_connection() as conn:
        cur = conn.cursor()
        for stmt in statements:
            cur.execute(stmt)


def _row_to_dict(row: Any) -> dict[str, Any]:
    return dict(row) if row is not None else {}


def find_lead_by_email(email: str) -> dict[str, Any] | None:
    sql = _convert_placeholders("SELECT * FROM leads WHERE LOWER(email) = LOWER(?) LIMIT 1")
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, (email.strip(),))
        row = cur.fetchone()
        return _row_to_dict(row) if row else None


def create_lead(data: dict[str, Any]) -> dict[str, Any]:
    now = utc_now_iso()
    columns = (
        "full_name",
        "email",
        "phone",
        "company",
        "service_interest",
        "budget_range",
        "message",
        "source",
        "status",
        "priority",
        "lead_score",
        "created_at",
        "updated_at",
    )
    values = (
        data["full_name"],
        data["email"].lower(),
        data.get("phone", ""),
        data.get("company", ""),
        data["service_interest"],
        data.get("budget_range", "Not specified"),
        data["message"],
        data.get("source", "web_form"),
        data.get("status", "new"),
        data.get("priority", "Standard"),
        int(data.get("lead_score", 50)),
        now,
        now,
    )
    with get_connection() as conn:
        cur = conn.cursor()
        if settings.is_postgres:
            sql = (
                f"INSERT INTO leads ({', '.join(columns)}) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING *"
            )
            cur.execute(sql, values)
            return _row_to_dict(cur.fetchone())
        else:
            sql = (
                f"INSERT INTO leads ({', '.join(columns)}) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            )
            cur.execute(sql, values)
            lead_id = cur.lastrowid
            cur.execute("SELECT * FROM leads WHERE id = ?", (lead_id,))
            return _row_to_dict(cur.fetchone())


def list_leads(status: str | None = None, search: str | None = None) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if status and status != "all":
        clauses.append("status = ?")
        params.append(status)
    if search:
        term = f"%{search.strip().lower()}%"
        clauses.append(
            "(LOWER(full_name) LIKE ? OR LOWER(email) LIKE ? OR LOWER(company) LIKE ? OR LOWER(service_interest) LIKE ?)"
        )
        params.extend([term, term, term, term])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = _convert_placeholders(f"SELECT * FROM leads {where_sql} ORDER BY id DESC")
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, tuple(params))
        return [_row_to_dict(r) for r in cur.fetchall()]


def get_lead_by_id(lead_id: int) -> dict[str, Any] | None:
    sql = _convert_placeholders("SELECT * FROM leads WHERE id = ? LIMIT 1")
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, (lead_id,))
        row = cur.fetchone()
        return _row_to_dict(row) if row else None


def update_lead_status(lead_id: int, status: str) -> dict[str, Any] | None:
    now = utc_now_iso()
    sql = _convert_placeholders("UPDATE leads SET status = ?, updated_at = ? WHERE id = ?")
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, (status, now, lead_id))
        if cur.rowcount == 0:
            return None
    return get_lead_by_id(lead_id)


def create_automation_log(
    lead_id: int | None,
    trigger_event: str,
    workflow_name: str,
    channel: str,
    status: str,
    summary: str,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    now = utc_now_iso()
    payload_str = json.dumps(payload or {}, ensure_ascii=False)
    values = (lead_id, trigger_event, workflow_name, channel, status, summary, payload_str, now)
    with get_connection() as conn:
        cur = conn.cursor()
        if settings.is_postgres:
            cur.execute(
                """
                INSERT INTO automation_logs
                    (lead_id, trigger_event, workflow_name, channel, status, summary, payload_json, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING *
                """,
                values,
            )
            return _row_to_dict(cur.fetchone())
        else:
            cur.execute(
                """
                INSERT INTO automation_logs
                    (lead_id, trigger_event, workflow_name, channel, status, summary, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                values,
            )
            log_id = cur.lastrowid
            cur.execute("SELECT * FROM automation_logs WHERE id = ?", (log_id,))
            return _row_to_dict(cur.fetchone())


def list_automation_logs(limit: int = 50) -> list[dict[str, Any]]:
    sql = _convert_placeholders(
        """
        SELECT a.*, l.full_name AS lead_name, l.email AS lead_email
        FROM automation_logs a
        LEFT JOIN leads l ON a.lead_id = l.id
        ORDER BY a.id DESC
        LIMIT ?
        """
    )
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, (limit,))
        rows = []
        for r in cur.fetchall():
            item = _row_to_dict(r)
            try:
                item["payload"] = json.loads(item.get("payload_json") or "{}")
            except json.JSONDecodeError:
                item["payload"] = {}
            rows.append(item)
        return rows


def create_chat_log(
    session_id: str,
    user_message: str,
    assistant_reply: str,
    provider_mode: str,
    model_name: str,
    latency_ms: int,
) -> dict[str, Any]:
    now = utc_now_iso()
    values = (session_id, user_message, assistant_reply, provider_mode, model_name, latency_ms, now)
    with get_connection() as conn:
        cur = conn.cursor()
        if settings.is_postgres:
            cur.execute(
                """
                INSERT INTO chat_logs
                    (session_id, user_message, assistant_reply, provider_mode, model_name, latency_ms, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING *
                """,
                values,
            )
            return _row_to_dict(cur.fetchone())
        else:
            cur.execute(
                """
                INSERT INTO chat_logs
                    (session_id, user_message, assistant_reply, provider_mode, model_name, latency_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                values,
            )
            log_id = cur.lastrowid
            cur.execute("SELECT * FROM chat_logs WHERE id = ?", (log_id,))
            return _row_to_dict(cur.fetchone())


def list_chat_logs(limit: int = 40) -> list[dict[str, Any]]:
    sql = _convert_placeholders("SELECT * FROM chat_logs ORDER BY id DESC LIMIT ?")
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, (limit,))
        return [_row_to_dict(r) for r in cur.fetchall()]


def get_dashboard_metrics() -> dict[str, Any]:
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) AS c FROM leads")
        total_leads = cur.fetchone()["c"]

        cur.execute("SELECT COUNT(*) AS c FROM leads WHERE priority = 'High'")
        high_priority = cur.fetchone()["c"]

        cur.execute("SELECT COUNT(*) AS c FROM leads WHERE status = 'qualified'")
        qualified_leads = cur.fetchone()["c"]

        cur.execute("SELECT COUNT(*) AS c FROM automation_logs")
        total_automations = cur.fetchone()["c"]

        cur.execute("SELECT COUNT(*) AS c FROM automation_logs WHERE status IN ('success', 'simulated')")
        completed_automations = cur.fetchone()["c"]

        cur.execute("SELECT COUNT(*) AS c FROM chat_logs")
        total_chats = cur.fetchone()["c"]

    success_rate = round((completed_automations / total_automations) * 100, 1) if total_automations else 100.0
    return {
        "total_leads": total_leads,
        "high_priority_leads": high_priority,
        "qualified_leads": qualified_leads,
        "total_automations": total_automations,
        "automation_success_rate": success_rate,
        "total_chats": total_chats,
        "storage_engine": "PostgreSQL" if settings.is_postgres else "SQLite",
    }
