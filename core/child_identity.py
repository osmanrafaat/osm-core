#!/usr/bin/env python3
from __future__ import annotations
import hashlib, json, secrets
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANCHOR = ROOT / "identity" / "OSM_ORIGIN_ROOT.json"
CHILDREN = ROOT / "identity" / "children"


def main() -> None:
    anchor = json.loads(ANCHOR.read_text(encoding="utf-8"))
    child_id = "osm-child-" + secrets.token_hex(8)
    cert = {
        "child_id": child_id,
        "parent_id": anchor["entity_id"],
        "root_founder_id": anchor["founder"]["founder_id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "permissions": ["read_scoped_memory", "run_isolated_experiment", "write_experience_log"],
        "private_data_isolation": True,
        "may_modify_parent_root": False,
        "ownership_transfer_allowed": False,
    }
    cert["certificate_hash"] = hashlib.sha256(json.dumps(cert, sort_keys=True).encode()).hexdigest()
    CHILDREN.mkdir(exist_ok=True)
    path = CHILDREN / f"{child_id}.json"
    path.write_text(json.dumps(cert, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "child_identity_created", "child_id": child_id, "path": str(path)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
