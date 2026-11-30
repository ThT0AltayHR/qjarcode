"""End-to-end tests against the in-memory mock backend (same contract as the real Worker)."""
import json
import threading
import time
from datetime import datetime, timedelta

import pytest

from qjarcode.api import Api, ApiError
from qjarcode.config import Config, load_token
from qjarcode.session import Session


def wait(pred, timeout=8.0):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        time.sleep(0.05)
    return False


def _session(tmp_path, **kw):
    s = Session(Config(), root=tmp_path, **kw)
    s.cloud.poll_interval = 0.2
    s.cloud.heartbeat_interval = 0.5
    return s


def test_signup_login_me_logout(mock, tmp_path):
    s = _session(tmp_path)
    u = s.signup("muhammed@example.com", "supersecret1", "Muhammed")
    assert u["name"] == "Muhammed" and u["terminal_id"].startswith("QJC-") and len(u["terminal_id"]) == 13
    assert load_token()
    assert s.refresh_me()["email"] == "muhammed@example.com"
    s.logout()
    assert not load_token()
    with pytest.raises(ApiError) as e:
        s.login("muhammed@example.com", "wrong-password")
    assert e.value.status == 401
    s.login("muhammed@example.com", "supersecret1")
    assert s.signed_in
    s.cloud.stop()


def test_totp_2fa_flow(mock, tmp_path):
    from mock_server import totp_code

    s = _session(tmp_path)
    s.signup("a@b.co", "supersecret1", "Ayşe")
    d = s.api.totp_setup()
    assert d["otpauth_uri"].startswith("otpauth://totp/") and len(d["secret"]) >= 16
    with pytest.raises(ApiError):
        s.api.totp_enable("000000")
    s.api.totp_enable(totp_code(d["secret"]))
    s.logout()
    with pytest.raises(ApiError) as e:
        s.login("a@b.co", "supersecret1")
    assert e.value.code == "totp_required"
    s.login("a@b.co", "supersecret1", totp_code(d["secret"]))
    assert s.signed_in
    s.cloud.stop()


def test_qr_login(mock, tmp_path):
    phone = Api(mock.base)
    phone.token = phone.signup("q@r.co", "supersecret1", "Phone")["token"]
    s = _session(tmp_path)
    d = s.qr_start()
    assert d["qr_payload"] == f"qjarcode://login?c={d['code']}"
    assert s.qr_poll(d["code"]) is None
    phone.post("/auth/qr/approve", {"code": d["code"]})
    u = s.qr_poll(d["code"])
    assert u and u["email"] == "q@r.co" and s.signed_in
    s.cloud.stop()


def test_mobile_pairing(mock, tmp_path):
    s = _session(tmp_path)
    u = s.signup("p@r.co", "supersecret1", "P")
    d = s.pairing()
    assert len(d["pin"]) == 6 and d["pin"].isdigit() and d["terminal_id"] == u["terminal_id"]
    s.cloud.stop()


def test_agent_tool_loop_and_chat_sync(mock, tmp_path):
    mock.state.ai_script = [
        json.dumps({"tool_calls": [{"tool": "write_file", "args": {"path": "hello.py", "content": "print('merhaba')\n"}}],
                    "say": "Dosyayı yazıyorum"}),
        '```json\n{"tool_calls":[{"tool":"run_command","args":{"command":"python hello.py"}}]}\n```',
        "Tamam Muhammed, `hello.py` oluşturuldu ve çalıştı: çıktı **merhaba**.",
    ]
    events = []
    s = _session(tmp_path, on_event=lambda k, d: events.append((k, d)))
    s.perms.mode = "full-auto"
    s.signup("m@x.co", "supersecret1", "Muhammed")
    s.toolbox.root = tmp_path
    reply = s.ask("hello.py yaz ve çalıştır")
    assert "merhaba" in reply
    assert (tmp_path / "hello.py").read_text() == "print('merhaba')\n"
    tool_results = [d for k, d in events if k == "tool_result"]
    assert any("merhaba" in d["result"] for d in tool_results)
    # system prompt from BrainKit, personalised; tool results fed back
    first = mock.state.ai_calls[0]
    assert "Muhammed" in first["system"] and "QJar~Coder" in first["system"] and "## Tools" in first["system"]
    assert "TOOL_RESULT run_command" in mock.state.ai_calls[2]["messages"][-1]["content"]
    # cloud mirror: user + assistant + preview + status events
    s.cloud.flush(5)
    assert wait(lambda: any(m["kind"] == "preview" for m in mock.state.messages))
    kinds = {(m["role"], m["kind"]) for m in mock.state.messages}
    assert ("user", "text") in kinds and ("assistant", "text") in kinds and ("event", "status") in kinds
    chats = s.api.chats()
    assert len(chats) == 1 and chats[0]["origin"] == "terminal"
    s.cloud.stop()


