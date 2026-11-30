"""QJC themes: gece (default), gündüz, amber, violet — black + orange liquid-glass look."""
from __future__ import annotations

from typing import Dict

THEME_ALIASES = {"gece": "gece", "dark": "gece", "night": "gece", "gündüz": "gunduz", "gunduz": "gunduz",
                 "light": "gunduz", "day": "gunduz", "amber": "amber", "violet": "violet", "mor": "violet"}
THEME_NAMES = ["gece", "gunduz", "amber", "violet"]
THEME_LABELS = {"gece": "Gece (koyu)", "gunduz": "Gündüz (açık)", "amber": "Amber", "violet": "Violet"}

SPECS: Dict[str, Dict[str, object]] = {
    "gece": dict(primary="#FF7A1A", secondary="#8B7CFF", accent="#FFB347", foreground="#F5F5F7",
                 background="#07070A", surface="#0E0E12", panel="#15151C", warning="#FFB347", error="#FF4D4D",
                 success="#3DDC97", dark=True, muted="#A1A1AA", mascot="orange"),
    "gunduz": dict(primary="#E8650A", secondary="#6D5BEF", accent="#F59E0B", foreground="#18181B",
                   background="#F6F4F1", surface="#FFFFFF", panel="#EFEBE6", warning="#B45309", error="#DC2626",
                   success="#059669", dark=False, muted="#52525B", mascot="light"),
    "amber": dict(primary="#FFB000", secondary="#FF7A1A", accent="#FFD27A", foreground="#FFF6E5",
                  background="#0A0703", surface="#130E06", panel="#1C150A", warning="#FFD27A", error="#FF5A3D",
                  success="#B8E986", dark=True, muted="#C8B48F", mascot="amber"),
    "violet": dict(primary="#8B7CFF", secondary="#FF7A1A", accent="#C4B5FD", foreground="#F5F3FF",
                   background="#08060E", surface="#100D1A", panel="#181428", warning="#FFB347", error="#FF4D6D",
                   success="#3DDC97", dark=True, muted="#A5A1C2", mascot="orange"),
}


def normalize(name: str) -> str:
    return THEME_ALIASES.get((name or "").strip().lower(), "gece")


def register(app) -> None:
    """Register QJC themes with a Textual App (Textual ≥ 0.86)."""
    from textual.theme import Theme

    for name, s in SPECS.items():
        app.register_theme(Theme(
            name=f"qjc-{name}", primary=s["primary"], secondary=s["secondary"], accent=s["accent"],
            foreground=s["foreground"], background=s["background"], surface=s["surface"], panel=s["panel"],
            warning=s["warning"], error=s["error"], success=s["success"], dark=s["dark"],
            variables={"qjc-muted": s["muted"], "block-cursor-background": s["primary"],
                       "input-selection-background": f"{s['primary']} 35%", "footer-key-foreground": s["primary"]},
        ))
