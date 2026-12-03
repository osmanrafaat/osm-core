#!/usr/bin/env python3
"""OSM low-level invariant checks; model text is never an authorization source."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from root_anchor import ANCHOR_PATH, LOCK_PATH, canonical, contract_errors, read_anchor

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "memory" / "osm_state.sqlite3"
AUDIT = ROOT / "logs" / "AUDIT_CHAIN.jsonl"


def verify_audit_chain() -> list[str]:
    errors: list[str] = []
    if not AUDIT.exists():
        return ["audit chain missing"]
    previous = "GENESIS"
    expected_sequence = 1
    for line_number, line in enumerate(AUDIT.read_text(encoding="utf-8").splitlines(), 1):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            errors.append(f"audit line {line_number} invalid json")
            continue
        if record.get("sequence") != expected_sequence: errors.append(f"audit sequence mismatch at line {line_number}")
        if record.get("previous_hash") != previous: errors.append(f"audit previous hash mismatch at line {line_number}")
        unsigned = dict(record); entry_hash = unsigned.pop("entry_hash", None)
        computed = hashlib.sha256(canonical(unsigned)).hexdigest()
        if entry_hash != computed: errors.append(f"audit entry hash mismatch at line {line_number}")
        previous = entry_hash
        expected_sequence += 1
    return errors


def verify() -> tuple[bool, list[str]]:
    errors = contract_errors(read_anchor(), require_lock=True)
    if not DB.exists():
        errors.append("state database missing")
    else:
        with sqlite3.connect(DB) as db:
            try:
                rows = dict(db.execute("SELECT key,value FROM metadata"))
            except sqlite3.DatabaseError as exc:
                errors.append(f"state database unreadable: {exc}")
                rows = {}
        anchor = read_anchor()
        if rows.get("root_anchor_hash") != anchor.get("genesis_hash"): errors.append("database anchor mismatch")
        if rows.get("founder_id") != anchor.get("founder", {}).get("founder_id"): errors.append("database founder mismatch")
        if rows.get("entity_id") != anchor.get("entity_id"): errors.append("database entity mismatch")
    errors.extend(verify_audit_chain())
    return not errors, errors


def reject_root_change(action: str) -> None:
    raise PermissionError(f"ROOT_CHANGE_FORBIDDEN: {action}")


if __name__ == "__main__":
    ok, errors = verify()
    print(json.dumps({"ok": ok, "errors": errors}, ensure_ascii=False))
    raise SystemExit(0 if ok else 1)
