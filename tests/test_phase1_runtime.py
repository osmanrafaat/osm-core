#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))
from capability_registry import set_status, summary
from execution_engine import ExecutionEngine
from runtime_store import RuntimeStore
from self_modification import create_sandbox, propose_patch, tree_digest


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="osm-phase1-test-") as temp:
        store = RuntimeStore(Path(temp) / "runtime.sqlite3")
        engine = ExecutionEngine(store)
        result = engine.run("phase one acceptance inspection")
        assert result["status"] == "COMPLETED"
        task = store.get_task(result["task_id"])
        assert task["status"] == "COMPLETED"
        assert len(store.recent_events(100)) >= 10
        store.close()
        resumed_store = RuntimeStore(Path(temp) / "runtime.sqlite3")
        assert resumed_store.get_task(result["task_id"])["result"]["success"] is True
        resumed_store.close()

    try:
        set_status("capability-registry", "PROVEN")
    except PermissionError:
        pass
    else:
        raise AssertionError("registry allowed PROVEN without evidence")

    before = tree_digest(ROOT)
    sandbox = create_sandbox()
    assert sandbox.exists() and sandbox != ROOT
    proposal = propose_patch("runtime/capability_registry.py", (sandbox / "runtime/capability_registry.py").read_text(encoding="utf-8") + "\n# sandbox proposal\n")
    assert proposal["status"] == "PROPOSED"
    assert tree_digest(ROOT) == before
    try:
        propose_patch("identity/OSM_ORIGIN_ROOT.json", "tamper")
    except PermissionError:
        pass
    else:
        raise AssertionError("self-modification targeted Founder Root")

    data = summary()
    assert data["counts"]["PROVEN"] >= 1
    print(json.dumps({"status": "passed", "acceptance": ["execution_cycle", "restart_memory", "registry_proven_gate", "sandbox_patch_isolation", "founder_root_target_rejected"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
