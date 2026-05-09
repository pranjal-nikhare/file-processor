import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

DB_PATH = Path(__file__).parent / "threads.csv"
COLUMNS = ["thread_id", "user_id", "files", "messages", "created_at", "updated_at"]

_lock = Lock()


def _read_all() -> list[dict]:
    if not DB_PATH.exists():
        return []
    with open(DB_PATH, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write_all(rows: list[dict]) -> None:
    with open(DB_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_thread(thread_id: str, user_id: str) -> dict | None:
    for row in _read_all():
        if row["thread_id"] == thread_id and row["user_id"] == user_id:
            return row
    return None


def thread_has_file(thread_id: str, user_id: str) -> bool:
    row = get_thread(thread_id, user_id)
    if not row:
        return False
    return bool(json.loads(row.get("files") or "[]"))


def create_thread(thread_id: str, user_id: str) -> dict:
    with _lock:
        rows = _read_all()
        for row in rows:
            if row["thread_id"] == thread_id and row["user_id"] == user_id:
                return row
        now = _now()
        new_row = {
            "thread_id": thread_id,
            "user_id": user_id,
            "files": json.dumps([]),
            "messages": json.dumps([]),
            "created_at": now,
            "updated_at": now,
        }
        rows.append(new_row)
        _write_all(rows)
        return new_row


def add_thread_file(thread_id: str, user_id: str, file_name: str, r2_key: str) -> dict:
    with _lock:
        rows = _read_all()
        for row in rows:
            if row["thread_id"] == thread_id and row["user_id"] == user_id:
                files = json.loads(row.get("files") or "[]")
                files.append({"file_name": file_name, "r2_key": r2_key})
                row["files"] = json.dumps(files)
                row["updated_at"] = _now()
                _write_all(rows)
                return row
        # Thread doesn't exist yet — create it with the file
        now = _now()
        new_row = {
            "thread_id": thread_id,
            "user_id": user_id,
            "files": json.dumps([{"file_name": file_name, "r2_key": r2_key}]),
            "messages": json.dumps([]),
            "created_at": now,
            "updated_at": now,
        }
        rows.append(new_row)
        _write_all(rows)
        return new_row


def append_message(thread_id: str, user_id: str, message: str) -> dict:
    with _lock:
        rows = _read_all()
        for row in rows:
            if row["thread_id"] == thread_id and row["user_id"] == user_id:
                messages = json.loads(row["messages"] or "[]")
                messages.append({"text": message, "timestamp": _now()})
                row["messages"] = json.dumps(messages)
                row["updated_at"] = _now()
                _write_all(rows)
                return row
        # Thread doesn't exist yet — create it with the message
        now = _now()
        messages = [{"text": message, "timestamp": now}]
        new_row = {
            "thread_id": thread_id,
            "user_id": user_id,
            "files": json.dumps([]),
            "messages": json.dumps(messages),
            "created_at": now,
            "updated_at": now,
        }
        rows.append(new_row)
        _write_all(rows)
        return new_row


def get_thread_messages(thread_id: str, user_id: str) -> list[dict]:
    row = get_thread(thread_id, user_id)
    if not row:
        return []
    return json.loads(row["messages"] or "[]")


def get_thread_files(thread_id: str, user_id: str) -> list[dict]:
    row = get_thread(thread_id, user_id)
    if not row:
        return []
    return json.loads(row.get("files") or "[]")
