"""Unit tests: config, i18n, schedule, brain, skills, permissions, tools, parsing, QR, commands, upload, updater."""
import json
import os
import shutil
import subprocess
import sys
import threading
from datetime import datetime, timedelta
from pathlib import Path

import pytest

import qjarcode
from qjarcode import brain, commands, config, i18n, qr, schedule, skills, updater
from qjarcode.agent import parse_tool_calls
from qjarcode.permissions import PermissionManager
from qjarcode.tools import ToolBox, html_to_text


def test_version_and_links():
    assert qjarcode.__version__ == "1.0.0"
    assert qjarcode.WEBSITE == "https://qjc.qjarcode.workers.dev"
    assert "ThT0AltayHR/qjarcode" in qjarcode.GITHUB


def test_config_roundtrip(qjc_home):
    c = config.Config()
    c.set("name", "Muhammed")
    c.set("mascots", False)
    c.set("lang", "en")
    c2 = config.Config()
    assert c2.get("name") == "Muhammed" and c2.get("mascots") is False and c2.get("lang") == "en"
    assert c2.get("auto_update") == "ask"
    text = config.dumps_toml({"a": 1, "b": "x\"y", "c": [1, 2], "t": {"k": True}})
    assert config.loads_toml(text) == {"a": 1, "b": 'x"y', "c": [1, 2], "t": {"k": True}}


def test_token_permissions(qjc_home):
    config.save_token("abc")
    assert config.load_token() == "abc"
    if os.name != "nt":
        assert oct(os.stat(config.token_path()).st_mode)[-3:] == "600"
    config.clear_token()
    assert config.load_token() == ""


def test_i18n():
    i18n.set_lang("tr")
    assert "Modelin ~/x.gguf konumunda" in i18n.t("model_ready", path="~/x.gguf")
    i18n.set_lang("en")
    assert i18n.t("schedule_done") == "Scheduled task set"
    i18n.set_lang("tr")
    assert i18n.t("schedule_done") == "Zamanlanmış görev ayarlandı"


@pytest.mark.parametrize("text,repeat,prompt", [
    ("yarın 12:00'de raporu yaz", "none", "raporu yaz"),
    ("10 dakika sonra testleri çalıştır", "none", "testleri çalıştır"),
    ("her gün 09:00 haberleri özetle", "daily", "haberleri özetle"),
    ("2026-12-05 14:30 deploy", "none", "deploy"),
    ("in 2 hours check CI", "none", "check CI"),
    ("cuma 18:00 yedek al", "none", "yedek al"),
])
def test_parse_schedule(text, repeat, prompt):
    now = datetime(2026, 12, 1, 10, 0, tzinfo=schedule.get_tz())
    at, rep, pr = schedule.parse_schedule(text, now=now)
    assert rep == repeat and pr == prompt and at > now


def test_parse_schedule_values():
    now = datetime(2026, 12, 1, 10, 0, tzinfo=schedule.get_tz())
    at, _, _ = schedule.parse_schedule("yarın 12:00 x", now=now)
    assert (at.day, at.hour, at.minute) == (2, 12, 0)
    at, _, _ = schedule.parse_schedule("10 dakika sonra x", now=now)
    assert at - now == timedelta(minutes=10)
    with pytest.raises(ValueError):
        schedule.parse_schedule("bir ara bakarız", now=now)


def test_local_tasks_due(qjc_home):
    t = schedule.add_local("hello", datetime.now(schedule.get_tz()) - timedelta(seconds=1))
    schedule.add_local("later", datetime.now(schedule.get_tz()) + timedelta(hours=1))
    due = schedule.due_local()
    assert [d["prompt"] for d in due] == ["hello"]
    assert schedule.due_local() == []
    assert schedule.remove_local(t["id"])


def test_brainkit_bundled_and_valid():
    assert (brain.BRAINKIT / "brain.md").is_file()
    errs, _ = brain.validate()
    assert errs == []
    files = brain.resolve_profile("fullstack")
    assert "brain.md" in files and "modules/frontend_engineering.md" in files
    bundle = brain.build_prompt_bundle("minimal")
    assert "MODULE: core/intent_model.md" in bundle
    assert "plan" in brain.command_names() and "debug" in brain.command_names()


