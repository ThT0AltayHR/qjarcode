"""Thin, dependency-free client for the QJC backend REST API (stdlib urllib only).

Responses are unwrapped tolerantly so the client keeps working if the backend wraps
lists (``{"chats": [...]}``) or returns them bare (``[...]``).
"""
from __future__ import annotations

import json
import platform
import socket
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Iterator, List, Optional

from . import __version__


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(f"{status} {code}: {message}")
        self.status = status
        self.code = code
        self.message = message


def device_name() -> str:
    try:
        host = socket.gethostname()
    except Exception:
        host = "terminal"
    return f"{host} ({platform.system() or 'OS'})"


def unwrap_list(d: Any, *keys: str) -> List[Any]:
    if isinstance(d, list):
        return d
    if isinstance(d, dict):
        for k in keys + ("items", "data", "results"):
            v = d.get(k)
            if isinstance(v, list):
                return v
    return []


def unwrap_obj(d: Any, *keys: str) -> Dict[str, Any]:
    if isinstance(d, dict):
        for k in keys:
            v = d.get(k)
            if isinstance(v, dict):
                return v
        return d
    return {}


def extract_text(d: Any) -> str:
    """Pull assistant text out of whatever shape /ai/chat returns."""
    if isinstance(d, str):
        return d
    if not isinstance(d, dict):
        return ""
    for k in ("text", "content", "reply", "output", "response", "answer"):
        v = d.get(k)
        if isinstance(v, str):
            return v
    msg = d.get("message")
    if isinstance(msg, dict) and isinstance(msg.get("content"), str):
        return msg["content"]
    if isinstance(msg, str):
        return msg
    ch = d.get("choices")
    if isinstance(ch, list) and ch:
        c0 = ch[0]
        if isinstance(c0, dict):
            m = c0.get("message") or {}
            if isinstance(m, dict) and isinstance(m.get("content"), str):
                return m["content"]
            if isinstance(c0.get("text"), str):
                return c0["text"]
    cands = d.get("candidates")
    if isinstance(cands, list) and cands:
        parts = ((cands[0] or {}).get("content") or {}).get("parts") or []
        return "".join(p.get("text", "") for p in parts if isinstance(p, dict))
    data = d.get("data")
    if isinstance(data, dict):
        return extract_text(data)
    return ""


