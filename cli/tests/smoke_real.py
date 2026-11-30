"""Smoke test of the qjarcode client against a REAL backend (default: production).

    python tests/smoke_real.py [--api https://qjc.qjarcode.workers.dev/api] [--keep]

Creates a throwaway account, exercises auth / 2FA / QR / pairing / chats / inbox / permissions /
tasks / memory / AI agent loop / skills / release check, then deletes the account (unless --keep).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import secrets
import struct
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone

os.environ.setdefault("QJARCODE_HOME", tempfile.mkdtemp(prefix="qjc-smoke-"))
os.environ["QJARCODE_SKIP_UPDATE_CHECK"] = "1"

from qjarcode import updater  # noqa: E402
from qjarcode.api import Api, ApiError  # noqa: E402

RESULTS = []


def totp(secret: str) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    h = hmac.new(key, struct.pack(">Q", int(time.time() // 30)), hashlib.sha1).digest()
    o = h[-1] & 15
    return str((struct.unpack(">I", h[o:o + 4])[0] & 0x7FFFFFFF) % 1_000_000).zfill(6)


def step(name):
    def deco(fn):
        def run(*a, **k):
            t0 = time.time()
            try:
                detail = fn(*a, **k)
                RESULTS.append(("PASS", name, detail or "", time.time() - t0))
                print(f"PASS  {name}  {detail or ''}")
                return detail
            except Exception as e:  # report and continue
                RESULTS.append(("FAIL", name, f"{type(e).__name__}: {e}", time.time() - t0))
                print(f"FAIL  {name}  {type(e).__name__}: {e}")
        return run
    return deco


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default=os.environ.get("QJARCODE_API", "https://qjc.qjarcode.workers.dev/api"))
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    os.environ["QJARCODE_API"] = a.api
    email = f"qjc-smoke-{secrets.token_hex(4)}@example.com"
    pw = "Smoke-" + secrets.token_hex(8)
    api = Api(a.api)
    ctx = {}

    @step("release/check + updater")
    def _rel():
        info = updater.check(api, timeout=5)
        return f"latest={info['latest']} update_available={info['update_available']}"

    @step("signup")
    def _signup():
        d = api.signup(email, pw, "Smoke Tester")
        api.token = d["token"]
        ctx["user"] = d["user"]
        assert d["user"]["terminal_id"].startswith("QJC-")
        return d["user"]["terminal_id"]

    @step("me")
    def _me():
        return api.me()["email"]

    @step("2fa setup+enable+login")
    def _2fa():
        d = api.totp_setup()
        assert d["otpauth_uri"].startswith("otpauth://")
        api.totp_enable(totp(d["secret"]))
        ctx["secret"] = d["secret"]
        try:
            Api(a.api).login(email, pw)
            raise AssertionError("login without TOTP succeeded")
        except ApiError as e:
            assert e.code == "totp_required", e.code
        tok = Api(a.api).login(email, pw, totp(d["secret"]))["token"]
        api.token = tok
        api.totp_disable(totp(d["secret"]))
        return "totp_required enforced"

    @step("qr login (approve from 2nd session)")
    def _qr():
        cli = Api(a.api)
        d = cli.qr_start()
        assert cli.qr_poll(d["code"])["status"] == "pending"
        api.post("/auth/qr/approve", {"code": d["code"]})
        r = cli.qr_poll(d["code"])
        assert r["status"] == "approved" and r.get("token")
        return "approved"

    @step("pairing pin")
    def _pair():
        d = api.pair_start()
        assert len(str(d["pin"])) == 6
        return f"pin ok, expires_in={d.get('expires_in')}"

    @step("heartbeat + devices")
    def _hb():
        d = api.heartbeat("", os.getcwd(), "idle")
        ctx["device_id"] = d["device_id"]
        return f"device {d['device_id']}, {len(api.devices())} device(s)"

    @step("chat + messages (text/preview/status/permission/file)")
    def _chat():
        c = api.create_chat("smoke chat", ctx.get("device_id", ""))
        ctx["chat"] = c["id"]
        api.post_message(c["id"], "user", "merhaba")
        api.post_message(c["id"], "event", "a.py", "preview", {"language": "py", "filename": "a.py", "code": "print(1)"})
        api.post_message(c["id"], "event", "think", "status", {"agent_state": "think", "task": "x", "progress": 1})
        rid = "perm_" + secrets.token_hex(6)
        ctx["rid"] = rid
        api.post_message(c["id"], "event", "ls", "permission", {"request_id": rid, "action": "run_command", "command": "ls", "status": "pending"})
        api.post_message(c["id"], "assistant", "📦 m.gguf", "file", {"name": "m.gguf", "size": 1, "url": "https://x/m.gguf", "host": "catbox.moe", "mime": "application/octet-stream"})
        msgs = api.messages(c["id"])
        kinds = sorted({m["kind"] for m in msgs})
        assert {"text", "preview", "status", "permission", "file"} <= set(kinds), kinds
        return f"{len(msgs)} msgs kinds={kinds}"

    def _phone() -> Api:
        if "phone" not in ctx:
            ph = Api(a.api)
            ph.token = ph.post("/auth/login", {"email": email, "password": pw, "client": "mobile", "device_name": "smoke-phone"})["token"]
            ctx["phone"] = ph
        return ctx["phone"]

    def _wait_inbox(pred, tries=8):
        d = {}
        for _ in range(tries):
            d = api.inbox(ctx.get("device_id", ""), ctx["cursor"])
            ctx["cursor"] = max(ctx["cursor"], int(d.get("cursor") or 0))
            if pred(d):
                return d
            time.sleep(1)
        raise AssertionError(json.dumps(d)[:300])

    @step("inbox cursor init (after=0 → head, no replay)")
    def _cur():
        d = api.inbox(ctx.get("device_id", ""), 0)
        ctx["cursor"] = int(d.get("cursor") or 0)
        assert not d.get("messages")
        return f"cursor={ctx['cursor']}"

    @step("permission decided on phone → terminal inbox")
    def _perm():
        rid = "perm_" + secrets.token_hex(6)
        api.post_message(ctx["chat"], "event", "rm -rf build", "permission", {"request_id": rid, "action": "run_command", "command": "rm -rf build", "status": "pending"})
        _phone().permission_decide(rid, "approve")
        d = _wait_inbox(lambda d: any(p.get("request_id") == rid and (p.get("decision") or p.get("status")) in ("approve", "approved") for p in d.get("permissions") or []))
        return "approve delivered"

    @step("message sent from phone → terminal inbox")
    def _remote():
        _phone().request("POST", f"/chats/{ctx['chat']}/messages", {"role": "user", "content": "telefondan görev", "kind": "text", "source": "mobile"})
        _wait_inbox(lambda d: any(m.get("content") == "telefondan görev" for m in d.get("messages") or []))
        return "delivered"

    @step("scheduled task due → inbox → ack")
    def _task():
        run_at = (datetime.now(timezone.utc) + timedelta(seconds=2)).isoformat()
        t = api.create_task("smoke görev", run_at, "none", "Europe/Istanbul", ctx.get("chat", ""), ctx.get("device_id", ""))
        time.sleep(3)
        for _ in range(6):
            d = api.inbox(ctx.get("device_id", ""), 0)
            ts = d.get("tasks") or []
            if any(x.get("id") == t["id"] for x in ts):
                api.ack_task(t["id"], "done", "ok")
                return "delivered+acked"
            time.sleep(1.5)
        raise AssertionError(f"task not delivered: {json.dumps(d)[:300]}")

    @step("memory")
    def _mem():
        api.remember("favori dil", "Kotlin")
        assert any(m.get("key") == "favori dil" for m in api.memory())
        return "ok"

    @step("ai/model")
    def _model():
        return json.dumps(api.ai_model())

    @step("ai/chat (real Gemini)")
    def _ai():
        txt = api.ai_chat([{"role": "user", "content": "Sadece 'QJC hazır' yaz."}], system="Kısa cevap ver.")
        assert txt.strip(), "empty"
        return repr(txt[:80])

    @step("ai/chat stream")
    def _ai_stream():
        txt = "".join(api.ai_chat_stream([{"role": "user", "content": "1'den 5'e kadar say."}]))
        assert txt.strip()
        return repr(txt[:60])

    @step("agent loop with tools (real model)")
    def _agent():
        from qjarcode.config import Config, save_token
        from qjarcode.session import Session

        save_token(api.token)
        work = tempfile.mkdtemp(prefix="qjc-agent-")
        s = Session(Config(), root=__import__("pathlib").Path(work))
        s.perms.mode = "full-auto"
        reply = s.ask("Bu klasörde hello.py adlı bir dosya oluştur; içinde print('merhaba QJC') olsun. Sonra çalıştır ve çıktıyı söyle.")
        s.cloud.flush(3)
        s.cloud.stop()
        ok = os.path.exists(os.path.join(work, "hello.py"))
        assert ok, f"hello.py not created; reply={reply[:200]}"
        return f"file created; reply={reply[:120]!r}"

    @step("skills catalog")
    def _skills():
        sk = api.skills()
        body = api.skill(sk[0]["slug"]) if sk else ""
        return f"{len(sk)} skills, first body {len(body)} chars"

    for f in (_rel, _signup, _me, _2fa, _qr, _pair, _hb, _chat, _cur, _perm, _remote, _task, _mem, _model, _ai, _ai_stream, _agent, _skills):
        f()
    if not a.keep and api.token:
        try:
            api.delete("/account")
            print("cleanup: account deleted")
        except ApiError as e:
            print(f"cleanup failed: {e}")
    npass = sum(r[0] == "PASS" for r in RESULTS)
    print(f"\n{npass}/{len(RESULTS)} passed")
    return 0 if npass == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
