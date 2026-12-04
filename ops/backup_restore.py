#!/usr/bin/env python3
"""Create and validate OSM backups without weakening the root contract."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKUPS = ROOT / "backups"
ANCHOR = ROOT / "identity" / "OSM_ORIGIN_ROOT.json"
LOCK = ROOT / "identity" / "OSM_ORIGIN_ROOT.lock"
VERIFY = ROOT / "core" / "verify.py"


def stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_verify() -> None:
    result = subprocess.run([sys.executable, str(VERIFY)], capture_output=True, text=True, cwd=ROOT)
    if result.returncode != 0:
        raise SystemExit(result.stdout or result.stderr)


def backup() -> Path:
    run_verify()
    BACKUPS.mkdir(exist_ok=True)
    out = BACKUPS / f"osm-state-{stamp()}.tar.gz"
    with tarfile.open(out, "w:gz") as tar:
        for rel in ("identity/OSM_ORIGIN_ROOT.json", "identity/OSM_ORIGIN_ROOT.lock", "memory", "logs", "config"):
            tar.add(ROOT / rel, arcname=rel)
    anchor = json.loads(ANCHOR.read_text(encoding="utf-8"))
    manifest = {"schema": "osm.backup.manifest.v1", "archive": out.name, "anchor_hash": anchor["genesis_hash"], "lock_sha256": sha256(LOCK), "created_at": datetime.now(timezone.utc).isoformat(), "verification": "passed_before_archive"}
    (out.with_suffix(out.suffix + ".manifest.json")).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "backup"
    if command == "backup":
        print(json.dumps({"status": "backup_created", "path": str(backup())}, ensure_ascii=False))
        return
    if command == "verify":
        run_verify()
        print(json.dumps({"status": "verified"}, ensure_ascii=False))
        return
    raise SystemExit("usage: backup_restore.py [backup|verify]")


if __name__ == "__main__":
    main()