class Api:
    def __init__(self, base: str, token: str = "", timeout: float = 60.0):
        self.base = base.rstrip("/")
        self.token = token
        self.timeout = timeout

    # ------------------------------------------------------------ core
    def _headers(self, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        h = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": f"qjarcode-cli/{__version__} ({platform.system()})",
        }
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        if extra:
            h.update(extra)
        return h

    def request(self, method: str, path: str, body: Any = None, params: Optional[Dict[str, Any]] = None,
                timeout: Optional[float] = None) -> Any:
        url = self.base + path
        if params:
            q = {k: v for k, v in params.items() if v is not None and v != ""}
            if q:
                url += ("&" if "?" in url else "?") + urllib.parse.urlencode(q)
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers=self._headers())
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as r:
                raw = r.read()
                if not raw:
                    return {}
                try:
                    return json.loads(raw.decode("utf-8"))
                except ValueError:
                    return {"text": raw.decode("utf-8", "replace")}
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            code, msg = "http_error", raw[:300] or e.reason
            try:
                j = json.loads(raw)
                err = j.get("error", j)
                if isinstance(err, dict):
                    code = err.get("code", code)
                    msg = err.get("message", msg)
                elif isinstance(err, str):
                    code, msg = err, j.get("message", err)
            except ValueError:
                pass
            raise ApiError(e.code, str(code), str(msg))
        except (urllib.error.URLError, socket.timeout, ConnectionError, OSError) as e:
            raise ApiError(0, "network", str(getattr(e, "reason", e)))

    def get(self, path: str, **params: Any) -> Any:
        return self.request("GET", path, params=params or None)

    def post(self, path: str, body: Any = None) -> Any:
        return self.request("POST", path, body if body is not None else {})

    def patch(self, path: str, body: Any) -> Any:
        return self.request("PATCH", path, body)

    def delete(self, path: str) -> Any:
        return self.request("DELETE", path)

    # ------------------------------------------------------------ auth
    def signup(self, email: str, password: str, name: str) -> Dict[str, Any]:
        return self.post("/auth/signup", {"email": email, "password": password, "name": name,
                                          "client": "cli", "device_name": device_name()})

    def login(self, email: str, password: str, totp: str = "") -> Dict[str, Any]:
        body: Dict[str, Any] = {"email": email, "password": password, "client": "cli", "device_name": device_name()}
        if totp:
            body["totp"] = totp
        return self.post("/auth/login", body)

    def logout(self) -> Any:
        return self.post("/auth/logout")

    def me(self) -> Dict[str, Any]:
        return unwrap_obj(self.get("/me"), "user")

    def update_me(self, **fields: Any) -> Any:
        return self.patch("/me", fields)

    def qr_start(self) -> Dict[str, Any]:
        return self.post("/auth/qr/start", {"client": "cli", "device_name": device_name()})

    def qr_poll(self, code: str) -> Dict[str, Any]:
        return self.get("/auth/qr/poll", c=code)

    def totp_setup(self) -> Dict[str, Any]:
        return self.post("/auth/totp/setup")

    def totp_enable(self, code: str) -> Any:
        return self.post("/auth/totp/enable", {"code": code})

    def totp_disable(self, code: str) -> Any:
        return self.post("/auth/totp/disable", {"code": code})

    def pair_start(self) -> Dict[str, Any]:
        return self.post("/devices/pair/start", {"device_name": device_name()})

    def devices(self) -> List[Any]:
        return unwrap_list(self.get("/devices"), "devices")

    def heartbeat(self, device_id: str = "", cwd: str = "", status: str = "idle") -> Dict[str, Any]:
        return self.post("/devices/heartbeat", {"device_id": device_id or None, "cwd": cwd, "status": status})

    # ------------------------------------------------------------ chats
    def chats(self) -> List[Any]:
        return unwrap_list(self.get("/chats"), "chats")

    def create_chat(self, title: str, device_id: str = "") -> Dict[str, Any]:
        return unwrap_obj(self.post("/chats", {"title": title, "origin": "terminal", "device_id": device_id or None}), "chat")

    def rename_chat(self, chat_id: str, title: str) -> Any:
        return self.patch(f"/chats/{chat_id}", {"title": title})

    def messages(self, chat_id: str, after: int = 0) -> List[Any]:
        return unwrap_list(self.get(f"/chats/{chat_id}/messages", after=after), "messages")

    def post_message(self, chat_id: str, role: str, content: str, kind: str = "text",
                     meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return unwrap_obj(self.post(f"/chats/{chat_id}/messages", {
            "role": role, "content": content, "kind": kind, "meta": meta or {}, "source": "terminal"}), "message")

    def inbox(self, device_id: str, after: int = 0) -> Dict[str, Any]:
        d = self.get("/inbox", device_id=device_id, after=after)
        if isinstance(d, list):
            return {"messages": d, "permissions": [], "tasks": [], "cursor": after}
        return d if isinstance(d, dict) else {}

    def permission_decide(self, request_id: str, decision: str) -> Any:
        return self.post(f"/permissions/{request_id}", {"decision": decision})

    # ------------------------------------------------------------ tasks / memory
    def tasks(self) -> List[Any]:
        return unwrap_list(self.get("/tasks"), "tasks")

    def create_task(self, prompt: str, run_at: str, repeat: str = "none", timezone: str = "Europe/Istanbul",
                    chat_id: str = "", device_id: str = "") -> Dict[str, Any]:
        return unwrap_obj(self.post("/tasks", {"prompt": prompt, "run_at": run_at, "repeat": repeat,
                                              "timezone": timezone, "chat_id": chat_id or None,
                                              "device_id": device_id or None}), "task")

    def delete_task(self, task_id: str) -> Any:
        return self.delete(f"/tasks/{task_id}")

    def ack_task(self, task_id: str, status: str, result: str = "") -> Any:
        return self.post(f"/tasks/{task_id}/ack", {"status": status, "result": result[:4000]})

    def memory(self) -> List[Any]:
        return unwrap_list(self.get("/memory"), "memory", "items")

    def remember(self, key: str, value: str) -> Any:
        return self.post("/memory", {"key": key, "value": value})

    def notifications(self, after: Any = None) -> List[Any]:
        return unwrap_list(self.get("/notifications", after=after), "notifications")

    # ------------------------------------------------------------ AI
    def ai_chat(self, messages: List[Dict[str, str]], system: str = "", model: str = "",
                temperature: Optional[float] = None) -> str:
        body: Dict[str, Any] = {"messages": messages, "stream": False}
        if system:
            body["system"] = system
        if model:
            body["model"] = model
        if temperature is not None:
            body["temperature"] = temperature
        d = self.request("POST", "/ai/chat", body, timeout=180)
        return extract_text(d)

    def ai_chat_stream(self, messages: List[Dict[str, str]], system: str = "", model: str = "") -> Iterator[str]:
        body: Dict[str, Any] = {"messages": messages, "stream": True}
        if system:
            body["system"] = system
        if model:
            body["model"] = model
        req = urllib.request.Request(self.base + "/ai/chat", data=json.dumps(body).encode(), method="POST",
                                     headers=self._headers({"Accept": "text/event-stream"}))
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                ctype = r.headers.get("Content-Type", "")
                if "event-stream" not in ctype:
                    raw = r.read().decode("utf-8", "replace")
                    try:
                        yield extract_text(json.loads(raw))
                    except ValueError:
                        yield raw
                    return
                for line in r:
                    s = line.decode("utf-8", "replace").strip()
                    if not s.startswith("data:"):
                        continue
                    payload = s[5:].strip()
                    if payload == "[DONE]":
                        break
                    try:
                        j = json.loads(payload)
                    except ValueError:
                        continue
                    if isinstance(j, dict) and "delta" in j:
                        yield str(j["delta"])
                    else:
                        yield extract_text(j)
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            raise ApiError(e.code, "http_error", raw[:300])
        except (urllib.error.URLError, OSError) as e:
            raise ApiError(0, "network", str(e))

    def ai_model(self) -> Dict[str, Any]:
        return self.get("/ai/model")

    # ------------------------------------------------------------ public content
    def skills(self) -> List[Any]:
        return unwrap_list(self.get("/skills"), "skills")

    def skill(self, slug: str) -> str:
        d = self.get(f"/skills/{slug}")
        if isinstance(d, dict):
            for k in ("body", "markdown", "content", "text"):
                if isinstance(d.get(k), str):
                    return d[k]
            sk = d.get("skill")
            if isinstance(sk, dict):
                for k in ("body", "markdown", "content"):
                    if isinstance(sk.get(k), str):
                        return sk[k]
        return d if isinstance(d, str) else json.dumps(d, ensure_ascii=False)

    def brain_releases(self) -> Any:
        return self.get("/brain/releases")

    def release_latest(self) -> Dict[str, Any]:
        return self.get("/release/latest")
