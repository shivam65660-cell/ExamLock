#!/usr/bin/env python3
"""Create a consistent SQLite backup using the SQLite online backup API."""
import argparse
import sqlite3
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "instance" / "examlock.db"


def backup(source: Path, destination: Path) -> None:
    if not source.exists():
        raise FileNotFoundError(f"Database not found: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(source) as src, sqlite3.connect(destination) as dst:
        src.backup(dst)
    print(f"[OK] Backup created: {destination}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Back up the ExamLock SQLite database")
    parser.add_argument("--source", type=Path, default=DEFAULT_DB)
    parser.add_argument("--destination", type=Path, default=None)
    options = parser.parse_args()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    destination = options.destination or (ROOT / "instance" / "backups" / f"examlock_{stamp}.db")
    backup(options.source, destination)
