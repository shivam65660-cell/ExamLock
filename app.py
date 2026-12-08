"""ExamLock Lite - Flask based Google Forms exam wrapper.

This application provides lightweight browser-side monitoring. It is NOT a
replacement for Windows Assigned Access / Android Lock Task Mode and cannot
lock the student's operating system or control a cross-origin Google Forms
iframe.
"""
from __future__ import annotations

import csv
import hashlib
import io
import logging
import os
import re
import secrets
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from dotenv import load_dotenv
from flask import (
    Flask, Response, abort, flash, jsonify, redirect, render_template,
    request, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from tools.event_policy import evaluate_event

# PyInstaller one-file builds unpack read-only application assets into _MEIPASS.
# Keep mutable database/secret files in the user's persistent Windows profile instead.
BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
if getattr(sys, "frozen", False):
    LOCAL_APPDATA = Path(os.getenv("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    INSTANCE_DIR = LOCAL_APPDATA / "ExamLock"
    ENV_FILE = INSTANCE_DIR / ".env"
else:
    INSTANCE_DIR = BASE_DIR / "instance"
    ENV_FILE = BASE_DIR / ".env"
INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
load_dotenv(ENV_FILE)


def load_or_create_secret() -> str:
    env_secret = os.getenv("SECRET_KEY")
    if env_secret:
        return env_secret
    key_file = INSTANCE_DIR / "secret_key"
    if key_file.exists():
        return key_file.read_text(encoding="utf-8").strip()
    value = secrets.token_urlsafe(48)
    key_file.write_text(value, encoding="utf-8")
    try:
        key_file.chmod(0o600)
    except OSError:
        pass
    return value


app = Flask(
    __name__,
    template_folder=str(BASE_DIR / "templates"),
    static_folder=str(BASE_DIR / "static"),
)
app.config.update(
    SECRET_KEY=load_or_create_secret(),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "1") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=1 * 1024 * 1024,
)
DB_PATH = Path(os.getenv("DATABASE_PATH", str(INSTANCE_DIR / "examlock.db")))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("examlock")

EVENT_LABELS = {
    "visibility_hidden": "Tab / page became hidden",
    "mobile_background": "Mobile browser moved to background or screen was locked",
    "mobile_resume": "Mobile browser returned to foreground (informational)",
    "window_blur": "Browser focus changed (informational; may be Google Forms iframe focus)",
    "fullscreen_exit": "Fullscreen mode exited",
    "copy_attempt": "Copy shortcut / action attempted (outside Google Form)",
    "paste_attempt": "Paste shortcut / action attempted (outside Google Form)",
    "cut_attempt": "Cut shortcut / action attempted (outside Google Form)",
    "context_menu": "Right-click attempted (outside Google Form)",
    "restricted_shortcut": "Restricted keyboard shortcut attempted (outside Google Form)",
    "page_exit": "Exam page is being closed or navigated away",
    "time_expired": "Exam timer expired",
}
LOGIN_FAILURE_LIMIT = 5
LOGIN_WINDOW = timedelta(minutes=15)
LOGIN_LOCKOUT = timedelta(minutes=15)


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS exams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            form_url TEXT NOT NULL,
            public_token TEXT NOT NULL UNIQUE,
            duration_minutes INTEGER NOT NULL DEFAULT 60,
            max_violations INTEGER NOT NULL DEFAULT 3,
            policy TEXT NOT NULL DEFAULT 'threshold',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS exam_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
            candidate_name TEXT NOT NULL,
            candidate_roll TEXT DEFAULT '',
            session_key_hash TEXT NOT NULL,
            started_at TEXT NOT NULL,
            deadline_at TEXT NOT NULL,
            ended_at TEXT,
            status TEXT NOT NULL DEFAULT 'in_progress',
            violation_count INTEGER NOT NULL DEFAULT 0,
            last_event_at TEXT
        );
        CREATE TABLE IF NOT EXISTS violations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
            session_id INTEGER NOT NULL REFERENCES exam_sessions(id) ON DELETE CASCADE,
            event_type TEXT NOT NULL,
            details TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS login_attempts (
            scope TEXT NOT NULL,
            identifier TEXT NOT NULL,
            failed_attempts INTEGER NOT NULL,
            window_started_at TEXT NOT NULL,
            locked_until TEXT,
            PRIMARY KEY (scope, identifier)
        );
        CREATE INDEX IF NOT EXISTS idx_exams_token ON exams(public_token);
        CREATE INDEX IF NOT EXISTS idx_sessions_exam ON exam_sessions(exam_id);
        CREATE INDEX IF NOT EXISTS idx_violations_exam ON violations(exam_id);
        """)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso_now() -> str:
    return now_utc().isoformat(timespec="seconds")


def parse_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def login_throttle_keys(username: str, remote_addr: str) -> tuple[tuple[str, str], ...]:
    ip_address = remote_addr or "unknown"
    account_key = f"{username.casefold()[:32]}@{ip_address}"
    return (("ip", ip_address), ("account_ip", account_key))


def is_login_throttled(db, keys: tuple[tuple[str, str], ...], now: datetime) -> bool:
    for scope, identifier in keys:
        attempt = db.execute(
            "SELECT locked_until FROM login_attempts WHERE scope = ? AND identifier = ?",
            (scope, identifier),
        ).fetchone()
        if attempt and attempt["locked_until"] and parse_utc(attempt["locked_until"]) > now:
            return True
    return False


def record_login_failure(db, keys: tuple[tuple[str, str], ...], now: datetime) -> None:
    window_start = now - LOGIN_WINDOW
    for scope, identifier in keys:
        attempt = db.execute(
            "SELECT failed_attempts, window_started_at FROM login_attempts "
            "WHERE scope = ? AND identifier = ?",
            (scope, identifier),
        ).fetchone()
        if not attempt or parse_utc(attempt["window_started_at"]) < window_start:
            failed_attempts = 1
            window_started_at = now
        else:
            failed_attempts = attempt["failed_attempts"] + 1
            window_started_at = parse_utc(attempt["window_started_at"])
        locked_until = (
            (now + LOGIN_LOCKOUT).isoformat(timespec="seconds")
            if failed_attempts >= LOGIN_FAILURE_LIMIT
            else None
        )
        db.execute(
            "INSERT OR REPLACE INTO login_attempts "
            "(scope, identifier, failed_attempts, window_started_at, locked_until) "
            "VALUES (?, ?, ?, ?, ?)",
            (scope, identifier, failed_attempts,
             window_started_at.isoformat(timespec="seconds"), locked_until),
        )


def admin_exists() -> bool:
    with get_db() as db:
        return db.execute("SELECT 1 FROM admins LIMIT 1").fetchone() is not None


def validate_google_form_url(raw_url: str) -> tuple[bool, str, str]:
    """Allow only a Google Forms responder URL; return (ok, canonical, reason)."""
    raw_url = (raw_url or "").strip()
    if not raw_url:
        return False, "", "Google Forms responder URL is required."
    try:
        parts = urlsplit(raw_url)
    except ValueError:
        return False, "", "URL format is invalid."
    if parts.scheme != "https" or parts.hostname != "docs.google.com":
        return False, "", "Use the full HTTPS Google Forms responder URL from Publish / Send."
    try:
        port = parts.port
    except ValueError:
        return False, "", "URL contains an invalid port."
    if parts.username or parts.password or port not in (None, 443):
        return False, "", "URL contains an unsupported authority or port."
    path = parts.path.rstrip("/")
    # Accept responder links only. /edit is intentionally rejected.
    if not re.fullmatch(r"/forms/(?:u/\d+/)?d/(?:e/)?[A-Za-z0-9_-]+/viewform", path):
        return False, "", "This does not look like a responder link. Use a URL ending in /viewform, not /edit."
    # Drop fragments; preserve Google-generated query parameters.
    clean = urlunsplit(("https", "docs.google.com", path, parts.query, ""))
    return True, clean, ""


def make_embed_url(form_url: str) -> str:
    parts = urlsplit(form_url)
    params = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != "embedded"]
    params.append(("embedded", "true"))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(params), ""))


def csrf_token() -> str:
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


@app.context_processor
def inject_globals():
    return {"csrf_token": csrf_token, "current_year": now_utc().year}


@app.before_request
def protect_post_requests():
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        expected = session.get("csrf_token", "")
        supplied = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
        if not expected or not secrets.compare_digest(expected, supplied):
            if request.path.startswith("/api/"):
                return jsonify({"ok": False, "error": "Security token expired. Refresh the page and try again."}), 400
            abort(400, description="CSRF validation failed. Refresh the page and try again.")


@app.after_request
def security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self' data:; connect-src 'self'; "
        "frame-src https://docs.google.com; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    )
    if request.path.startswith("/exam/"):
        response.headers.setdefault("Cache-Control", "no-store, max-age=0")
    return response


def require_admin():
    if not session.get("admin_id"):
        return redirect(url_for("admin_login"))
    return None


def get_exam_by_token(token: str):
    with get_db() as db:
        return db.execute("SELECT * FROM exams WHERE public_token = ?", (token,)).fetchone()


@app.route("/")
def home():
    if not admin_exists():
        return redirect(url_for("admin_setup"))
    if session.get("admin_id"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("admin_login"))


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/admin/setup", methods=["GET", "POST"])
def admin_setup():
    if admin_exists():
        return redirect(url_for("admin_login"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}", username):
            flash("Username must be 3–32 characters: letters, numbers, dot, underscore or hyphen.", "error")
        elif len(password) < 12:
            flash("Use an admin password with at least 12 characters.", "error")
        elif password != confirm:
            flash("Passwords do not match.", "error")
        else:
            try:
                with get_db() as db:
                    db.execute(
                        "INSERT INTO admins(username, password_hash, created_at) VALUES (?, ?, ?)",
                        (username, generate_password_hash(password), iso_now()),
                    )
                logger.info("First administrator account created")
                flash("Admin account created. Please sign in.", "success")
                return redirect(url_for("admin_login"))
            except sqlite3.IntegrityError:
                flash("That username is already in use.", "error")
    return render_template("setup.html")


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if not admin_exists():
        return redirect(url_for("admin_setup"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()[:32]
        password = request.form.get("password", "")
        keys = login_throttle_keys(username, request.remote_addr or "")
        current_time = now_utc()
        with get_db() as db:
            db.execute(
                "DELETE FROM login_attempts WHERE window_started_at < ?",
                ((current_time - timedelta(days=1)).isoformat(timespec="seconds"),),
            )
            throttled = is_login_throttled(db, keys, current_time)
            admin = None if throttled else db.execute(
                "SELECT * FROM admins WHERE username = ?", (username,)
            ).fetchone()
            authenticated = bool(
                admin and check_password_hash(admin["password_hash"], password)
            )
            if authenticated:
                for scope, identifier in keys:
                    db.execute(
                        "DELETE FROM login_attempts WHERE scope = ? AND identifier = ?",
                        (scope, identifier),
                    )
            elif not throttled:
                record_login_failure(db, keys, current_time)
        if authenticated:
            session.clear()
            session["admin_id"] = admin["id"]
            session["admin_username"] = admin["username"]
            session["csrf_token"] = secrets.token_urlsafe(32)
            session.permanent = True
            return redirect(url_for("dashboard"))
        flash("Invalid username or password, or too many attempts. Try again later.", "error")
    return render_template("login.html")


@app.post("/admin/logout")
def admin_logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("admin_login"))


@app.route("/admin")
def dashboard():
    guard = require_admin()
    if guard:
        return guard
    with get_db() as db:
        exams = db.execute("""
            SELECT e.*, COUNT(DISTINCT s.id) AS candidate_count,
                   COALESCE(SUM(CASE WHEN s.status = 'terminated' THEN 1 ELSE 0 END), 0) AS terminated_count
            FROM exams e
            LEFT JOIN exam_sessions s ON s.exam_id = e.id
            GROUP BY e.id ORDER BY e.id DESC
        """).fetchall()
        stats = {
            "exams": db.execute("SELECT COUNT(*) FROM exams").fetchone()[0],
            "active": db.execute("SELECT COUNT(*) FROM exams WHERE is_active = 1").fetchone()[0],
            "sessions": db.execute("SELECT COUNT(*) FROM exam_sessions").fetchone()[0],
            "violations": db.execute("SELECT COUNT(*) FROM violations").fetchone()[0],
        }
    return render_template("dashboard.html", exams=exams, stats=stats)


@app.route("/admin/exams/new", methods=["GET", "POST"])
def create_exam():
    guard = require_admin()
    if guard:
        return guard
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        raw_url = request.form.get("form_url", "").strip()
        try:
            duration = int(request.form.get("duration_minutes", "60"))
            max_violations = int(request.form.get("max_violations", "3"))
        except ValueError:
            duration, max_violations = 0, 0
        policy = request.form.get("policy", "threshold")
        ok, clean_url, reason = validate_google_form_url(raw_url)
        if not title or len(title) > 100:
            flash("Enter an exam title (maximum 100 characters).", "error")
        elif not ok:
            flash(reason, "error")
        elif not 1 <= duration <= 360:
            flash("Duration must be between 1 and 360 minutes.", "error")
        elif not 1 <= max_violations <= 20:
            flash("Violation threshold must be between 1 and 20.", "error")
        elif policy not in {"threshold", "immediate"}:
            flash("Select a valid violation policy.", "error")
        else:
            token = secrets.token_urlsafe(9)
            with get_db() as db:
                cur = db.execute("""
                    INSERT INTO exams(title, description, form_url, public_token,
                                      duration_minutes, max_violations, policy, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (title, description, clean_url, token, duration, max_violations, policy, iso_now()))
                exam_id = cur.lastrowid
            logger.info("Exam created: id=%s", exam_id)
            flash("Exam link generated successfully.", "success")
            return redirect(url_for("exam_detail", exam_id=exam_id))
    return render_template("new_exam.html")


@app.route("/admin/exams/<int:exam_id>")
def exam_detail(exam_id: int):
    guard = require_admin()
    if guard:
        return guard
    with get_db() as db:
        exam = db.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
        if not exam:
            abort(404)
        candidates = db.execute("""
            SELECT s.*, (SELECT COUNT(*) FROM violations v WHERE v.session_id = s.id) AS event_count
            FROM exam_sessions s WHERE s.exam_id = ? ORDER BY s.id DESC LIMIT 100
        """, (exam_id,)).fetchall()
        violations = db.execute("""
            SELECT v.*, s.candidate_name, s.candidate_roll
            FROM violations v JOIN exam_sessions s ON s.id = v.session_id
            WHERE v.exam_id = ? ORDER BY v.id DESC LIMIT 100
        """, (exam_id,)).fetchall()
    return render_template("exam_detail.html", exam=exam, candidates=candidates,
                           violations=violations, event_labels=EVENT_LABELS)


@app.post("/admin/exams/<int:exam_id>/toggle")
def toggle_exam(exam_id: int):
    guard = require_admin()
    if guard:
        return guard
    with get_db() as db:
        exam = db.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
        if not exam:
            abort(404)
        new_state = 0 if exam["is_active"] else 1
        db.execute("UPDATE exams SET is_active = ? WHERE id = ?", (new_state, exam_id))
    flash("Exam availability updated.", "success")
    return redirect(url_for("exam_detail", exam_id=exam_id))


@app.route("/admin/exams/<int:exam_id>/export.csv")
def export_csv(exam_id: int):
    guard = require_admin()
    if guard:
        return guard
    with get_db() as db:
        exam = db.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
        if not exam:
            abort(404)
        rows = db.execute("""
            SELECT s.candidate_name, s.candidate_roll, s.started_at, s.ended_at,
                   s.status, s.violation_count, v.event_type, v.details, v.created_at AS event_time
            FROM exam_sessions s LEFT JOIN violations v ON v.session_id = s.id
            WHERE s.exam_id = ? ORDER BY s.id DESC, v.id ASC
        """, (exam_id,)).fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Candidate", "Roll number", "Started (UTC)", "Ended (UTC)",
                     "Session status", "Violation count", "Event type", "Details", "Event time (UTC)"])
    for row in rows:
        writer.writerow([safe_csv_cell(value) for value in row])
    filename = f"examlock_exam_{exam_id}_audit.csv"
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


