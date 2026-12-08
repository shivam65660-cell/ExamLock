#!/usr/bin/env python3
"""Summarize the ExamLock audit trail for a quick security review."""
import argparse
import sqlite3
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "instance" / "examlock.db"


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize ExamLock exam events")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--exam-id", type=int, required=True)
    args = parser.parse_args()
    if not args.db.exists():
        raise SystemExit(f"Database not found: {args.db}")
    with sqlite3.connect(args.db) as db:
        totals = db.execute(
            "SELECT COUNT(*), COUNT(DISTINCT session_id) FROM violations WHERE exam_id = ?",
            (args.exam_id,),
        ).fetchone()
        rows = db.execute(
            "SELECT event_type, COUNT(*) FROM violations WHERE exam_id = ? GROUP BY event_type ORDER BY COUNT(*) DESC",
            (args.exam_id,),
        ).fetchall()
        sessions = db.execute(
            "SELECT status, COUNT(*) FROM exam_sessions WHERE exam_id = ? GROUP BY status",
            (args.exam_id,),
        ).fetchall()
    print(f"\nEXAMLOCK AUDIT SUMMARY | exam_id={args.exam_id}")
    print("=" * 54)
    print(f"Total browser events : {totals[0]}")
    print(f"Sessions with events : {totals[1]}")
    print("\nEvent breakdown:")
    for kind, count in rows:
        print(f"  {kind:<24} {count:>5}")
    print("\nSession status:")
    for status, count in sessions:
        print(f"  {status:<24} {count:>5}")
    print("\nNote: browser events are best-effort signals, not proof of misconduct.")


if __name__ == "__main__":
    main()
