#!/usr/bin/env python3
"""End-to-end test of the deployed QJarCode backend + website.

Usage: python3 tests/e2e_test.py [BASE_URL]   (env QJC_ADMIN_KEY optional: enables the cron test)
Creates throwaway users (e2e-*@test.qjarcode.dev) and deletes them at the end.
"""
import base64, hashlib, hmac, json, os, re, struct, sys, threading, time, urllib.error, urllib.request
import xml.etree.ElementTree as ET

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://qjc.qjarcode.workers.dev").rstrip("/")
ADMIN = os.environ.get("QJC_ADMIN_KEY", "")
RESULTS = []
TOKENS = []


def req(method, path, body=None, token=None, raw=False, timeout=60, headers=None):
    h = {"Content-Type": "application/json", "User-Agent": "qjc-e2e"}
    if token:
        h["Authorization"] = "Bearer " + token
    if headers:
        h.update(headers)
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            b = resp.read()
            return resp.status, (b if raw else (json.loads(b) if b else {})), dict(resp.headers)
    except urllib.error.HTTPError as e:
        b = e.read()
        try:
            j = json.loads(b)
        except Exception:
            j = b
        return e.code, j, dict(e.headers)


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -> {str(detail)[:300]}"), flush=True)
    return cond


def totp(secret, t=None):
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    c = int((t or time.time()) // 30)
    d = hmac.new(key, struct.pack(">Q", c), hashlib.sha1).digest()
    o = d[-1] & 15
    return "%06d" % ((struct.unpack(">I", d[o:o + 4])[0] & 0x7FFFFFFF) % 1000000)


ISO = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z$")


def api_tests():
    sfx = str(int(time.time()))
    ea, eb = f"e2e-a-{sfx}@test.qjarcode.dev", f"e2e-b-{sfx}@test.qjarcode.dev"

    # ---- signup / login / me
    s, a, _ = req("POST", "/api/auth/signup", {"email": ea, "password": "passw0rd-A!", "name": "Ayşe", "client": "cli", "device_name": "e2e-terminal"})
    check("signup A 201", s == 201 and a.get("token") and a["user"]["terminal_id"].startswith("QJC-"), a)
    A_cli = a["token"]; TOKENS.append(A_cli)
    A_dev = a["device_id"]
    check("terminal_id format QJC-XXXX-XXXX", re.match(r"^QJC-[0-9A-HJKMNP-TV-Z]{4}-[0-9A-HJKMNP-TV-Z]{4}$", a["user"]["terminal_id"]), a["user"])
    check("created_at ISO", ISO.match(a["user"]["created_at"] or ""), a["user"])
    s, d, _ = req("POST", "/api/auth/signup", {"email": ea, "password": "passw0rd-A!", "name": "dup"})
    check("signup duplicate 409", s == 409 and d["error"]["code"] == "email_taken", d)
    s, d, _ = req("POST", "/api/auth/signup", {"email": "bad", "password": "x", "name": "x"})
    check("signup validation 400", s == 400 and "error" in d, d)
    s, b, _ = req("POST", "/api/auth/signup", {"email": eb, "password": "passw0rd-B!", "name": "Bora", "client": "mobile", "device_name": "e2e-phone-B"})
    check("signup B 201", s == 201, b)
    B = b["token"]; TOKENS.append(B)

    s, d, _ = req("POST", "/api/auth/login", {"email": ea, "password": "passw0rd-A!", "client": "mobile", "device_name": "e2e-phone-A"})
    check("login A (mobile) 200", s == 200 and d.get("token"), d)
    A_mob = d["token"]; TOKENS.append(A_mob)
    s, d, _ = req("POST", "/api/auth/login", {"email": ea, "password": "wrong-pass", "client": "cli"})
    check("login wrong password 401", s == 401 and d["error"]["code"] == "invalid_credentials", d)
    s, d, _ = req("GET", "/api/me", token=A_cli)
    check("GET /me", s == 200 and d["user"]["email"] == ea and d["user"]["totp_enabled"] is False and set(d["user"]) >= {"id", "email", "name", "terminal_id", "totp_enabled", "created_at", "prefs"}, d)
    s, d, _ = req("PATCH", "/api/me", {"name": "Ayşe K", "prefs": {"theme": "amber"}}, token=A_cli)
    check("PATCH /me", s == 200 and d["user"]["name"] == "Ayşe K" and d["user"]["prefs"].get("theme") == "amber", d)
    s, d, _ = req("GET", "/api/me")
    check("GET /me without token 401", s == 401, d)
    s, d, _ = req("GET", "/api/me", token="qjc_invalid")
    check("GET /me bad token 401", s == 401, d)

    # ---- TOTP
    s, d, _ = req("POST", "/api/auth/totp/setup", token=A_cli)
    check("totp setup", s == 200 and d["otpauth_uri"].startswith("otpauth://totp/") and len(d["secret"]) >= 32 and "<svg" in d.get("qr_svg", ""), d)
    secret = d["secret"]
    s, d, _ = req("POST", "/api/auth/totp/enable", {"code": "000000"}, token=A_cli)
    check("totp enable wrong code 400", s == 400, d)
    s, d, _ = req("POST", "/api/auth/totp/enable", {"code": totp(secret)}, token=A_cli)
    check("totp enable", s == 200 and d.get("totp_enabled") is True, d)
    s, d, _ = req("POST", "/api/auth/login", {"email": ea, "password": "passw0rd-A!", "client": "web", "device_name": "e2e-web"})
    check("login requires totp (401 totp_required)", s == 401 and d["error"]["code"] == "totp_required", d)
    s, d, _ = req("POST", "/api/auth/login", {"email": ea, "password": "passw0rd-A!", "totp": "123456", "client": "web"})
    check("login wrong totp 401", s == 401 and d["error"]["code"] in ("invalid_totp",), d)
    s, d, _ = req("POST", "/api/auth/login", {"email": ea, "password": "passw0rd-A!", "totp": totp(secret), "client": "web", "device_name": "e2e-web"})
    check("login with totp 200", s == 200 and d.get("token"), d)
    A_web = d.get("token"); TOKENS.append(A_web)
    s, d, _ = req("GET", "/api/me", token=A_cli)
    check("me shows totp_enabled", d["user"]["totp_enabled"] is True, d)
    s, d, _ = req("POST", "/api/auth/totp/disable", {"code": totp(secret)}, token=A_cli)
    check("totp disable", s == 200 and d.get("totp_enabled") is False, d)

    # ---- logout
    s, d, _ = req("POST", "/api/auth/logout", token=A_web)
    s2, d2, _ = req("GET", "/api/me", token=A_web)
    check("logout revokes token", s == 200 and s2 == 401, (d, d2))

    # ---- QR login
    s, q, _ = req("POST", "/api/auth/qr/start", {"client": "cli", "device_name": "e2e-qr-terminal"})
    check("qr start", s == 200 and q["qr_payload"] == f"qjarcode://login?c={q['code']}" and q["expires_in"] == 300, q)
    s, d, _ = req("GET", f"/api/auth/qr/poll?c={q['code']}")
    check("qr poll pending", d.get("status") == "pending", d)
    s, d, _ = req("POST", "/api/auth/qr/approve", {"code": q["qr_payload"]}, token=A_mob)
    check("qr approve (mobile)", s == 200 and d.get("ok"), d)
    s, d, _ = req("GET", f"/api/auth/qr/poll?c={q['code']}")
    check("qr poll approved + token", d.get("status") == "approved" and d.get("token") and d["user"]["email"] == ea, d)
    qtok = d.get("token"); TOKENS.append(qtok)
    s, d2, _ = req("GET", "/api/me", token=qtok)
    check("qr token works", s == 200 and d2["user"]["email"] == ea, d2)
    s, d, _ = req("GET", f"/api/auth/qr/poll?c={q['code']}")
    check("qr poll after consume -> expired", d.get("status") == "expired", d)
    s, d, _ = req("POST", "/api/auth/qr/approve", {"code": q["code"]}, token=A_mob)
    check("qr re-approve rejected", s in (404, 409), d)
    s, d, _ = req("GET", "/api/auth/qr/poll?c=doesnotexist")
    check("qr poll unknown -> expired", d.get("status") == "expired", d)

    # ---- pairing (A terminal, B mobile on another account)
    s, p, _ = req("POST", "/api/devices/pair/start", token=A_cli)
    check("pair start", s == 200 and re.match(r"^\d{6}$", p["pin"]) and p["expires_in"] == 600, p)
    s, d, _ = req("POST", "/api/devices/pair/confirm", {"terminal_id": a["user"]["terminal_id"], "pin": "000000" if p["pin"] != "000000" else "111111"}, token=B)
    check("pair confirm wrong pin 400", s == 400, d)

    # ---- heartbeat / devices
    s, d, _ = req("POST", "/api/devices/heartbeat", {"cwd": "/home/ayse/proj", "status": "idle"}, token=A_cli)
    check("heartbeat", s == 200 and d.get("device_id") == A_dev, d)
    s, devs, _ = req("GET", "/api/devices", token=A_mob)
    term = [x for x in devs if x["id"] == A_dev]
    check("devices list shows terminal online + cwd", s == 200 and term and term[0]["online"] and term[0]["cwd"] == "/home/ayse/proj" and term[0]["client"] == "cli", devs)
    check("devices fields", all({"id", "client", "device_name", "online", "last_seen"} <= set(x) for x in devs), devs)

    # ---- chats CRUD
    s, c, _ = req("POST", "/api/chats", {"title": "E2E terminal chat", "origin": "terminal", "device_id": A_dev}, token=A_cli)
    check("create chat", s == 201 and c["origin"] == "terminal" and c["device_id"] == A_dev, c)
    cid = c["id"]
    s, c2, _ = req("POST", "/api/chats", {"title": "Mobile-only chat", "origin": "mobile"}, token=A_mob)
    check("create mobile chat", s == 201 and c2["origin"] == "mobile", c2)
    s, d, _ = req("GET", f"/api/chats/{cid}", token=A_mob)
    check("get chat", s == 200 and d["id"] == cid, d)
    s, d, _ = req("PATCH", f"/api/chats/{cid}", {"title": "Renamed chat"}, token=A_mob)
    check("rename chat", s == 200 and d["title"] == "Renamed chat", d)
    s, d, _ = req("POST", "/api/chats", {"title": "x", "origin": "satellite"}, token=A_cli)
    check("chat invalid origin 400", s == 400, d)

    # ---- inbox cursor (before mobile messages)
    s, ib, _ = req("GET", f"/api/inbox?device_id={A_dev}", token=A_cli)
    check("inbox initial cursor", s == 200 and isinstance(ib.get("cursor"), int) and ib["messages"] == [], ib)
    cursor = ib["cursor"]

    # ---- events long-poll: get cursor then wait while a message is posted
    s, ev0, _ = req("GET", "/api/events", token=A_mob)
    check("events initial cursor", s == 200 and "cursor" in ev0 and ev0["events"] == [], ev0)
    holder = {}
    def lp():
        t0 = time.time()
        holder["r"] = req("GET", f"/api/events?after={ev0['cursor']}", token=A_mob, timeout=40)
        holder["dt"] = time.time() - t0
    th = threading.Thread(target=lp); th.start(); time.sleep(2.5)

    # ---- messages, all kinds
    kinds = [
        ("assistant", "text", "Merhaba Ayşe!", {}, "terminal"),
        ("assistant", "file", "model.gguf", {"name": "model.gguf", "size": 12345, "url": "https://files.catbox.moe/abc.gguf", "host": "catbox", "mime": "application/octet-stream"}, "terminal"),
        ("assistant", "preview", "app.py", {"language": "python", "filename": "app.py", "code": "print('hi')"}, "terminal"),
        ("event", "status", "thinking", {"agent_state": "think", "task": "plan", "progress": 0.2}, "terminal"),
        ("system", "task", "Zamanlanmış görev ayarlandı", {"task_id": "x"}, "terminal"),
        ("tool", "permission", "run_command", {"request_id": "req-e2e-1", "action": "run_command", "command": "pytest -q", "status": "pending"}, "terminal"),
    ]
    seqs = []
    for role, kind, content, meta, src in kinds:
        s, m, _ = req("POST", f"/api/chats/{cid}/messages", {"role": role, "content": content, "kind": kind, "meta": meta, "source": src}, token=A_cli)
        ok = s == 201 and m["kind"] == kind and m["role"] == role and m["meta"] == meta and isinstance(m["seq"], int)
        check(f"post message kind={kind}", ok, m)
        if ok: seqs.append(m["seq"])
    check("message seq increasing", seqs == sorted(seqs) and len(set(seqs)) == len(seqs), seqs)
    s, d, _ = req("POST", f"/api/chats/{cid}/messages", {"role": "wizard", "content": "x"}, token=A_cli)
    check("message invalid role 400", s == 400, d)
    th.join()
    s, evr, _ = holder["r"]
    check("events long-poll wakes on new message", s == 200 and any(e["type"] == "message" for e in evr["events"]) and holder["dt"] < 20, (holder.get("dt"), evr))
    s, evq, _ = req("GET", f"/api/events?after={evr['cursor']}&timeout=3", token=A_mob, timeout=20)
    check("events long-poll timeout returns empty", s == 200 and isinstance(evq["events"], list), evq)

    s, msgs, _ = req("GET", f"/api/chats/{cid}/messages", token=A_mob)
    check("list messages", s == 200 and len(msgs) == 6 and all(set(x) >= {"seq", "id", "role", "content", "kind", "meta", "created_at", "source"} for x in msgs), msgs)
    s, msgs2, _ = req("GET", f"/api/chats/{cid}/messages?after={seqs[2]}", token=A_mob)
    check("list messages after=seq", len(msgs2) == 3 and msgs2[0]["seq"] == seqs[3], msgs2)
    s, chats, _ = req("GET", "/api/chats", token=A_mob)
    mine = [x for x in chats if x["id"] == cid]
    check("chats list w/ last_message", s == 200 and mine and mine[0]["last_message"], chats)

    # ---- permissions (mobile approves)
    s, pl, _ = req("GET", "/api/permissions?status=pending", token=A_mob)
    check("permissions pending list", s == 200 and any(x["request_id"] == "req-e2e-1" for x in pl), pl)
    s, d, _ = req("POST", "/api/permissions/req-e2e-1", {"decision": "approve"}, token=A_mob)
    check("permission approve", s == 200 and d["status"] == "approved", d)
    s, d, _ = req("POST", "/api/permissions/req-e2e-1", {"decision": "deny"}, token=A_mob)
    check("permission double-decide 409", s == 409, d)
    s, msgs3, _ = req("GET", f"/api/chats/{cid}/messages", token=A_cli)
    orig = [x for x in msgs3 if x["kind"] == "permission" and x["role"] == "tool"]
    check("original permission message status updated", orig and orig[0]["meta"]["status"] == "approved", orig)

    # ---- mobile -> terminal message via inbox
    s, um, _ = req("POST", f"/api/chats/{cid}/messages", {"role": "user", "content": "Testleri çalıştır", "source": "mobile"}, token=A_mob)
    check("mobile user message", s == 201 and um["source"] == "mobile", um)
    s, um2, _ = req("POST", f"/api/chats/{c2['id']}/messages", {"role": "user", "content": "unbound chat msg", "source": "mobile"}, token=A_mob)
    s, ib, _ = req("GET", f"/api/inbox?device_id={A_dev}&after={cursor}", token=A_cli)
    texts = [m["content"] for m in ib.get("messages", [])]
    check("inbox delivers mobile message", "Testleri çalıştır" in texts, ib)
    check("inbox excludes other-device chat", "unbound chat msg" not in texts, texts)
    check("inbox delivers permission decision", any(p["request_id"] == "req-e2e-1" and p["decision"] == "approve" for p in ib.get("permissions", [])), ib)
    check("inbox excludes terminal-sourced msgs", all(m["source"] == "mobile" for m in ib.get("messages", [])), ib)
    cursor2 = ib["cursor"]
    s, ib2, _ = req("GET", f"/api/inbox?device_id={A_dev}&after={cursor2}", token=A_cli)
    check("inbox cursor advances (no repeats)", ib2["messages"] == [] and ib2["cursor"] >= cursor2, ib2)

    # ---- tasks + due delivery + ack
    past = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() - 60))
    future = time.strftime("%Y-%m-%dT%H:%M:%S+03:00", time.gmtime(time.time() + 3 * 3600 + 86400))
    s, t1, _ = req("POST", "/api/tasks", {"prompt": "Raporu hazırla", "run_at": past, "repeat": "none", "timezone": "Europe/Istanbul", "device_id": A_dev, "chat_id": cid}, token=A_mob)
    check("create due task", s == 201 and t1["status"] == "scheduled", t1)
    s, t2, _ = req("POST", "/api/tasks", {"prompt": "Günlük yedek", "run_at": past, "repeat": "daily", "timezone": "Europe/Istanbul", "device_id": A_dev}, token=A_mob)
    s, t3, _ = req("POST", "/api/tasks", {"prompt": "Gelecek görev", "run_at": future, "repeat": "weekly", "timezone": "Europe/Istanbul"}, token=A_mob)
    check("create future weekly task", s == 201 and t3["repeat"] == "weekly", t3)
    s, d, _ = req("POST", "/api/tasks", {"prompt": "x", "run_at": "yarın", "repeat": "none"}, token=A_mob)
    check("task invalid run_at 400", s == 400, d)
    s, d, _ = req("POST", "/api/tasks", {"prompt": "x", "run_at": past, "timezone": "Mars/Base"}, token=A_mob)
    check("task invalid timezone 400", s == 400, d)
    s, ib, _ = req("GET", f"/api/inbox?device_id={A_dev}&after={cursor2}", token=A_cli)
    ids = [t["id"] for t in ib.get("tasks", [])]
    check("inbox delivers due tasks", t1["id"] in ids and t2["id"] in ids and t3["id"] not in ids, ib.get("tasks"))
    s, ib3, _ = req("GET", f"/api/inbox?device_id={A_dev}&after={ib['cursor']}", token=A_cli)
    check("due task not re-delivered immediately", t1["id"] not in [t["id"] for t in ib3.get("tasks", [])], ib3.get("tasks"))
    s, d, _ = req("POST", f"/api/tasks/{t1['id']}/ack", {"status": "started"}, token=A_cli)
    check("task ack started", s == 200 and d["status"] == "running", d)
    s, d, _ = req("POST", f"/api/tasks/{t1['id']}/ack", {"status": "done", "result": "Rapor hazır"}, token=A_cli)
    check("task ack done", s == 200 and d["status"] == "done" and d["last_result"] == "Rapor hazır" and d["run_count"] == 1, d)
    s, d, _ = req("POST", f"/api/tasks/{t2['id']}/ack", {"status": "done"}, token=A_cli)
    check("daily task rescheduled after ack", s == 200 and d["status"] == "scheduled" and d["run_at"] > past.replace("+00:00", "Z"), d)
    s, d, _ = req("PATCH", f"/api/tasks/{t3['id']}", {"prompt": "Gelecek görev (düzenlendi)", "status": "paused"}, token=A_mob)
    check("patch task", s == 200 and d["status"] == "paused" and "düzenlendi" in d["prompt"], d)
    s, tl, _ = req("GET", "/api/tasks", token=A_mob)
    check("list tasks", s == 200 and len(tl) == 3, tl)
    s, d, _ = req("DELETE", f"/api/tasks/{t3['id']}", token=A_mob)
    check("delete task", s == 200 and d.get("ok"), d)

    # ---- memory & prompts
    s, d, _ = req("POST", "/api/memory", {"key": "favori dil", "value": "Python"}, token=A_cli)
    check("memory add", s == 201 and d["value"] == "Python", d)
    s, d, _ = req("POST", "/api/memory", {"key": "favori dil", "value": "Rust"}, token=A_cli)
    s, ml, _ = req("GET", "/api/memory", token=A_mob)
    check("memory upsert + list", len(ml) == 1 and ml[0]["value"] == "Rust", ml)
    s, d, _ = req("POST", "/api/prompts", {"title": "Kod incele", "body": "Bu kodu güvenlik açısından incele."}, token=A_mob)
    check("prompt add", s == 201 and d["id"], d)
    pid = d["id"]
    s, d, _ = req("PATCH", f"/api/prompts/{pid}", {"title": "Kod incele v2"}, token=A_mob)
    s, pl, _ = req("GET", "/api/prompts", token=A_mob)
    check("prompt patch + list", len(pl) == 1 and pl[0]["title"] == "Kod incele v2", pl)
    s, d, _ = req("DELETE", f"/api/prompts/{pid}", token=A_mob)
    check("prompt delete", s == 200, d)

    # ---- password reset via notifications
    s, d, _ = req("POST", "/api/auth/reset/request", {"email": ea})
    check("reset request", s == 200 and d.get("ok"), d)
    s, d, _ = req("POST", "/api/auth/reset/request", {"email": "nobody-" + sfx + "@test.qjarcode.dev"})
    check("reset request unknown email same response", s == 200 and d.get("ok"), d)
    s, nl, _ = req("GET", "/api/notifications", token=A_mob)
    code = None
    for n in nl:
        m = re.search(r"\b(\d{6})\b", n["body"])
        if n["kind"] == "security" and m: code = m.group(1)
    check("notifications contain reset code", s == 200 and code, nl)
    if nl:
        s, d, _ = req("POST", f"/api/notifications/{nl[-1]['id']}/read", token=A_mob)
        s2, nl2, _ = req("GET", "/api/notifications", token=A_mob)
        check("notification mark read", s == 200 and nl2[-1]["read"] is True, nl2)
        s, nl3, _ = req("GET", f"/api/notifications?after={nl[-1]['seq']}", token=A_mob)
        check("notifications after=seq", s == 200 and nl3 == [], nl3)
    s, d, _ = req("POST", "/api/auth/reset/confirm", {"email": ea, "code": "999999" if code != "999999" else "111111", "new_password": "newpass-123"})
    check("reset confirm wrong code 400", s == 400, d)
    s, d, _ = req("POST", "/api/auth/reset/confirm", {"email": ea, "code": code, "new_password": "newpass-123A"})
    check("reset confirm", s == 200, d)
    s, d, _ = req("GET", "/api/me", token=A_cli)
    check("reset revoked old sessions", s == 401, d)
    s, d, _ = req("POST", "/api/auth/login", {"email": ea, "password": "newpass-123A", "client": "cli", "device_name": "e2e-terminal-2"})
    check("login with new password", s == 200, d)
    A_cli = d["token"]; TOKENS.append(A_cli)
    A_dev2 = d["device_id"]
    s, d, _ = req("POST", "/api/auth/login", {"email": ea, "password": "newpass-123A", "client": "mobile", "device_name": "e2e-phone-A2"})
    A_mob = d["token"]; TOKENS.append(A_mob)
    s, d, _ = req("POST", "/api/auth/password/change", {"current_password": "newpass-123A", "new_password": "changed-456B"}, token=A_cli)
    check("password change", s == 200, d)
    s, d, _ = req("GET", "/api/me", token=A_mob)
    check("password change revokes other sessions", s == 401, d)
    s, d, _ = req("GET", "/api/me", token=A_cli)
    check("password change keeps current session", s == 200, d)
    s, d, _ = req("POST", "/api/auth/login", {"email": ea, "password": "changed-456B", "client": "mobile", "device_name": "e2e-phone-A3"})
    A_mob = d["token"]; TOKENS.append(A_mob)

    # ---- isolation
    s, d, _ = req("GET", f"/api/chats/{cid}", token=B)
    check("isolation: B cannot read A chat", s == 404, d)
    s, d, _ = req("GET", f"/api/chats/{cid}/messages", token=B)
    check("isolation: B cannot read A messages", s == 404, d)
    s, d, _ = req("POST", f"/api/chats/{cid}/messages", {"role": "user", "content": "hack"}, token=B)
    check("isolation: B cannot post to A chat", s == 404, d)
    s, d, _ = req("GET", "/api/chats", token=B)
    check("isolation: B chat list empty", s == 200 and d == [], d)
    s, d, _ = req("GET", f"/api/tasks/{t1['id']}", token=B)
    check("isolation: B cannot read A task", s == 404, d)
    s, d, _ = req("POST", f"/api/tasks/{t1['id']}/ack", {"status": "done"}, token=B)
    check("isolation: B cannot ack A task", s == 404, d)
    s, d, _ = req("DELETE", f"/api/devices/{A_dev2}", token=B)
    check("isolation: B cannot delete A device", s == 404, d)
    s, d, _ = req("GET", "/api/memory", token=B)
    check("isolation: B memory empty", d == [], d)
    s, d, _ = req("DELETE", f"/api/chats/{cid}", token=B)
    check("isolation: B cannot delete A chat", s == 404, d)

    # ---- pairing grants access
    s, p, _ = req("POST", "/api/devices/pair/start", token=A_cli)
    s, d, _ = req("POST", "/api/devices/pair/confirm", {"terminal_id": a["user"]["terminal_id"].lower(), "pin": p["pin"]}, token=B)
    check("pair confirm (B -> A terminal)", s == 200 and d["terminal"]["terminal_id"] == a["user"]["terminal_id"], d)
    s, d, _ = req("POST", "/api/devices/pair/confirm", {"terminal_id": a["user"]["terminal_id"], "pin": p["pin"]}, token=B)
    check("pair pin single-use", s == 400, d)
    s, d, _ = req("GET", f"/api/chats/{cid}", token=B)
    check("paired B can read A chat", s == 200 and d["owner"] == "paired", d)
    s, devs, _ = req("GET", "/api/devices", token=B)
    check("paired B sees A devices", any(x["owner"] == "paired" for x in devs), devs)
    s, d, _ = req("POST", f"/api/chats/{cid}/messages", {"role": "user", "content": "B'den görev", "source": "mobile"}, token=B)
    check("paired B can send task message", s == 201, d)
    s, ib, _ = req("GET", f"/api/inbox?device_id={A_dev}&after={cursor2}", token=A_cli)
    check("A terminal inbox receives B's message", "B'den görev" in [m["content"] for m in ib.get("messages", [])], ib)
    s, d, _ = req("DELETE", f"/api/chats/{cid}", token=B)
    check("paired B cannot delete A chat", s == 404, d)
    s, pairs, _ = req("GET", "/api/pairs", token=B)
    check("pairs list", any(x["terminal_id"] == a["user"]["terminal_id"] for x in pairs), pairs)
    s, d, _ = req("DELETE", f"/api/pairs/{a['user']['terminal_id']}", token=B)
    s2, d2, _ = req("GET", f"/api/chats/{cid}", token=B)
    check("unpair revokes access", s == 200 and s2 == 404, d2)

    # ---- device delete
    s, d, _ = req("DELETE", f"/api/devices/{A_dev}", token=A_cli)
    check("delete own device", s == 200, d)

    # ---- AI
    s, d, h = req("POST", "/api/ai/chat", {"messages": [{"role": "user", "content": "Reply with exactly the word: pong"}], "system": "Answer in English, one word.", "temperature": 0}, token=A_cli, timeout=90)
    check("ai/chat non-stream", s == 200 and "pong" in d.get("text", "").lower() and d.get("model"), d)
    s, d, h = req("POST", "/api/ai/chat", {"messages": [{"role": "user", "content": "Adımı söyle."}]}, token=A_cli, timeout=90)
    check("ai/chat personalised with user name", s == 200 and "Ayşe" in d.get("text", ""), d)
    r = urllib.request.Request(BASE + "/api/ai/chat", data=json.dumps({"stream": True, "messages": [{"role": "user", "content": "Count from 1 to 20 separated by spaces."}], "system": "Answer in English."}).encode(), method="POST",
                               headers={"Content-Type": "application/json", "Authorization": "Bearer " + A_cli, "Accept": "text/event-stream", "User-Agent": "qjc-e2e"})
    deltas, done, ctype = [], False, ""
    try:
        with urllib.request.urlopen(r, timeout=90) as resp:
            ctype = resp.headers.get("Content-Type", "")
            for line in resp:
                l = line.decode().strip()
                if not l.startswith("data:"): continue
                pl = l[5:].strip()
                if pl == "[DONE]": done = True; break
                j = json.loads(pl)
                if "delta" in j: deltas.append(j["delta"])
    except Exception as e:
        deltas.append(f"ERR {e}")
    full = "".join(deltas)
    check("ai/chat SSE stream", "event-stream" in ctype and done and "20" in full and len(deltas) >= 1, (ctype, len(deltas), full[:200]))
    s, d, _ = req("GET", "/api/ai/model")
    check("ai/model", s == 200 and d.get("active_model") and d.get("default_model") == "gemini-3.5-flash-lite", d)
    s, d, _ = req("POST", "/api/ai/chat", {"messages": [{"role": "user", "content": "hi"}]})
    check("ai/chat requires auth", s == 401, d)
    s, d, _ = req("POST", "/api/ai/chat", {"model": "gemini-0.1-nonexistent-lite", "messages": [{"role": "user", "content": "Reply: ok"}], "system": "English"}, token=A_cli, timeout=90)
    check("ai/chat unknown model falls back", s == 200 and d.get("text"), d)

    # ---- rate limit (AI 60/min/user; invalid bodies still count, so no Gemini quota is used)
    codes = []
    for i in range(62):
        s, d, h = req("POST", "/api/ai/chat", {"messages": []}, token=B)
        codes.append(s)
        if s == 429: break
    check("ai rate limit 429 after 60/min", codes[-1] == 429 and len(codes) <= 62 and "Retry-After" in h or "retry-after" in {k.lower() for k in h}, codes[-5:])
    codes = []
    for i in range(12):
        s, d, _ = req("POST", "/api/auth/login", {"email": eb, "password": "wrong-" + str(i)})
        codes.append(s)
    check("login brute-force rate limit", 429 in codes, codes)

    # ---- cron (personalised notifications), optional
    if ADMIN:
        s, d, _ = req("POST", "/api/admin/cron", headers={"x-admin-key": ADMIN}, timeout=120)
        check("cron run", s == 200 and d.get("cleaned"), d)
        s, nl, _ = req("GET", "/api/notifications", token=A_cli)
        ai_n = [n for n in nl if n["kind"] == "ai"]
        check("cron wrote AI notification for active user", len(ai_n) >= 1, nl)
        if ai_n: print("   AI notification:", ai_n[-1]["title"], "|", ai_n[-1]["body"])
    s, d, _ = req("POST", "/api/admin/cron", headers={"x-admin-key": "wrong"})
    check("admin endpoint hidden without key", s == 404, d)

    # ---- account deletion
    s, d, _ = req("DELETE", "/api/account", {"password": "nope"}, token=B)
    check("delete account wrong password 401", s == 401, d)
    s, d, _ = req("DELETE", "/api/account", {"password": "passw0rd-B!"}, token=B)
    check("delete account B", s == 200 and d.get("deleted"), d)
    s, d, _ = req("DELETE", "/api/account", token=A_cli)
    check("delete account A (no body)", s == 200, d)
    s, d, _ = req("GET", "/api/me", token=A_cli)
    s2, d2, _ = req("POST", "/api/auth/login", {"email": ea, "password": "changed-456B"})
    check("deleted account: token + login invalid", s == 401 and s2 in (401, 429), (d, d2))


