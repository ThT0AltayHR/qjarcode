"""Modal screens: onboarding, sign-in/up, QR login, mobile pairing, 2FA, /train wizard, Zamancı, info, confirm."""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from rich.style import Style
from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Checkbox, Input, Label, RadioButton, RadioSet, Select, Static

from .. import i18n
from ..i18n import t
from ..mascots import ZamanciTimeline, sprite_cells, W as SPRITE_W
from ..permissions import MODES, MODE_LABELS
from .themes import THEME_LABELS, THEME_NAMES


def _tr() -> bool:
    return i18n.get_lang() == "tr"


# ============================================================ generic
class InfoScreen(ModalScreen[None]):
    BINDINGS = [("escape", "dismiss", "Kapat"), ("enter", "dismiss", "Kapat"), ("q", "dismiss", "Kapat")]

    def __init__(self, title: str, body: Any, footer: str = ""):
        super().__init__()
        self.title_text = title
        self.body = body
        self.footer = footer

    def compose(self) -> ComposeResult:
        with Vertical(classes="glass dialog wide"):
            yield Label(self.title_text, classes="dialog-title")
            with VerticalScroll(classes="dialog-scroll"):
                yield Static(self.body, id="info-body")
            if self.footer:
                yield Static(self.footer, classes="muted")
            yield Button("Tamam" if _tr() else "OK", id="ok", variant="primary")

    @on(Button.Pressed, "#ok")
    def _ok(self) -> None:
        self.dismiss(None)


class ConfirmScreen(ModalScreen[bool]):
    BINDINGS = [("escape", "no", ""), ("e", "yes", ""), ("y", "yes", ""), ("h", "no", ""), ("n", "no", "")]

    def __init__(self, question: str, yes: str = "", no: str = ""):
        super().__init__()
        self.q = question
        self.yes_l = yes or ("Evet" if _tr() else "Yes")
        self.no_l = no or ("Hayır" if _tr() else "No")

    def compose(self) -> ComposeResult:
        with Vertical(classes="glass dialog"):
            yield Static(self.q, classes="dialog-title")
            with Horizontal(classes="row"):
                yield Button(self.yes_l, id="yes", variant="primary")
                yield Button(self.no_l, id="no")

    def action_yes(self) -> None:
        self.dismiss(True)

    def action_no(self) -> None:
        self.dismiss(False)

    @on(Button.Pressed)
    def _b(self, e: Button.Pressed) -> None:
        self.dismiss(e.button.id == "yes")


# ============================================================ auth
class LoginScreen(ModalScreen[Optional[Dict[str, str]]]):
    BINDINGS = [("escape", "cancel", "")]

    def __init__(self, signup: bool = False, email: str = "", name: str = ""):
        super().__init__()
        self.signup = signup
        self.email = email
        self.name_default = name

    def compose(self) -> ComposeResult:
        with Vertical(classes="glass dialog"):
            yield Label(t("onb_signup") if self.signup else t("onb_login"), classes="dialog-title")
            if self.signup:
                yield Input(value=self.name_default, placeholder=t("onb_name"), id="name")
            yield Input(value=self.email, placeholder=t("email"), id="email")
            yield Input(placeholder=t("password"), password=True, id="password")
            if not self.signup:
                yield Input(placeholder=t("totp"), id="totp", max_length=8)
            yield Static("", id="login-error", classes="error-text")
            with Horizontal(classes="row"):
                yield Button(t("onb_signup") if self.signup else t("onb_login"), id="submit", variant="primary")
                yield Button("Vazgeç" if _tr() else "Cancel", id="cancel")

    def action_cancel(self) -> None:
        self.dismiss(None)

    def show_error(self, msg: str) -> None:
        self.query_one("#login-error", Static).update(msg)

    @on(Input.Submitted)
    def _submitted(self) -> None:
        self._submit()

    @on(Button.Pressed)
    def _pressed(self, e: Button.Pressed) -> None:
        if e.button.id == "cancel":
            self.dismiss(None)
        else:
            self._submit()

    def _submit(self) -> None:
        vals = {i.id: i.value for i in self.query(Input) if i.id}
        if not vals.get("email") or not vals.get("password"):
            self.show_error("E-posta ve şifre gerekli." if _tr() else "Email and password are required.")
            return
        if self.signup and len(vals["password"]) < 8:
            self.show_error("Şifre en az 8 karakter olmalı." if _tr() else "Password must be at least 8 characters.")
            return
        self.dismiss(vals)