def test_system_prompt_personalised():
    sp = brain.system_prompt(user_name="Muhammed", lang="tr", memory={"editor": "vim"}, query="debug a flaky test",
                             tools_doc="## Tools\n- read_file")
    assert "Muhammed" in sp and "editor: vim" in sp and "Turkish" in sp
    assert "BrainKit 3.7 constitution" in sp
    assert len(sp) < 40000
    assert "Relevant BrainKit modules" in sp


def test_brainkit_search():
    hits = brain.search_brainkit("cloudflare workers deploy", 3)
    assert any("cloudflare" in h["rel"] for h in hits)


def _make_archive(tmp: Path) -> Path:
    import zipfile

    root = "QJar-Coder-Brain-Archive-3.7/"
    cards = [
        {"id": "C1", "title": "GGUF export for llama models", "path": "knowledge/a/c1.md", "domain": "ai", "task": "export",
         "stage": "x", "environment": "local", "summary": "convert to gguf", "keywords": ["gguf", "llama"]},
        {"id": "C2", "title": "Flutter release checklist", "path": "knowledge/b/c2.md", "domain": "mobile", "task": "release",
         "stage": "x", "environment": "ci", "summary": "android apk", "keywords": ["flutter", "apk"]},
    ]
    p = tmp / "QJar-Coder-Brain-Archive-3.7-30000.zip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr(root + "index/catalog.jsonl", "\n".join(json.dumps(c) for c in cards))
        z.writestr(root + "knowledge/a/c1.md", "# GGUF card\nUse the gguf writer.")
        z.writestr(root + "knowledge/b/c2.md", "# Flutter card")
    return p


def test_archive_pull_index_search(qjc_home, tmp_path):
    src = _make_archive(tmp_path)
    url = src.as_uri()
    brain.pull(keys=["brain-30k"], urls={"brain-30k": url})
    st = brain.archive_status()
    assert st["index"] and st["cards"] == 2
    hits = brain.search_archive("how to export gguf model", 3)
    assert hits and hits[0]["id"] == "C1"
    assert "gguf writer" in brain.read_card(hits[0])


def test_skill_front_matter_and_git_install(qjc_home, tmp_path):
    if not shutil.which("git"):
        pytest.skip("git missing")
    repo = tmp_path / "my-skills"
    (repo / "skills" / "pdf").mkdir(parents=True)
    (repo / "skills" / "pdf" / "SKILL.md").write_text("---\nname: pdf-tools\ndescription: Work with PDFs\n---\n# PDF\nSteps…")
    (repo / "AGENTS.md").write_text("# Agents\nignored when SKILL.md exists")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.email=a@b", "-c", "user.name=t", "commit", "-qm", "x"], cwd=repo, check=True)
    dest, loaded = skills.add_from_git(str(repo))
    assert [s.slug for s in loaded] == ["pdf-tools"]
    assert skills.find("pdf-tools").summary == "Work with PDFs"
    assert "pdf-tools" in skills.summary_for_prompt()
    assert skills.remove(dest.name)


def test_skill_agents_md_only(qjc_home, tmp_path):
    d = config.skills_dir() / "codex-style"
    d.mkdir()
    (d / "AGENTS.md").write_text("# Repo rules\nAlways run tests.")
    s = skills.find("codex-style")
    assert s and "Always run tests" in s.body()


def test_parse_git_url():
    i = skills.parse_git_url("https://github.com/anthropics/skills/tree/main/document-skills/pdf")
    assert (i["owner"], i["repo"], i["branch"], i["subdir"]) == ("anthropics", "skills", "main", "document-skills/pdf")
    assert skills.parse_git_url("owner/repo")["clone"] == "https://github.com/owner/repo.git"


def test_new_skill(qjc_home):
    p = skills.save_new_skill("My Flow", "does things", "# Steps\n1. a")
    assert p.exists() and skills.find("my-flow")


def test_parse_tool_calls():
    calls, say = parse_tool_calls('Tamam.\n```json\n{"tool_calls":[{"tool":"read_file","args":{"path":"a.py"}}],"say":"okuyorum"}\n```')
    assert calls == [{"tool": "read_file", "args": {"path": "a.py"}}] and say == "okuyorum"
    calls, _ = parse_tool_calls('{"tool": "list_dir", "args": {}}')
    assert calls[0]["tool"] == "list_dir"
    calls, _ = parse_tool_calls("Sonuç: her şey yolunda. {not json}")
    assert calls == []
    calls, _ = parse_tool_calls('{"tool_calls":[{"name":"search","arguments":"{\\"pattern\\":\\"x\\"}"}]}')
    assert calls[0]["args"] == {"pattern": "x"}


