"""`qjc doctor` — install, environment and connectivity diagnostics."""
from __future__ import annotations

import importlib
import platform
import shutil
import sys
import time
from typing import List, Tuple

from . import __version__, brain
from .api import Api, ApiError
from .config import Config, home, load_token

Check = Tuple[str, str, str]  # (status ok|warn|fail, name, detail)


def _mod(name: str) -> Tuple[bool, str]:
    try:
        m = importlib.import_module(name)
        return True, str(getattr(m, "__version__", "") or "ok")
    except Exception as e:
        return False, type(e).__name__


def run(online: bool = True, api_base: str = "") -> List[Check]:
    cfg = Config()
    out: List[Check] = []
    out.append(("ok", "qjarcode", __version__))
    out.append(("ok" if sys.version_info >= (3, 9) else "fail", "python", platform.python_version()))
    out.append(("ok", "platform", f"{platform.system()} {platform.release()} {platform.machine()}"))
    out.append(("ok", "config", str(home())))
    for mod, need in (("textual", True), ("rich", True), ("qrcode", False), ("numpy", False), ("torch", False),
                      ("tokenizers", False), ("gguf", False), ("llama_cpp", False)):
        ok, ver = _mod(mod)
        out.append(("ok" if ok else ("fail" if need else "warn"), mod, ver if ok else
                    ("eksik (pip install qjarcode)" if need else "isteğe bağlı: pip install 'qjarcode[train]'")))
    errs, warns = brain.validate()
    out.append(("ok" if not errs else "fail", "brainkit 3.7", "VALIDATION: PASS" if not errs else "; ".join(errs[:3])))
    st = brain.archive_status()
    out.append(("ok" if st.get("index") else "warn", "brain archives",
                f"{st.get('cards', 0):,} kart indeksli" if st.get("index") else "indirilmedi — /brain pull"))
    out.append(("ok" if shutil.which("git") else "warn", "git", shutil.which("git") or "yok (skill add zip ile çalışır)"))
    if online:
        api = Api(api_base or cfg.get("api_base"), load_token(), timeout=8)
        t0 = time.time()
        try:
            r = api.release_latest()
            out.append(("ok", "backend", f"{api.base} ({(time.time() - t0) * 1000:.0f} ms) · son CLI {r.get('cli_version', '?')}"))
        except ApiError as e:
            out.append(("warn", "backend", f"{api.base}: {e.status} {e.message[:80]}"))
        if api.token:
            try:
                me = api.me()
                out.append(("ok", "account", f"{me.get('name', '')} <{me.get('email', '')}> {me.get('terminal_id', '')}"))
            except ApiError as e:
                out.append(("warn", "account", f"{e.status} {e.code}"))
        else:
            out.append(("warn", "account", "giriş yapılmadı (qjc login)"))
    return out


def format_checks(checks: List[Check]) -> str:
    icon = {"ok": "✓", "warn": "!", "fail": "✗"}
    return "\n".join(f" {icon[s]} {n:<16} {d}" for s, n, d in checks)
