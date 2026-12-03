#!/usr/bin/env python3
from __future__ import annotations
import json, shutil, sys, tarfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKUPS = ROOT / "backups"
ANCHOR = ROOT / "identity" / "OSM_ORIGIN_ROOT.json"
VERIFY = ROOT / "core" / "verify.py"


def stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def backup() -> Path:
    BACKUPS.mkdir(exist_ok=True)
    out = BACKUPS / f"osm-state-{stamp()}.tar.gz"
    with tarfile.open(out, "w:gz") as tar:
        for rel in ("identity/OSM_ORIGIN_ROOT.json", "memory", "logs", "config"):
            tar.add(ROOT / rel, arcname=rel)
    manifest = {"archive": out.name, "anchor_hash": json.loads(ANCHOR.read_text())["genesis_hash"], "created_at": stamp()}
    (out.with_suffix(out.suffix + ".manifest.json")).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return out


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] == "backup":
        print(json.dumps({"status": "backup_created", "path": str(backup())}))
        return
    if sys.argv[1] == "verify":
        import subprocess
        result = subprocess.run(["python3", str(VERIFY)], capture_output=True, text=True)
        print(result.stdout, end="")
        raise SystemExit(result.returncode)
    raise SystemExit("usage: backup_restore.py [backup|verify]")


if __name__ == "__main__":
    main()
