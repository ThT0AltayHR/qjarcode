"""Agent loop: JSON tool-calling over the backend /ai/chat (Gemini chosen server-side)."""
from __future__ import annotations

import json
import re
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import brain, skills
from .config import load_memory
from .tools import ToolBox, tools_doc

LLM = Callable[[List[Dict[str, str]], str], str]
EventFn = Callable[[str, Dict[str, Any]], None]

HANDOFF_SCHEMA_PATH = Path(__file__).resolve().parent / "data" / "subagent_handoff_schema.json"
MAX_HISTORY_CHARS = 160_000


def handoff_schema() -> Dict[str, Any]:
    try:
        return json.loads(HANDOFF_SCHEMA_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"required": ["task_id", "role", "goal", "status", "summary", "evidence"]}


def _balanced_json_objects(text: str) -> List[str]:
    out = []
    depth = 0
    start = -1
    in_str = False
    esc = False
    for i, ch in enumerate(text):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0 and start >= 0:
                out.append(text[start:i + 1])
    return out


def parse_tool_calls(text: str) -> Tuple[List[Dict[str, Any]], str]:
    """Return (calls, say). Accepts {"tool_calls":[...]} or {"tool":..,"args":..} anywhere in the text."""
    candidates: List[str] = []
    for m in re.finditer(r"```(?:json|tool)?\s*\n(.*?)```", text, re.S):
        candidates.append(m.group(1).strip())
    candidates += _balanced_json_objects(text)
    for c in candidates:
        try:
            obj = json.loads(c)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        calls: List[Dict[str, Any]] = []
        if isinstance(obj.get("tool_calls"), list):
            for tc in obj["tool_calls"]:
                if isinstance(tc, dict) and (tc.get("tool") or tc.get("name")):
                    calls.append({"tool": tc.get("tool") or tc.get("name"),
                                  "args": tc.get("args") or tc.get("arguments") or tc.get("parameters") or {}})
        elif obj.get("tool") or (obj.get("name") and "args" in obj):
            calls.append({"tool": obj.get("tool") or obj.get("name"), "args": obj.get("args") or obj.get("arguments") or {}})
        if calls:
            for c2 in calls:
                if isinstance(c2["args"], str):
                    try:
                        c2["args"] = json.loads(c2["args"])
                    except ValueError:
                        c2["args"] = {"input": c2["args"]}
            return calls, str(obj.get("say") or "")
    return [], ""


