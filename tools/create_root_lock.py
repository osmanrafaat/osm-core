#!/usr/bin/env python3
"""One-time local bootstrap for a non-secret root lock."""
from __future__ import annotations

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
from root_anchor import ANCHOR_PATH, LOCK_PATH, EXPECTED_FOUNDER_ID, read_anchor, unsigned_hash

anchor = read_anchor()
computed = unsigned_hash(anchor)
if anchor.get("genesis_hash") != computed:
    raise SystemExit("refusing to lock an anchor whose genesis_hash is invalid")
lock = {
    "schema": "osm.origin.lock.v1",
    "anchor_hash": computed,
    "founder_id": EXPECTED_FOUNDER_ID,
    "purpose": "tamper-evident runtime gate; not a substitute for external founder signature",
    "created_from": str(ANCHOR_PATH.relative_to(ANCHOR_PATH.parents[1])),
}
LOCK_PATH.write_text(json.dumps(lock, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(lock, ensure_ascii=False))