def test_permission_modes():
    pm = PermissionManager("ask")
    assert not pm.needs_prompt("read") and pm.needs_prompt("write") and pm.needs_prompt("exec")
    pm.mode = "auto-edit"
    assert not pm.needs_prompt("write") and pm.needs_prompt("exec")
    pm.mode = "full-auto"
    assert not pm.needs_prompt("exec")


def test_permission_ask_flow_and_always():
    seen = []

    def asker(req):
        seen.append(req)
        threading.Timer(0.05, lambda: req.resolve("always")).start()

    pm = PermissionManager("ask", asker=asker)
    assert pm.request("exec", "run_command", "ls")
    assert pm.request("exec", "run_command", "ls -la")  # session-always, no second prompt
    assert len(seen) == 1


def test_permission_remote_resolution():
    mirrored = []
    pm = PermissionManager("ask", mirror=lambda r: mirrored.append(r), timeout=5)
    threading.Timer(0.1, lambda: pm.resolve_remote(mirrored[0].id, "deny")).start()
    assert pm.request("write", "write_file", "x") is False
    assert mirrored[0].source == "mobile"


def test_tools_files_and_exec(tmp_path):
    events = []
    tb = ToolBox(tmp_path, PermissionManager("full-auto"), lambda k, d: events.append(k))
    assert tb.call("write_file", {"path": "pkg/a.py", "content": "x = 1\nprint('hi')\n"}).startswith("OK")
    assert "print('hi')" in tb.call("read_file", {"path": "pkg/a.py"})
    assert tb.call("edit_file", {"path": "pkg/a.py", "old": "x = 1", "new": "x = 2"}).startswith("OK")
    assert "pkg/a.py:1: x = 2" in tb.call("search", {"pattern": r"x = \d"})
    assert "a.py" in tb.call("list_dir", {})
    out = tb.call("run_command", {"command": f'"{sys.executable}" -c "print(6*7)"'})
    assert out.startswith("exit code 0") and "42" in out
    assert "exit code 0" in tb.call("run_python", {"code": "print('py ok')"}) and "preview" in events
    assert tb.call("nope", {}).startswith("ERROR")
    assert "BrainKit" in tb.call("skill_load", {"slug": "cmd-plan"}) or "# /plan" in tb.call("skill_load", {"slug": "cmd-plan"})


def test_tools_denied(tmp_path):
    pm = PermissionManager("ask", asker=lambda r: r.resolve("deny"))
    tb = ToolBox(tmp_path, pm)
    assert tb.call("write_file", {"path": "x.txt", "content": "a"}).startswith("DENIED")
    assert not (tmp_path / "x.txt").exists()
    assert tb.call("run_command", {"command": "echo hi"}).startswith("DENIED")


def test_html_to_text():
    assert html_to_text("<html><script>x</script><h1>Başlık</h1><p>a &amp; b</p></html>").split() == ["Başlık", "a", "&", "b"]


def test_qr_render():
    art = qr.render("qjarcode://login?c=abc")
    lines = art.splitlines()
    assert len(lines) > 10 and all(len(l) == len(lines[0]) for l in lines)
    assert set("".join(lines)) <= set(" █▀▄")


def test_commands_registry():
    names = [n for n, _, _ in commands.all_commands("tr")]
    for c in ["help", "new", "chats", "resume", "model", "theme", "login", "logout", "signup", "qr", "mobile", "2fa",
              "skills", "skill", "brain", "train", "test-model", "upload", "tasks", "schedule", "agents", "permissions",
              "memory", "clear", "export", "update", "doctor", "lang", "exit", "egitim",
              "plan", "debug", "review", "test", "security", "refactor", "deploy", "docs", "explain"]:
        assert c in names, c
    assert commands.filter_commands("/th")[0][0] == "theme"
    assert commands.filter_commands("/tr")[0][0] == "train"


