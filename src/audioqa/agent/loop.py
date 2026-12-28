"""Agent loop: intent, plan, tools, approval, DSP, verification, limited retry."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from audioqa.agent.diagnosis import diagnose_file
from audioqa.agent.memory import remember
from audioqa.agent.planner import plan_task
from audioqa.agent.registry import TOOLS, call_tool
from audioqa.llm.store import home_dir

CancelFn = Callable[[], bool]


@dataclass
class AgentState:
    status: str = "idle"
    intent: str = ""
    plan: dict[str, Any] = field(default_factory=dict)
    step_index: int = 0
    timeline: list[dict[str, Any]] = field(default_factory=list)
    logs: list[str] = field(default_factory=list)
    diagnosis: dict[str, Any] | None = None
    preview: dict[str, Any] | None = None
    verified: dict[str, Any] | None = None
    error: str = ""
    tokens: dict[str, Any] = field(default_factory=dict)
    started_at: float = 0.0
    max_steps: int = 12
    time_budget_s: float = 120.0
    token_budget: int = 8000
    tokens_used: int = 0
    approved: bool = False
    ask_model: bool = False


class AgentLoop:
    def __init__(self, max_steps: int = 12, time_budget_s: float = 120.0, token_budget: int = 8000) -> None:
        self.state = AgentState(max_steps=max_steps, time_budget_s=time_budget_s, token_budget=token_budget)
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True
        self.state.status = "cancelled"
        self._save()

    def start(
        self,
        text: str,
        path: str | None = None,
        output_dir: str | None = None,
        approve: bool = False,
        ask_model: bool = False,
    ) -> dict[str, Any]:
        self._cancel = False
        self.state = AgentState(
            max_steps=self.state.max_steps,
            time_budget_s=self.state.time_budget_s,
            token_budget=self.state.token_budget,
            approved=approve,
            ask_model=ask_model,
        )
        self.state.started_at = time.time()
        self.state.status = "planning"
        self.state.plan = plan_task(text, path, output_dir)
        self.state.intent = self.state.plan["intent"]
        self._log(f"intent {self.state.intent}")
        if path and Path(path).is_file():
            try:
                self.state.diagnosis = diagnose_file(path, ask_model=ask_model)
                self._record_usage((self.state.diagnosis.get("model") or {}).get("usage"))
                remember("task_context", {"last_path": path, "intent": self.state.intent})
            except Exception as exc:
                self.state.status = "failed"
                self.state.error = str(exc)
                self._log(f"diagnosis failed: {exc}")
                self._save()
                return self.snapshot()
        if approve:
            self._mark_confirmed()
        return self.resume()

    def approve(self) -> dict[str, Any]:
        self.state.approved = True
        self._mark_confirmed()
        return self.resume()

    def resume(self) -> dict[str, Any]:
        if self.state.status == "cancelled":
            self._cancel = False
        self.state.status = "running"
        steps = self.state.plan.get("steps") or []
        retries = 0
        while self.state.step_index < len(steps):
            if self._cancel:
                self.state.status = "cancelled"
                break
            if self.state.step_index >= self.state.max_steps:
                self.state.status = "failed"
                self.state.error = "max steps reached"
                break
            if time.time() - self.state.started_at > self.state.time_budget_s:
                self.state.status = "failed"
                self.state.error = "time budget exceeded"
                break
            if self.state.tokens_used > self.state.token_budget:
                self.state.status = "failed"
                self.state.error = "token budget exceeded"
                break
            step = steps[self.state.step_index]
            tool = step["tool"]
            if tool not in TOOLS:
                self.state.status = "failed"
                self.state.error = f"unknown tool: {tool}"
                break
            if TOOLS[tool].get("risk") == "high" and not self.state.approved:
                self.state.status = "awaiting_approval"
                break
            try:
                result = call_tool(tool, step.get("params") or {})
                self.state.timeline.append({"tool": tool, "ok": True, "result_keys": sorted(result)})
                if tool == "preview_repair":
                    self.state.preview = result
                if tool == "validate_repair":
                    self.state.verified = result
                    if self.state.diagnosis is not None:
                        self.state.diagnosis["verified"] = result
                self._log(f"{tool} ok")
                self.state.step_index += 1
                retries = 0
            except Exception as exc:
                retries += 1
                self.state.timeline.append({"tool": tool, "ok": False, "error": str(exc)})
                self._log(f"{tool} failed: {exc}")
                if retries > 1:
                    self.state.status = "failed"
                    self.state.error = str(exc)
                    break
        else:
            self.state.status = "completed"
            if self.state.verified:
                remember("completed_repairs", {"intent": self.state.intent, "verified": True})
        self._save()
        return self.snapshot()

    def snapshot(self) -> dict[str, Any]:
        return {
            "status": self.state.status,
            "intent": self.state.intent,
            "plan": self.state.plan,
            "step_index": self.state.step_index,
            "timeline": self.state.timeline,
            "logs": self.state.logs,
            "diagnosis": self.state.diagnosis,
            "preview": self.state.preview,
            "verified": self.state.verified,
            "error": self.state.error,
            "tokens": self.state.tokens,
            "tokens_used": self.state.tokens_used,
            "approved": self.state.approved,
            "progress": f"{self.state.step_index}/{len(self.state.plan.get('steps') or [])}",
        }

    def _mark_confirmed(self) -> None:
        for step in self.state.plan.get("steps", []):
            if step.get("risk") == "high":
                step.setdefault("params", {})["confirm"] = True

    def _record_usage(self, usage: dict[str, Any] | None) -> None:
        if not usage:
            return
        self.state.tokens = dict(usage)
        total = usage.get("total_tokens")
        if isinstance(total, int):
            self.state.tokens_used += total

    def _log(self, message: str) -> None:
        self.state.logs.append(message)

    def _save(self) -> None:
        path = home_dir() / "agent_last_run.json"
        path.write_text(json.dumps(self.snapshot(), indent=2, default=str), encoding="utf-8")


def load_last_run() -> dict[str, Any]:
    path = home_dir() / "agent_last_run.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))