def safe_csv_cell(value):
    if value is None:
        return ""
    text = str(value)
    if text.startswith(("\t", "\r", "\n")) or text.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


@app.route("/exam/<token>")
def student_exam(token: str):
    exam = get_exam_by_token(token)
    if not exam or not exam["is_active"]:
        return render_template("exam_unavailable.html"), 404
    # A new student page should not inherit a previous student's active exam context.
    session.pop("active_exam", None)
    return render_template("exam.html", exam=exam, embed_url=make_embed_url(exam["form_url"]))


@app.post("/api/exam/<token>/start")
def api_start_exam(token: str):
    payload = request.get_json(silent=True) or {}
    candidate_name = str(payload.get("candidate_name", "")).strip()[:80]
    candidate_roll = str(payload.get("candidate_roll", "")).strip()[:50]
    if len(candidate_name) < 2:
        return jsonify({"ok": False, "error": "Enter your name to start the exam."}), 400
    raw_key = secrets.token_urlsafe(32)
    with get_db() as db:
        db.execute("BEGIN IMMEDIATE")
        exam = db.execute(
            "SELECT * FROM exams WHERE public_token = ? AND is_active = 1", (token,)
        ).fetchone()
        if not exam:
            return jsonify({"ok": False, "error": "This exam is unavailable."}), 404
        started = now_utc()
        deadline = started + timedelta(minutes=exam["duration_minutes"])
        cur = db.execute("""
            INSERT INTO exam_sessions(exam_id, candidate_name, candidate_roll, session_key_hash,
                                      started_at, deadline_at, status)
            VALUES (?, ?, ?, ?, ?, ?, 'in_progress')
        """, (exam["id"], candidate_name, candidate_roll, sha256_text(raw_key),
              started.isoformat(timespec="seconds"), deadline.isoformat(timespec="seconds")))
        session_id = cur.lastrowid
    session["active_exam"] = {"session_id": session_id, "exam_id": exam["id"], "token": token}
    logger.info("Exam session started: exam_id=%s session_id=%s", exam["id"], session_id)
    return jsonify({"ok": True, "session_key": raw_key, "deadline": deadline.timestamp(),
                    "duration_minutes": exam["duration_minutes"]})


