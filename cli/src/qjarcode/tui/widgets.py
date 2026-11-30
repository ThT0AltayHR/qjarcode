"""QJC widgets: logo header, mascot stage, chat messages, permission card, slash palette."""
from __future__ import annotations

from typing import Callable, List, Optional, Tuple

from rich.markdown import Markdown as RichMarkdown
from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Button, OptionList, Static
from textual.widgets.option_list import Option

from .. import TAGLINE, __version__
from ..mascots import Stage

_LOGO_PIX = [
    ".###.  ..###  .####",
    "#...#  ...#.  #....",
    "#...#  ...#.  #....",
    "#.#.#  ...#.  #....",
    "#..#.  #..#.  #....",
    ".##.#  .##..  .####",
]


def _halfblock(pix: List[str]) -> List[str]:
    rows = []
    for y in range(0, len(pix), 2):
        r = ""
        for a, b in zip(pix[y], pix[y + 1]):
            ta, tb = a == "#", b == "#"
            r += "█" if ta and tb else "▀" if ta else "▄" if tb else " "
        rows.append(r)
    return rows


LOGO = _halfblock(_LOGO_PIX)
FLOW = ["Plan", "Code", "Run", "Tests", "Success"]


class Header(Widget):
    stage_idx: reactive[int] = reactive(-1)

    def __init__(self, accent: str = "#FF7A1A", muted: str = "#A1A1AA", **kw):
        super().__init__(**kw)
        self.accent = accent
        self.muted = muted

    def render(self) -> Text:
        t = Text()
        logo = LOGO
        title = Text.assemble(("QJar~Coder", f"bold {self.accent}"), ("  ", ""), (f"v{__version__}", self.muted))
        flow = Text()
        for i, f in enumerate(FLOW):
            on = i <= self.stage_idx
            flow.append(f, f"bold {self.accent}" if on else self.muted)
            if i < len(FLOW) - 1:
                flow.append("  ·  ", self.muted)
        lines = [title, Text(TAGLINE, self.muted), flow]
        for i in range(3):
            t.append(" " + logo[i] + "  ", f"bold {self.accent}")
            t.append_text(lines[i])
            if i < 2:
                t.append("\n")
        return t


class MascotStage(Widget):
    """Animated strip of pixel agents (8 fps)."""

    DEFAULT_CSS = "MascotStage { height: 11; }"

    def __init__(self, lang: str = "tr", palette: str = "orange", agents: int = 3, animate: bool = True, **kw):
        super().__init__(**kw)
        self.stage = Stage(agents, lang=lang, palette=palette)
        self.animate = animate
        self.bubble_style = "bold #0E0E12 on #FFB347"
        self.accent = "#FFB347"

    def on_mount(self) -> None:
        if self.animate:
            self.set_interval(1 / 8, self._tick)

    def _tick(self) -> None:
        self.stage.tick()
        self.refresh()

    def set_mode(self, mode: str) -> None:
        self.stage.set_mode(mode)
        self.refresh()

    def say(self, text: str) -> None:
        if self.stage.agents:
            self.stage.agents[0].say(text)
        self.refresh()

    def set_palette(self, palette: str, bubble_style: str, accent: str) -> None:
        self.stage.palette = palette
        for a in self.stage.agents:
            a.palette = palette
        self.bubble_style = bubble_style
        self.accent = accent
        self.refresh()

    def render(self) -> Text:
        return self.stage.render(max(20, self.size.width), self.bubble_style, self.accent)


class ChatMessage(Static):
    """One chat bubble: role in {user, assistant, system, tool, error, event}."""

    def __init__(self, role: str, content: str, who: str = "", markdown: bool = True, **kw):
        self.role = role
        self.content_text = content
        self.who = who
        self.markdown = markdown
        super().__init__(self._renderable(), classes=f"msg msg-{role}", **kw)

    def _renderable(self):
        if self.role == "assistant" and self.markdown:
            return RichMarkdown(self.content_text or " ", code_theme="monokai")
        return Text(self.content_text)

    def on_mount(self) -> None:
        if self.who:
            self.border_title = self.who

    def append(self, more: str) -> None:
        self.content_text += more
        self.update(self._renderable())


class PermissionCard(Vertical):
    class Decided(Message):
        def __init__(self, card: "PermissionCard", decision: str):
            super().__init__()
            self.card = card
            self.decision = decision

    def __init__(self, request, labels: Tuple[str, str, str, str], **kw):
        super().__init__(classes="perm-card", **kw)
        self.request = request
        self.labels = labels

    def compose(self) -> ComposeResult:
        title, allow, always, deny = self.labels
        r = self.request
        body = Text()
        body.append(f"⚠ {title}\n", "bold")
        body.append(f"{r.action}: ", "bold")
        body.append(r.detail[:800])
        body.append("\n[y] izin · [a] hep · [n] reddet — mobil uygulamadan da onaylayabilirsin", "dim")
        yield Static(body, classes="perm-body")
        with Horizontal(classes="perm-buttons"):
            yield Button(allow, id="perm-allow", variant="primary")
            yield Button(always, id="perm-always")
            yield Button(deny, id="perm-deny", variant="error")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        decision = {"perm-allow": "approve", "perm-always": "always", "perm-deny": "deny"}.get(event.button.id or "", "deny")
        self.post_message(self.Decided(self, decision))

    def mark(self, text: str) -> None:
        for b in self.query(Button):
            b.disabled = True
        self.query_one(".perm-body", Static).update(Text(text, "dim"))


class SlashPalette(OptionList):
    """Filtered slash-command list shown above the input when the text starts with '/'."""

    def set_items(self, items: List[Tuple[str, str, str]]) -> None:
        self.clear_options()
        opts = []
        for name, args, desc in items[:60]:
            t = Text()
            t.append(f"/{name}", "bold")
            if args:
                t.append(f" {args}", "dim")
            t.append(f"  —  {desc}")
            opts.append(Option(t, id=name))
        self.add_options(opts)
        if opts:
            self.highlighted = 0


class StatusBar(Static):
    pass
