"""Terminal QR rendering with Unicode half-blocks (two modules per character row)."""
from __future__ import annotations

from typing import List


def matrix(data: str, border: int = 2) -> List[List[bool]]:
    try:
        import qrcode  # type: ignore
    except ImportError:  # pragma: no cover
        return []
    q = qrcode.QRCode(border=border, error_correction=qrcode.constants.ERROR_CORRECT_M)
    q.add_data(data)
    q.make(fit=True)
    return q.get_matrix()


def render(data: str, invert: bool = True) -> str:
    """Return a QR code as text. Dark modules are drawn as spaces on a light background when invert=True,
    which scans reliably on dark terminals."""
    m = matrix(data)
    if not m:
        return f"[QR] {data}"
    if len(m) % 2:
        m.append([False] * len(m[0]))
    lines = []
    for y in range(0, len(m), 2):
        row = []
        for x in range(len(m[0])):
            top, bot = m[y][x], m[y + 1][x]
            if invert:
                top, bot = not top, not bot
            row.append("█" if top and bot else "▀" if top else "▄" if bot else " ")
        lines.append("".join(row))
    return "\n".join(lines)