def find_active_exam_session(token: str):
    active = session.get("active_exam") or {}
    if active.get("token") != token:
        return None
    raw_key = request.headers.get("X-Exam-Key", "")
    if len(raw_key) < 30:
        return None
    with get_db() as db:
        row = db.execute("""
            SELECT s.*, e.policy, e.max_violations, e.is_active
            FROM exam_sessions s JOIN exams e ON e.id = s.exam_id
            WHERE s.id = ? AND s.exam_id = ?
        """, (active.get("session_id"), active.get("exam_id"))).fetchone()
    if not row or not secrets.compare_digest(row["session_key_hash"], sha256_text(raw_key)):
        return None
    return row


def enforce_exam_session_state(db, row):
    if row["status"] != "in_progress":
        return {
            "ok": True,
            "terminated": row["status"] == "terminated",
            "completed": row["status"] == "completed",
            "status": row["status"],
        }
    ended_at = now_utc()
    if not row["is_active"]:
        db.execute(
            "UPDATE exam_sessions SET status = 'terminated', ended_at = ? "
            "WHERE id = ? AND status = 'in_progress'",
            (ended_at.isoformat(timespec="seconds"), row["id"]),
        )
        return {
            "ok": True, "terminated": True, "completed": False,
            "status": "terminated", "message": "This exam has been paused.",
        }
    if parse_utc(row["deadline_at"]) <= ended_at:
        event_time = ended_at.isoformat(timespec="seconds")
        new_count, status = evaluate_event(
            row["policy"], row["max_violations"], row["violation_count"], "time_expired"
        )
        db.execute(
            "INSERT INTO violations(exam_id, session_id, event_type, details, created_at) "
            "VALUES (?, ?, 'time_expired', ?, ?)",
            (row["exam_id"], row["id"], "Server-enforced exam deadline reached", event_time),
        )
        db.execute(
            "UPDATE exam_sessions SET violation_count = ?, last_event_at = ?, status = ?, "
            "ended_at = ? WHERE id = ? AND status = 'in_progress'",
            (new_count, event_time, status, event_time, row["id"]),
        )
        return {
            "ok": True, "terminated": False, "completed": True,
            "status": "completed", "message": "The exam deadline has passed.",
        }
    return None