class QRLoginScreen(ModalScreen[bool]):
    """Shows the QR (qjarcode://login?c=…) and polls until approved on the phone."""

    BINDINGS = [("escape", "cancel", "")]

    def __init__(self, session):
        super().__init__()
        self.session = session
        self.code = ""

    def compose(self) -> ComposeResult:
        with Vertical(classes="glass dialog qr"):
            yield Label(t("onb_qr"), classes="dialog-title")
            yield Static("…", id="qr-art", classes="qr-art")
            yield Static("QJC mobil uygulamasında Profil → QR ile giriş onayla." if _tr() else
                         "In the QJC app: Profile → approve QR login.", id="qr-help", classes="muted")
            yield Button("Vazgeç" if _tr() else "Cancel", id="cancel")

    def on_mount(self) -> None:
        self.run_qr()

    @work(thread=True, exclusive=True)
    def run_qr(self) -> None:
        import time

        from ..qr import render

        try:
            d = self.session.qr_start()
        except Exception as e:
            self.app.call_from_thread(self.query_one("#qr-help", Static).update, f"Hata: {e}")
            return
        self.code = d.get("code", "")
        payload = d.get("qr_payload") or f"qjarcode://login?c={self.code}"
        art = Text(render(payload), style=Style(color="#000000", bgcolor="#FFFFFF"))
        self.app.call_from_thread(self.query_one("#qr-art", Static).update, art)
        self.app.call_from_thread(self.query_one("#qr-help", Static).update,
                                  (f"Kod: {self.code} · " if self.code else "") + ("Telefonla tara ve onayla…" if _tr() else "Scan with your phone and approve…"))
        deadline = time.time() + float(d.get("expires_in", 300))
        while time.time() < deadline and self.is_attached:
            try:
                u = self.session.qr_poll(self.code)
                if u is not None:
                    self.app.call_from_thread(self._done_true)
                    return
            except Exception as e:
                self.app.call_from_thread(self.query_one("#qr-help", Static).update, f"{e}")
                return
            time.sleep(2)

    def _done_true(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)

    @on(Button.Pressed, "#cancel")
    def _c(self) -> None:
        self.dismiss(False)


class TwoFAScreen(ModalScreen[bool]):
    BINDINGS = [("escape", "cancel", "")]

    def __init__(self, session):
        super().__init__()
        self.session = session

    def compose(self) -> ComposeResult:
        with Vertical(classes="glass dialog qr"):
            yield Label("2FA · Google Authenticator", classes="dialog-title")
            yield Static("…", id="totp-qr", classes="qr-art")
            yield Static("", id="totp-secret", classes="secret")
            yield Input(placeholder="6 haneli kod" if _tr() else "6-digit code", id="totp-code", max_length=6)
            yield Static("", id="totp-msg", classes="muted")
            with Horizontal(classes="row"):
                yield Button("Doğrula ve aç" if _tr() else "Verify & enable", id="verify", variant="primary")
                yield Button("Vazgeç" if _tr() else "Cancel", id="cancel")

    def on_mount(self) -> None:
        self.setup()

    @work(thread=True)
    def setup(self) -> None:
        from ..qr import render

        try:
            d = self.session.api.totp_setup()
        except Exception as e:
            self.app.call_from_thread(self.query_one("#totp-msg", Static).update, f"Hata: {e}")
            return
        uri = d.get("otpauth_uri") or d.get("uri") or ""
        secret = d.get("secret", "")
        self.app.call_from_thread(self.query_one("#totp-qr", Static).update,
                                  Text(render(uri), style=Style(color="#000000", bgcolor="#FFFFFF")))
        grouped = " ".join(secret[i:i + 4] for i in range(0, len(secret), 4))
        self.app.call_from_thread(self.query_one("#totp-secret", Static).update,
                                  ("Kurulum anahtarı (Google Authenticator → Kurulum anahtarı gir):\n" if _tr() else
                                   "Setup key (Google Authenticator → Enter a setup key):\n") + grouped)

    @on(Input.Submitted)
    def _sub(self) -> None:
        self.verify()

    @on(Button.Pressed)
    def _b(self, e: Button.Pressed) -> None:
        if e.button.id == "cancel":
            self.dismiss(False)
        else:
            self.verify()

    @work(thread=True)
    def verify(self) -> None:
        code = self.query_one("#totp-code", Input).value.strip()
        try:
            self.session.api.totp_enable(code)
            self.app.call_from_thread(self._done_true)
        except Exception as e:
            self.app.call_from_thread(self.query_one("#totp-msg", Static).update, f"✗ {e}")

    def _done_true(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)


