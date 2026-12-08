"""One-file Windows launcher for ExamLock Lite.

Starts a local Waitress server, opens the default browser, and keeps a console
window available so the user can stop the server with Enter or Ctrl+C.
"""
from __future__ import annotations

import os
import threading
import time
import webbrowser


def main() -> int:
    host = "127.0.0.1"
    os.environ.setdefault("HOST", host)
    os.environ.setdefault("COOKIE_SECURE", "0")

    # Import after environment defaults are set. Importing app initializes its
    # persistent database under %LOCALAPPDATA% when running as a frozen EXE.
    from waitress import create_server
    from app import app

    requested_port = int(os.getenv("EXAMLOCK_PORT", "5000"))
    server = None
    port = None
    last_error = None

    for candidate in range(requested_port, requested_port + 25):
        try:
            server = create_server(app, host=host, port=candidate, threads=8)
            port = candidate
            break
        except OSError as exc:
            last_error = exc

    if server is None or port is None:
        print("[ExamLock] Could not find an available port between", requested_port, "and", requested_port + 24)
        if last_error:
            print("Reason:", last_error)
        input("Press Enter to close...")
        return 1

    url = f"http://{host}:{port}"
    worker = threading.Thread(target=server.run, name="ExamLock-Waitress", daemon=True)
    worker.start()

    # Allow the local WSGI server a moment to start before launching the browser.
    for _ in range(50):
        if not worker.is_alive():
            print("[ExamLock] The local server stopped unexpectedly.")
            input("Press Enter to close...")
            return 1
        time.sleep(0.1)

    print("\n============================================")
    print("             EXAMLOCK LITE")
    print("============================================")
    print("Local dashboard:", url)
    print("Database: %LOCALAPPDATA%\\ExamLock\\examlock.db")
    print("The browser will open automatically.")
    print("Keep this console window open while ExamLock is running.")
    print("Press Enter or Ctrl+C here to stop the local server.\n")
    webbrowser.open(url, new=2)

    try:
        input("ExamLock is running. Press Enter to stop... ")
    except (KeyboardInterrupt, EOFError):
        print("\n[ExamLock] Stopping...")
    finally:
        server.close()
        worker.join(timeout=5)

    print("[ExamLock] Stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
