"""In-memory mock of the QJC backend API (SPEC.md contract) for end-to-end tests.

Run standalone:  python tests/mock_server.py 8787   → http://127.0.0.1:8787/api
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import struct
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

CROCK = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def totp_code(secret_b32: str, t: Optional[float] = None, step: int = 30) -> str:
    key = base64.b32decode(secret_b32 + "=" * (-len(secret_b32) % 8))
    counter = int((t or time.time()) // step)
    h = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    o = h[-1] & 15
    return str((struct.unpack(">I", h[o:o + 4])[0] & 0x7FFFFFFF) % 1_000_000).zfill(6)


class State:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.users: Dict[str, Dict[str, Any]] = {}
        self.sessions: Dict[str, Dict[str, Any]] = {}
        self.devices: Dict[str, Dict[str, Any]] = {}
        self.chats: Dict[str, Dict[str, Any]] = {}
        self.messages: List[Dict[str, Any]] = []
        self.seq = 0
        self.tasks: Dict[str, Dict[str, Any]] = {}
        self.memory: Dict[str, Dict[str, str]] = {}
        self.qr: Dict[str, Dict[str, Any]] = {}
        self.pins: Dict[str, Dict[str, Any]] = {}
        self.permissions: Dict[str, Dict[str, Any]] = {}
        self.decided: List[Dict[str, Any]] = []
        self.ai_script: List[str] = []
        self.ai_handler: Optional[Callable[[Dict[str, Any]], str]] = None
        self.ai_calls: List[Dict[str, Any]] = []
        self.cli_latest = "1.0.0"
        self.pypi_latest = "1.0.0"
        self.skills = [{"id": "s1", "slug": "web-test", "title": "Web Test", "category": "testing",
                        "summary": "Test a web app", "version": "1", "source": "community"}]


S = State()


def _id(prefix: str) -> str:
    return prefix + secrets.token_hex(6)


class Handler(BaseHTTPRequestHandler):
    server_version = "qjc-mock/1"

    def log_message(self, *a: Any) -> None:  # silence
        pass

    # ------------------------------------------------------------ utils
    def _send(self, code: int, obj: Any) -> None:
        raw = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _err(self, code: int, c: str, msg: str = "") -> None:
        self._send(code, {"error": {"code": c, "message": msg or c}})

    def _body(self) -> Dict[str, Any]:
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n))
        except ValueError:
            return {}

    def _user(self) -> Optional[Dict[str, Any]]:
        a = self.headers.get("Authorization", "")
        if a.startswith("Bearer "):
            s = S.sessions.get(a[7:])
            if s:
                s["last_seen"] = time.time()
                return S.users.get(s["email"])
        return None

    def _new_session(self, user: Dict[str, Any], client: str = "cli", device: str = "") -> str:
        tok = secrets.token_hex(32)
        S.sessions[tok] = {"email": user["email"], "client": client, "device_name": device, "id": _id("ses_"),
                           "last_seen": time.time()}
        return tok

    @staticmethod
    def _pub(u: Dict[str, Any]) -> Dict[str, Any]:
        return {k: u[k] for k in ("id", "email", "name", "terminal_id", "totp_enabled", "created_at", "prefs")}

    def _add_msg(self, user, chat_id, role, content, kind="text", meta=None, source="terminal") -> Dict[str, Any]:
        S.seq += 1
        m = {"seq": S.seq, "id": _id("msg_"), "chat_id": chat_id, "user_id": user["id"], "role": role, "content": content,
             "kind": kind, "meta": meta or {}, "created_at": time.time(), "source": source}
        S.messages.append(m)
        S.chats[chat_id]["updated_at"] = time.time()
        S.chats[chat_id]["last_message"] = content[:120]
        if kind == "permission" and (meta or {}).get("request_id"):
            S.permissions.setdefault(meta["request_id"], {"user_id": user["id"], "chat_id": chat_id, **meta})
        return m

    # ------------------------------------------------------------ routing
    def do_GET(self) -> None:
        self._route("GET")

    def do_POST(self) -> None:
        self._route("POST")

    def do_PATCH(self) -> None:
        self._route("PATCH")

    def do_DELETE(self) -> None:
        self._route("DELETE")

    def _route(self, method: str) -> None:
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        path = u.path
        with S.lock:
            try:
                self._dispatch(method, path, q)
            except Exception as e:  # pragma: no cover
                self._err(500, "internal", str(e))

    def _dispatch(self, method: str, path: str, q: Dict[str, str]) -> None:
        if path == "/pypi/qjarcode/json":
            return self._send(200, {"info": {"version": S.pypi_latest}})
        if not path.startswith("/api"):
            return self._err(404, "not_found")
        p = path[4:]
        b = self._body() if method in ("POST", "PATCH") else {}
        # ---------------- public
        if p == "/release/latest":
            return self._send(200, {"cli_version": S.cli_latest, "apk_version": "1.0.0", "pypi_url": "https://pypi.org/project/qjarcode/",
                                    "github_url": "https://github.com/ThT0AltayHR/qjarcode"})
        if p == "/release/check":
            from qjarcode.updater import is_newer

            cur = q.get("version", "0")
            return self._send(200, {"update_available": is_newer(S.cli_latest, cur), "mandatory": False,
                                    "latest": S.cli_latest, "changelog_tr": "Yeni özellikler"})
        if p == "/skills":
            return self._send(200, {"skills": S.skills})
        if p.startswith("/skills/"):
            slug = p.split("/")[2]
            return self._send(200, {"slug": slug, "body": f"# {slug}\n\nMock skill body."})
        if p == "/brain/releases":
            return self._send(200, {"assets": []})
        if p == "/auth/signup" and method == "POST":
            email = str(b.get("email", "")).lower()
            if not re.match(r"^[^@\s]+@[^@\s]+$", email) or len(str(b.get("password", ""))) < 8:
                return self._err(400, "invalid", "invalid email or password")
            if email in S.users:
                return self._err(409, "email_taken")
            tid = "QJC-" + "".join(secrets.choice(CROCK) for _ in range(4)) + "-" + "".join(secrets.choice(CROCK) for _ in range(4))
            user = {"id": _id("usr_"), "email": email, "name": b.get("name") or email.split("@")[0], "terminal_id": tid,
                    "totp_enabled": False, "created_at": time.time(), "prefs": {}, "password": b["password"], "totp_secret": ""}
            S.users[email] = user
            return self._send(200, {"token": self._new_session(user, b.get("client", "cli"), b.get("device_name", "")), "user": self._pub(user)})
        if p == "/auth/login" and method == "POST":
            user = S.users.get(str(b.get("email", "")).lower())
            if not user or user["password"] != b.get("password"):
                return self._err(401, "invalid_credentials", "wrong email or password")
            if user["totp_enabled"]:
                if not b.get("totp"):
                    return self._err(401, "totp_required", "2FA code required")
                if b["totp"] != totp_code(user["totp_secret"]):
                    return self._err(401, "totp_invalid")
            return self._send(200, {"token": self._new_session(user, b.get("client", "cli"), b.get("device_name", "")), "user": self._pub(user)})
        if p == "/auth/qr/start" and method == "POST":
            code = secrets.token_urlsafe(8)
            S.qr[code] = {"status": "pending", "expires": time.time() + 300}
            return self._send(200, {"code": code, "qr_payload": f"qjarcode://login?c={code}", "expires_in": 300})
        if p == "/auth/qr/poll":
            r = S.qr.get(q.get("c", ""))
            if not r:
                return self._err(404, "not_found")
            if r["status"] == "approved":
                user = S.users[r["email"]]
                r["status"] = "consumed"
                return self._send(200, {"status": "approved", "token": self._new_session(user), "user": self._pub(user)})
            return self._send(200, {"status": "expired" if time.time() > r["expires"] else "pending"})
        # ---------------- authenticated
        user = self._user()
        if user is None:
            return self._err(401, "unauthorized", "sign in required")
        if p == "/auth/logout":
            tok = self.headers["Authorization"][7:]
            S.sessions.pop(tok, None)
            return self._send(200, {"ok": True})
        if p == "/me":
            if method == "PATCH":
                if "name" in b:
                    user["name"] = b["name"]
                if "prefs" in b:
                    user["prefs"] = b["prefs"]
            return self._send(200, {"user": self._pub(user)})
        if p == "/auth/qr/approve":
            r = S.qr.get(b.get("code", ""))
            if not r:
                return self._err(404, "not_found")
            r.update(status="approved", email=user["email"])
            return self._send(200, {"ok": True})
        if p == "/auth/totp/setup":
            user["totp_secret"] = base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")
            uri = f"otpauth://totp/QJarCode:{user['email']}?secret={user['totp_secret']}&issuer=QJarCode&digits=6&period=30"
            return self._send(200, {"secret": user["totp_secret"], "otpauth_uri": uri})
        if p == "/auth/totp/enable":
            if b.get("code") != totp_code(user["totp_secret"]):
                return self._err(400, "totp_invalid", "invalid code")
            user["totp_enabled"] = True
            return self._send(200, {"ok": True})
        if p == "/auth/totp/disable":
            user["totp_enabled"] = False
            return self._send(200, {"ok": True})
        if p == "/devices/pair/start":
            pin = "".join(secrets.choice("0123456789") for _ in range(6))
            S.pins[pin] = {"email": user["email"], "expires": time.time() + 600}
            return self._send(200, {"pin": pin, "expires_in": 600, "terminal_id": user["terminal_id"]})
        if p == "/devices/heartbeat":
            did = b.get("device_id") or _id("dev_")
            S.devices[did] = {"id": did, "user_id": user["id"], "cwd": b.get("cwd"), "status": b.get("status"), "last_seen": time.time()}
            return self._send(200, {"device_id": did})
        if p == "/devices":
            return self._send(200, {"devices": [dict(d, online=time.time() - d["last_seen"] < 60) for d in S.devices.values() if d["user_id"] == user["id"]]})
        if p == "/chats":
            if method == "POST":
                cid = _id("chat_")
                S.chats[cid] = {"id": cid, "user_id": user["id"], "title": b.get("title", "Sohbet"), "origin": b.get("origin", "terminal"),
                                "device_id": b.get("device_id"), "updated_at": time.time(), "last_message": ""}
                return self._send(200, {"chat": S.chats[cid]})
            return self._send(200, {"chats": [c for c in S.chats.values() if c["user_id"] == user["id"]]})
        m = re.match(r"^/chats/([^/]+)(/messages)?$", p)
        if m:
            c = S.chats.get(m.group(1))
            if not c or c["user_id"] != user["id"]:
                return self._err(404, "not_found")
            if m.group(2):
                if method == "POST":
                    msg = self._add_msg(user, c["id"], b.get("role", "user"), b.get("content", ""), b.get("kind", "text"),
                                        b.get("meta"), b.get("source", "terminal"))
                    return self._send(200, {"message": msg})
                after = int(q.get("after", 0) or 0)
                return self._send(200, {"messages": [x for x in S.messages if x["chat_id"] == c["id"] and x["seq"] > after]})
            if method == "PATCH":
                c["title"] = b.get("title", c["title"])
            if method == "DELETE":
                S.chats.pop(c["id"], None)
                return self._send(200, {"ok": True})
            return self._send(200, {"chat": c})
        if p == "/inbox":
            did = q.get("device_id", "")
            after = int(q.get("after", 0) or 0)
            mine = {cid for cid, c in S.chats.items() if c["user_id"] == user["id"] and (c.get("device_id") in (did, None, ""))}
            if after <= 0:  # like the real Worker: first poll only establishes the cursor (no replay)
                msgs, perms = [], []
                after = S.seq
            else:
                msgs = [x for x in S.messages if x["chat_id"] in mine and x["seq"] > after and x["source"] == "mobile" and x["role"] == "user"]
                perms = [d for d in S.decided if d["user_id"] == user["id"] and not d.get("delivered")]
            for d in perms:
                d["delivered"] = True
            now = time.time()
            due = []
            for t in S.tasks.values():
                if t["user_id"] == user["id"] and t["status"] == "scheduled" and t["_due"] <= now:
                    t["status"] = "delivered"
                    due.append({k: v for k, v in t.items() if not k.startswith("_")})
            cursor = max([after] + [x["seq"] for x in msgs])
            return self._send(200, {"cursor": cursor, "messages": msgs,
                                    "permissions": [{"request_id": d["request_id"], "decision": d["decision"]} for d in perms], "tasks": due})
        m = re.match(r"^/permissions/([^/]+)$", p)
        if m and method == "POST":
            S.seq += 1
            S.decided.append({"user_id": user["id"], "request_id": m.group(1), "decision": b.get("decision", "deny")})
            if m.group(1) in S.permissions:
                S.permissions[m.group(1)]["status"] = "approved" if b.get("decision") == "approve" else "denied"
            return self._send(200, {"ok": True})
        if p == "/tasks":
            if method == "POST":
                from datetime import datetime

                tid = _id("task_")
                due = datetime.fromisoformat(b["run_at"]).timestamp()
                S.tasks[tid] = {"id": tid, "user_id": user["id"], "prompt": b.get("prompt"), "run_at": b["run_at"],
                                "repeat": b.get("repeat", "none"), "timezone": b.get("timezone"), "chat_id": b.get("chat_id"),
                                "device_id": b.get("device_id"), "status": "scheduled", "_due": due}
                return self._send(200, {"task": {k: v for k, v in S.tasks[tid].items() if not k.startswith("_")}})
            return self._send(200, {"tasks": [{k: v for k, v in t.items() if not k.startswith("_")} for t in S.tasks.values() if t["user_id"] == user["id"]]})
        m = re.match(r"^/tasks/([^/]+)(/ack)?$", p)
        if m:
            t = S.tasks.get(m.group(1))
            if not t:
                return self._err(404, "not_found")
            if m.group(2):
                t["status"] = b.get("status")
                t["result"] = b.get("result")
            elif method == "DELETE":
                S.tasks.pop(t["id"])
            return self._send(200, {"ok": True})
        if p == "/memory":
            if method == "POST":
                S.memory.setdefault(user["id"], {})[b["key"]] = b["value"]
            return self._send(200, {"memory": [{"key": k, "value": v} for k, v in S.memory.get(user["id"], {}).items()]})
        if p == "/notifications":
            return self._send(200, {"notifications": []})
        if p == "/ai/model":
            return self._send(200, {"active_model": "gemini-3.5-flash-lite", "default_model": "gemini-3.5-flash-lite"})
        if p == "/ai/chat" and method == "POST":
            S.ai_calls.append(b)
            if S.ai_handler:
                text = S.ai_handler(b)
            elif S.ai_script:
                text = S.ai_script.pop(0)
            else:
                last = b["messages"][-1]["content"] if b.get("messages") else ""
                text = f"Mock yanıt: {last[:200]}"
            if b.get("stream"):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for i in range(0, len(text), 8):
                    self.wfile.write(f"data: {json.dumps({'delta': text[i:i + 8]})}\n\n".encode())
                self.wfile.write(b"data: [DONE]\n\n")
                return
            return self._send(200, {"text": text, "model": "gemini-3.5-flash-lite"})
        return self._err(404, "not_found", p)


class MockServer:
    def __init__(self, port: int = 0):
        global S
        S = State()
        self.state = S
        self.httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.port = self.httpd.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}/api"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def start(self) -> "MockServer":
        self.thread.start()
        return self

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

    # helpers for tests (act as the mobile app)
    def mobile_send(self, email: str, chat_id: str, text: str) -> Dict[str, Any]:
        with S.lock:
            user = S.users[email]
            S.seq += 1
            m = {"seq": S.seq, "id": _id("msg_"), "chat_id": chat_id, "user_id": user["id"], "role": "user", "content": text,
                 "kind": "text", "meta": {}, "created_at": time.time(), "source": "mobile"}
            S.messages.append(m)
            return m

    def mobile_decide(self, email: str, request_id: str, decision: str) -> None:
        with S.lock:
            S.seq += 1
            S.decided.append({"user_id": S.users[email]["id"], "request_id": request_id, "decision": decision})


if __name__ == "__main__":
    srv = MockServer(int(sys.argv[1]) if len(sys.argv) > 1 else 8787).start()
    print("mock backend on", srv.base)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        srv.stop()