class Agent:
    def __init__(self, llm: LLM, toolbox: ToolBox, user_name: str = "", lang: str = "tr", profile: str = "coding",
                 on_event: Optional[EventFn] = None, max_steps: int = 30, depth: int = 0, role: str = "",
                 extra_system: str = ""):
        self.llm = llm
        self.tools = toolbox
        self.user_name = user_name
        self.lang = lang
        self.profile = profile
        self.on_event = on_event or (lambda k, d: None)
        self.max_steps = max_steps
        self.depth = depth
        self.role = role
        self.extra_system = extra_system
        self.history: List[Dict[str, str]] = []
        self.cancel = threading.Event()
        if depth == 0:
            toolbox.subagent_runner = self.run_subagents

    # ------------------------------------------------------------ prompt
    def system(self, query: str = "") -> str:
        extra = f"Working directory: {self.tools.root}\n" + self.extra_system
        if self.depth > 0:
            extra += ("\nYou are a SUBAGENT with role '" + self.role + "'. Work only on your goal and write scope. "
                      "When done, reply with ONLY a JSON handoff object with keys: " +
                      ", ".join(handoff_schema().get("required", [])) + ". Status is one of completed|blocked|failed.")
        return brain.system_prompt(user_name=self.user_name, lang=self.lang, profile=self.profile,
                                   memory=load_memory(), query=query, skills_summary=skills.summary_for_prompt(),
                                   tools_doc=tools_doc() if self.depth == 0 else tools_doc().replace(
                                       "- subagent_spawn", "- (not available to subagents) subagent_spawn"),
                                   extra=extra)

    def _trim(self) -> None:
        total = sum(len(m["content"]) for m in self.history)
        i = 0
        while total > MAX_HISTORY_CHARS and i < len(self.history) - 4:
            m = self.history[i]
            if len(m["content"]) > 600:
                total -= len(m["content"]) - 300
                m["content"] = m["content"][:300] + "\n…[older content trimmed]"
            i += 1

    # ------------------------------------------------------------ loop
    def run(self, user_text: str) -> str:
        self.cancel.clear()
        self.history.append({"role": "user", "content": user_text})
        system = self.system(user_text)
        final = ""
        for step in range(self.max_steps):
            if self.cancel.is_set():
                final = "(iptal edildi)" if self.lang == "tr" else "(cancelled)"
                break
            self.on_event("status", {"agent_state": "think", "task": user_text[:80], "progress": step})
            self._trim()
            reply = self.llm(list(self.history), system) or ""
            calls, say = parse_tool_calls(reply)
            if not calls:
                final = reply.strip()
                self.history.append({"role": "assistant", "content": final})
                break
            self.history.append({"role": "assistant", "content": reply})
            if say:
                self.on_event("say", {"text": say})
            results = []
            for c in calls[:8]:
                name = str(c["tool"])
                args = c["args"] if isinstance(c["args"], dict) else {}
                state = "write" if name in ("write_file", "edit_file") else "run" if name in (
                    "run_command", "run_python", "git") else "think"
                self.on_event("status", {"agent_state": state, "task": f"{name}", "progress": step})
                self.on_event("tool_call", {"tool": name, "args": args})
                if name == "subagent_spawn" and self.depth > 0:
                    out = "ERROR: subagents cannot spawn subagents"
                else:
                    out = self.tools.call(name, args)
                ok = not out.startswith(("ERROR", "DENIED")) and not out.startswith("exit code") or out.startswith("exit code 0")
                if out.startswith("ERROR") or (out.startswith("exit code") and not out.startswith("exit code 0")):
                    self.on_event("status", {"agent_state": "error", "task": name})
                self.on_event("tool_result", {"tool": name, "result": out, "ok": ok})
                results.append(f"### TOOL_RESULT {name}\n{out}")
            self.history.append({"role": "user", "content": "\n\n".join(results) +
                                 "\n\n(Continue. Call more tools if needed, otherwise give the final answer.)"})
        else:
            final = ("Adım sınırına ulaştım; şu ana kadarki ilerleme yukarıda." if self.lang == "tr"
                     else "Reached the step limit; progress so far is above.")
        self.on_event("status", {"agent_state": "success", "task": user_text[:80]})
        self.on_event("assistant", {"text": final})
        return final

    # ------------------------------------------------------------ subagents
    def run_subagents(self, tasks: List[Dict[str, Any]]) -> str:
        if not isinstance(tasks, list) or not tasks:
            return "ERROR: tasks must be a non-empty list"
        tasks = tasks[:6]
        req = handoff_schema().get("required", [])

        def work(i: int, t: Dict[str, Any]) -> Dict[str, Any]:
            task_id = t.get("task_id") or f"sub-{i + 1}-{uuid.uuid4().hex[:6]}"
            role = str(t.get("role") or f"worker-{i + 1}")
            self.on_event("subagent", {"task_id": task_id, "role": role, "status": "running", "goal": t.get("goal", "")})
            child = Agent(self.llm, ToolBox(self.tools.root, self.tools.perms, self.tools.on_event, self.tools.api),
                          self.user_name, self.lang, self.profile, self.on_event, max_steps=15, depth=1, role=role)
            brief = json.dumps({"task_id": task_id, "role": role, "goal": t.get("goal", ""),
                                "context_refs": t.get("context_refs", []), "write_scope": t.get("write_scope", []),
                                "constraints": t.get("constraints", []),
                                "acceptance_criteria": t.get("acceptance_criteria", [])}, ensure_ascii=False)
            try:
                text = child.run("Subagent assignment:\n" + brief)
                calls_free = _balanced_json_objects(text)
                handoff: Dict[str, Any] = {}
                for c in reversed(calls_free):
                    try:
                        handoff = json.loads(c)
                        break
                    except ValueError:
                        continue
                if not handoff:
                    handoff = {"summary": text}
            except Exception as e:
                handoff = {"status": "failed", "summary": f"{type(e).__name__}: {e}"}
            base = {"task_id": task_id, "role": role, "goal": t.get("goal", ""), "context_refs": t.get("context_refs", []),
                    "allowed_tools": t.get("allowed_tools", ["all"]), "write_scope": t.get("write_scope", []),
                    "constraints": t.get("constraints", []), "acceptance_criteria": t.get("acceptance_criteria", []),
                    "status": "completed", "summary": "", "evidence": [], "risks": [], "open_questions": []}
            base.update({k: v for k, v in handoff.items() if k in base or k in req})
            if base["status"] not in ("queued", "running", "blocked", "completed", "failed", "cancelled"):
                base["status"] = "completed"
            self.on_event("subagent", {"task_id": task_id, "role": role, "status": base["status"]})
            return base

        with ThreadPoolExecutor(max_workers=min(4, len(tasks))) as ex:
            results = list(ex.map(lambda it: work(*it), enumerate(tasks)))
        return json.dumps({"handoffs": results}, ensure_ascii=False, indent=1)
