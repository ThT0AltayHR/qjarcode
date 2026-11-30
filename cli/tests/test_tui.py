"""Headless Textual UI tests (App.run_test / Pilot)."""
import json
import time

import pytest

from qjarcode import mascots
from qjarcode.config import Config
from qjarcode.tui.app import QJCApp
from qjarcode.tui.screens import OnboardingScreen, TrainWizard, ZamanciScreen
from qjarcode.tui.widgets import ChatMessage, MascotStage, PermissionCard, SlashPalette


def _app(**kw):
    cfg = Config()
    cfg.set("onboarded", kw.pop("onboarded", True))
    cfg.set("name", "Muhammed")
    return QJCApp(cfg=cfg, animate=False, check_updates=kw.pop("check_updates", False), **kw)


def _texts(app):
    return "\n".join(m.content_text for m in app.query(ChatMessage))


async def wait_for(pilot, pred, timeout=8.0):
    end = time.time() + timeout
    while time.time() < end:
        await pilot.pause(0.05)
        if pred():
            return True
    return False


def test_sprites_all_states():
    for st in mascots.STATES:
        for f in range(4):
            g = mascots.make_sprite(st, f)
            assert len(g) == mascots.H and all(len(r) == mascots.W for r in g)
            assert sum(c != "." for r in g for c in r) > 40
    # eyes (K) present on awake states and antennae above the body
    g = mascots.make_sprite("idle", 0)
    assert any("K" in r for r in g) and "W" in "".join("".join(r) for r in g)
    rows = mascots.render_sprite(g)
    assert len(rows) == 8 and all(len(r.plain) == 16 for r in rows)


def test_stage_agents_walk_and_talk():
    st = mascots.Stage(3, seed=1)
    st.width = 90
    st.set_mode("write")
    xs0 = [a.x for a in st.agents]
    for _ in range(200):
        st.tick()
    assert [a.x for a in st.agents] != xs0  # they moved toward each other
    out = st.render(90)
    assert len(out.plain.splitlines()) == mascots.Stage.HEIGHT
    st.set_mode("success")
    assert any(a.bubble for a in st.agents)


def test_zamanci_timeline_phases():
    tl = mascots.ZamanciTimeline("yarın testleri çalıştır ve raporla".split(), 72)
    seen = set()
    for _ in range(400):
        tl.tick()
        seen.add(tl.phase)
        if tl.done:
            break
    assert tl.done and {"run_in", "pack", "shoulder", "carry_out", "draw_clock", "celebrate"} <= seen
    assert tl.packed == "yarın testleri çalıştır ve raporla".split()
    assert "12" in "".join(tl.clock_lines())


async def test_app_starts_and_palette_filters():
    app = _app()
    async with app.run_test(size=(120, 40)) as pilot:
        assert app.query_one(MascotStage)
        assert "Hoş geldin Muhammed" in _texts(app)
        await pilot.press("slash", "t", "h")
        pal = app.query_one(SlashPalette)
        assert pal.has_class("visible") and pal.get_option_at_index(0).id == "theme"
        await pilot.press("tab")
        assert app.query_one("#prompt").value == "/theme "
        await pilot.press(*"amber", "enter")
        await pilot.pause()
        assert app.theme == "qjc-amber" and app.cfg.get("theme") == "amber"
        await pilot.press("slash")
        await pilot.press("escape")
        assert not pal.has_class("visible")


async def test_all_themes_apply():
    app = _app()
    async with app.run_test(size=(100, 32)) as pilot:
        for n, tn in (("gündüz", "qjc-gunduz"), ("violet", "qjc-violet"), ("gece", "qjc-gece")):
            app.run_command(f"/theme {n}")
            await pilot.pause()
            assert app.theme == tn


