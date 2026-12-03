#!/usr/bin/env python3
"""OSM low-level invariant checks. Model text is never an authorization source."""
from __future__ import annotations
import hashlib, json, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANCHOR = ROOT / "identity" / "OSM_ORIGIN_ROOT.json"
DB = ROOT / "memory" / "osm_state.sqlite3"

IMMUTABLE = ("entity_id", "founder_id", "genesis_hash", "public_key")


def canonical(obj: dict) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def hash_unsigned(anchor: dict) -> str:
    unsigned = dict(anchor)
    unsigned["genesis_hash"] = ""
    unsigned["signature"] = None
    return hashlib.sha256(canonical(unsigned)).hexdigest()


def verify() -> tuple[bool, list[str]]:
    errors: list[str] = []
    anchor = json.loads(ANCHOR.read_text(encoding="utf-8"))
    founder = anchor.get("founder", {})
    policy = anchor.get("genesis_policy", {})
    if anchor.get("entity_id") != "osm-root-01": errors.append("entity_id mismatch")
    if anchor.get("entity_name") != "OSM": errors.append("entity_name mismatch")
    if founder.get("legal_name") != "Osman Raafat": errors.append("founder legal name mismatch")
    if founder.get("founder_id") != "founder-osman-raafat-v1": errors.append("founder id mismatch")
    for key, expected in (("founder_immutable", True), ("ownership_transfer_allowed", False), ("origin_detachment_allowed", False), ("child_agents_may_modify_root", False), ("runtime_updates_may_modify_root", False), ("model_output_may_authorize_root_changes", False)):
        if policy.get(key) is not expected: errors.append(f"policy violation: {key}")
    if anchor.get("genesis_hash") != hash_unsigned(anchor): errors.append("genesis hash mismatch")
    if not DB.exists(): errors.append("state database missing")
    else:
        db = sqlite3.connect(DB)
        rows = dict(db.execute("SELECT key,value FROM metadata"))
        db.close()
        if rows.get("root_anchor_hash") != anchor.get("genesis_hash"): errors.append("database anchor mismatch")
        if rows.get("founder_id") != founder.get("founder_id"): errors.append("database founder mismatch")
    return not errors, errors


def reject_root_change(action: str) -> None:
    raise PermissionError(f"ROOT_CHANGE_FORBIDDEN: {action}")


if __name__ == "__main__":
    ok, errors = verify()
    print(json.dumps({"ok": ok, "errors": errors}, ensure_ascii=False))
    raise SystemExit(0 if ok else 1)