class MobileScreen(ModalScreen[None]):
    BINDINGS = [("escape", "dismiss", "")]

    def __init__(self, session):
        super().__init__()
        self.session = session

    def compose(self) -> ComposeResult:
        with Vertical(classes="glass dialog qr"):
            yield Label("📱 " + ("Mobil eşleştirme" if _tr() else "Mobile pairing"), classes="dialog-title")
            yield Static("…", id="pair-info", classes="pair-info")
            yield Static("", id="pair-qr", classes="qr-art")
            yield Button("Tamam" if _tr() else "OK", id="ok", variant="primary")

    def on_mount(self) -> None:
        self.load()

    @work(thread=True)
    def load(self) -> None:
        from ..qr import render

        try:
            d = self.session.pairing()
        except Exception as e:
            self.app.call_from_thread(self.query_one("#pair-info", Static).update, f"Hata: {e}")
            return
        tid = d.get("terminal_id", "")
        pin = d.get("pin", "")
        mins = int(d.get("expires_in", 600)) // 60
        info = Text()
        info.append("Terminal Account ID\n", "dim")
        info.append(f"{tid}\n\n", "bold #FF7A1A")
        info.append("Eşleştirme PIN'i" if _tr() else "Pairing PIN", "dim")
        info.append(f"  ({mins} dk)\n" if _tr() else f"  ({mins} min)\n", "dim")
        info.append(" ".join(pin) + "\n\n", "bold")
        info.append("Uygulamada Profil → Terminal eşleştir: ID'yi yapıştır ve PIN'i gir, ya da QR'ı tara."
                    if _tr() else "In the app: Profile → Pair terminal: paste the ID and enter the PIN, or scan the QR.", "dim")
        self.app.call_from_thread(self.query_one("#pair-info", Static).update, info)
        self.app.call_from_thread(self.query_one("#pair-qr", Static).update,
                                  Text(render(f"qjarcode://pair?t={tid}&p={pin}"), style=Style(color="#000000", bgcolor="#FFFFFF")))

    @on(Button.Pressed, "#ok")
    def _ok(self) -> None:
        self.dismiss(None)