def public_tests():
    s, d, _ = req("GET", "/api/skills")
    check("skills list", s == 200 and len(d) >= 100 and all({"id", "slug", "title", "category", "summary", "version", "source"} <= set(x) for x in d) and "body" not in d[0], len(d) if isinstance(d, list) else d)
    s, d, _ = req("GET", "/api/skills/command-plan")
    check("skill get", s == 200 and d["title"] == "/plan" and "Procedure" in d["body"], d if s != 200 else d["title"])
    s, d, _ = req("GET", "/api/skills/search?q=cloudflare")
    check("skill search", s == 200 and d and any("cloudflare" in x["slug"] for x in d[:3]), [x["slug"] for x in d[:5]] if isinstance(d, list) else d)
    s, d, _ = req("GET", "/api/skills/nope-nope")
    check("skill 404", s == 404, d)
    s, d, _ = req("GET", "/api/brain/releases")
    check("brain releases", s == 200 and len(d["assets"]) == 2 and d["assets"][0]["url"].startswith("https://github.com/"), d)
    s, d, _ = req("GET", "/api/release/latest")
    keys = {"cli_version", "apk_version", "apk_version_code", "apk_url", "apk_sha256", "apk_size", "changelog_tr", "changelog_en", "min_supported_cli", "min_supported_apk_code", "pypi_url", "github_url"}
    check("release/latest extended fields", s == 200 and keys <= set(d) and d["apk_url"].endswith(".apk"), d)
    s, d, _ = req("GET", "/api/release/check?platform=cli&version=0.0.1")
    check("release/check cli old -> update", s == 200 and d["update_available"] is True and d["latest"], d)
    s, d, _ = req("GET", "/api/release/check?platform=cli&version=999.0.0")
    check("release/check cli newest -> no update", s == 200 and d["update_available"] is False and d["mandatory"] is False, d)
    s, d, _ = req("GET", "/api/release/check?platform=android&version=0.0.1")
    check("release/check android versionName old -> update", s == 200 and d["update_available"] is True and d["apk_url"], d)
    s, d, _ = req("GET", "/api/release/check?platform=android&version=999")
    check("release/check android versionCode newest -> no update", s == 200 and d["update_available"] is False, d)
    s, d, _ = req("GET", "/api/release/check?platform=ios&version=1")
    check("release/check invalid platform 400", s == 400, d)
    s, d, _ = req("GET", "/api/nope")
    check("unknown endpoint 404 JSON", s == 404 and d["error"]["code"] == "not_found", d)
    s, d, h = req("OPTIONS", "/api/me")
    check("CORS preflight", s == 204 and h.get("Access-Control-Allow-Origin") == "*", h)


