"""QJar~Coder Textual application."""
from __future__ import annotations

import os
import shlex
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from rich.text import Text
from textual import events, on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical, VerticalScroll
from textual.widgets import Input, OptionList, Static

from .. import GITHUB, PYPI, WEBSITE, __version__, brain, commands, i18n, skills, updater
from ..config import Config, load_memory, model_output_dir
from ..i18n import t
from ..permissions import MODES, PermissionRequest
from ..session import Session
from . import themes
from .screens import (ConfirmScreen, InfoScreen, LoginScreen, MobileScreen, OnboardingScreen, QRLoginScreen,
                      TrainWizard, TwoFAScreen, ZamanciScreen)
from .widgets import ChatMessage, Header, MascotStage, PermissionCard, SlashPalette, StatusBar

CSS = """
Screen { background: $background; color: $foreground; layers: base overlay; }
#root { height: 1fr; padding: 0 1; }
.glass { background: $surface 78%; border: round $foreground 12%; padding: 0 1; }
#top { height: auto; margin: 0 0 0 0; }
Header { height: 3; margin: 0 0 0 0; }
MascotStage { height: 11; }
#chat { height: 1fr; margin-top: 0; scrollbar-color: $primary 40%; scrollbar-size-vertical: 1; }
.msg { margin: 0 0 1 0; padding: 0 1; height: auto; }
.msg-user { background: $primary 10%; border-left: thick $primary; }
.msg-assistant { background: $panel 55%; border: round $foreground 8%; padding: 0 1; }
.msg-system { color: $text-muted; }
.msg-tool { color: $text-muted; padding: 0 2; margin: 0; }
.msg-error { color: $error; border-left: thick $error; }
.msg-event { color: $secondary; }
.perm-card { height: auto; background: $warning 10%; border: round $warning 60%; padding: 0 1; margin: 0 0 1 0; }
.perm-buttons { height: auto; }
.perm-buttons Button { margin-right: 1; min-width: 12; }
#palette { layer: overlay; dock: bottom; offset: 0 -4; max-height: 14; height: auto; margin: 0 1;
           background: $surface 96%; border: round $primary 55%; display: none; }
#palette.visible { display: block; }
#prompt { margin: 0 0 0 0; border: round $primary 45%; background: $surface 70%; }
#prompt:focus { border: round $primary; }
StatusBar { height: 1; color: $text-muted; padding: 0 1; }
.dialog { width: 74; max-width: 96%; height: auto; max-height: 92%; padding: 1 2; background: $surface 96%;
          border: round $primary 55%; }
.dialog.wide { width: 100; }
.dialog-title { text-style: bold; color: $primary; margin-bottom: 1; }
.dialog-scroll { height: auto; max-height: 30; }
.dialog Input { margin-bottom: 1; }
.dialog Label { margin-top: 1; color: $text-muted; }
.row { height: auto; margin-top: 1; }
.row Button { margin-right: 1; }
.wrap { layout: horizontal; }
.muted { color: $text-muted; }
.error-text { color: $error; height: auto; }
.qr-art { width: auto; height: auto; margin: 1 0; }
.secret { color: $accent; text-style: bold; margin-bottom: 1; }
ModalScreen { align: center middle; background: $background 70%; }
#onb { align: center middle; }
.onb { width: 80; }
.zamanci { width: 80; }
.z-input { border: round $primary 50%; padding: 0 1; margin-top: 1; }
.z-msg { margin-top: 1; height: 1; }
"""