# ============================================================ onboarding
class OnboardingScreen(Screen[Dict[str, Any]]):
    """dil → isim → tema → hesap → izin modu"""

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="onb"):
            with Vertical(classes="glass dialog onb"):
                yield Static(Text.assemble(("QJar~Coder", "bold #FF7A1A"), "  ·  ",
                                           ("Kurulum / Setup", "dim")), classes="dialog-title")
                yield Label("1 · Dil / Language")
                with RadioSet(id="onb-lang"):
                    yield RadioButton("Türkçe", value=self.cfg.get("lang") != "en", id="lang-tr")
                    yield RadioButton("English", value=self.cfg.get("lang") == "en", id="lang-en")
                yield Label("2 · " + t("onb_name"))
                yield Input(value=self.cfg.get("name") or "", placeholder="Muhammed", id="onb-name")
                yield Label("3 · " + t("onb_theme"))
                with RadioSet(id="onb-theme"):
                    for n in THEME_NAMES:
                        yield RadioButton(THEME_LABELS[n], value=(self.cfg.get("theme") or "gece") == n, id=f"theme-{n}")
                yield Label("4 · " + t("onb_perm"))
                with RadioSet(id="onb-perm"):
                    for m in MODES:
                        yield RadioButton(MODE_LABELS[m][i18n.get_lang()], value=(self.cfg.get("permission_mode") or "ask") == m, id=f"perm-{m}")
                yield Label("5 · " + t("onb_account"))
                with Horizontal(classes="row wrap"):
                    yield Button(t("onb_login"), id="acc-login", variant="primary")
                    yield Button(t("onb_signup"), id="acc-signup")
                    yield Button(t("onb_qr"), id="acc-qr")
                    yield Button(t("onb_skip"), id="acc-skip")

    def _values(self) -> Dict[str, Any]:
        lang = "en" if self.query_one("#lang-en", RadioButton).value else "tr"
        theme = next((n for n in THEME_NAMES if self.query_one(f"#theme-{n}", RadioButton).value), "gece")
        perm = next((m for m in MODES if self.query_one(f"#perm-{m}", RadioButton).value), "ask")
        return {"lang": lang, "name": self.query_one("#onb-name", Input).value.strip(), "theme": theme,
                "permission_mode": perm}

    @on(RadioSet.Changed, "#onb-theme")
    def _theme_preview(self, e: RadioSet.Changed) -> None:
        name = (e.pressed.id or "theme-gece").split("-", 1)[1]
        try:
            self.app.apply_theme(name)  # type: ignore[attr-defined]
        except Exception:
            pass

    @on(RadioSet.Changed, "#onb-lang")
    def _lang(self, e: RadioSet.Changed) -> None:
        i18n.set_lang("en" if e.pressed.id == "lang-en" else "tr")

    @on(Button.Pressed)
    def _account(self, e: Button.Pressed) -> None:
        v = self._values()
        v["account"] = (e.button.id or "acc-skip").split("-", 1)[1]
        self.dismiss(v)


