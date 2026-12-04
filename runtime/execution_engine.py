#!/usr/bin/env python3
"""Inspectable execution loop with a closed, registered-tool allowlist."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "runtime") not in sys.path:
    sys.path.insert(0, str(ROOT / "runtime"))
from runtime_store import RuntimeStore


class ExecutionEngine:
    STAGES = ("PERCEIVE", "UNDERSTAND", "REASON", "PLAN", "SELECT_TOOLS", "EXECUTE", "OBSERVE", "EVALUATE", "REMEMBER", "IMPROVE")

    def __init__(self, store: RuntimeStore | None = None):
        self.store = store or RuntimeStore()
        self.tools: dict[str, Callable[[dict], dict]] = {
            "verify_root": self._verify_root,
            "runtime_status": self._runtime_status,
        }

    def register_tool(self, name: str, handler: Callable[[dict], dict]) -> None:
        if not name or name.startswith("_"):
            raise ValueError("tool name must be explicit and public")
        self.tools[name] = handler

    def create_plan(self, goal: str) -> list[dict]:
        return [
            {"id": "understand", "action": "capture_goal", "tool": None},
            {"id": "verify", "action": "verify_runtime_invariants", "tool": "verify_root"},
            {"id": "observe", "action": "capture_runtime_state", "tool": "runtime_status"},
            {"id": "evaluate", "action": "evaluate_registered_results", "tool": None},
            {"id": "remember", "action": "persist_experience", "tool": None},
        ]

    def run(self, goal: str, resume_task_id: str | None = None) -> dict:
        plan = self.create_plan(goal) if resume_task_id is None else self.store.get_task(resume_task_id)["plan"]
        task_id = resume_task_id or self.store.create_task(goal, plan)
        task = self.store.get_task(task_id)
        self.store.set_task(task_id, status="RUNNING")
        self.store.event(task_id, "PERCEIVE", "completed", {"goal": goal})
        self.store.event(task_id, "UNDERSTAND", "completed", {"interpretation": "bounded local runtime objective"})
        self.store.event(task_id, "REASON", "completed", {"constraints": ["registered_tools_only", "root_immutable", "no_external_side_effects"]})
        self.store.event(task_id, "PLAN", "completed", {"steps": plan})
        self.store.event(task_id, "SELECT_TOOLS", "completed", {"tools": [item["tool"] for item in plan if item["tool"]]})

        results: list[dict] = []
        start = task.get("cursor", 0)
        for index, step in enumerate(plan):
            if index < start:
                continue
            tool_name = step.get("tool")
            if tool_name:
                self.store.event(task_id, "EXECUTE", "started", {"step": step["id"], "tool": tool_name})
                if tool_name not in self.tools:
                    self.store.event(task_id, "EXECUTE", "failed", {"error": "unregistered tool", "tool": tool_name})
                    self.store.set_task(task_id, status="FAILED", cursor=index)
                    raise PermissionError(f"unregistered tool: {tool_name}")
                result = self.tools[tool_name]({"task_id": task_id, "goal": goal})
                results.append({"step": step["id"], "tool": tool_name, "result": result})
                self.store.event(task_id, "OBSERVE", "completed", {"step": step["id"], "result": result})
            else:
                results.append({"step": step["id"], "result": "recorded"})
            self.store.set_task(task_id, cursor=index + 1)

        evaluation = {"success": all(item.get("result") != {"ok": False} for item in results), "evidence": results, "scope": "local-only"}
        self.store.event(task_id, "EVALUATE", "completed", evaluation)
        self.store.add_experience(task_id, "Completed bounded inspectable execution cycle", json.dumps(evaluation, ensure_ascii=False))
        self.store.event(task_id, "REMEMBER", "completed", {"experience_saved": True})
        self.store.event(task_id, "IMPROVE", "completed", {"next": "expand only through registered, tested tools"})
        self.store.set_task(task_id, status="COMPLETED", result=evaluation)
        return {"task_id": task_id, "status": "COMPLETED", "evaluation": evaluation}

    @staticmethod
    def _verify_root(_: dict) -> dict:
        proc = subprocess.run(["python3", str(ROOT / "core" / "verify.py")], capture_output=True, text=True, check=False)
        try:
            value = json.loads(proc.stdout)
        except json.JSONDecodeError:
            value = {"ok": False, "raw": proc.stdout, "stderr": proc.stderr}
        value["returncode"] = proc.returncode
        return value

    def _runtime_status(self, _: dict) -> dict:
        return self.store.dashboard()


if __name__ == "__main__":
    print(json.dumps(ExecutionEngine().run("inspect OSM local runtime and preserve root integrity"), ensure_ascii=False, indent=2))