@app.post("/api/exam/<token>/event")
def api_exam_event(token: str):
    row = find_active_exam_session(token)
    if not row:
        return jsonify({"ok": False, "error": "Exam session is invalid or expired."}), 401
    payload = request.get_json(silent=True) or {}
    event_type = str(payload.get("event_type", ""))[:40]
    details = str(payload.get("details", ""))[:240]
    if event_type not in EVENT_LABELS:
        return jsonify({"ok": False, "error": "Unsupported event type."}), 400
    with get_db() as db:
        db.execute("BEGIN IMMEDIATE")
        current = db.execute("""
            SELECT s.*, e.policy, e.max_violations, e.is_active
            FROM exam_sessions s JOIN exams e ON e.id = s.exam_id
            WHERE s.id = ? AND s.exam_id = ?
        """, (row["id"], row["exam_id"])).fetchone()
        if not current or not secrets.compare_digest(
            current["session_key_hash"], sha256_text(request.headers.get("X-Exam-Key", ""))
        ):
            return jsonify({"ok": False, "error": "Exam session is invalid or expired."}), 401
        terminal = enforce_exam_session_state(db, current)
        if terminal:
            return jsonify(terminal)
        if event_type == "time_expired":
            return jsonify({
                "ok": True, "completed": False,
                "deadline": parse_utc(current["deadline_at"]).timestamp(),
            })
        created = iso_now()
        db.execute("INSERT INTO violations(exam_id, session_id, event_type, details, created_at) VALUES (?, ?, ?, ?, ?)",
                   (current["exam_id"], current["id"], event_type, details, created))
        new_count, status = evaluate_event(current["policy"], current["max_violations"], current["violation_count"], event_type)
        ended_at = created if status in {"terminated", "completed"} else None
        db.execute("UPDATE exam_sessions SET violation_count = ?, last_event_at = ?, status = ?, ended_at = COALESCE(?, ended_at) WHERE id = ?",
                   (new_count, created, status, ended_at, current["id"]))
    logger.info("Exam audit event: session_id=%s type=%s violation_count=%s status=%s", current["id"], event_type, new_count, status)
    return jsonify({"ok": True, "violation_count": new_count, "terminated": status == "terminated",
                    "completed": status == "completed", "status": status,
                    "message": "Exam session locked by policy." if status == "terminated" else "Event recorded."})