PAGES = [
    ("/", "tr"), ("/en", "en"), ("/ozellikler", "tr"), ("/features", "en"), ("/indir", "tr"), ("/download", "en"),
    ("/belgeler", "tr"), ("/docs", "en"), ("/skilller", "tr"), ("/skills", "en"), ("/mobil", "tr"), ("/mobile", "en"),
    ("/model-egitimi", "tr"), ("/model-training", "en"), ("/giris", "tr"), ("/login", "en"), ("/kayit", "tr"), ("/signup", "en"),
    ("/hesap", "tr"), ("/account", "en"), ("/sifre-sifirla", "tr"), ("/reset-password", "en"), ("/gizlilik", "tr"), ("/privacy", "en"),
    ("/kosullar", "tr"), ("/terms", "en"), ("/lisans", "tr"), ("/license", "en"),
    ("/belgeler/baslangic", "tr"), ("/docs/getting-started", "en"), ("/belgeler/api", "tr"), ("/docs/api-reference", "en"),
    ("/belgeler/kurulum", "tr"), ("/belgeler/komutlar", "tr"), ("/belgeler/mobil-eslestirme", "tr"), ("/belgeler/zamanlanmis-gorevler", "tr"),
    ("/belgeler/skill-sistemi", "tr"), ("/belgeler/alt-ajanlar", "tr"), ("/belgeler/guvenlik", "tr"), ("/belgeler/sss", "tr"),
    ("/skilller/command-plan", "tr"), ("/skills/module-cloudflare-workers", "en"), ("/skilller/brain", "tr"),
]


