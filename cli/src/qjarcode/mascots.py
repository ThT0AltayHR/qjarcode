"""Pixel mascots (cute orange QJC agents) rendered with Unicode half-blocks.

Sprites are generated procedurally on a 16×16 pixel grid (= 16 columns × 8 text rows):
round body, tiny square eyes with a white glint, small mouth, two little antennae, stubby arms
and legs — never a crab or lobster. States: idle, walk, run, think, write, error, fix, happy,
sleep, surprised, carry. A :class:`Stage` animates several agents that walk to each other and
talk in speech bubbles; the Zamancı timeline drives the scheduled-task animation.
"""
from __future__ import annotations

import math
import random
from typing import Dict, List, Optional, Sequence, Tuple

from rich.style import Style
from rich.text import Text

W, H = 16, 16
STATES = ("idle", "walk", "run", "think", "write", "error", "fix", "happy", "sleep", "surprised", "carry")

PALETTES: Dict[str, Dict[str, str]] = {
    "orange": {"O": "#FF7A1A", "L": "#FFB347", "D": "#B8430A", "K": "#140A05", "W": "#FFFFFF", "B": "#7A4A22",
               "b": "#A8703C", "G": "#3A3A44", "g": "#6B6B78", "R": "#FF4D4D", "Y": "#FFD166", "P": "#8B7CFF"},
    "amber": {"O": "#FFB000", "L": "#FFD27A", "D": "#A86B00", "K": "#140C02", "W": "#FFFFFF", "B": "#6B4A1E",
              "b": "#9A6E32", "G": "#3A342A", "g": "#6E6452", "R": "#FF5A3D", "Y": "#FFF0B3", "P": "#C9A2FF"},
    "light": {"O": "#FF7A1A", "L": "#FFB347", "D": "#A63A06", "K": "#140A05", "W": "#FFFFFF", "B": "#7A4A22",
              "b": "#A8703C", "G": "#4A4A55", "g": "#8A8A96", "R": "#E5383B", "Y": "#F4A300", "P": "#6D5BEF"},
}


def _blank() -> List[List[str]]:
    return [["." for _ in range(W)] for _ in range(H)]


def _put(g: List[List[str]], x: int, y: int, c: str) -> None:
    if 0 <= x < W and 0 <= y < H:
        g[y][x] = c


def _rect(g, x0, y0, x1, y1, c):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            _put(g, x, y, c)


