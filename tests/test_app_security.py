import csv
import io
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as app_module
from werkzeug.security import generate_password_hash


class AppSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = app_module.DB_PATH
        app_module.DB_PATH = Path(self.temp_dir.name) / "test.db"
        app_module.init_db()
        self.client = app_module.app.test_client()
        with app_module.get_db() as db:
            db.execute(
                "INSERT INTO admins(username, password_hash, created_at) VALUES (?, ?, ?)",
                ("admin", generate_password_hash("correct-password"), app_module.iso_now()),
            )
        with self.client.session_transaction() as session:
            session["csrf_token"] = "test-csrf-token"

    def tearDown(self):
        app_module.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def create_exam_session(self, *, active=True, deadline=None):
        token = "test-exam-token"
        deadline = deadline or (app_module.now_utc() + timedelta(minutes=5))
        raw_key = "s" * 40
        with app_module.get_db() as db:
            cursor = db.execute(
                "INSERT INTO exams(title, form_url, public_token, duration_minutes, created_at, is_active) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                ("Test exam", "https://docs.google.com/forms/d/e/test/viewform",
                 token, 5, app_module.iso_now(), int(active)),
            )
            exam_id = cursor.lastrowid
            cursor = db.execute(
                "INSERT INTO exam_sessions(exam_id, candidate_name, session_key_hash, started_at, "
                "deadline_at, status) VALUES (?, ?, ?, ?, ?, 'in_progress')",
                (exam_id, "Candidate", app_module.sha256_text(raw_key),
                 app_module.iso_now(), deadline.isoformat(timespec="seconds")),
            )
            session_id = cursor.lastrowid
        with self.client.session_transaction() as session:
            session["active_exam"] = {
                "session_id": session_id,
                "exam_id": exam_id,
                "token": token,
            }
        return exam_id, session_id, token, raw_key

    def post_exam_event(self, token, raw_key, event_type):
        return self.client.post(
            f"/api/exam/{token}/event",
            json={"event_type": event_type, "details": "test"},
            headers={"X-CSRF-Token": "test-csrf-token", "X-Exam-Key": raw_key},
        )

    def test_about_page_shows_project_scope_and_author_contact(self):
        response = self.client.get("/about")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Google Forms", response.data)
        self.assertIn(b"Shivam Patel", response.data)
        self.assertIn(b"shivamsinghpatel5297@gmail.com", response.data)
        self.assertIn(b"cannot lock a device", response.data)

    def test_start_requires_active_exam_and_remains_available_for_active_exam(self):
        with app_module.get_db() as db:
            db.executemany(
                "INSERT INTO exams(title, form_url, public_token, duration_minutes, created_at, is_active) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [
                    ("Active exam", "https://docs.google.com/forms/d/e/test/viewform",
                     "active-token", 5, app_module.iso_now(), 1),
                    ("Paused exam", "https://docs.google.com/forms/d/e/test/viewform",
                     "paused-token", 5, app_module.iso_now(), 0),
                ],
            )
        headers = {"X-CSRF-Token": "test-csrf-token"}
        active_response = self.client.post(
            "/api/exam/active-token/start",
            json={"candidate_name": "Candidate"},
            headers=headers,
        )
        paused_response = self.client.post(
            "/api/exam/paused-token/start",
            json={"candidate_name": "Candidate"},
            headers=headers,
        )
        self.assertEqual(active_response.status_code, 200)
        self.assertTrue(active_response.json["ok"])
        self.assertEqual(paused_response.status_code, 404)
        with app_module.get_db() as db:
            count = db.execute("SELECT COUNT(*) FROM exam_sessions").fetchone()[0]
        self.assertEqual(count, 1)

    def test_login_is_throttled_after_five_failed_attempts(self):
        for _ in range(app_module.LOGIN_FAILURE_LIMIT):
            self.client.post(
                "/admin/login",
                data={"username": "admin", "password": "wrong", "csrf_token": "test-csrf-token"},
            )

        response = self.client.post(
            "/admin/login",
            data={
                "username": "admin",
                "password": "correct-password",
                "csrf_token": "test-csrf-token",
            },
        )
        self.assertEqual(response.status_code, 200)
        with self.client.session_transaction() as session:
            self.assertNotIn("admin_id", session)
        with app_module.get_db() as db:
            attempts = db.execute(
                "SELECT COUNT(*) FROM login_attempts WHERE locked_until IS NOT NULL"
            ).fetchone()[0]
        self.assertEqual(attempts, 2)

    def test_expired_session_is_completed_by_server_not_client_event_type(self):
        exam_id, session_id, token, raw_key = self.create_exam_session(
            deadline=app_module.now_utc() - timedelta(seconds=1)
        )
        response = self.post_exam_event(token, raw_key, "page_exit")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["completed"])
        with app_module.get_db() as db:
            state = db.execute(
                "SELECT status, violation_count FROM exam_sessions WHERE id = ?", (session_id,)
            ).fetchone()
            events = db.execute(
                "SELECT event_type FROM violations WHERE session_id = ?", (session_id,)
            ).fetchall()
        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["violation_count"], 1)
        self.assertEqual([event["event_type"] for event in events], ["time_expired"])

    def test_early_client_timer_event_does_not_complete_session(self):
        _, session_id, token, raw_key = self.create_exam_session(
            deadline=app_module.now_utc() + timedelta(minutes=5)
        )
        response = self.post_exam_event(token, raw_key, "time_expired")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json["completed"])
        self.assertIn("deadline", response.json)
        with app_module.get_db() as db:
            status = db.execute(
                "SELECT status FROM exam_sessions WHERE id = ?", (session_id,)
            ).fetchone()["status"]
        self.assertEqual(status, "in_progress")

    def test_paused_exam_terminates_existing_session(self):
        _, session_id, token, raw_key = self.create_exam_session(active=False)
        response = self.post_exam_event(token, raw_key, "visibility_hidden")
        self.assertTrue(response.json["terminated"])
        with app_module.get_db() as db:
            status = db.execute(
                "SELECT status FROM exam_sessions WHERE id = ?", (session_id,)
            ).fetchone()["status"]
            event_count = db.execute(
                "SELECT COUNT(*) FROM violations WHERE session_id = ?", (session_id,)
            ).fetchone()[0]
        self.assertEqual(status, "terminated")
        self.assertEqual(event_count, 0)

    def test_finish_after_deadline_is_server_completed(self):
        _, session_id, token, raw_key = self.create_exam_session(
            deadline=app_module.now_utc() - timedelta(seconds=1)
        )
        response = self.client.post(
            f"/api/exam/{token}/finish",
            json={},
            headers={"X-CSRF-Token": "test-csrf-token", "X-Exam-Key": raw_key},
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["completed"])
        with app_module.get_db() as db:
            status = db.execute(
                "SELECT status FROM exam_sessions WHERE id = ?", (session_id,)
            ).fetchone()["status"]
        self.assertEqual(status, "completed")

    def test_csv_export_escapes_formula_like_candidate_and_event_fields(self):
        exam_id, _, _, _ = self.create_exam_session()
        with app_module.get_db() as db:
            db.execute(
                "UPDATE exam_sessions SET candidate_name = ?, candidate_roll = ? WHERE exam_id = ?",
                (" =1+1", "\t@SUM(1,1)", exam_id),
            )
            session_id = db.execute(
                "SELECT id FROM exam_sessions WHERE exam_id = ?", (exam_id,)
            ).fetchone()["id"]
            db.execute(
                "INSERT INTO violations(exam_id, session_id, event_type, details, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (exam_id, session_id, "page_exit", "=2+2", app_module.iso_now()),
            )
        with self.client.session_transaction() as session:
            session["admin_id"] = 1
            session["admin_username"] = "admin"

        response = self.client.get(f"/admin/exams/{exam_id}/export.csv")
        self.assertEqual(response.status_code, 200)
        rows = list(csv.reader(io.StringIO(response.get_data(as_text=True))))
        self.assertEqual(rows[1][0], "' =1+1")
        self.assertEqual(rows[1][1], "'\t@SUM(1,1)")
        self.assertEqual(rows[1][7], "'=2+2")


if __name__ == "__main__":
    unittest.main(verbosity=2)
