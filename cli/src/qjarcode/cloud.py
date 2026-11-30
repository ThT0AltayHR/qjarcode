"""Cloud sync: chat mirroring, heartbeat (20 s) and the remote-control inbox poller (2 s)."""
from __future__ import annotations

import os
import queue
import threading
import time
from typing import Any, Callable, Dict, List, Optional

from .api import Api, ApiError
from .config import Config


class Cloud:
    def __init__(self, api: Api, cfg: Config,
                 on_message: Optional[Callable[[Dict[str, Any]], None]] = None,
                 on_permission: Optional[Callable[[str, str], None]] = None,
                 on_task: Optional[Callable[[Dict[str, Any]], None]] = None,
                 on_state: Optional[Callable[[bool], None]] = None,
                 poll_interval: float = 2.0, heartbeat_interval: float = 20.0):
        self.api = api
        self.cfg = cfg
        self.on_message = on_message
        self.on_permission = on_permission
        self.on_task = on_task
        self.on_state = on_state
        self.poll_interval = poll_interval
        self.heartbeat_interval = heartbeat_interval
        self.online = False
        self.status = "idle"
        self.cursor = 0
        self._stop = threading.Event()
        self._out: "queue.Queue[tuple]" = queue.Queue()
        self._threads: List[threading.Thread] = []
        self._seen_tasks: set = set()
        self._seen_msgs: set = set()
        self._hb_lock = threading.Lock()

    @property
    def signed_in(self) -> bool:
        return bool(self.api.token)

    @property
    def device_id(self) -> str:
        return str(self.cfg.get("device_id") or "")

    @property
    def chat_id(self) -> str:
        return str(self.cfg.get("chat_id") or "")

    # ------------------------------------------------------------ lifecycle
    def start(self) -> None:
        if not self.signed_in or self._threads:
            return
        self._stop.clear()
        for target in (self._heartbeat_loop, self._inbox_loop, self._sender_loop):
            t = threading.Thread(target=target, daemon=True, name=target.__name__)
            t.start()
            self._threads.append(t)

    def stop(self) -> None:
        self._stop.set()
        self._out.put(("stop",))
        self._threads = []

    def _set_online(self, v: bool) -> None:
        if v != self.online:
            self.online = v
            if self.on_state:
                try:
                    self.on_state(v)
                except Exception:
                    pass

    def heartbeat_once(self) -> None:
        with self._hb_lock:  # one device registration even when several threads race at startup
            self._heartbeat_locked()

    def _heartbeat_locked(self) -> None:
        try:
            r = self.api.heartbeat(self.device_id, os.getcwd(), self.status)
            did = str((r or {}).get("device_id") or (r or {}).get("id") or "")
            if did and did != self.device_id:
                self.cfg.set("device_id", did)
            self._set_online(True)
        except ApiError:
            self._set_online(False)

    def _heartbeat_loop(self) -> None:
        while not self._stop.is_set():
            self.heartbeat_once()
            self._stop.wait(self.heartbeat_interval)

    def poll_once(self) -> int:
        if not self.device_id:
            self.heartbeat_once()
        d = self.api.inbox(self.device_id, self.cursor)
        n = 0
        for m in d.get("messages") or []:
            key = m.get("id") or m.get("seq")
            if key in self._seen_msgs:
                continue
            self._seen_msgs.add(key)
            try:
                self.cursor = max(self.cursor, int(m.get("seq") or 0))
            except (TypeError, ValueError):
                pass
            n += 1
            if self.on_message:
                self.on_message(m)
        for p in d.get("permissions") or d.get("decisions") or []:
            rid = p.get("request_id") or p.get("id")
            dec = p.get("decision") or p.get("status")
            if rid and dec and self.on_permission:
                n += 1
                self.on_permission(str(rid), str(dec))
        for t in d.get("tasks") or []:
            tid = t.get("id")
            if tid in self._seen_tasks:
                continue
            self._seen_tasks.add(tid)
            n += 1
            if self.on_task:
                self.on_task(t)
        cur = d.get("cursor") or d.get("after") or d.get("seq")
        try:
            if cur is not None:
                self.cursor = max(self.cursor, int(cur))
        except (TypeError, ValueError):
            pass
        return n

    def _inbox_loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.poll_once()
                self._set_online(True)
            except ApiError:
                self._set_online(False)
            except Exception:
                pass
            self._stop.wait(self.poll_interval)

    # ------------------------------------------------------------ outgoing (non-blocking)
    def ensure_chat(self, title: str = "Terminal sohbeti") -> str:
        if self.chat_id or not self.signed_in:
            return self.chat_id
        if not self.device_id:
            self.heartbeat_once()  # chats must be bound to this terminal so phone messages reach /inbox
        try:
            c = self.api.create_chat(title[:80], self.device_id)
            cid = str(c.get("id") or "")
            if cid:
                self.cfg.set("chat_id", cid)
            return cid
        except ApiError:
            return ""

    def new_chat(self) -> None:
        self.cfg.set("chat_id", "")

    def post(self, role: str, content: str, kind: str = "text", meta: Optional[Dict[str, Any]] = None,
             sync: bool = False) -> Optional[Dict[str, Any]]:
        if not self.signed_in:
            return None
        if sync:
            return self._post_now(role, content, kind, meta)
        self._out.put(("msg", role, content, kind, meta))
        return None

    def _post_now(self, role: str, content: str, kind: str, meta: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        cid = self.ensure_chat(content[:60] if role == "user" else "Terminal sohbeti")
        if not cid:
            return None
        try:
            return self.api.post_message(cid, role, content, kind, meta)
        except ApiError:
            return None

    def _sender_loop(self) -> None:
        while not self._stop.is_set():
            item = self._out.get()
            try:
                if item[0] == "stop":
                    break
                if item[0] == "msg":
                    self._post_now(*item[1:])
            finally:
                self._out.task_done()

    def flush(self, timeout: float = 5.0) -> None:
        end = time.time() + timeout
        while self._out.unfinished_tasks and time.time() < end:
            time.sleep(0.05)

    def set_status(self, state: str, task: str = "", progress: Any = None) -> None:
        self.status = state
        self.post("event", task or state, "status", {"agent_state": state, "task": task, "progress": progress})