def make_sprite(state: str = "idle", frame: int = 0) -> List[List[str]]:
    g = _blank()
    f = frame % 4
    bob = 0
    if state in ("idle", "think", "sleep"):
        bob = 1 if (frame // 2) % 2 else 0
    elif state in ("walk", "carry"):
        bob = f % 2
    elif state == "run":
        bob = (f + 1) % 2
    elif state == "happy":
        bob = -1 if f in (1, 2) else 0
    cy = 7 + bob
    # body: rounded blob
    cx, rx, ry = 7.5, 6.2, 5.0
    if state == "sleep":
        ry, cy = 4.0, 9
    for y in range(H):
        for x in range(W):
            d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
            if d <= 1.0:
                g[y][x] = "O"
    # outline
    for y in range(H):
        for x in range(W):
            if g[y][x] == "O":
                nb = [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
                if any(not (0 <= a < W and 0 <= b < H) or g[b][a] == "." for a, b in nb):
                    g[y][x] = "D"
    # highlight
    top = int(cy - ry) + 1
    _put(g, 4, top + 1, "L")
    _put(g, 5, top + 1, "L")
    _put(g, 4, top + 2, "L")
    # antennae (two little ears)
    ant_y = int(cy - ry)
    sway = 0
    if state in ("walk", "run", "carry"):
        sway = 1 if f in (1, 2) else 0
    if state != "sleep":
        for (ax, d) in ((4, -1), (11, 1)):
            x = ax + (sway if d > 0 else -sway) * 0
            _put(g, x, ant_y, "D")
            tip_dx = d * (1 if state in ("surprised", "happy", "error") or (sway and d > 0) else 0)
            _put(g, x + tip_dx, ant_y - 1, "D")
            _put(g, x + tip_dx, ant_y - 2, "O" if state not in ("surprised", "error") else "L")
    # eyes
    ey = int(cy) - 1
    lx, rxx = 5, 9
    if state == "think":
        ey -= 1
        lx, rxx = 6, 10
    if state == "sleep" or (state == "idle" and frame % 23 == 22):
        _rect(g, lx, ey + 1, lx + 1, ey + 1, "K")
        _rect(g, rxx, ey + 1, rxx + 1, ey + 1, "K")
    elif state == "happy":
        # ^ ^ eyes
        _put(g, lx, ey + 1, "K"); _put(g, lx + 1, ey, "K")
        _put(g, rxx, ey, "K"); _put(g, rxx + 1, ey + 1, "K")
    elif state == "error":
        _rect(g, lx, ey, lx + 1, ey + 1, "K")
        _rect(g, rxx, ey, rxx + 1, ey + 1, "K")
        _put(g, lx, ey, "R"); _put(g, rxx + 1, ey, "R")
    else:
        big = state == "surprised"
        _rect(g, lx, ey, lx + 1, ey + 1 + (1 if big else 0), "K")
        _rect(g, rxx, ey, rxx + 1, ey + 1 + (1 if big else 0), "K")
        _put(g, lx, ey, "W")
        _put(g, rxx, ey, "W")
    # mouth
    my = ey + 3
    if state == "surprised":
        _rect(g, 7, my, 8, my + 1, "K")
    elif state == "error":
        _put(g, 6, my + 1, "K"); _put(g, 7, my, "K"); _put(g, 8, my, "K"); _put(g, 9, my + 1, "K")
    elif state == "sleep":
        _put(g, 7, my - 1, "K"); _put(g, 8, my - 1, "K")
    elif state in ("happy",):
        _put(g, 6, my, "K"); _rect(g, 7, my + 1, 8, my + 1, "K"); _put(g, 9, my, "K")
        _put(g, 7, my, "R")
    elif state in ("think", "fix"):
        _rect(g, 7, my, 8, my, "K")
    else:
        _put(g, 6, my - 0, "K"); _rect(g, 7, my + 1, 8, my + 1, "K"); _put(g, 9, my, "K")
    # arms
    ay = int(cy) + 1
    if state == "happy" or (state == "surprised"):
        up = 3 if f in (1, 2) or state == "surprised" else 2
        _rect(g, 0, ay - up, 1, ay - up + 1, "O"); _put(g, 0, ay - up, "D")
        _rect(g, 14, ay - up, 15, ay - up + 1, "O"); _put(g, 15, ay - up, "D")
    elif state == "write":
        hand = 1 if f % 2 else 0
        _rect(g, 2, ay + 2 - hand, 3, ay + 3 - hand, "O")
        _rect(g, 12, ay + 1 + hand, 13, ay + 2 + hand, "O")
    elif state == "fix":
        _rect(g, 0, ay, 1, ay + 1, "O")
        # wrench in right hand
        wy = ay - 1 + (f % 2)
        _rect(g, 14, wy, 15, wy + 1, "O")
        _put(g, 15, wy - 1, "g"); _put(g, 15, wy - 2, "g"); _put(g, 14, wy - 3, "g"); _put(g, 15, wy - 3, "g")
    elif state == "carry":
        _rect(g, 0, ay - 1, 1, ay, "O")
        _rect(g, 14, ay - 4, 15, ay - 3, "O")
    elif state == "think":
        _rect(g, 0, ay + 1, 1, ay + 2, "O")
        _rect(g, 12, ay + 1, 13, ay + 2, "O")  # hand on chin
    elif state != "sleep":
        sw = 0
        if state in ("walk", "run"):
            sw = 1 if f in (0, 1) else -1
        _rect(g, 0, ay + sw, 1, ay + 1 + sw, "O"); _put(g, 0, ay + 1 + sw, "D")
        _rect(g, 14, ay - sw, 15, ay + 1 - sw, "O"); _put(g, 15, ay + 1 - sw, "D")
    else:
        _rect(g, 2, 13, 3, 13, "O"); _rect(g, 12, 13, 13, 13, "O")
    # legs
    if state != "sleep":
        ly = min(H - 2, int(cy + ry))
        if state in ("walk", "carry"):
            a = (0, 1, 0, -1)[f]
            _rect(g, 5, ly - max(0, a), 6, ly + 1 - max(0, a), "O")
            _rect(g, 9, ly - max(0, -a), 10, ly + 1 - max(0, -a), "O")
        elif state == "run":
            if f % 2:
                _rect(g, 3, ly, 5, ly + 1, "O"); _rect(g, 10, ly - 1, 11, ly, "O")
            else:
                _rect(g, 5, ly - 1, 6, ly, "O"); _rect(g, 10, ly, 12, ly + 1, "O")
        elif state == "happy" and f in (1, 2):
            _rect(g, 5, ly, 6, ly, "O"); _rect(g, 9, ly, 10, ly, "O")
        else:
            _rect(g, 5, ly, 6, ly + 1, "O"); _rect(g, 9, ly, 10, ly + 1, "O")
            _put(g, 5, ly + 1, "D"); _put(g, 10, ly + 1, "D")
    # props
    if state == "write":
        _rect(g, 2, 14, 13, 14, "G")
        for x in range(3, 13, 2):
            _put(g, x, 14, "g" if (x + f) % 4 else "Y")
    if state == "carry":
        # bag on the back (left side, sprite faces right)
        _rect(g, 0, 2, 3, 5, "B")
        _rect(g, 1, 1, 2, 1, "b")
        _put(g, 1, 3, "b")
    return g


def flip(g: List[List[str]]) -> List[List[str]]:
    return [list(reversed(r)) for r in g]


def render_sprite(g: Sequence[Sequence[str]], palette: str = "orange", bg: Optional[str] = None) -> List[Text]:
    pal = PALETTES.get(palette, PALETTES["orange"])
    rows: List[Text] = []
    for y in range(0, H, 2):
        t = Text()
        for x in range(W):
            top, bot = g[y][x], g[y + 1][x]
            if top == "." and bot == ".":
                t.append(" ", Style(bgcolor=bg) if bg else Style())
            elif top != "." and bot != ".":
                t.append("▀", Style(color=pal[top], bgcolor=pal[bot]))
            elif top != ".":
                t.append("▀", Style(color=pal[top], bgcolor=bg) if bg else Style(color=pal[top]))
            else:
                t.append("▄", Style(color=pal[bot], bgcolor=bg) if bg else Style(color=pal[bot]))
        rows.append(t)
    return rows


_CACHE: Dict[Tuple[str, int, bool, str], List[List[Tuple[str, Style]]]] = {}


def sprite_cells(state: str, frame: int, facing_left: bool = False, palette: str = "orange") -> List[List[Tuple[str, Style]]]:
    key = (state, frame % 24 if state in ("idle",) else frame % 4, facing_left, palette)
    c = _CACHE.get(key)
    if c is None:
        g = make_sprite(state, key[1])
        if facing_left:
            g = flip(g)
        c = []
        for row in render_sprite(g, palette):
            cells = []
            for seg in row.render(_console()):
                for ch in seg.text:
                    cells.append((ch, seg.style or Style()))
            c.append(cells)
        _CACHE[key] = c
    return c


_CONSOLE = None


def _console():
    global _CONSOLE
    if _CONSOLE is None:
        from rich.console import Console

        _CONSOLE = Console(width=200, color_system="truecolor", force_terminal=True)
    return _CONSOLE


# ------------------------------------------------------------ speech lines
LINES: Dict[str, Dict[str, List[str]]] = {
    "think": {"tr": ["Hmm… önce projeyi bir inceleyeyim.", "Plan yapıyorum, bir saniye.", "Bu işin aslı ne acaba?",
                     "Dosyalara bakıyorum…", "Önce anlayalım, sonra yazalım.", "Bağlamı topluyorum.",
                     "Bunu en temiz nasıl yaparız?", "Kabul kriterlerini düşünüyorum."],
              "en": ["Hmm… let me inspect the project first.", "Planning, one sec.", "What's the real goal here?",
                     "Reading the files…", "Understand first, then write.", "Gathering context."]},
    "write": {"tr": ["Kod yazıyorum, tık tık tık…", "Şu fonksiyonu sen yazar mısın?", "Testleri ben hallederim!",
                     "Bu satır çok güzel oldu.", "Değişkene güzel bir isim lazım…", "Commit mesajını ben yazarım.",
                     "Küçük, geri alınabilir adımlar!", "Sen backend, ben frontend?"],
              "en": ["Writing code, tap tap tap…", "Can you write that function?", "I'll handle the tests!",
                     "That line looks great.", "Small reversible steps!"]},
    "run": {"tr": ["Çalıştırıyorum… parmaklar çapraz.", "Terminal ısınıyor!", "Testler koşuyor!", "Build başladı."],
            "en": ["Running… fingers crossed.", "Tests are running!", "Build started."]},
    "error": {"tr": ["Ayy, bir hata!", "Bu stack trace de neyin nesi?", "Hata buldum, çözüyorum!", "Sakin, logları okuyalım.",
                     "Kırmızı yazı… iyi değil."],
              "en": ["Oops, an error!", "What is this stack trace?", "Found the bug, fixing it!", "Calm, let's read the logs."]},
    "fix": {"tr": ["Hata buldum, çözüyorum!", "Anahtarı ver, sıkıştırayım.", "Bir satırlık düzeltme yeter gibi.",
                   "Kök nedeni buldum!", "Şimdi tekrar test edelim."],
            "en": ["Found the bug, fixing it!", "Pass me the wrench.", "Root cause found!", "Let's re-test."]},
    "success": {"tr": ["Başardık!", "Testler yeşil!", "Harika iş çıkardık!", "Beşlik çak!", "Kanıtla tamamlandı ✓"],
                "en": ["We did it!", "Tests are green!", "High five!", "Done, with evidence ✓"]},
    "train": {"tr": ["Bu modeli neden bu kadar zor eğitiyorum…", "Loss düşüyor, devam!", "Bir epoch daha…",
                     "Gradyanlar uçuşuyor!", "Ağırlıklar yerine oturuyor.", "GPU olsa ne güzel olurdu…",
                     "Tokenizer hazır, sıra modelde!", "Checkpoint kaydettim."],
              "en": ["Why is this model so hard to train…", "Loss is dropping, keep going!", "One more epoch…",
                     "Checkpoint saved."]},
    "idle": {"tr": ["Ne inşa edelim?", "Hazırım!", "Bir görev ver bakalım.", "Kahve molası mı?", "/ ile komutları gör."],
             "en": ["What shall we build?", "Ready!", "Give me a task.", "Type / for commands."]},
    "sleep": {"tr": ["Zzz…"], "en": ["Zzz…"]},
}


def line(kind: str, lang: str = "tr", rng: Optional[random.Random] = None) -> str:
    pool = LINES.get(kind, LINES["idle"])
    lst = pool.get(lang) or pool["tr"]
    return (rng or random).choice(lst)


# ------------------------------------------------------------ stage / director
class Agent:
    def __init__(self, name: str, x: float, palette: str = "orange"):
        self.name = name
        self.x = x
        self.target = x
        self.state = "idle"
        self.facing_left = False
        self.frame = 0
        self.bubble = ""
        self.bubble_ttl = 0
        self.palette = palette
        self.hold = 0  # ticks to hold current state

    def say(self, text: str, ttl: int = 28) -> None:
        self.bubble = text
        self.bubble_ttl = ttl


class Stage:
    """Several agents on a strip; call tick() ~8×/s and render(width) to draw."""

    HEIGHT = 11  # 2 bubble rows + 1 gap + 8 sprite rows

    def __init__(self, n: int = 3, lang: str = "tr", palette: str = "orange", seed: Optional[int] = None):
        self.rng = random.Random(seed)
        self.lang = lang
        self.palette = palette
        names = ["Qubi", "Jarvi", "Zamancı", "Koda", "Testo"]
        self.agents = [Agent(names[i], 4 + i * 22, palette) for i in range(n)]
        self.mode = "idle"
        self.width = 80
        self.tick_n = 0
        self.sparkles: List[Tuple[int, int, int]] = []

    def set_mode(self, mode: str, announce: bool = True) -> None:
        if mode == self.mode:
            return
        self.mode = mode
        if not announce:
            return
        kind = {"write": "write", "think": "think", "run": "run", "error": "error", "fix": "fix",
                "success": "success", "train": "train", "sleep": "sleep"}.get(mode, "idle")
        if self.agents:
            self.rng.choice(self.agents).say(line(kind, self.lang, self.rng))
        if mode == "success":
            for a in self.agents:
                a.hold = 0

    def _walk_to(self, a: Agent, x: float, run: bool = False) -> None:
        a.target = max(0, min(self.width - W, x))
        a.state = "run" if run else "walk"

    def tick(self) -> None:
        self.tick_n += 1
        n = len(self.agents)
        for i, a in enumerate(self.agents):
            a.frame += 1
            if a.bubble_ttl > 0:
                a.bubble_ttl -= 1
                if a.bubble_ttl == 0:
                    a.bubble = ""
            moving = abs(a.target - a.x) > 0.6
            if moving:
                speed = 1.6 if a.state == "run" else 0.8
                step = speed if a.target > a.x else -speed
                a.facing_left = step < 0
                a.x += step if abs(a.target - a.x) > speed else (a.target - a.x)
                if a.state not in ("walk", "run", "carry"):
                    a.state = "walk"
                continue
            if a.hold > 0:
                a.hold -= 1
                continue
            m = self.mode
            r = self.rng.random()
            if m == "idle":
                if r < 0.06:
                    self._walk_to(a, self.rng.uniform(0, self.width - W))
                else:
                    a.state = "idle"
                    a.hold = self.rng.randint(8, 30)
                    if r > 0.985:
                        a.say(line("idle", self.lang, self.rng))
            elif m == "sleep":
                a.state = "sleep"
                a.hold = 20
            elif m in ("write", "think", "run", "train"):
                # agents walk to each other and collaborate
                partner = self.agents[(i + 1) % n] if n > 1 else a
                if r < 0.12 and n > 1:
                    off = W + 2 if partner.x > a.x else -(W + 2)
                    self._walk_to(a, partner.x - off)
                else:
                    a.state = {"write": "write", "think": "think", "run": "run" if r < 0.5 else "write",
                               "train": "write" if i % 2 == 0 else "think"}[m]
                    if a.state == "run":
                        self._walk_to(a, self.rng.uniform(0, self.width - W), run=True)
                    a.hold = self.rng.randint(10, 24)
                    if r > 0.93:
                        a.say(line("train" if m == "train" else m, self.lang, self.rng))
            elif m == "error":
                a.state = "error" if i == 0 or r < 0.5 else "surprised"
                a.hold = 12
            elif m == "fix":
                a.state = "fix" if i % 2 == 0 else "think"
                a.hold = 14
                if r > 0.9:
                    a.say(line("fix", self.lang, self.rng))
            elif m == "success":
                a.state = "happy"
                a.hold = 16
                if r > 0.85:
                    a.say(line("success", self.lang, self.rng))
                if r < 0.4:
                    self.sparkles.append((int(a.x + self.rng.randint(0, W)), self.rng.randint(0, 2), 6))
        self.sparkles = [(x, y, t - 1) for x, y, t in self.sparkles if t > 1]

    def render(self, width: int, bubble_style: str = "bold #0E0E12 on #FFB347", accent: str = "#FFB347") -> Text:
        self.width = max(W + 2, width)
        canvas: List[List[Tuple[str, Style]]] = [[(" ", Style()) for _ in range(self.width)] for _ in range(self.HEIGHT)]
        bstyle = Style.parse(bubble_style)
        tail_style = Style.parse(accent)
        for a in sorted(self.agents, key=lambda z: z.x):
            ax = int(round(a.x))
            ax = max(0, min(self.width - W, ax))
            a.x = min(a.x, self.width - W)
            a.target = min(a.target, self.width - W)
            cells = sprite_cells(a.state, a.frame, a.facing_left, a.palette)
            for ry, row in enumerate(cells):
                for rx, (ch, st) in enumerate(row):
                    if ch != " " and 0 <= ax + rx < self.width:
                        canvas[3 + ry][ax + rx] = (ch, st)
            if a.state == "sleep":
                z = "z" if (a.frame // 4) % 2 else "Z"
                canvas[2][min(self.width - 1, ax + 13)] = (z, tail_style)
            if a.state == "think" and (a.frame // 3) % 2:
                canvas[2][min(self.width - 1, ax + 13)] = ("?", tail_style)
            if a.state in ("error", "surprised"):
                canvas[2][min(self.width - 1, ax + 13)] = ("!", Style(color="#FF4D4D", bold=True))
            if a.bubble:
                txt = " " + a.bubble + " "
                maxw = self.width
                if len(txt) > maxw:
                    txt = txt[: maxw - 1] + "…"
                bx = max(0, min(self.width - len(txt), ax + W // 2 - len(txt) // 2))
                for k, ch in enumerate(txt):
                    canvas[0][bx + k] = (ch, bstyle)
                tx = max(0, min(self.width - 1, ax + W // 2))
                canvas[1][tx] = ("▼", tail_style)
        for x, y, t in self.sparkles:
            if 0 <= x < self.width:
                canvas[y][x] = ("✦" if t % 2 else "·", tail_style)
        out = Text()
        for i, row in enumerate(canvas):
            for ch, st in row:
                out.append(ch, st)
            if i < len(canvas) - 1:
                out.append("\n")
        return out


# ------------------------------------------------------------ Zamancı timeline
CLOCK_ART = [
    "      .-''''''-.      ",
    "    .'    12    '.    ",
    "   /       |      \\   ",
    "  ;  9     o---- 3 ;  ",
    "   \\              /   ",
    "    '.     6    .'    ",
    "      '-......-'      ",
]


class ZamanciTimeline:
    """Phases: run_in → pack (one word per beat into the bag) → shoulder → carry_out → draw_clock → done."""

    def __init__(self, words: List[str], width: int = 80, lang: str = "tr"):
        self.words = list(words)[:40]
        self.packed: List[str] = []
        self.flying: Optional[Tuple[str, int]] = None
        self.width = width
        self.lang = lang
        self.phase = "run_in"
        self.t = 0
        self.agent = Agent("Zamancı", width - W - 1)
        self.agent.target = 4
        self.agent.state = "run"
        self.clock_progress = 0
        self.helpers = [Agent("Qubi", 2), Agent("Jarvi", width - W - 2)]

    @property
    def done(self) -> bool:
        return self.phase == "done"

    def tick(self) -> None:
        self.t += 1
        a = self.agent
        a.frame += 1
        for ag in [a] + self.helpers:
            if ag.bubble_ttl > 0:
                ag.bubble_ttl -= 1
                if ag.bubble_ttl == 0:
                    ag.bubble = ""
        if self.phase == "run_in":
            a.state = "run"
            a.facing_left = True
            a.x -= 2.2
            if a.x <= 6:
                a.x = 6
                self.phase = "pack"
                a.state = "idle"
                a.facing_left = False
                a.say("Hepsini çantaya koyuyorum!" if self.lang == "tr" else "Packing it all up!", 20)
        elif self.phase == "pack":
            a.state = "write" if self.t % 2 else "idle"
            if self.flying:
                w, k = self.flying
                if k <= 0:
                    self.packed.append(w)
                    self.flying = None
                else:
                    self.flying = (w, k - 1)
            elif self.words:
                self.flying = (self.words.pop(0), 2)
            else:
                self.phase = "shoulder"
                self.t = 0
        elif self.phase == "shoulder":
            a.state = "carry"
            if self.t > 6:
                self.phase = "carry_out"
                a.say("Zamanı gelince getiririm!" if self.lang == "tr" else "I'll bring it back on time!", 16)
        elif self.phase == "carry_out":
            a.state = "carry"
            a.facing_left = True
            a.x -= 1.4
            if a.x < -W:
                self.phase = "draw_clock"
                self.t = 0
        elif self.phase == "draw_clock":
            for h in self.helpers:
                h.frame += 1
                h.state = "write"
            total = sum(len(r) for r in CLOCK_ART)
            self.clock_progress = min(total, self.clock_progress + 9)
            if self.clock_progress >= total and self.t > 4:
                self.phase = "celebrate"
                self.t = 0
                self.helpers[0].say("Başardık!" if self.lang == "tr" else "We did it!", 30)
        elif self.phase == "celebrate":
            for h in self.helpers:
                h.frame += 1
                h.state = "happy"
            if self.t > 16:
                self.phase = "done"

    def clock_lines(self) -> List[str]:
        left = self.clock_progress
        out = []
        for r in CLOCK_ART:
            if left >= len(r):
                out.append(r)
                left -= len(r)
            else:
                out.append(r[:left] + " " * (len(r) - left))
                left = 0
        return out
