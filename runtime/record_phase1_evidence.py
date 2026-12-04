#!/usr/bin/env python3
from __future__ import annotations
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from capability_registry import set_status

EVIDENCE = "phase1 acceptance: core/verify.py, tests/test_phase1_runtime.py, local HTTP API POST /api/tasks"
updates = [
    ("capability-registry", "PROVEN", "passed", EVIDENCE),
    ("resumable-local-runtime", "PROVEN", "passed", EVIDENCE),
    ("execution-engine", "PROVEN", "passed", EVIDENCE),
    ("sandbox-self-modification-foundation", "PROVEN", "passed", EVIDENCE),
    ("local-status-dashboard", "TESTED", "passed", EVIDENCE),
]
for capability_id, status, result, evidence in updates:
    set_status(capability_id, status, result, evidence)
print(json.dumps({"status": "recorded", "updated": [item[0] for item in updates]}, ensure_ascii=False))