def test_upload_fallback_chain(tmp_path):
    from qjarcode import upload

    f = tmp_path / "m.gguf"
    f.write_bytes(b"GGUF" + b"\0" * 100)
    calls = []

    def bad(p, progress=None):
        calls.append("bad")
        raise RuntimeError("down")

    def good(p, progress=None):
        calls.append("good")
        return "https://files.example/m.gguf"

    meta = upload.upload(f, hosts=[("tiny", 10, bad), ("bad", 10 ** 9, bad), ("good", 10 ** 9, good)])
    assert calls == ["bad", "good"]  # 'tiny' skipped due to size limit
    assert meta["url"].endswith("m.gguf") and meta["host"] == "good" and len(meta["sha256"]) == 64


def test_multipart_streaming(tmp_path):
    from qjarcode.upload import _Multipart

    f = tmp_path / "a.bin"
    f.write_bytes(b"x" * 3000)
    mp = _Multipart({"reqtype": "fileupload"}, "fileToUpload", f)
    body = b""
    while True:
        c = mp.read(1024)
        if not c:
            break
        body += c
    assert len(body) == mp.length and b'name="reqtype"' in body and body.count(b"x") >= 3000


def test_hardware_detect():
    from qjarcode.hardware import detect

    hw = detect()
    assert hw["cpu_cores"] >= 1 and "ram_gb" in hw


# ------------------------------------------------------------ updater
def test_version_compare():
    assert updater.is_newer("1.0.1", "1.0.0")
    assert updater.is_newer("1.10.0", "1.9.9")
    assert not updater.is_newer("1.0.0", "1.0.0")
    assert not updater.is_newer("1.0", "1.0.0")
    assert updater.is_newer("1.0.0", "1.0.0rc1")
    assert not updater.is_newer("0.9", "1.0.0")


def test_update_check_with_mock_newer(mock, monkeypatch):
    from qjarcode.api import Api

    mock.state.cli_latest = "1.2.0"
    monkeypatch.setenv("QJARCODE_PYPI_JSON", mock.base.replace("/api", "") + "/pypi/qjarcode/json")
    info = updater.check(Api(mock.base), timeout=2)
    assert info["update_available"] and info["latest"] == "1.2.0" and info["source"] == "api"
    mock.state.pypi_latest = "1.3.0"
    info = updater.check(Api(mock.base), timeout=2)
    assert info["latest"] == "1.3.0"
    mock.state.cli_latest = "1.0.0"
    mock.state.pypi_latest = "1.0.0"
    assert not updater.check(Api(mock.base), timeout=2)["update_available"]


def test_update_check_never_raises(monkeypatch):
    from qjarcode.api import Api

    monkeypatch.setenv("QJARCODE_PYPI_JSON", "http://127.0.0.1:9/nope")
    info = updater.check(Api("http://127.0.0.1:9/api"), timeout=0.5)
    assert info["update_available"] is False


def test_update_command_variants(monkeypatch):
    monkeypatch.setattr(updater, "install_method", lambda: "pip")
    cmd = updater.update_command()
    assert cmd[:4] == [sys.executable, "-m", "pip", "install"] and "qjarcode" in cmd and "-U" in cmd
    monkeypatch.setattr(updater, "install_method", lambda: "pipx")
    monkeypatch.setattr(updater.shutil, "which", lambda n: "/usr/bin/" + n)
    assert updater.update_command() == ["pipx", "upgrade", "qjarcode"]
    monkeypatch.setattr(updater, "install_method", lambda: "uv")
    assert updater.update_command() == ["uv", "tool", "upgrade", "qjarcode"]


def test_run_update_uses_runner():
    got = []
    assert updater.run_update(log=lambda s: None, runner=lambda c: got.append(c) or 0)
    assert got and "qjarcode" in " ".join(got[0])
    assert updater.yes("") and updater.yes("E") and not updater.yes("h")


def test_cli_update_subcommand(mock, monkeypatch, capsys):
    from qjarcode import main

    mock.state.cli_latest = "9.9.9"
    monkeypatch.setenv("QJARCODE_PYPI_JSON", mock.base.replace("/api", "") + "/pypi/qjarcode/json")
    ran = []
    monkeypatch.setattr(updater, "run_update", lambda *a, **k: ran.append(1) or True)
    assert main.main(["update", "--check"]) == 0
    assert "9.9.9" in capsys.readouterr().out and not ran
    assert main.main(["update", "-y"]) == 0 and ran
    assert main.main(["update", "--set-mode", "never"]) == 0
    assert config.Config().get("auto_update") == "never"
