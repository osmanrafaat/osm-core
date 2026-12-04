#!/usr/bin/env python3
"""Founder communication queue with auditable local records.

This is a durable outbox/inbox boundary. It does not send external messages
until an approved connector and founder-scoped authorization are configured.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHANNEL = ROOT / "ops" / "FOUNDER_CHANNEL.jsonl"


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def append(kind: str, subject: str, body: str, source: str) -> dict:
    record = {"timestamp": now(), "kind": kind, "recipient": "Osman Raafat", "subject": subject, "body": body, "source": source, "delivery": "local_queue_pending_external_connector"}
    CHANNEL.parent.mkdir(parents=True, exist_ok=True)
    with CHANNEL.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return record


def main() -> None:
    if len(sys.argv) < 4:
        raise SystemExit("usage: founder_channel.py <discovery|question|approval_request|alert> <subject> <body>")
    record = append(sys.argv[1], sys.argv[2], sys.argv[3], "osm-runtime")
    print(json.dumps({"status": "queued_locally", "delivery": record["delivery"], "timestamp": record["timestamp"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