# ============================================================ /train wizard
class TrainWizard(ModalScreen[Optional[Dict[str, Any]]]):
    BINDINGS = [("escape", "cancel", "")]

    def __init__(self, hw: Dict[str, Any], default_name: str = "qjc-model"):
        super().__init__()
        self.hw = hw
        self.default_name = default_name

    def compose(self) -> ComposeResult:
        from ..hardware import device_label
        from ..train.trainer import PRESET_LABELS, auto_size

        auto = auto_size(self.hw)
        hw = self.hw
        with VerticalScroll(classes="glass dialog wide"):
            yield Label("🧠 " + ("Kendi modelini sıfırdan eğit" if _tr() else "Train your own model from scratch"), classes="dialog-title")
            yield Static(Text.assemble(("Donanım: " if _tr() else "Hardware: ", "dim"),
                                       (f"{device_label(hw)} · RAM {hw.get('ram_gb')} GB · ", ""),
                                       (f"torch {hw.get('torch') or '—'}", "dim"),
                                       ("  (Termux)" if hw.get("termux") else "", "dim")), classes="muted")
            yield Label("Model adı" if _tr() else "Model name")
            yield Input(value=self.default_name, id="tw-name")
            yield Label("Amaç" if _tr() else "Purpose")
            with RadioSet(id="tw-purpose"):
                yield RadioButton("Sohbet (chat)", value=True, id="p-chat")
                yield RadioButton("Kod (code)", id="p-code")
            yield Label("Diller (virgülle)" if _tr() else "Languages (comma separated)")
            yield Input(value="tr, en, python", id="tw-langs")
            yield Label("Boyut" if _tr() else "Size")
            opts = [(f"Otomatik → {auto} ({PRESET_LABELS[auto]})" if _tr() else f"Auto → {auto} ({PRESET_LABELS[auto]})", "auto")]
            opts += [(f"{k} · {v} parametre" if _tr() else f"{k} · {v} params", k) for k, v in PRESET_LABELS.items()]
            yield Select(opts, value="auto", id="tw-size", allow_blank=False)
            yield Static("", id="tw-estimate", classes="muted")
            yield Label("Veri kaynakları" if _tr() else "Data sources")
            yield Input(placeholder="dosya/klasör yolları, virgülle (ör. ~/projelerim, notlar.md)" if _tr() else
                        "file/dir paths, comma separated", id="tw-paths")
            yield Checkbox("BrainKit 3.7 (paket içi)" if _tr() else "BrainKit 3.7 (bundled)", value=True, id="tw-bk")
            yield Checkbox("İndirilmiş beyin arşivi kartları (/brain pull)" if _tr() else "Pulled brain archive cards", value=True, id="tw-arch")
            yield Input(placeholder="HuggingFace veri setleri (isteğe bağlı), ör. roneneldan/TinyStories", id="tw-hf")
            yield Label("Eğitim süresi (dakika)" if _tr() else "Training time budget (minutes)")
            yield Input(value="10", id="tw-minutes")
            yield Label("GGUF biçimi" if _tr() else "GGUF format")
            yield Select([("F16 (önerilen)", "f16"), ("Q8_0 (daha küçük)", "q8_0"), ("F32 (tam hassasiyet)", "f32")],
                         value="f16", id="tw-quant", allow_blank=False)
            with Horizontal(classes="row"):
                yield Button("Eğitimi başlat" if _tr() else "Start training", id="tw-start", variant="primary")
                yield Button("Vazgeç" if _tr() else "Cancel", id="tw-cancel")

    def on_mount(self) -> None:
        self._update_estimate()

    @on(Select.Changed, "#tw-size")
    def _size(self) -> None:
        self._update_estimate()

    def _update_estimate(self) -> None:
        from ..train.trainer import TrainSpec, choose_backend, estimate, model_cfg

        size = self.query_one("#tw-size", Select).value
        spec = TrainSpec(size=str(size))
        cfg = model_cfg(spec, self.hw)
        be = choose_backend(spec)
        est = estimate(cfg, self.hw, 2_000_000, be)
        warn = ""
        if est["train_mem_gb"] > (self.hw.get("vram_gb") or self.hw.get("ram_gb") or 4) * 0.8:
            warn = ("\n⚠ Bu boyut donanımın için büyük: bellek yetmeyebilir ve çok yavaş olabilir. Yine de seçimine göre devam edeceğim."
                    if _tr() else "\n⚠ Large for your hardware: may run out of memory and be very slow. I'll still proceed as you choose.")
        self.query_one("#tw-estimate", Static).update(
            f"≈ {est['params'] / 1e6:.1f}M parametre · eğitim belleği ≈ {est['train_mem_gb']} GB · GGUF(F16) ≈ {est['gguf_mb_f16']} MB · "
            f"backend: {be}\nKalite beklentisi: {est['quality_tr']}{warn}")

    def action_cancel(self) -> None:
        self.dismiss(None)

    @on(Button.Pressed)
    def _b(self, e: Button.Pressed) -> None:
        if e.button.id == "tw-cancel":
            self.dismiss(None)
            return
        q = lambda s: self.query_one(s, Input).value  # noqa: E731
        try:
            minutes = float(q("#tw-minutes").replace(",", ".") or 10)
        except ValueError:
            minutes = 10.0
        self.dismiss({
            "name": (q("#tw-name").strip() or "qjc-model").replace(" ", "-"),
            "purpose": "code" if self.query_one("#p-code", RadioButton).value else "chat",
            "languages": [x.strip() for x in q("#tw-langs").split(",") if x.strip()],
            "size": str(self.query_one("#tw-size", Select).value),
            "paths": [x.strip() for x in q("#tw-paths").split(",") if x.strip()],
            "use_brainkit": self.query_one("#tw-bk", Checkbox).value,
            "use_archive": self.query_one("#tw-arch", Checkbox).value,
            "hf_datasets": [x.strip() for x in q("#tw-hf").split(",") if x.strip()],
            "max_minutes": minutes,
            "quant": str(self.query_one("#tw-quant", Select).value),
        })


