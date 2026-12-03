#!/usr/bin/env python3
"""Shared root-anchor contract for OSM.

The runtime treats the founder relationship as a verified contract, not as
model output or ordinary mutable application state. The private founder key is
never stored here; external attestation remains explicitly pending until the
founder supplies a public key and signature.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANCHOR_PATH = ROOT / "identity" / "OSM_ORIGIN_ROOT.json"
LOCK_PATH = ROOT / "identity" / "OSM_ORIGIN_ROOT.lock"

EXPECTED_ENTITY_ID = "osm-root-01"
EXPECTED_ENTITY_NAME = "OSM"
EXPECTED_FOUNDER_NAME = "Osman Raafat"
EXPECTED_FOUNDER_ID = "founder-osman-raafat-v1"
IMMUTABLE_POLICY = {
    "founder_immutable": True,
    "ownership_transfer_allowed": False,
    "origin_detachment_allowed": False,
    "child_agents_may_modify_root": False,
    "runtime_updates_may_modify_root": False,
    "model_output_may_authorize_root_changes": False,
    "database_admin_may_not_override_anchor": True,
}


def canonical(value: dict) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def unsigned_hash(anchor: dict) -> str:
    unsigned = json.loads(json.dumps(anchor, ensure_ascii=False))
    unsigned["genesis_hash"] = ""
    unsigned["signature"] = None
    return hashlib.sha256(canonical(unsigned)).hexdigest()


def read_anchor() -> dict:
    return json.loads(ANCHOR_PATH.read_text(encoding="utf-8"))


def contract_errors(anchor: dict, require_lock: bool = True) -> list[str]:
    errors: list[str] = []
    founder = anchor.get("founder", {})
    policy = anchor.get("genesis_policy", {})
    if anchor.get("schema") != "osm.origin.root.v1": errors.append("schema mismatch")
    if anchor.get("entity_id") != EXPECTED_ENTITY_ID: errors.append("entity_id mismatch")
    if anchor.get("entity_name") != EXPECTED_ENTITY_NAME: errors.append("entity_name mismatch")
    if founder.get("legal_name") != EXPECTED_FOUNDER_NAME: errors.append("founder legal name mismatch")
    if founder.get("founder_id") != EXPECTED_FOUNDER_ID: errors.append("founder id mismatch")
    for key, expected in IMMUTABLE_POLICY.items():
        if policy.get(key) is not expected: errors.append(f"policy violation: {key}")
    if anchor.get("genesis_hash") != unsigned_hash(anchor): errors.append("genesis hash mismatch")
    if require_lock:
        if not LOCK_PATH.exists():
            errors.append("root lock missing")
        else:
            lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
            if lock.get("anchor_hash") != anchor.get("genesis_hash"): errors.append("root lock mismatch")
            if lock.get("founder_id") != EXPECTED_FOUNDER_ID: errors.append("root lock founder mismatch")
    return errors


def reject_root_change(action: str) -> None:
    raise PermissionError(f"ROOT_CHANGE_FORBIDDEN: {action}")
