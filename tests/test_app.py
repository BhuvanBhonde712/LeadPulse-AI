"""End-to-end verification tests for Codenixia AI Business Automation Assistant."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

# Point SQLite to an isolated temporary database before importing the app
_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["SQLITE_DB_PATH"] = str(Path(_TMP_DIR.name) / "test_codenixia.db")
os.environ["DATABASE_URL"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["ALLOW_DEMO_FALLBACK"] = "true"
os.environ["ADMIN_PASSWORD"] = "test-admin-pass-123"
os.environ["SESSION_SECRET"] = "test-session-secret-xyz"

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402


class TestCodenixiaApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def test_01_health_and_public_home(self) -> None:
        res_health = self.client.get("/health")
        self.assertEqual(res_health.status_code, 200)
        body = res_health.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["storage_engine"], "SQLite")

        res_home = self.client.get("/")
        self.assertEqual(res_home.status_code, 200)
        self.assertIn("Codenixia AI Business Assistant", res_home.text)

    def test_02_ai_chat_endpoint_fallback_labeling(self) -> None:
        res = self.client.post(
            "/api/chat",
            json={
                "message": "What is the starting pricing for your AI assistant?",
                "session_id": "test-session-1",
                "history": [],
            },
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["provider_mode"], "demo_fallback")
        self.assertIn("Not an LLM Response", data["reply"])
        self.assertIn("₹95,000", data["reply"])

    def test_03_lead_validation_and_submission_triggers_automation(self) -> None:
        # Invalid email should return 422
        bad = self.client.post(
            "/api/leads",
            json={
                "full_name": "Aarav Test",
                "email": "not-an-email",
                "service_interest": "Business Workflow Automation",
                "message": "Need help automating our lead pipeline ASAP.",
            },
        )
        self.assertEqual(bad.status_code, 422)

        # Valid submission should persist lead and run automation workflow
        good = self.client.post(
            "/api/leads",
            json={
                "full_name": "Aarav Test",
                "email": "aarav.test@example.com",
                "phone": "+91 9876543210",
                "company": "Horizon Labs",
                "service_interest": "AI Customer & Lead Assistant",
                "budget_range": "₹1,00,000+ ($1,200+ / Enterprise)",
                "message": "We want to deploy an urgent AI assistant for our sales team this month.",
            },
        )
        self.assertEqual(good.status_code, 201)
        payload = good.json()
        self.assertEqual(payload["lead"]["priority"], "High")
        self.assertGreaterEqual(payload["lead"]["lead_score"], 75)
        self.assertGreaterEqual(len(payload["automation"]["steps_executed"]), 3)
        self.assertIn("Aarav Test", payload["automation"]["welcome_message"])

        # Duplicate email should return 409 Conflict
        dup = self.client.post(
            "/api/leads",
            json={
                "full_name": "Aarav Test",
                "email": "aarav.test@example.com",
                "service_interest": "AI Customer & Lead Assistant",
                "message": "Duplicate submission test message.",
            },
        )
        self.assertEqual(dup.status_code, 409)

    def test_04_admin_protection_login_and_dashboard_actions(self) -> None:
        # Unauthenticated API request must fail with 401
        unauth = self.client.get("/api/admin/overview")
        self.assertEqual(unauth.status_code, 401)

        # Wrong password must fail with 401
        bad_login = self.client.post("/api/admin/login", json={"password": "wrong-password"})
        self.assertEqual(bad_login.status_code, 401)

        # Correct password sets signed cookie
        ok_login = self.client.post("/api/admin/login", json={"password": "test-admin-pass-123"})
        self.assertEqual(ok_login.status_code, 200)

        # Overview now succeeds and returns persisted lead, automation logs, and chat logs
        overview = self.client.get("/api/admin/overview")
        self.assertEqual(overview.status_code, 200)
        data = overview.json()
        self.assertEqual(data["metrics"]["total_leads"], 1)
        self.assertGreaterEqual(data["metrics"]["total_automations"], 3)
        self.assertGreaterEqual(data["metrics"]["total_chats"], 1)

        lead_id = data["leads"][0]["id"]

        # Update lead status
        patch_res = self.client.patch(
            f"/api/admin/leads/{lead_id}/status",
            json={"status": "qualified"},
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.json()["lead"]["status"], "qualified")

        # Manually re-trigger follow-up automation
        trig_res = self.client.post(f"/api/admin/leads/{lead_id}/trigger-automation")
        self.assertEqual(trig_res.status_code, 200)
        self.assertGreaterEqual(trig_res.json()["steps_count"], 3)

        # Export CSV
        csv_res = self.client.get("/api/admin/leads/export.csv")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("aarav.test@example.com", csv_res.text)

        # Logout clears cookie
        logout_res = self.client.post("/api/admin/logout")
        self.assertEqual(logout_res.status_code, 200)
        after_logout = self.client.get("/api/admin/overview")
        self.assertEqual(after_logout.status_code, 401)


if __name__ == "__main__":
    unittest.main()