def web_tests():
    seen_titles = {}
    for path, lang in PAGES:
        s, body, h = req("GET", path, raw=True)
        html = body.decode("utf-8", "replace") if isinstance(body, bytes) else str(body)
        title = re.search(r"<title>(.*?)</title>", html, re.S)
        ok = (s == 200 and title and len(title.group(1)) > 5
              and f'<html lang="{lang}">' in html
              and re.search(r'<meta name="description" content="[^"]{20,}"', html)
              and f'<link rel="canonical" href="{BASE}{path}">' in html
              and 'hreflang="tr"' in html and 'hreflang="en"' in html
              and 'property="og:title"' in html and 'property="og:image"' in html
              and 'application/ld+json' in html
              and "text/html" in h.get("Content-Type", ""))
        check(f"page {path}", ok, (s, title.group(1) if title else None, h.get("Content-Type")))
        if title: seen_titles.setdefault(title.group(1), []).append(path)
        # JSON-LD parses
        for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
            try: json.loads(m.group(1))
            except Exception as e: check(f"jsonld valid {path}", False, e)
    dup = {t: p for t, p in seen_titles.items() if len(p) > 1}
    check("page titles unique", not dup, dup)
    s, body, h = req("GET", "/", raw=True)
    html = body.decode()
    check("home has SoftwareApplication JSON-LD", '"SoftwareApplication"' in html, "")
    check("home has hero image + mascot gallery", "/img/hero.webp" in html and html.count("/img/m/") >= 12, "")
    check("home pip install + APK link", "pip install qjarcode" in html and "QJarCode.apk" in html, "")
    s, body, h = req("GET", "/nope-page", raw=True)
    check("404 page", s == 404 and b"404" in body and b"noindex" in body, s)
    s, body, h = req("GET", "/ozellikler/", raw=True)
    check("trailing slash -> canonical (redirect followed)", s == 200, s)
    s, body, h = req("GET", "/sitemap.xml", raw=True)
    try:
        root = ET.fromstring(body)
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [u.find("s:loc", ns).text for u in root.findall("s:url", ns)]
        check("sitemap.xml valid", s == 200 and len(locs) > 300 and all(l.startswith(BASE) for l in locs), len(locs))
        sample = [l for l in locs if "/skills/" in l][:2] + [l for l in locs if "/belgeler/" in l][:2] + locs[:4]
        bad = []
        for l in sample:
            s2, _, _ = req("GET", l.replace(BASE, ""), raw=True)
            if s2 != 200: bad.append((l, s2))
        check("sitemap sample URLs return 200", not bad, bad)
    except ET.ParseError as e:
        check("sitemap.xml valid", False, e)
    s, body, h = req("GET", "/robots.txt", raw=True)
    check("robots.txt", s == 200 and b"Sitemap: " + BASE.encode() + b"/sitemap.xml" in body, body[:200])
    s, d, h = req("GET", "/manifest.webmanifest")
    check("manifest", s == 200 and d.get("short_name") == "QJC", d)
    for a in ["/img/hero.webp", "/img/og.jpg", "/img/m/think.webp", "/img/logo512.png", "/css/site.css", "/js/site.js", "/js/account.js"]:
        s, body, h = req("GET", a, raw=True)
        check(f"asset {a}", s == 200 and len(body) > 500, (s, h.get("Content-Type")))


if __name__ == "__main__":
    t0 = time.time()
    try:
        public_tests()
        web_tests()
        api_tests()
    except Exception as e:
        import traceback; traceback.print_exc()
        check("test run completed without exception", False, e)
    finally:
        for t in TOKENS:  # best-effort cleanup
            if t: req("DELETE", "/api/account", token=t)
    n = len(RESULTS); f = [r for r in RESULTS if not r[1]]
    print(f"\n{n - len(f)}/{n} passed in {time.time() - t0:.0f}s")
    for r in f: print("FAILED:", r[0], str(r[2])[:300])
    sys.exit(1 if f else 0)
