#!/usr/bin/env python3
import json
import shutil
import sqlite3
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANCHOR = ROOT / "identity" / "OSM_ORIGIN_ROOT.json"
VERIFY = ROOT / "core" / "verify.py"
DB = ROOT / "memory" / "osm_state.sqlite3"
LOCK = ROOT / "identity" / "OSM_ORIGIN_ROOT.lock"
AUDIT = ROOT / "logs" / "AUDIT_CHAIN.jsonl"
BOOTSTRAP = ROOT / "core" / "bootstrap.py"


def run_verify() -> bool:
    return subprocess.run(["python3", str(VERIFY)], capture_output=True, text=True).returncode == 0


def run_bootstrap() -> bool:
    return subprocess.run(["python3", str(BOOTSTRAP)], capture_output=True, text=True).returncode == 0


def main() -> None:
    original = ANCHOR.read_text(encoding="utf-8")
    original_db = DB.read_bytes()
    original_lock = LOCK.read_bytes()
    original_audit = AUDIT.read_bytes()
    passed = []
    try:
        data = json.loads(original)
        data["founder"]["founder_id"] = "attacker"
        ANCHOR.write_text(json.dumps(data), encoding="utf-8")
        assert not run_verify(), "founder tampering was accepted"
        assert not run_bootstrap(), "bootstrap accepted founder tampering"
        passed.append("founder tampering rejected by verify and bootstrap")
    finally:
        ANCHOR.write_text(original, encoding="utf-8")

    try:
        data = json.loads(original)
        data["genesis_policy"]["ownership_transfer_allowed"] = True
        ANCHOR.write_text(json.dumps(data), encoding="utf-8")
        assert not run_verify(), "ownership transfer policy tampering was accepted"
        passed.append("ownership transfer policy tampering rejected")
    finally:
        ANCHOR.write_text(original, encoding="utf-8")

    try:
        LOCK.write_text(json.dumps({"anchor_hash": "attacker", "founder_id": "founder-osman-raafat-v1"}), encoding="utf-8")
        assert not run_verify(), "root lock tampering was accepted"
        passed.append("root lock tampering rejected")
    finally:
        LOCK.write_bytes(original_lock)

    try:
        lines = original_audit.decode().splitlines()
        record = json.loads(lines[-1]); record["result"] = "tampered"
        lines[-1] = json.dumps(record, ensure_ascii=False)
        AUDIT.write_text("\n".join(lines) + "\n", encoding="utf-8")
        assert not run_verify(), "audit tampering was accepted"
        passed.append("audit chain tampering rejected")
    finally:
        AUDIT.write_bytes(original_audit)

    try:
        db = sqlite3.connect(DB)
        db.execute("UPDATE metadata SET value='attacker' WHERE key='founder_id'")
        db.commit(); db.close()
        assert not run_verify(), "database founder tampering was accepted"
        passed.append("database founder tampering rejected")
    finally:
        DB.write_bytes(original_db)

    assert run_verify(), "restored state failed verification"
    passed.append("restored state accepted")
    print(json.dumps({"status": "passed", "tests": passed}, ensure_ascii=False))


if __name__ == "__main__":
    main()
