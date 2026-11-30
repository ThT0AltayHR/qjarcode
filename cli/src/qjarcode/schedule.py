"""Natural-language scheduling (Turkish + English) and a local fallback task store."""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any, Dict, List, Optional, Tuple

from .config import home

DEFAULT_TZ = "Europe/Istanbul"


def get_tz(name: str = DEFAULT_TZ) -> tzinfo:
    try:
        from zoneinfo import ZoneInfo  # py3.9+

        return ZoneInfo(name)
    except Exception:
        if name == "Europe/Istanbul":
            return timezone(timedelta(hours=3), "+03")
        return datetime.now().astimezone().tzinfo or timezone.utc


WEEKDAYS = {
    "pazartesi": 0, "salı": 1, "sali": 1, "çarşamba": 2, "carsamba": 2, "perşembe": 3, "persembe": 3,
    "cuma": 4, "cumartesi": 5, "pazar": 6,
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6,
}
UNITS = {"dakika": 60, "dk": 60, "minute": 60, "minutes": 60, "min": 60, "saat": 3600, "hour": 3600, "hours": 3600,
         "saniye": 1, "sn": 1, "second": 1, "seconds": 1, "gün": 86400, "gun": 86400, "day": 86400, "days": 86400}


def parse_schedule(text: str, now: Optional[datetime] = None, tz: str = DEFAULT_TZ) -> Tuple[datetime, str, str]:
    """Parse e.g. "yarın 12:00'de raporu yaz", "10 dakika sonra testleri çalıştır",
    "her gün 09:00 haberleri özetle", "2026-12-05 14:30 deploy", "in 2 hours check CI".
    Returns (run_at aware datetime, repeat none|daily|weekly, prompt)."""
    z = get_tz(tz)
    now = (now or datetime.now(z)).astimezone(z)
    s = text.strip()
    low = s.lower()
    repeat = "none"
    m = re.match(r"^(her\s+gün|hergün|every\s+day|daily)\b[,:]?\s*", low)
    if m:
        repeat = "daily"
        s, low = s[m.end():], low[m.end():]
    m = re.match(r"^(her\s+hafta|every\s+week|weekly)\b[,:]?\s*", low)
    if m:
        repeat = "weekly"
        s, low = s[m.end():], low[m.end():]

    run_at: Optional[datetime] = None
    consumed = 0
    # relative: "10 dakika sonra", "in 10 minutes", "2 saat içinde"
    m = re.match(r"^(?:in\s+)?(\d+)\s*(dakika|dk|minutes?|min|saat|hours?|saniye|sn|seconds?|gün|gun|days?)\s*(sonra|içinde|later)?\b[,:]?\s*", low)
    if m:
        run_at = now + timedelta(seconds=int(m.group(1)) * UNITS[m.group(2)])
        consumed = m.end()
    if run_at is None:
        day = now.date()
        mm = re.match(r"^(\d{4})-(\d{2})-(\d{2})[ t]?", low)
        mm2 = re.match(r"^(\d{1,2})[./](\d{1,2})(?:[./](\d{4}))?\s+", low)
        pos = 0
        if mm:
            day = datetime(int(mm.group(1)), int(mm.group(2)), int(mm.group(3))).date()
            pos = mm.end()
        elif mm2:
            day = datetime(int(mm2.group(3) or now.year), int(mm2.group(2)), int(mm2.group(1))).date()
            pos = mm2.end()
        else:
            w = re.match(r"^(bugün|bugun|today|yarın|yarin|tomorrow|öbür\s+gün|obur\s+gun|day\s+after\s+tomorrow)\b\s*", low)
            if w:
                word = w.group(1)
                if word in ("yarın", "yarin", "tomorrow"):
                    day = day + timedelta(days=1)
                elif word not in ("bugün", "bugun", "today"):
                    day = day + timedelta(days=2)
                pos = w.end()
            else:
                w = re.match(r"^(?:next\s+|gelecek\s+)?(" + "|".join(WEEKDAYS) + r")\b\s*(?:günü\s*)?", low)
                if w:
                    delta = (WEEKDAYS[w.group(1)] - now.weekday()) % 7 or 7
                    day = day + timedelta(days=delta)
                    pos = w.end()
        rest = low[pos:]
        t = re.match(r"^(?:saat\s+|at\s+)?(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)?(?:'?\s*(?:de|da|te|ta|'de|'da|'te|'ta))?\b[,:]?\s*", rest)
        if t and (t.group(2) or t.group(3) or pos or rest.startswith(("saat", "at "))):
            hh = int(t.group(1))
            mi = int(t.group(2) or 0)
            if t.group(3) == "pm" and hh < 12:
                hh += 12
            if t.group(3) == "am" and hh == 12:
                hh = 0
            run_at = datetime(day.year, day.month, day.day, hh % 24, mi, tzinfo=z)
            consumed = pos + t.end()
            if run_at <= now and not pos:
                run_at += timedelta(days=1)
        elif pos:
            run_at = datetime(day.year, day.month, day.day, 9, 0, tzinfo=z)
            consumed = pos
    if run_at is None:
        raise ValueError("zaman anlaşılamadı / could not understand the time (örn: 'yarın 12:00 testleri çalıştır')")
    prompt = s[consumed:].strip(" ,:;-")
    prompt = re.sub(r"^(şunu yap|bunu yap|do this|do)[:,]?\s*", "", prompt, flags=re.I)
    if not prompt:
        raise ValueError("görev metni boş / empty task")
    return run_at, repeat, prompt


def human_time(dt: datetime, lang: str = "tr") -> str:
    return dt.strftime("%d.%m.%Y %H:%M") if lang == "tr" else dt.strftime("%Y-%m-%d %H:%M")


# ------------------------------------------------------------ local store (offline fallback)
def _path():
    return home() / "tasks.json"


def local_tasks() -> List[Dict[str, Any]]:
    try:
        return json.loads(_path().read_text(encoding="utf-8"))
    except Exception:
        return []


def _save(tasks: List[Dict[str, Any]]) -> None:
    _path().write_text(json.dumps(tasks, ensure_ascii=False, indent=1), encoding="utf-8")


def add_local(prompt: str, run_at: datetime, repeat: str = "none", tz: str = DEFAULT_TZ) -> Dict[str, Any]:
    t = {"id": "local_" + uuid.uuid4().hex[:10], "prompt": prompt, "run_at": run_at.isoformat(), "repeat": repeat,
         "timezone": tz, "status": "scheduled"}
    tasks = local_tasks()
    tasks.append(t)
    _save(tasks)
    return t


def remove_local(task_id: str) -> bool:
    tasks = local_tasks()
    new = [t for t in tasks if t["id"] != task_id]
    _save(new)
    return len(new) != len(tasks)


def due_local(now: Optional[datetime] = None) -> List[Dict[str, Any]]:
    now = now or datetime.now(timezone.utc)
    tasks = local_tasks()
    due = []
    changed = False
    for t in tasks:
        if t.get("status") != "scheduled":
            continue
        at = datetime.fromisoformat(t["run_at"])
        if at <= now:
            due.append(dict(t))
            if t.get("repeat") == "daily":
                t["run_at"] = (at + timedelta(days=1)).isoformat()
            elif t.get("repeat") == "weekly":
                t["run_at"] = (at + timedelta(days=7)).isoformat()
            else:
                t["status"] = "done"
            changed = True
    if changed:
        _save(tasks)
    return due