class QJCApp(App):
    TITLE = "QJar~Coder"
    CSS = CSS
    BINDINGS = [
        Binding("ctrl+c", "interrupt", "Durdur", show=False, priority=True),
        Binding("ctrl+d", "quit", "Çık", show=False),
        Binding("ctrl+l", "clear", "Temizle", show=False),
        Binding("escape", "hide_palette", show=False),
    ]

    def __init__(self, cfg: Optional[Config] = None, session: Optional[Session] = None, animate: bool = True,
                 check_updates: bool = True, onboarding: Optional[bool] = None):
        super().__init__()
        self.cfg = cfg or Config()
        i18n.set_lang(self.cfg.get("lang"))
        self.session = session or Session(self.cfg)
        self.session.on_event = self._session_event
        self.session.perms.asker = self._ask_permission
        self.animate = animate
        self.check_updates = check_updates
        self.force_onboarding = onboarding
        self.busy = False
        self.pending_inputs: List[tuple] = []
        self.perm_cards: Dict[str, PermissionCard] = {}
        self.reexec_after = False
        self.update_info: Dict[str, Any] = {}
        self.last_state = "idle"
        self.online = False
        self.train_stop: Optional[threading.Event] = None
        self.last_gguf: Optional[str] = None
        self._ui_thread = threading.get_ident()
        self.log_lines: List[str] = []

    # ------------------------------------------------------------ layout
    def compose(self) -> ComposeResult:
        spec = themes.SPECS[themes.normalize(self.cfg.get("theme"))]
        with Vertical(id="root"):
            with Vertical(id="top", classes="glass"):
                yield Header(accent=str(spec["primary"]), muted=str(spec["muted"]), id="header")
                yield MascotStage(lang=i18n.get_lang(), palette=str(spec["mascot"]), animate=self.animate, id="stage")
            yield VerticalScroll(id="chat")
            yield SlashPalette(id="palette")
            yield Input(placeholder=t("input_placeholder"), id="prompt")
            yield StatusBar(id="status")

    def on_mount(self) -> None:
        self._ui_thread = threading.get_ident()
        themes.register(self)
        self.apply_theme(self.cfg.get("theme"), save=False)
        self.query_one("#prompt", Input).focus()
        need_onb = self.force_onboarding if self.force_onboarding is not None else not self.cfg.get("onboarded")
        if need_onb:
            self.push_screen(OnboardingScreen(self.cfg), self._onboarding_done)
        else:
            self._after_start()
        self.set_interval(15, self._check_local_tasks)
        self.set_interval(5, self._update_status)

    def on_unmount(self) -> None:
        try:
            self.session.cloud.stop()
        except Exception:
            pass

    def _after_start(self) -> None:
        if self.session.signed_in:
            self._bg_refresh_me()
        name = self.session.name
        self.add_msg("system", t("welcome_name", name=name) if name else t("welcome"))
        if not self.session.signed_in:
            self.add_msg("system", t("not_signed_in"))
        self._update_status()
        if self.check_updates and not updater.should_skip() and self.cfg.get("auto_update") != "never":
            updater.check_async(self.session.api, lambda info: self._ui(self._update_found, info))

    @work(thread=True)
    def _bg_refresh_me(self) -> None:
        self.session.refresh_me()
        self.session.start_cloud()
        self._ui(self._update_status)

    # ------------------------------------------------------------ helpers
    def _ui(self, fn: Callable, *a: Any) -> Any:
        if threading.get_ident() == self._ui_thread:
            return fn(*a)
        try:
            return self.call_from_thread(fn, *a)
        except RuntimeError:
            return None

    def add_msg(self, role: str, content: str, who: str = "") -> ChatMessage:
        chat = self.query_one("#chat", VerticalScroll)
        if not who:
            who = {"user": "🧑 " + (self.session.name or ("Sen" if i18n.get_lang() == "tr" else "You")),
                   "assistant": "◆ QJC"}.get(role, "")
        m = ChatMessage(role, content, who=who)
        chat.mount(m)
        chat.scroll_end(animate=False)
        self.log_lines.append(f"[{role}] {content}")
        return m

    def apply_theme(self, name: str, save: bool = True) -> str:
        n = themes.normalize(name)
        try:
            self.theme = f"qjc-{n}"
        except Exception:
            pass
        spec = themes.SPECS[n]
        try:
            stage = self.query_one("#stage", MascotStage)
            bubble = f"bold {spec['background']} on {spec['accent']}"
            stage.set_palette(str(spec["mascot"]), bubble, str(spec["accent"]))
            hdr = self.query_one("#header", Header)
            hdr.accent, hdr.muted = str(spec["primary"]), str(spec["muted"])
            hdr.refresh()
        except Exception:
            pass
        if save:
            self.cfg.set("theme", n)
        return n

    def _update_status(self) -> None:
        try:
            bar = self.query_one("#status", StatusBar)
        except Exception:
            return
        s = self.session
        model = self.cfg.get("model") or "gemini-3.5-flash-lite"
        cwd = str(s.toolbox.root).replace(str(Path.home()), "~")
        net = ("● " + t("online")) if (s.signed_in and s.cloud.online) else ("○ " + t("offline"))
        who = s.name or "—"
        paired = f" · {self.cfg.get('terminal_id')}" if self.cfg.get("terminal_id") else ""
        upd = f" · ⬆ {self.update_info.get('latest')}" if self.update_info.get("update_available") else ""
        bar.update(Text.assemble((" QJC ", "bold reverse"), f"  {model}  ·  {cwd}  ·  izin: {s.perms.mode}  ·  ",
                                 (net, "bold"), f"  ·  {who}{paired}{upd}"))

    def set_state(self, state: str, task: str = "") -> None:
        stage = self.query_one("#stage", MascotStage)
        hdr = self.query_one("#header", Header)
        if state == "think" and self.last_state == "error":
            state = "fix"
        mode = {"think": "think", "write": "write", "run": "run", "error": "error", "fix": "fix",
                "success": "success", "idle": "idle", "sleep": "sleep", "train": "train"}.get(state, "idle")
        stage.set_mode(mode)
        idx = {"think": 0, "fix": 1, "write": 1, "run": 2, "train": 2, "success": 4}.get(mode, hdr.stage_idx)
        if mode == "run" and any(k in task.lower() for k in ("test", "pytest", "jest", "check")):
            idx = 3
        if mode == "idle":
            idx = -1
        hdr.stage_idx = idx
        self.last_state = state

    # ------------------------------------------------------------ onboarding
    def _onboarding_done(self, v: Optional[Dict[str, Any]]) -> None:
        v = v or {}
        for k in ("lang", "name", "theme", "permission_mode"):
            if v.get(k) is not None and v.get(k) != "":
                self.cfg.set(k, v[k], save=False)
        self.cfg.set("onboarded", True)
        i18n.set_lang(self.cfg.get("lang"))
        self.session.perms.mode = self.cfg.get("permission_mode")
        self.session.agent.user_name = self.session.name
        self.apply_theme(self.cfg.get("theme"))
        acc = v.get("account", "skip")
        self._after_start()
        if acc == "login":
            self.cmd_login("")
        elif acc == "signup":
            self.cmd_signup("")
        elif acc == "qr":
            self.cmd_qr("")

    # ------------------------------------------------------------ palette & input
    @on(Input.Changed, "#prompt")
    def _changed(self, e: Input.Changed) -> None:
        pal = self.query_one("#palette", SlashPalette)
        v = e.value
        if v.startswith("/") and " " not in v:
            pal.set_items(commands.filter_commands(v, i18n.get_lang()))
            pal.add_class("visible")
        else:
            pal.remove_class("visible")

    def palette_visible(self) -> bool:
        return self.query_one("#palette", SlashPalette).has_class("visible")

    def action_hide_palette(self) -> None:
        self.query_one("#palette", SlashPalette).remove_class("visible")

    def on_key(self, event: events.Key) -> None:
        if not self.palette_visible() or not isinstance(self.focused, Input):
            if isinstance(self.focused, Input) and event.key in ("y", "a", "n") and self.perm_cards and not self.focused.value:
                card = list(self.perm_cards.values())[-1]
                self._decide(card, {"y": "approve", "a": "always", "n": "deny"}[event.key])
                event.prevent_default()
                event.stop()
            return
        pal = self.query_one("#palette", SlashPalette)
        if event.key in ("down", "up"):
            n = pal.option_count
            if n:
                cur = pal.highlighted or 0
                pal.highlighted = (cur + (1 if event.key == "down" else -1)) % n
            event.prevent_default()
            event.stop()
        elif event.key == "tab":
            self._complete_from_palette()
            event.prevent_default()
            event.stop()

    def _complete_from_palette(self) -> Optional[str]:
        pal = self.query_one("#palette", SlashPalette)
        if pal.highlighted is None or not pal.option_count:
            return None
        name = pal.get_option_at_index(pal.highlighted).id or ""
        inp = self.query_one("#prompt", Input)
        inp.value = f"/{name} "
        inp.cursor_position = len(inp.value)
        pal.remove_class("visible")
        return name

    @on(OptionList.OptionSelected, "#palette")
    def _picked(self, e: OptionList.OptionSelected) -> None:
        inp = self.query_one("#prompt", Input)
        inp.value = f"/{e.option.id} "
        inp.cursor_position = len(inp.value)
        self.query_one("#palette", SlashPalette).remove_class("visible")
        inp.focus()

    @on(Input.Submitted, "#prompt")
    def _submitted(self, e: Input.Submitted) -> None:
        text = e.value.strip()
        if self.palette_visible() and text.startswith("/") and " " not in text:
            items = commands.filter_commands(text, i18n.get_lang())
            exact = any(n == text[1:] for n, _, _ in items)
            if not exact and items:
                name = self._complete_from_palette()
                if name and not commands.BUILTIN.get(name, ("",))[0]:
                    text = f"/{name}"
                else:
                    return
        self.query_one("#prompt", Input).value = ""
        self.action_hide_palette()
        if not text:
            return
        self.handle_input(text)

    def handle_input(self, text: str) -> None:
        if text.startswith("/"):
            self.run_command(text)
            return
        self.add_msg("user", text)
        self.start_agent(text)

    # ------------------------------------------------------------ agent
    def start_agent(self, text: str, source: str = "terminal") -> None:
        if self.busy:
            self.pending_inputs.append((text, source))
            self.add_msg("system", "Sıraya alındı." if i18n.get_lang() == "tr" else "Queued.")
            return
        self.busy = True
        self._agent_worker(text, source)

    @work(thread=True, group="agent")
    def _agent_worker(self, text: str, source: str) -> None:
        try:
            if source == "task":
                self.session.run_task({"prompt": text, "id": ""})
            else:
                self.session.ask(text, source=source)
        except Exception as e:
            self._ui(self.add_msg, "error", f"{type(e).__name__}: {e}")
        finally:
            self._ui(self._agent_done)

    def _agent_done(self) -> None:
        self.busy = False
        self.set_timer(4, lambda: self.set_state("idle") if not self.busy else None)
        if self.pending_inputs:
            text, source = self.pending_inputs.pop(0)
            self.start_agent(text, source)

    def action_interrupt(self) -> None:
        if self.busy:
            self.session.agent.cancel.set()
            self.add_msg("system", "Durduruluyor…" if i18n.get_lang() == "tr" else "Stopping…")
        elif self.train_stop is not None and not self.train_stop.is_set():
            self.train_stop.set()
            self.add_msg("system", "Eğitim durduruluyor; checkpoint kaydedilip GGUF dışa aktarılacak.")
        else:
            self.exit()

    def _session_event(self, kind: str, data: Dict[str, Any]) -> None:
        self._ui(self._handle_event, kind, data)

    def _handle_event(self, kind: str, data: Dict[str, Any]) -> None:
        if kind == "status":
            self.set_state(data.get("agent_state", "idle"), str(data.get("task", "")))
        elif kind == "assistant":
            self.add_msg("assistant", data.get("text", ""))
        elif kind == "say":
            self.add_msg("system", "◆ " + data.get("text", ""))
        elif kind == "tool_call":
            args = data.get("args") or {}
            brief = args.get("path") or args.get("command") or args.get("pattern") or args.get("url") or args.get("slug") or args.get("query") or ""
            self.add_msg("tool", f"⚙ {data.get('tool')} {str(brief)[:120]}")
        elif kind == "tool_result":
            res = str(data.get("result", ""))
            first = res.splitlines()[0][:160] if res else ""
            self.add_msg("tool", ("  ✓ " if data.get("ok") else "  ✗ ") + first)
        elif kind == "subagent":
            self.add_msg("event", f"🤖 {data.get('role')} · {data.get('status')} {data.get('goal', '')[:80]}")
        elif kind == "online":
            self.online = bool(data.get("online"))
            self._update_status()
        elif kind == "permission_resolved":
            req: PermissionRequest = data["request"]
            card = self.perm_cards.pop(req.id, None)
            if card is not None:
                src = "📱 mobil" if req.source == "mobile" else "terminal"
                card.mark(f"{req.action}: {'onaylandı' if req.decision in ('approve', 'always') else 'reddedildi'} ({src})")
        elif kind == "remote_message":
            text = str(data.get("content", ""))
            self.add_msg("user", text, who="📱 " + (self.session.name or "Mobil"))
            self.start_agent(text, source="mobile")
        elif kind == "remote_task":
            self.add_msg("event", f"⏰ Zamanlanmış görev: {data.get('prompt', '')}")
            self._run_task_worker(data)

    @work(thread=True)
    def _run_task_worker(self, task: Dict[str, Any]) -> None:
        while self.busy:
            time.sleep(0.5)
        self._ui(setattr, self, "busy", True)
        try:
            self.session.run_task(task)
        finally:
            self._ui(self._agent_done)

    def _check_local_tasks(self) -> None:
        for task in self.session.due_local_tasks():
            self._handle_event("remote_task", task)

    # ------------------------------------------------------------ permissions
    def _ask_permission(self, req: PermissionRequest) -> None:
        self._ui(self._mount_perm, req)

    def _mount_perm(self, req: PermissionRequest) -> None:
        card = PermissionCard(req, (t("perm_title"), t("perm_allow"), t("perm_always"), t("perm_deny")))
        self.perm_cards[req.id] = card
        chat = self.query_one("#chat", VerticalScroll)
        chat.mount(card)
        chat.scroll_end(animate=False)
        self.query_one("#stage", MascotStage).say("İzin lazım!" if i18n.get_lang() == "tr" else "Need permission!")

    @on(PermissionCard.Decided)
    def _perm_decided(self, e: PermissionCard.Decided) -> None:
        self._decide(e.card, e.decision)

    def _decide(self, card: PermissionCard, decision: str) -> None:
        card.request.resolve(decision, "terminal")

    # ------------------------------------------------------------ updates
    def _update_found(self, info: Dict[str, Any]) -> None:
        self.update_info = info
        self._update_status()
        if not info.get("update_available"):
            return
        latest = info.get("latest")
        mode = self.cfg.get("auto_update") or "ask"
        if mode == "always":
            self._do_update(str(latest))
        elif mode == "ask":
            q = updater.prompt_text(str(latest), i18n.get_lang())
            if info.get("changelog"):
                q += "\n\n" + str(info["changelog"])[:600]
            self.push_screen(ConfirmScreen(q), lambda ok: self._do_update(str(latest)) if ok else None)

    def _do_update(self, latest: str) -> None:
        self.add_msg("event", f"⬆ Güncelleniyor → {latest}")
        self._update_worker(latest)

    @work(thread=True)
    def _update_worker(self, latest: str) -> None:
        ok = updater.run_update("", log=lambda s: self._ui(self.add_msg, "tool", s))
        if ok:
            self._ui(self.add_msg, "event", "✓ Güncellendi, yeniden başlatılıyor…")
            self.reexec_after = True
            time.sleep(0.8)
            self._ui(self.exit)
        else:
            self._ui(self.add_msg, "error", "Güncelleme başarısız. Elle: pip install -U qjarcode")

    # ------------------------------------------------------------ commands
    def run_command(self, text: str) -> None:
        parts = text[1:].split(" ", 1)
        name = parts[0].strip().lower()
        arg = parts[1].strip() if len(parts) > 1 else ""
        fn = getattr(self, "cmd_" + name.replace("-", "_"), None)
        if name == "2fa":
            fn = self.cmd_twofa
        if fn is not None:
            fn(arg)
            return
        if name in brain.command_names():
            self.add_msg("user", text)
            self.busy = True
            self._brainkit_worker(name, arg)
            return
        sk = skills.find(name)
        if sk is not None and sk.source != "builtin":
            self.add_msg("user", text)
            self.start_agent(f"Use the skill '{sk.slug}' (load it with skill_load first). Request: {arg or 'apply it to this project'}")
            return
        self.add_msg("error", t("unknown_cmd", cmd="/" + name))

    @work(thread=True, group="agent")
    def _brainkit_worker(self, name: str, arg: str) -> None:
        try:
            self.session.run_brainkit_command(name, arg)
        finally:
            self._ui(self._agent_done)

    def cmd_help(self, arg: str) -> None:
        lines = Text()
        lines.append("Komutlar\n" if i18n.get_lang() == "tr" else "Commands\n", "bold")
        for n, a, d in commands.all_commands(i18n.get_lang()):
            lines.append(f"  /{n}", "bold")
            lines.append(f" {a}" if a else "", "dim")
            lines.append(f"  {d}\n")
        lines.append("\nKısayollar: / palet · ↑↓ seç · Tab tamamla · Ctrl+C durdur · Ctrl+L temizle · Ctrl+D çık\n", "dim")
        lines.append(f"{WEBSITE} · {GITHUB} · {PYPI}", "dim")
        self.push_screen(InfoScreen("QJar~Coder " + __version__, lines))

    def cmd_new(self, arg: str) -> None:
        self.session.new_chat()
        self.query_one("#chat", VerticalScroll).remove_children()
        self.add_msg("system", t("new_chat"))

    def cmd_clear(self, arg: str) -> None:
        self.query_one("#chat", VerticalScroll).remove_children()

    def action_clear(self) -> None:
        self.cmd_clear("")

    def cmd_exit(self, arg: str) -> None:
        self.exit()

    cmd_quit = cmd_exit

    def cmd_theme(self, arg: str) -> None:
        if not arg:
            names = themes.THEME_NAMES
            cur = themes.normalize(self.cfg.get("theme"))
            arg = names[(names.index(cur) + 1) % len(names)]
        n = self.apply_theme(arg)
        self.add_msg("system", t("theme_set", theme=themes.THEME_LABELS[n]))

    def cmd_lang(self, arg: str) -> None:
        lang = arg or ("en" if i18n.get_lang() == "tr" else "tr")
        i18n.set_lang(lang)
        self.cfg.set("lang", i18n.get_lang())
        self.query_one("#stage", MascotStage).stage.lang = i18n.get_lang()
        self.query_one("#prompt", Input).placeholder = t("input_placeholder")
        self.add_msg("system", t("lang_set"))

    def cmd_permissions(self, arg: str) -> None:
        if arg in MODES:
            self.session.perms.mode = arg
            self.cfg.set("permission_mode", arg)
        self.add_msg("system", f"İzin modu: {self.session.perms.mode}  (ask | auto-edit | full-auto)")
        self._update_status()

    def cmd_memory(self, arg: str) -> None:
        if "=" in arg:
            k, v = arg.split("=", 1)
            self.session.remember(k.strip(), v.strip())
            self.add_msg("system", t("mem_saved", key=k.strip()))
        elif arg:
            key = arg[:40]
            self.session.remember(key, arg)
            self.add_msg("system", t("mem_saved", key=key))
        else:
            mem = load_memory()
            self.add_msg("system", "\n".join(f"• {k}: {v}" for k, v in mem.items()) or "Hafıza boş. /memory anahtar=değer")

    def cmd_model(self, arg: str) -> None:
        if arg:
            self.cfg.set("model", "" if arg in ("default", "varsayılan") else arg)
            self.add_msg("system", f"Model: {self.cfg.get('model') or 'sunucu varsayılanı'}")
            self._update_status()
            return
        self._model_worker()

    @work(thread=True)
    def _model_worker(self) -> None:
        try:
            d = self.session.api.ai_model()
            self._ui(self.add_msg, "system", f"Aktif model: {d.get('active_model')} · varsayılan: {d.get('default_model')}"
                                             f" · seçili: {self.cfg.get('model') or 'sunucu'}")
        except Exception as e:
            self._ui(self.add_msg, "error", str(e))

    def cmd_export(self, arg: str) -> None:
        p = self.session.export_markdown(Path(arg) if arg else None)
        self.add_msg("system", f"Dışa aktarıldı: {p}")

    def cmd_doctor(self, arg: str) -> None:
        self._doctor_worker()

    @work(thread=True)
    def _doctor_worker(self) -> None:
        from ..doctor import format_checks, run

        self._ui(self.add_msg, "system", "```\n" + format_checks(run()) + "\n```")

    def cmd_update(self, arg: str) -> None:
        self.add_msg("system", "Güncellemeler kontrol ediliyor…" if i18n.get_lang() == "tr" else "Checking for updates…")
        self._update_check_worker()

    @work(thread=True)
    def _update_check_worker(self) -> None:
        info = updater.check(self.session.api, timeout=5)
        if not info.get("update_available"):
            self._ui(self.add_msg, "system", f"✓ En güncel sürümdesin ({__version__}).")
        else:
            prev = self.cfg.get("auto_update")
            if prev == "never":
                self.cfg.data["auto_update"] = "ask"
            self._ui(self._update_found, info)
            self.cfg.data["auto_update"] = prev

    # --- account
    def cmd_login(self, arg: str) -> None:
        self.push_screen(LoginScreen(False, self.cfg.get("email") or ""), self._login_result)

    def cmd_signup(self, arg: str) -> None:
        self.push_screen(LoginScreen(True, "", self.cfg.get("name") or ""), lambda v: self._login_result(v, True))

    def _login_result(self, v: Optional[Dict[str, str]], signup: bool = False) -> None:
        if v:
            self._auth_worker(v, signup)

    @work(thread=True)
    def _auth_worker(self, v: Dict[str, str], signup: bool) -> None:
        from ..api import ApiError

        try:
            if signup:
                self.session.signup(v["email"], v["password"], v.get("name") or self.cfg.get("name") or "")
            else:
                self.session.login(v["email"], v["password"], v.get("totp", ""))
            self._ui(self.add_msg, "event", "✓ " + t("signed_in_as", name=self.session.name))
            self._ui(self._update_status)
        except ApiError as e:
            if e.code == "totp_required":
                self._ui(self.add_msg, "error", "2FA kodu gerekli — tekrar /login yap ve kodu gir.")
            else:
                self._ui(self.add_msg, "error", f"Giriş başarısız: {e.message}")

    def cmd_qr(self, arg: str) -> None:
        def done(ok: Optional[bool]) -> None:
            if ok:
                self.add_msg("event", "✓ " + t("signed_in_as", name=self.session.name))
                self._update_status()
        self.push_screen(QRLoginScreen(self.session), done)

    def cmd_logout(self, arg: str) -> None:
        self.session.logout()
        self.add_msg("system", t("logout_ok"))
        self._update_status()

    def _need_login(self) -> bool:
        if not self.session.signed_in:
            self.add_msg("error", t("not_signed_in"))
            return True
        return False

    def cmd_mobile(self, arg: str) -> None:
        if self._need_login():
            return
        self.push_screen(MobileScreen(self.session))

    def cmd_twofa(self, arg: str) -> None:
        if self._need_login():
            return
        if arg.startswith("disable"):
            code = arg.split()[-1] if len(arg.split()) > 1 else ""
            try:
                self.session.api.totp_disable(code)
                self.add_msg("system", "2FA kapatıldı.")
            except Exception as e:
                self.add_msg("error", str(e))
            return
        self.push_screen(TwoFAScreen(self.session), lambda ok: self.add_msg("event", "✓ 2FA etkin. Girişte kod istenecek.") if ok else None)

    # --- chats
    def cmd_chats(self, arg: str) -> None:
        if self._need_login():
            return
        self._chats_worker()

    @work(thread=True)
    def _chats_worker(self) -> None:
        try:
            chats = self.session.api.chats()
        except Exception as e:
            self._ui(self.add_msg, "error", str(e))
            return
        lines = [f"{'💻' if c.get('origin') == 'terminal' else '💬'} {c.get('id')}  {c.get('title', '')}  ({c.get('updated_at', '')})"
                 for c in chats[:40]]
        self._ui(self.add_msg, "system", "\n".join(lines) or "Sohbet yok.")

    def cmd_resume(self, arg: str) -> None:
        if self._need_login() or not arg:
            return
        self._resume_worker(arg)

    @work(thread=True)
    def _resume_worker(self, cid: str) -> None:
        try:
            msgs = self.session.api.messages(cid)
        except Exception as e:
            self._ui(self.add_msg, "error", str(e))
            return
        self.cfg.set("chat_id", cid)
        self.session.agent.history = [{"role": "user" if m.get("role") == "user" else "assistant", "content": m.get("content", "")}
                                      for m in msgs if m.get("kind", "text") == "text" and m.get("role") in ("user", "assistant")]
        for m in msgs[-30:]:
            if m.get("kind", "text") == "text" and m.get("role") in ("user", "assistant"):
                self._ui(self.add_msg, m["role"], m.get("content", ""))
        self._ui(self.add_msg, "system", f"Sohbete devam: {cid}")

    # --- skills / brain
    def cmd_skills(self, arg: str) -> None:
        inst = skills.installed_skills()
        txt = Text()
        txt.append("Yüklü skill'ler\n" if inst else "Yüklü skill yok — /skill add <git-url>\n", "bold")
        for s in inst:
            txt.append(f"  • {s.slug}", "bold")
            txt.append(f"  {s.summary[:90]}\n")
        txt.append("\nBrainKit 3.7 (dahili): ", "bold")
        txt.append(", ".join("/" + c for c in commands.brainkit_commands()) + "\n")
        txt.append(f"+ {len(skills.builtin_skills())} modül/iş akışı (skill_load ile)\n", "dim")
        self.push_screen(InfoScreen("Skills", txt))
        self._web_skills_worker()

    @work(thread=True)
    def _web_skills_worker(self) -> None:
        try:
            web = self.session.api.skills()
            if web:
                self._ui(self.add_msg, "system", "🌐 Web skill'leri: " + ", ".join(str(s.get("slug")) for s in web[:40]))
        except Exception:
            pass

    def cmd_skill(self, arg: str) -> None:
        sub, _, rest = arg.partition(" ")
        if sub == "add" and rest:
            self.add_msg("system", f"Skill indiriliyor: {rest}")
            self._skill_add_worker(rest.strip())
        elif sub in ("rm", "remove") and rest:
            self.add_msg("system", "Silindi." if skills.remove(rest.strip()) else "Bulunamadı.")
        elif sub == "new":
            self.add_msg("user", f"/skill new {rest}")
            self.start_agent("Create a new reusable skill for QJar~Coder. Write it as a SKILL.md with YAML front matter "
                             "(name, description) and clear step-by-step instructions, and save it with write_file to "
                             f"{(skills.skills_dir() / '<slug>' / 'SKILL.md')}. Skill idea: {rest or 'ask me what it should do'}")
        elif arg:
            s = skills.find(arg)
            if s:
                self.push_screen(InfoScreen(f"Skill: {s.title}", s.body()[:20000]))
            else:
                self._web_skill_worker(arg)
        else:
            self.cmd_skills("")

    @work(thread=True)
    def _skill_add_worker(self, url: str) -> None:
        try:
            dest, loaded = skills.add_from_git(url)
            self._ui(self.add_msg, "event", f"✓ {len(loaded)} skill yüklendi ({dest.name}): " + ", ".join(s.slug for s in loaded[:12]) +
                     " — yeniden başlatmadan kullanılabilir.")
        except Exception as e:
            self._ui(self.add_msg, "error", f"Skill eklenemedi: {e}")

    @work(thread=True)
    def _web_skill_worker(self, slug: str) -> None:
        try:
            body = self.session.api.skill(slug)
            self._ui(self.push_screen, InfoScreen(f"Skill: {slug}", body[:20000]))
        except Exception as e:
            self._ui(self.add_msg, "error", f"Skill bulunamadı: {slug} ({e})")

    def cmd_brain(self, arg: str) -> None:
        sub, _, rest = arg.partition(" ")
        if sub == "pull":
            self.add_msg("system", "Beyin arşivleri indiriliyor (~340 MB, GitHub release brain-3.7)…")
            self._brain_pull_worker()
        elif sub == "search" and rest:
            hits = brain.search_archive(rest, 8) or []
            bk = brain.search_brainkit(rest, 4)
            lines = [f"[brainkit] {h['rel']} — {h['title']}" for h in bk] + [f"[{h['id']}] {h['title']}" for h in hits]
            self.add_msg("system", "\n".join(lines) or "Sonuç yok.")
        else:
            st = brain.archive_status()
            self.add_msg("system", f"BrainKit 3.7: dahili ✓\nArşiv indeksi: {'✓ ' + format(st.get('cards', 0), ',') + ' kart' if st['index'] else '✗ (/brain pull)'}")

    @work(thread=True)
    def _brain_pull_worker(self) -> None:
        msg = self._ui(self.add_msg, "tool", "…")
        last = [0.0]

        def prog(k: str, d: int, tot: int) -> None:
            if time.time() - last[0] < 0.5:
                return
            last[0] = time.time()
            s = f"{k}: {d / 1e6:.0f} MB" + (f" / {tot / 1e6:.0f} MB" if tot else "")
            self._ui(msg.update, s)

        try:
            brain.pull(progress=prog)
            st = brain.archive_status()
            self._ui(self.add_msg, "event", f"✓ Beyin hazır: {st.get('cards', 0):,} kart indekslendi.")
        except Exception as e:
            self._ui(self.add_msg, "error", f"İndirme hatası: {e}")

    # --- agents
    def cmd_agents(self, arg: str) -> None:
        goals = [g.strip() for g in arg.split("|") if g.strip()]
        if not goals:
            self.add_msg("system", "Kullanım: /agents <görev1> | <görev2> | …  (paralel alt ajanlar)")
            return
        self.add_msg("user", "/agents " + arg)
        self.busy = True
        self._agents_worker(goals)

    @work(thread=True, group="agent")
    def _agents_worker(self, goals: List[str]) -> None:
        import json

        try:
            self._ui(self.set_state, "write")
            out = self.session.agent.run_subagents([{"role": f"worker-{i + 1}", "goal": g} for i, g in enumerate(goals)])
            d = json.loads(out)
            lines = [f"**{h['role']}** · {h['status']}\n{h.get('summary', '')}" for h in d.get("handoffs", [])]
            self._ui(self.add_msg, "assistant", "\n\n".join(lines))
            self._ui(self.set_state, "success")
        except Exception as e:
            self._ui(self.add_msg, "error", str(e))
        finally:
            self._ui(self._agent_done)

    # --- schedule / tasks
    def cmd_schedule(self, arg: str) -> None:
        if not arg:
            self.add_msg("system", "Kullanım: /schedule yarın 12:00 testleri çalıştır  ·  /schedule 10 dakika sonra raporu özetle  ·  /schedule her gün 09:00 …")
            return
        try:
            task = self.session.schedule(arg)
        except ValueError as e:
            self.add_msg("error", str(e))
            return
        from datetime import datetime

        from ..schedule import human_time

        when = human_time(datetime.fromisoformat(str(task.get("run_at"))), i18n.get_lang())
        spec = themes.SPECS[themes.normalize(self.cfg.get("theme"))]
        self.push_screen(ZamanciScreen(str(task.get("prompt", arg)), when, fps=12 if self.animate else 200,
                                       palette=str(spec["mascot"]), accent=str(spec["primary"])),
                         lambda _: self.add_msg("event", f"⏰ {t('schedule_done')} · {when} · {task.get('prompt')}"
                                                         f" ({'bulut' if task.get('_where') == 'cloud' else 'yerel'})"))

    def cmd_tasks(self, arg: str) -> None:
        if arg.startswith("rm "):
            tid = arg[3:].strip()
            from ..schedule import remove_local

            ok = remove_local(tid)
            if not ok and self.session.signed_in:
                try:
                    self.session.api.delete_task(tid)
                    ok = True
                except Exception:
                    pass
            self.add_msg("system", "Silindi." if ok else "Bulunamadı.")
            return
        tasks = self.session.list_tasks()
        self.add_msg("system", "\n".join(f"⏰ {x.get('id')} · {x.get('run_at')} · {x.get('repeat', 'none')} · {x.get('prompt')} ({x.get('_where')})"
                                         for x in tasks) or "Zamanlanmış görev yok. /schedule ile ekle.")

    # --- train / test / upload
    def cmd_train(self, arg: str) -> None:
        from ..hardware import detect

        self.push_screen(TrainWizard(detect()), self._train_start)

    def _train_start(self, v: Optional[Dict[str, Any]]) -> None:
        if not v:
            return
        from ..train.trainer import TrainSpec

        spec = TrainSpec(**v)
        self.add_msg("user", f"/train {spec.name} · {spec.size} · {spec.purpose} · {spec.max_minutes:g} dk")
        self.set_state("train")
        self.train_stop = threading.Event()
        self._train_worker(spec)

    @work(thread=True, group="train")
    def _train_worker(self, spec) -> None:
        from ..train import trainer

        prog_msg = self._ui(self.add_msg, "tool", "Hazırlanıyor…")
        last = [0.0]

        def progress(d: Dict[str, Any]) -> None:
            if time.time() - last[0] < 0.4:
                return
            last[0] = time.time()
            pct = d["step"] / max(1, d["total"])
            bar = "█" * int(pct * 30) + "░" * (30 - int(pct * 30))
            self._ui(prog_msg.update, Text(f"{bar} {pct * 100:5.1f}%  adım {d['step']}/{d['total']}  loss {d['loss']:.3f}  {d.get('tok_s', 0):,.0f} tok/s"))
            self.session.cloud.set_status("run", f"train {spec.name}", round(pct * 100))

        try:
            res = trainer.run(spec, progress=progress, log=lambda s: self._ui(self.add_msg, "tool", s), stop=self.train_stop)
        except Exception as e:
            self._ui(self.add_msg, "error", f"Eğitim hatası: {type(e).__name__}: {e}")
            self._ui(self.set_state, "error")
            return
        self.last_gguf = res["gguf"]
        self._ui(self.set_state, "success")
        self._ui(self.add_msg, "event", f"✓ Model eğitildi: {res['gguf']} · {res['size'] / 1e6:.1f} MB · {res['params'] / 1e6:.2f}M parametre · "
                                        f"{res['steps']} adım · val loss {res.get('val_loss', 0):.3f}")
        self._test_model(res["gguf"])
        self._upload(res["gguf"])

    def cmd_test_model(self, arg: str) -> None:
        path = arg or self.last_gguf or self._latest_gguf()
        if not path:
            self.add_msg("error", "GGUF bulunamadı. Önce /train çalıştır ya da yol ver: /test-model ~/model.gguf")
            return
        self._test_worker(os.path.expanduser(path))

    def _latest_gguf(self) -> Optional[str]:
        files = sorted(model_output_dir().glob("*.gguf"), key=lambda p: p.stat().st_mtime, reverse=True)
        return str(files[0]) if files else None

    @work(thread=True, group="test")
    def _test_worker(self, path: str) -> None:
        self._test_model(path)

    def _test_model(self, path: str) -> None:
        from ..train.infer import Runtime, chat_prompt

        q = "Merhaba! Kendini kısaca tanıtır mısın?" if i18n.get_lang() == "tr" else "Hello! Can you introduce yourself briefly?"
        try:
            rt = Runtime(Path(path))
            self._ui(self.add_msg, "tool", f"Çalışma zamanı: {rt.kind}")
            self._ui(self.add_msg, "user", q, "🧪 Test sorusu")
            ans = rt.generate(chat_prompt(q), max_tokens=60, temperature=0.7)
            self._ui(self.add_msg, "assistant", ans.strip() or "(boş yanıt)")
            shown = path.replace(str(Path.home()), "~")
            self._ui(self.add_msg, "event", t("model_ready", path=shown))
        except Exception as e:
            self._ui(self.add_msg, "error", f"Model testi başarısız: {e}")

    def cmd_upload(self, arg: str) -> None:
        path = os.path.expanduser(arg) if arg else (self.last_gguf or self._latest_gguf())
        if not path or not os.path.exists(path):
            self.add_msg("error", "Dosya bulunamadı.")
            return
        self._upload_worker(path)

    @work(thread=True, group="upload")
    def _upload_worker(self, path: str) -> None:
        self._upload(path)

    def _upload(self, path: str) -> None:
        from ..upload import upload

        self._ui(self.add_msg, "tool", f"Yükleniyor: {os.path.basename(path)}")
        try:
            meta = upload(path, log=lambda s: self._ui(self.add_msg, "tool", s))
        except Exception as e:
            self._ui(self.add_msg, "error", str(e))
            return
        self.session.cloud.post("assistant", f"📦 {meta['name']}", "file", meta)
        self._ui(self.add_msg, "event", f"✓ Yüklendi ({meta['host']}): {meta['url']}  — mobil uygulamada dosya kartı olarak görünür.")

    # --- tutorial
    LESSONS = [
        ("1/6 · Sohbet", "Bir şey yaz ve Enter'a bas. QJC projeni inceler, plan yapar, kodu yazar, çalıştırır ve kanıtla raporlar."),
        ("2/6 · Komut paleti", "`/` yaz: tüm komutlar açılır. ↑↓ ile seç, Tab ile tamamla. BrainKit komutları: /plan /debug /review /test …"),
        ("3/6 · İzinler", "/permissions ask | auto-edit | full-auto. Dosya yazma ve komutlar için onay istenir; telefondan da onaylayabilirsin."),
        ("4/6 · Bulut ve mobil", "/login veya /qr ile giriş yap, /mobile ile Terminal Account ID ve PIN'i al; telefondan görev gönder."),
        ("5/6 · Zamancı", "/schedule yarın 12:00 testleri çalıştır — Zamancı görevi çantasına koyar ve zamanı gelince getirir."),
        ("6/6 · Kendi modelin", "/train ile sıfırdan llama mimarili bir model eğit, GGUF olarak ~/ dizinine kaydet, /test-model ile dene."),
    ]

    def cmd_egitim(self, arg: str, idx: int = 0) -> None:
        if idx >= len(self.LESSONS):
            self.add_msg("event", "🎓 Eğitim tamamlandı! Başardık!")
            self.set_state("success")
            return
        title, body = self.LESSONS[idx]
        self.push_screen(InfoScreen("🎓 " + title, body), lambda _: self.cmd_egitim(arg, idx + 1))


def run_app(**kw: Any) -> int:
    app = QJCApp(**kw)
    app.run()
    if app.reexec_after:
        updater.reexec()
    return 0
