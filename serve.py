"""Production-style local runner using Waitress (use behind HTTPS in production)."""
import os
from waitress import serve
from app import app

host = os.getenv("HOST", "127.0.0.1")
port = int(os.getenv("PORT", "5000"))
threads = int(os.getenv("WAITRESS_THREADS", "8"))
print(f"[ExamLock] Waitress listening on http://{host}:{port}")
print("[ExamLock] For public use, put this behind an HTTPS reverse proxy.")
serve(app, host=host, port=port, threads=threads)
