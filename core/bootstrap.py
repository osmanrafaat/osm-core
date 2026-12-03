#!/usr/bin/env python3
"""OSM genesis bootstrap: deterministic root integrity and append-only records."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDENTITY = ROOT / "identity"
MEMORY = ROOT / "memory"
LOGS = ROOT / "logs"
DB = ROOT / "memory" / "osm_state.sqlite3"
ANCHOR = IDENTITY / "OSM_ORIGIN_ROOT.json"
GENESIS = MEMORY / "GENESIS_JOURNAL.jsonl"
AUDIT = LOGS / "AUDIT_CHAIN.jsonl"


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical(obj: dict) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_anchor() -> dict:
    return json.loads(ANCHOR.read_text(encoding="utf-8"))


def anchor_hash(anchor: dict) -> str:
    unsigned = dict(anchor)
    unsigned["genesis_hash"] = ""
    unsigned["signature"] = None
    return sha256(canonical(unsigned))


def append_chain(path: Path, event: dict) -> None:
    previous = "GENESIS" if not path.exists() else json.loads(path.read_text(encoding="utf-8").splitlines()[-1])["entry_hash"]
    record = {
        "sequence": 1 if previous == "GENESIS" else sum(1 for _ in path.open("r", encoding="utf-8")) + 1,
        "timestamp": now(),
        "actor": event["actor"],
        "action": event["action"],
        "result": event["result"],
        "previous_hash": previous,
    }
    record["entry_hash"] = sha256(canonical(record))
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def main() -> None:
    for folder in (IDENTITY, MEMORY, LOGS):
        folder.mkdir(parents=True, exist_ok=True)
    anchor = load_anchor()
    if anchor["founder"]["legal_name"] != "Osman Raafat":
        raise SystemExit("ROOT REJECTED: founder mismatch")
    if anchor["genesis_policy"]["founder_immutable"] is not True or anchor["genesis_policy"]["ownership_transfer_allowed"] is not False:
        raise SystemExit("ROOT REJECTED: unsafe genesis policy")
    if not anchor["created_at"] or anchor["created_at"] == "2026-12-03T00:00:00+02:00":
        anchor["created_at"] = now()
    anchor["genesis_hash"] = anchor_hash(anchor)
    ANCHOR.write_text(json.dumps(anchor, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    db = sqlite3.connect(DB)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS memories (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, content TEXT NOT NULL, source TEXT NOT NULL, created_at TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS experiences (id INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT NOT NULL, result TEXT NOT NULL, evidence TEXT NOT NULL, created_at TEXT NOT NULL)")
    db.execute("INSERT OR REPLACE INTO metadata(key,value) VALUES (?,?)", ("root_anchor_hash", anchor["genesis_hash"]))
    db.execute("INSERT OR REPLACE INTO metadata(key,value) VALUES (?,?)", ("founder_id", anchor["founder"]["founder_id"]))
    db.commit()
    db.close()

    genesis = {
        "event": "OSM_GENESIS",
        "timestamp": anchor["created_at"],
        "entity_id": anchor["entity_id"],
        "entity_name": "OSM",
        "founder": "Osman Raafat",
        "role": "founder_creator_permanent_root_owner",
        "source": "OSM Genesis Command + OSM_Founder_Root_Security_Specification.md",
        "result": "root_initialized; founder_attestation_pending",
        "anchor_hash": anchor["genesis_hash"],
    }
    if not GENESIS.exists():
        GENESIS.write_text(json.dumps(genesis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    append_chain(AUDIT, {"actor": "osm-bootstrap", "action": "genesis_initialize", "result": "accepted_with_external_attestation_pending"})
    print(json.dumps({"status": "initialized", "entity_id": anchor["entity_id"], "anchor_hash": anchor["genesis_hash"], "database": str(DB)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
