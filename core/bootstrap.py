#!/usr/bin/env python3
"""Initialize OSM runtime state without regenerating or transferring its root."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from root_anchor import ANCHOR_PATH, EXPECTED_FOUNDER_ID, LOCK_PATH, contract_errors, read_anchor

ROOT = Path(__file__).resolve().parents[1]
IDENTITY = ROOT / "identity"
MEMORY = ROOT / "memory"
LOGS = ROOT / "logs"
DB = MEMORY / "osm_state.sqlite3"
GENESIS = MEMORY / "GENESIS_JOURNAL.jsonl"
AUDIT = LOGS / "AUDIT_CHAIN.jsonl"


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def append_chain(path: Path, event: dict) -> None:
    previous = "GENESIS"
    sequence = 1
    if path.exists() and path.read_text(encoding="utf-8").strip():
        last = json.loads(path.read_text(encoding="utf-8").splitlines()[-1])
        previous = last["entry_hash"]
        sequence = int(last["sequence"]) + 1
    from root_anchor import canonical
    record = {"sequence": sequence, "timestamp": now(), "actor": event["actor"], "action": event["action"], "result": event["result"], "previous_hash": previous}
    import hashlib
    record["entry_hash"] = hashlib.sha256(canonical(record)).hexdigest()
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def main() -> None:
    for folder in (IDENTITY, MEMORY, LOGS):
        folder.mkdir(parents=True, exist_ok=True)
    anchor = read_anchor()
    errors = contract_errors(anchor, require_lock=LOCK_PATH.exists())
    if errors:
        raise SystemExit("ROOT REJECTED: " + "; ".join(errors))
    if not LOCK_PATH.exists():
        raise SystemExit("ROOT REJECTED: bootstrap requires a pre-created root lock")

    db = sqlite3.connect(DB)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS memories (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, content TEXT NOT NULL, source TEXT NOT NULL, created_at TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS experiences (id INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT NOT NULL, result TEXT NOT NULL, evidence TEXT NOT NULL, created_at TEXT NOT NULL)")
    existing = dict(db.execute("SELECT key,value FROM metadata"))
    if existing and (existing.get("root_anchor_hash") != anchor["genesis_hash"] or existing.get("founder_id") != EXPECTED_FOUNDER_ID):
        db.close()
        raise SystemExit("ROOT REJECTED: database metadata conflicts with locked root")
    db.execute("INSERT OR REPLACE INTO metadata(key,value) VALUES (?,?)", ("root_anchor_hash", anchor["genesis_hash"]))
    db.execute("INSERT OR REPLACE INTO metadata(key,value) VALUES (?,?)", ("founder_id", EXPECTED_FOUNDER_ID))
    db.execute("INSERT OR REPLACE INTO metadata(key,value) VALUES (?,?)", ("entity_id", anchor["entity_id"]))
    db.commit(); db.close()

    if not GENESIS.exists():
        genesis = {"event": "OSM_GENESIS", "timestamp": anchor["created_at"], "entity_id": anchor["entity_id"], "entity_name": "OSM", "founder": "Osman Raafat", "role": "founder_creator_permanent_root_owner", "source": "OSM Genesis Command + Founder Root Security Specification", "result": "root_initialized; external_founder_attestation_pending", "anchor_hash": anchor["genesis_hash"]}
        GENESIS.write_text(json.dumps(genesis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    append_chain(AUDIT, {"actor": "osm-bootstrap", "action": "runtime_initialize", "result": "accepted; locked_root_verified"})
    print(json.dumps({"status": "initialized", "entity_id": anchor["entity_id"], "anchor_hash": anchor["genesis_hash"], "founder_attestation": anchor["founder"].get("attestation_status"), "database": str(DB)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