async def test_onboarding_flow():
    app = _app(onboarded=False)
    async with app.run_test(size=(120, 50)) as pilot:
        assert isinstance(app.screen, OnboardingScreen)
        app.screen.query_one("#onb-name").value = "Ali"
        app.screen.query_one("#theme-violet").value = True
        app.screen.query_one("#perm-auto-edit").value = True
        await pilot.pause()
        await pilot.click("#acc-skip")
        await pilot.pause()
        assert not isinstance(app.screen, OnboardingScreen)
        assert app.cfg.get("onboarded") is True and app.cfg.get("name") == "Ali"
        assert app.cfg.get("theme") == "violet" and app.cfg.get("permission_mode") == "auto-edit"
        assert app.session.perms.mode == "auto-edit"


async def test_chat_with_agent_and_permission_card(mock, tmp_path):
    from qjarcode.config import save_token
    from qjarcode.api import Api

    tok = Api(mock.base).signup("tui@x.co", "supersecret1", "Muhammed")["token"]
    save_token(tok)
    mock.state.ai_script = [json.dumps({"tool_calls": [{"tool": "write_file", "args": {"path": "t.txt", "content": "hi"}}]}),
                            "Yazdım Muhammed!"]
    app = _app()
    app.session.toolbox.root = tmp_path
    app.session.perms.mode = "ask"
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press(*"dosya yaz", "enter")
        assert await wait_for(pilot, lambda: len(app.query(PermissionCard)) == 1)
        await pilot.click("#perm-allow")
        assert await wait_for(pilot, lambda: "Yazdım Muhammed!" in _texts(app))
        assert (tmp_path / "t.txt").read_text() == "hi"
        assert any(m["kind"] == "permission" for m in mock.state.messages)


async def test_zamanci_screen_schedule(tmp_path):
    app = _app()
    async with app.run_test(size=(120, 40)) as pilot:
        app.run_command("/schedule 5 dakika sonra testleri çalıştır")
        await pilot.pause()
        assert isinstance(app.screen, ZamanciScreen)
        assert await wait_for(pilot, lambda: not isinstance(app.screen, ZamanciScreen), timeout=20)
        assert "Zamanlanmış görev ayarlandı" in _texts(app)
        app.run_command("/tasks")
        await pilot.pause()
        assert "testleri çalıştır" in _texts(app)


async def test_train_wizard_opens_and_cancels():
    app = _app()
    async with app.run_test(size=(130, 50)) as pilot:
        app.run_command("/train")
        await pilot.pause(0.3)
        assert isinstance(app.screen, TrainWizard)
        assert "parametre" in str(app.screen.query_one("#tw-estimate").render())
        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, TrainWizard)


async def test_misc_commands():
    app = _app()
    async with app.run_test(size=(120, 40)) as pilot:
        for c in ("/permissions full-auto", "/memory editor=helix", "/brain status", "/lang en", "/lang tr", "/unknowncmd"):
            app.run_command(c)
            await pilot.pause()
        txt = _texts(app)
        assert "full-auto" in txt and "editor" in txt and "BrainKit 3.7" in txt and "Bilinmeyen komut" in txt
        app.run_command("/help")
        await pilot.pause()
        body = str(app.screen.query_one("#info-body").render())
        assert "/train" in body and "/schedule" in body and "/plan" in body


async def test_update_prompt_on_start(mock, monkeypatch):
    from qjarcode import updater
    from qjarcode.tui.screens import ConfirmScreen

    mock.state.cli_latest = "2.0.0"
    monkeypatch.delenv("QJARCODE_SKIP_UPDATE_CHECK", raising=False)
    monkeypatch.setenv("QJARCODE_PYPI_JSON", mock.base.replace("/api", "") + "/pypi/qjarcode/json")
    ran = []
    monkeypatch.setattr(updater, "run_update", lambda *a, **k: ran.append(1) or True)
    app = _app(check_updates=True)
    async with app.run_test(size=(120, 40)) as pilot:
        assert await wait_for(pilot, lambda: isinstance(app.screen, ConfirmScreen))
        assert "2.0.0" in str(app.screen.q)
        await pilot.press("e")
        assert await wait_for(pilot, lambda: ran and app.reexec_after, timeout=5)