def test_permission_mirrored_and_approved_from_mobile(mock, tmp_path):
    mock.state.ai_script = [json.dumps({"tool_calls": [{"tool": "run_command", "args": {"command": "echo onay"}}]}), "Bitti."]
    s = _session(tmp_path)
    s.perms.mode = "ask"
    s.perms.asker = lambda req: None  # terminal user doesn't answer → phone does
    s.signup("perm@x.co", "supersecret1", "Muhammed")
    s.start_cloud()
    assert wait(lambda: s.cloud.cursor > 0 or s.cloud.online)
    out = {}
    th = threading.Thread(target=lambda: out.setdefault("r", s.ask("echo çalıştır")))
    th.start()
    assert wait(lambda: any(m["kind"] == "permission" and m["meta"].get("status") == "pending" for m in mock.state.messages))
    perm = next(m for m in mock.state.messages if m["kind"] == "permission")
    assert perm["meta"]["command"] == "echo onay"
    # phone approves via the REST endpoint
    phone = Api(mock.base, s.api.token)
    phone.permission_decide(perm["meta"]["request_id"], "approve")
    th.join(15)
    assert out.get("r") == "Bitti."
    assert any("onay" in c["messages"][-1]["content"] for c in mock.state.ai_calls[1:])
    assert wait(lambda: any(m["kind"] == "permission" and m["meta"].get("status") == "approved" for m in mock.state.messages))
    s.cloud.stop()


def test_remote_message_from_mobile_runs(mock, tmp_path):
    got = []
    s = _session(tmp_path, on_event=lambda k, d: got.append(d) if k == "remote_message" else None)
    s.signup("r@x.co", "supersecret1", "R")
    s.cloud.post("user", "ilk mesaj", sync=True)
    s.start_cloud()
    assert wait(lambda: s.cloud.cursor > 0)
    cid = s.cfg.get("chat_id")
    mock.mobile_send("r@x.co", cid, "telefondan görev: testleri çalıştır")
    assert wait(lambda: got)
    assert got[0]["content"].startswith("telefondan") and got[0]["source"] == "mobile"
    s.cloud.stop()


def test_scheduled_task_delivered_and_acked(mock, tmp_path):
    tasks = []
    mock.state.ai_script = ["Zamanlanmış görev tamam."]
    s = _session(tmp_path, on_event=lambda k, d: tasks.append(d) if k == "remote_task" else None)
    s.signup("t@x.co", "supersecret1", "T")
    t = s.schedule("1 saniye sonra raporu özetle")
    assert t["_where"] == "cloud" and t["prompt"] == "raporu özetle"
    s.start_cloud()
    assert wait(lambda: tasks, timeout=10)
    out = s.run_task(tasks[0])
    assert out == "Zamanlanmış görev tamam."
    assert mock.state.tasks[t["id"]]["status"] == "done"
    s.cloud.stop()


def test_schedule_offline_local(tmp_path):
    s = _session(tmp_path)
    t = s.schedule("yarın 12:00 yedek al")
    assert t["_where"] == "local" and any(x["prompt"] == "yedek al" for x in s.list_tasks())


def test_memory_sync(mock, tmp_path):
    s = _session(tmp_path)
    s.signup("mem@x.co", "supersecret1", "M")
    s.remember("favori dil", "Kotlin")
    assert {"key": "favori dil", "value": "Kotlin"} in s.api.memory()
    from qjarcode.brain import system_prompt
    from qjarcode.config import load_memory

    assert "Kotlin" in system_prompt(user_name="M", memory=load_memory())
    s.cloud.stop()


def test_subagents_parallel_handoffs(mock, tmp_path):
    def handler(body):
        sysmsg = body.get("system", "")
        if "SUBAGENT" in sysmsg:
            role = "worker-1" if "worker-1" in sysmsg else "worker-2"
            return json.dumps({"task_id": "x", "role": role, "status": "completed", "summary": f"{role} bitti",
                               "evidence": ["pytest: 3 passed"]})
        return "ok"

    mock.state.ai_handler = handler
    s = _session(tmp_path)
    s.signup("sub@x.co", "supersecret1", "S")
    out = json.loads(s.agent.run_subagents([{"role": "worker-1", "goal": "a"}, {"role": "worker-2", "goal": "b"}]))
    hs = out["handoffs"]
    assert len(hs) == 2 and all(h["status"] == "completed" for h in hs)
    from qjarcode.agent import handoff_schema

    for k in handoff_schema()["required"]:
        assert k in hs[0]
    s.cloud.stop()


def test_streaming_ai(mock, tmp_path):
    api = Api(mock.base)
    api.token = api.signup("st@x.co", "supersecret1", "S")["token"]
    mock.state.ai_script = ["parça parça akış testi"]
    assert "".join(api.ai_chat_stream([{"role": "user", "content": "x"}])) == "parça parça akış testi"


def test_web_skills_and_release(mock):
    api = Api(mock.base)
    assert api.skills()[0]["slug"] == "web-test"
    assert "Mock skill body" in api.skill("web-test")
    assert api.release_latest()["cli_version"]


def test_cli_headless_run_and_doctor(mock, tmp_path, monkeypatch, capsys):
    from qjarcode import main

    api = Api(mock.base)
    tok = api.signup("cli@x.co", "supersecret1", "Cli")["token"]
    from qjarcode.config import save_token

    save_token(tok)
    mock.state.ai_script = ["Merhaba Cli! Nasıl yardımcı olabilirim?"]
    monkeypatch.chdir(tmp_path)
    assert main.main(["run", "-y", "selam"]) == 0
    assert "Merhaba Cli" in capsys.readouterr().out
    assert main.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert "brainkit 3.7" in out and "VALIDATION: PASS" in out and "cli@x.co" in out