@app.post("/api/exam/<token>/finish")
def api_finish_exam(token: str):
    row = find_active_exam_session(token)
    if not row:
        return jsonify({"ok": False, "error": "Exam session is invalid or expired."}), 401
    with get_db() as db:
        db.execute("BEGIN IMMEDIATE")
        current = db.execute("""
            SELECT s.*, e.policy, e.max_violations, e.is_active
            FROM exam_sessions s JOIN exams e ON e.id = s.exam_id
            WHERE s.id = ? AND s.exam_id = ?
        """, (row["id"], row["exam_id"])).fetchone()
        if not current or not secrets.compare_digest(
            current["session_key_hash"], sha256_text(request.headers.get("X-Exam-Key", ""))
        ):
            return jsonify({"ok": False, "error": "Exam session is invalid or expired."}), 401
        terminal = enforce_exam_session_state(db, current)
        if terminal:
            return jsonify(terminal)
        db.execute(
            "UPDATE exam_sessions SET status = 'completed', ended_at = ? "
            "WHERE id = ? AND status = 'in_progress'",
            (iso_now(), current["id"]),
        )
    return jsonify({"ok": True, "completed": True, "status": "completed"})


@app.errorhandler(400)
def bad_request(error):
    return render_template("error.html", code=400, message=getattr(error, "description", "Bad request.")), 400


@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404, message="The page or exam link could not be found."), 404


@app.errorhandler(500)
def server_error(error):
    logger.exception("Unhandled server error")
    return render_template("error.html", code=500, message="An unexpected server error occurred."), 500


init_db()

if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    print("\n[ExamLock] Starting Flask application")
    print(f"[ExamLock] Local URL: http://127.0.0.1:{port}")
    print("[ExamLock] First run: open the URL and create your admin account.\n")
    app.run(host=host, port=port, debug=debug)
