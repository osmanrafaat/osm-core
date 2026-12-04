#!/usr/bin/env python3
"""Sandbox-only self-modification foundation; no automatic integration."""
from __future__ import annotations

import difflib
import hashlib
import json
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_PREFIXES = ("identity/OSM_ORIGIN_ROOT", "logs/", "memory/")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def tree_digest(path: Path) -> str:
    digest = hashlib.sha256()
    for item in sorted(p for p in path.rglob("*") if p.is_file() and ".git" not in p.parts and "sandbox_workspace" not in p.parts):
        digest.update(str(item.relative_to(path)).encode())
        digest.update(item.read_bytes())
    return digest.hexdigest()


def inspect_repository() -> dict:
    files = [str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts]
    return {"root": str(ROOT), "file_count": len(files), "digest": tree_digest(ROOT), "files": sorted(files)}


def create_sandbox() -> Path:
    sandbox = Path(tempfile.mkdtemp(prefix="osm-sandbox-", dir=ROOT / "sandbox_workspace"))
    for source in ROOT.iterdir():
        if source.name in {".git", "sandbox_workspace", "ui"}:
            continue
        target = sandbox / source.name
        if source.is_dir():
            shutil.copytree(source, target)
        else:
            shutil.copy2(source, target)
    return sandbox


def propose_patch(relative_path: str, new_text: str) -> dict:
    if relative_path.startswith(FORBIDDEN_PREFIXES):
        raise PermissionError("self-modification cannot target root, logs, or memory")
    sandbox = create_sandbox()
    target = sandbox / relative_path
    if not target.exists() or not target.is_file():
        raise FileNotFoundError(relative_path)
    old = target.read_text(encoding="utf-8")
    before_digest = tree_digest(ROOT)
    target.write_text(new_text, encoding="utf-8")
    diff = "".join(difflib.unified_diff(old.splitlines(True), new_text.splitlines(True), fromfile=f"a/{relative_path}", tofile=f"b/{relative_path}"))
    test = subprocess.run(["python3", "-m", "compileall", "-q", str(sandbox)], capture_output=True, text=True, check=False)
    return {"status": "PROPOSED" if test.returncode == 0 else "REJECTED", "created_at": now(), "sandbox": str(sandbox), "target": relative_path, "diff": diff, "compile_test_returncode": test.returncode, "stderr": test.stderr, "stable_tree_unchanged": tree_digest(ROOT) == before_digest}


if __name__ == "__main__":
    print(json.dumps(inspect_repository(), ensure_ascii=False, indent=2))
