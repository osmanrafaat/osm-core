#!/usr/bin/env python3
"""Capability lifecycle registry. PROVEN requires a successful evidence record."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "runtime" / "capabilities.json"
ALLOWED = {"PLANNED", "DESIGNED", "IMPLEMENTED", "CONFIGURED", "TESTED", "PROVEN", "FAILED", "DISABLED"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load() -> dict:
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def save(data: dict) -> None:
    tmp = REGISTRY.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(REGISTRY)


def set_status(capability_id: str, status: str, test_result: str | None = None, evidence: str | None = None) -> dict:
    if status not in ALLOWED:
        raise ValueError(f"unknown capability status: {status}")
    data = load()
    for item in data["capabilities"]:
        if item["id"] == capability_id:
            if status == "PROVEN" and not (test_result == "passed" and evidence):
                raise PermissionError("PROVEN requires test_result=passed and non-empty evidence")
            item["status"] = status
            item["last_test"] = now() if test_result else item.get("last_test")
            item["test_result"] = test_result
            item["evidence"] = evidence
            data["updated_at"] = now()
            save(data)
            return item
    raise KeyError(capability_id)


def summary() -> dict:
    data = load()
    counts = {status: 0 for status in ALLOWED}
    for item in data["capabilities"]:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    return {"updated_at": data["updated_at"], "counts": counts, "capabilities": data["capabilities"]}


if __name__ == "__main__":
    print(json.dumps(summary(), ensure_ascii=False, indent=2))
