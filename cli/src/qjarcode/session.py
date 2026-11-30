"""Session: the shared controller used by both the Textual TUI and the headless CLI."""
from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from . import __version__, brain, i18n, schedule
from .agent import Agent
from .api import Api, ApiError
from .cloud import Cloud
from .config import Config, clear_token, load_memory, load_token, save_memory_item, save_token, chats_dir
from .permissions import PermissionManager, PermissionRequest
from .tools import ToolBox

EventFn = Callable[[str, Dict[str, Any]], None]


class Session:
    def __init__(self, cfg: Optional[Config] = None, on_event: Optional[EventFn] = None,
                 asker: Optional[Callable[[PermissionRequest], None]] = None, root: Optional[Path] = None):
        self.cfg = cfg or Config()
        i18n.set_lang(self.cfg.get("lang"))
        self.on_event = on_event or (lambda k, d: None)
        self.api = Api(self.cfg.get("api_base"), load_token())
        self.user: Dict[str, Any] = {}
        self.perms = PermissionManager(self.cfg.get("permission_mode"), asker=asker, mirror=self._mirror_permission,
                                       on_resolved=self._permission_resolved)
        self.cloud = Cloud(self.api, self.cfg, on_message=self._remote_message, on_permission=self._remote_permission,
                           on_task=self._remote_task, on_state=lambda v: self.on_event("online", {"online": v}))
        self.toolbox = ToolBox(root or Path.cwd(), self.perms, self._tool_event, self.api)
        self.agent = self._new_agent()
        self.transcript: List[Dict[str, Any]] = []
        self.remote_queue: List[Dict[str, Any]] = []
        self.llm_override: Optional[Callable[[List[Dict[str, str]], str], str]] = None

    # ------------------------------------------------------------ identity
    @property
    def name(self) -> str:
        return self.user.get("name") or self.cfg.get("name") or ""

    @property
    def signed_in(self) -> bool:
        return bool(self.api.token)

    def refresh_me(self) -> Dict[str, Any]:
        if not self.signed_in:
            return {}
        try:
            self.user = self.api.me()
            if self.user.get("terminal_id"):
                self.cfg.set("terminal_id", self.user["terminal_id"], save=False)
            if self.user.get("name") and not self.cfg.get("name"):
                self.cfg.set("name", self.user["name"], save=False)
            self.cfg.set("email", self.user.get("email", ""), save=False)
            self.cfg.save()
        except ApiError as e:
            if e.status == 401:
                self.logout(remote=False)
        return self.user

    def _apply_auth(self, d: Dict[str, Any]) -> Dict[str, Any]:
        tok = d.get("token") or (d.get("session") or {}).get("token")
        if not tok:
            raise ApiError(500, "no_token", "server returned no token")
        save_token(tok)
        self.api.token = tok
        self.user = d.get("user") or {}
        if self.user.get("name"):
            self.cfg.set("name", self.user["name"], save=False)
        if self.user.get("terminal_id"):
            self.cfg.set("terminal_id", self.user["terminal_id"], save=False)
        self.cfg.set("email", self.user.get("email", ""), save=False)
        self.cfg.set("device_id", str(d.get("device_id") or ""), save=False)  # login/signup return this session's device
        self.cfg.set("chat_id", "", save=False)
        self.cfg.save()
        self.agent.user_name = self.name
        self.cloud.start()
        return self.user

    def login(self, email: str, password: str, totp: str = "") -> Dict[str, Any]:
        return self._apply_auth(self.api.login(email.strip(), password, totp.strip()))

    def signup(self, email: str, password: str, name: str) -> Dict[str, Any]:
        return self._apply_auth(self.api.signup(email.strip(), password, name.strip()))

    def qr_start(self) -> Dict[str, Any]:
        return self.api.qr_start()

    def qr_poll(self, code: str) -> Optional[Dict[str, Any]]:
        d = self.api.qr_poll(code)
        st = d.get("status")
        if st == "approved" and d.get("token"):
            return self._apply_auth(d)
        if st == "expired":
            raise ApiError(410, "expired", "QR code expired")
        return None

    def logout(self, remote: bool = True) -> None:
        if remote and self.signed_in:
            try:
                self.api.logout()
            except ApiError:
                pass
        self.cloud.stop()
        clear_token()
        self.api.token = ""
        self.user = {}
        self.cfg.set("chat_id", "", save=False)
        self.cfg.set("device_id", "", save=False)
        self.cfg.save()

    def start_cloud(self) -> None:
        if self.signed_in:
            self.cloud.start()

    # ------------------------------------------------------------ agent
    def _llm(self, messages: List[Dict[str, str]], system: str) -> str:
        if self.llm_override:
            return self.llm_override(messages, system)
        msgs = list(messages)
        reply = ""
        for _attempt in range(3):
            reply = self.api.ai_chat(msgs, system=system, model=self.cfg.get("model") or "")
            if reply and reply.strip():
                return reply
            # Gemini sometimes tries native function calling (finish_reason MALFORMED_FUNCTION_CALL) → empty text.
            msgs = list(messages) + [{"role": "user", "content": (
                "(Your previous reply was empty. This API has NO native function calling. Reply in plain text; "
                "to use a tool, write the JSON object {\"tool_calls\": [{\"tool\": ..., \"args\": {...}}]} as text.)")}]
        return reply

    def _new_agent(self) -> Agent:
        return Agent(self._llm, self.toolbox, user_name=self.name, lang=i18n.get_lang(),
                     profile=self.cfg.get("profile") or "coding", on_event=self._agent_event)

    def new_chat(self) -> None:
        self.agent = self._new_agent()
        self.transcript = []
        self.cloud.new_chat()

    def ask(self, text: str, source: str = "terminal") -> str:
        self.agent.user_name = self.name
        self.agent.lang = i18n.get_lang()
        self.transcript.append({"role": "user", "content": text, "source": source, "at": time.time()})
        if source == "terminal":
            self.cloud.post("user", text)
        try:
            reply = self.agent.run(text)
        except ApiError as e:
            reply = self._api_error_text(e)
            self.on_event("status", {"agent_state": "error", "task": e.code})
            self.on_event("assistant", {"text": reply})
        self.transcript.append({"role": "assistant", "content": reply, "at": time.time()})
        self.cloud.post("assistant", reply)
        self.save_local_chat()
        return reply

    def _api_error_text(self, e: ApiError) -> str:
        tr = i18n.get_lang() == "tr"
        if e.status == 401:
            return i18n.t("not_signed_in")
        if e.status == 429:
            return "Hız sınırına ulaşıldı, biraz sonra tekrar dene." if tr else "Rate limited, try again shortly."
        if e.status == 0:
            return ("Sunucuya ulaşılamadı: " if tr else "Could not reach the server: ") + e.message
        return f"API {e.status} {e.code}: {e.message}"

    def run_brainkit_command(self, cmd: str, arg: str) -> str:
        doc = brain.command_doc(cmd)
        prompt = (f"BrainKit command /{cmd} invoked.\n\n<command_spec>\n{doc}\n</command_spec>\n\n"
                  f"User request: {arg or '(no extra arguments — apply the command to the current project)'}")
        return self.ask(prompt)

    def remember(self, key: str, value: str) -> None:
        save_memory_item(key, value)
        if self.signed_in:
            try:
                self.api.remember(key, value)
            except ApiError:
                pass

    def save_local_chat(self) -> None:
        cid = self.cfg.get("chat_id") or "local"
        p = chats_dir() / f"{cid}.json"
        try:
            p.write_text(json.dumps(self.transcript[-400:], ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass

    def export_markdown(self, path: Optional[Path] = None) -> Path:
        path = Path(path or f"qjc-chat-{datetime.now():%Y%m%d-%H%M%S}.md")
        lines = [f"# QJar~Coder chat export ({datetime.now():%Y-%m-%d %H:%M})", ""]
        for m in self.transcript:
            who = "🧑 " + (self.name or "User") if m["role"] == "user" else "🤖 QJC"
            lines += [f"### {who}", "", m["content"], ""]
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    # ------------------------------------------------------------ events → cloud
    def _tool_event(self, kind: str, data: Dict[str, Any]) -> None:
        if kind == "preview":
            self.cloud.post("event", data.get("filename", ""), "preview", data)
        elif kind == "status":
            self.cloud.set_status(data.get("agent_state", "idle"), data.get("task", ""))
        self.on_event(kind, data)

    def _agent_event(self, kind: str, data: Dict[str, Any]) -> None:
        if kind == "status":
            self.cloud.set_status(data.get("agent_state", "idle"), data.get("task", ""), data.get("progress"))
        elif kind == "tool_call":
            self.cloud.post("tool", f"{data['tool']}", "text", {"tool": data["tool"], "args": _short(data.get("args"))})
        self.on_event(kind, data)

    def _mirror_permission(self, req: PermissionRequest) -> None:
        self.cloud.post("event", req.detail, "permission", {"request_id": req.id, "action": req.action,
                                                             "command": req.command or None, "path": req.path or None,
                                                             "status": "pending"})

    def _permission_resolved(self, req: PermissionRequest) -> None:
        status = "approved" if req.decision in ("approve", "always") else "denied"
        self.cloud.post("event", f"{req.action}: {status}", "permission",
                        {"request_id": req.id, "action": req.action, "status": status, "source": req.source})
        self.on_event("permission_resolved", {"request": req})

    def _remote_permission(self, request_id: str, decision: str) -> None:
        if self.perms.resolve_remote(request_id, decision):
            self.on_event("permission_remote", {"request_id": request_id, "decision": decision})

    def _remote_message(self, m: Dict[str, Any]) -> None:
        if m.get("source", "mobile") != "mobile" or m.get("role", "user") != "user":
            return
        self.on_event("remote_message", m)

    def _remote_task(self, t: Dict[str, Any]) -> None:
        self.on_event("remote_task", t)

    def run_task(self, task: Dict[str, Any]) -> str:
        tid = str(task.get("id", ""))
        if tid and not tid.startswith("local_") and self.signed_in:
            try:
                self.api.ack_task(tid, "started")
            except ApiError:
                pass
        try:
            out = self.ask(task.get("prompt", ""), source="task")
            status = "done"
        except Exception as e:  # pragma: no cover
            out, status = str(e), "failed"
        if tid and not tid.startswith("local_") and self.signed_in:
            try:
                self.api.ack_task(tid, status, out)
            except ApiError:
                pass
        return out

    # ------------------------------------------------------------ scheduling
    def schedule(self, text: str) -> Dict[str, Any]:
        tz = "Europe/Istanbul"
        run_at, repeat, prompt = schedule.parse_schedule(text, tz=tz)
        if self.signed_in:
            try:
                t = self.api.create_task(prompt, run_at.isoformat(), repeat, tz, self.cfg.get("chat_id") or "",
                                         self.cfg.get("device_id") or "")
                t.setdefault("prompt", prompt)
                t.setdefault("run_at", run_at.isoformat())
                t["_where"] = "cloud"
                return t
            except ApiError:
                pass
        t = schedule.add_local(prompt, run_at, repeat, tz)
        t["_where"] = "local"
        return t

    def list_tasks(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        if self.signed_in:
            try:
                out += [dict(t, _where="cloud") for t in self.api.tasks()]
            except ApiError:
                pass
        out += [dict(t, _where="local") for t in schedule.local_tasks() if t.get("status") == "scheduled"]
        return out

    def due_local_tasks(self) -> List[Dict[str, Any]]:
        return schedule.due_local()

    # ------------------------------------------------------------ mobile / 2FA
    def pairing(self) -> Dict[str, Any]:
        d = self.api.pair_start()
        if not self.cfg.get("terminal_id"):
            self.refresh_me()
        d.setdefault("terminal_id", self.cfg.get("terminal_id") or self.user.get("terminal_id", ""))
        return d


def _short(v: Any, n: int = 300) -> Any:
    s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    return s if len(s) <= n else s[:n] + "…"