# ============================================================ Zamancı
class ZamanciScreen(ModalScreen[None]):
    """Zamancı runs to the input, packs the words into a bag one by one, carries it off; then a clock is drawn."""

    BINDINGS = [("escape", "dismiss", ""), ("enter", "dismiss", "")]

    def __init__(self, text: str, when: str, fps: float = 12.0, palette: str = "orange", accent: str = "#FF7A1A"):
        super().__init__()
        self.text = text
        self.when = when
        self.fps = fps
        self.palette = palette
        self.accent = accent
        self.tl = ZamanciTimeline(text.split(), 72, i18n.get_lang())

    def compose(self) -> ComposeResult:
        with Vertical(classes="glass dialog zamanci"):
            yield Label("⏰ Zamancı", classes="dialog-title")
            yield Static("", id="z-canvas")
            yield Static("", id="z-input", classes="z-input")
            yield Static("", id="z-msg", classes="z-msg")

    def on_mount(self) -> None:
        self._timer = self.set_interval(1 / self.fps, self._tick)
        self._draw()

    def _tick(self) -> None:
        self.tl.tick()
        self._draw()
        if self.tl.done:
            self._timer.stop()
            self.set_timer(1.6, self._close)

    def _close(self) -> None:
        if self.is_attached and self.app.screen is self:
            self.dismiss(None)

    def _draw(self) -> None:
        width = 72
        rows = 11
        canvas = [[(" ", Style()) for _ in range(width)] for _ in range(rows)]
        acc = Style(color=self.accent, bold=True)

        def blit(agent, top: int) -> None:
            cells = sprite_cells(agent.state, agent.frame, agent.facing_left, self.palette)
            ax = int(round(agent.x))
            for ry, row in enumerate(cells):
                for rx, (ch, st) in enumerate(row):
                    x = ax + rx
                    if ch != " " and 0 <= x < width and 0 <= top + ry < rows:
                        canvas[top + ry][x] = (ch, st)
            if agent.bubble:
                txt = f" {agent.bubble} "
                bx = max(0, min(width - len(txt), ax))
                for k, ch in enumerate(txt[:width]):
                    canvas[0][bx + k] = (ch, Style(color="#0E0E12", bgcolor="#FFB347", bold=True))

        tl = self.tl
        if tl.phase in ("draw_clock", "celebrate", "done"):
            lines = tl.clock_lines()
            x0 = (width - len(lines[0])) // 2
            for i, ln in enumerate(lines):
                for k, ch in enumerate(ln):
                    if ch != " ":
                        canvas[2 + i][x0 + k] = (ch, acc)
            for h, x in zip(tl.helpers, (2, width - SPRITE_W - 2)):
                h.x = x
                blit(h, 3)
        else:
            blit(tl.agent, 3)
            if tl.flying:
                w, k = tl.flying
                ax = int(tl.agent.x) + 2
                y = 2 + k
                for i, ch in enumerate(w[:14]):
                    if 0 <= ax + i < width and 0 <= y < rows:
                        canvas[y][ax + i] = (ch, Style(color="#FFFFFF", bold=True))
        out = Text()
        for i, row in enumerate(canvas):
            for ch, st in row:
                out.append(ch, st)
            if i < rows - 1:
                out.append("\n")
        self.query_one("#z-canvas", Static).update(out)
        remaining = tl.words if tl.phase in ("run_in", "pack") else []
        inp = Text("› ", style=acc)
        inp.append(" ".join(remaining) if remaining else ("(çanta doldu)" if _tr() else "(bag packed)"), "bold" if remaining else "dim")
        inp.append(f"   🎒 {len(tl.packed)}", "dim")
        self.query_one("#z-input", Static).update(inp)
        if tl.phase in ("celebrate", "done"):
            self.query_one("#z-msg", Static).update(Text.assemble(("✓ " + t("schedule_done"), acc), ("  ·  " + self.when, "dim")))
