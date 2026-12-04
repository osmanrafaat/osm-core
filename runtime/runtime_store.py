#!/usr/bin/env python3
"""Persistent, local-only state store for resumable OSM execution."""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "runtime" / "runtime.sqlite3"


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class RuntimeStore:
    def __init__(self, path: Path = DB):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY,
            goal TEXT NOT NULL,
            status TEXT NOT NULL,
            plan_json TEXT NOT NULL,
            cursor INTEGER NOT NULL DEFAULT 0,
            result_json TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS execution_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT NOT NULL,
            stage TEXT NOT NULL,
            status TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(task_id) REFERENCES tasks(id)
        );
        CREATE TABLE IF NOT EXISTS experiences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT NOT NULL,
            summary TEXT NOT NULL,
            evidence TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(task_id) REFERENCES tasks(id)
        );
        """)
        self.db.commit()

    def close(self) -> None:
        self.db.close()

    def create_task(self, goal: str, plan: list[dict]) -> str:
        task_id = "task-" + uuid.uuid4().hex[:12]
        timestamp = now()
        self.db.execute("INSERT INTO tasks(id,goal,status,plan_json,created_at,updated_at) VALUES(?,?,?,?,?,?)", (task_id, goal, "QUEUED", json.dumps(plan), timestamp, timestamp))
        self.db.commit()
        return task_id

    def event(self, task_id: str, stage: str, status: str, payload: dict) -> None:
        self.db.execute("INSERT INTO execution_events(task_id,stage,status,payload_json,created_at) VALUES(?,?,?,?,?)", (task_id, stage, status, json.dumps(payload, ensure_ascii=False), now()))
        self.db.commit()

    def set_task(self, task_id: str, status: str | None = None, cursor: int | None = None, result: dict | None = None) -> None:
        current = self.db.execute("SELECT status,cursor,result_json FROM tasks WHERE id=?", (task_id,)).fetchone()
        if current is None:
            raise KeyError(task_id)
        self.db.execute("UPDATE tasks SET status=?,cursor=?,result_json=?,updated_at=? WHERE id=?", (status or current["status"], cursor if cursor is not None else current["cursor"], json.dumps(result, ensure_ascii=False) if result is not None else current["result_json"], now(), task_id))
        self.db.commit()

    def add_experience(self, task_id: str, summary: str, evidence: str) -> None:
        self.db.execute("INSERT INTO experiences(task_id,summary,evidence,created_at) VALUES(?,?,?,?)", (task_id, summary, evidence, now()))
        self.db.commit()

    def get_task(self, task_id: str) -> dict:
        row = self.db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            raise KeyError(task_id)
        value = dict(row)
        value["plan"] = json.loads(value.pop("plan_json"))
        value["result"] = json.loads(value.pop("result_json")) if value.get("result_json") else None
        value.pop("result_json", None)
        return value

    def resumable(self) -> list[dict]:
        rows = self.db.execute("SELECT id FROM tasks WHERE status IN ('QUEUED','RUNNING','PAUSED','INTERRUPTED') ORDER BY created_at").fetchall()
        return [self.get_task(row["id"]) for row in rows]

    def recent_events(self, limit: int = 50) -> list[dict]:
        rows = self.db.execute("SELECT * FROM execution_events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        values = []
        for row in rows:
            item = dict(row); item["payload"] = json.loads(item.pop("payload_json")); values.append(item)
        return values

    def dashboard(self) -> dict:
        task_count = self.db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        active_count = self.db.execute("SELECT COUNT(*) FROM tasks WHERE status IN ('QUEUED','RUNNING','PAUSED','INTERRUPTED')").fetchone()[0]
        return {"total_tasks": task_count, "active_tasks": active_count, "resumable_tasks": self.resumable(), "recent_events": self.recent_events()}
