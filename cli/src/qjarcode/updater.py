"""Auto-update: check /api/release/check (+ PyPI JSON), self-update from PyPI (pip / pipx / uv / Termux aware), re-exec.

Config ``auto_update`` = ask (default) | always | never.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.request
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import __version__
from .api import Api, ApiError

PYPI_JSON = "https://pypi.org/pypi/qjarcode/json"
MODES = ("ask", "always", "never")


def parse_version(v: str) -> Tuple:
    """(release ints without trailing zeros, is_final, pre-release tag) — 1.0.0 > 1.0.0rc1, 1.10 > 1.9."""
    m = re.match(r"^\s*[vV]?(\d+(?:\.\d+)*)(.*)$", str(v or "0"))
    if not m:
        return ((0,), 0, str(v))
    rel = [int(x) for x in m.group(1).split(".")]
    while len(rel) > 1 and rel[-1] == 0:
        rel.pop()
    pre = m.group(2).strip(".-+_ ").lower()
    if pre.startswith("post"):
        return (tuple(rel), 2, pre)
    return (tuple(rel), 0 if pre else 1, pre)


def is_newer(latest: str, current: str = __version__) -> bool:
    try:
        return parse_version(latest) > parse_version(current)
    except Exception:
        return False


def pypi_latest(timeout: float = 2.0, url: str = "") -> Optional[str]:
    url = url or os.environ.get("QJARCODE_PYPI_JSON") or PYPI_JSON
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": f"qjarcode/{__version__}"}),
                                    timeout=timeout) as r:
            return str(json.loads(r.read())["info"]["version"])
    except Exception:
        return None


def check(api: Optional[Api] = None, timeout: float = 2.0, use_pypi: bool = True) -> Dict[str, Any]:
    """Returns {update_available, latest, mandatory, changelog, source}. Never raises."""
    res: Dict[str, Any] = {"update_available": False, "latest": __version__, "current": __version__,
                           "mandatory": False, "changelog": "", "source": ""}
    if api is not None:
        try:
            old = api.timeout
            api.timeout = timeout
            try:
                d = api.get("/release/check", platform="cli", version=__version__)
            finally:
                api.timeout = old
            if isinstance(d, dict):
                latest = str(d.get("latest") or d.get("cli_version") or d.get("version") or __version__)
                if isinstance(d.get("latest"), dict):
                    latest = str(d["latest"].get("cli_version") or d["latest"].get("version") or __version__)
                res.update(latest=latest, mandatory=bool(d.get("mandatory")), source="api",
                           changelog=d.get("changelog_tr") or d.get("changelog") or "",
                           update_available=bool(d.get("update_available")) or is_newer(latest))
                if d.get("min_supported_cli") and is_newer(str(d["min_supported_cli"])):
                    res["mandatory"] = True
        except (ApiError, Exception):
            pass
    if use_pypi:
        pv = pypi_latest(timeout)
        if pv and is_newer(pv, res["latest"]):
            res.update(latest=pv, source=res["source"] or "pypi")
    res["update_available"] = is_newer(res["latest"])
    if not res["update_available"]:
        res["mandatory"] = False
    return res


def check_async(api: Optional[Api], callback: Callable[[Dict[str, Any]], None], timeout: float = 2.0) -> threading.Thread:
    def run() -> None:
        try:
            callback(check(api, timeout))
        except Exception:
            pass

    t = threading.Thread(target=run, daemon=True, name="qjc-update-check")
    t.start()
    return t


# ------------------------------------------------------------ installer detection
def is_termux() -> bool:
    return "com.termux" in os.environ.get("PREFIX", "") or os.path.isdir("/data/data/com.termux/files")


def install_method() -> str:
    exe = os.path.realpath(sys.executable).replace("\\", "/").lower()
    prefix = sys.prefix.replace("\\", "/").lower()
    if "/pipx/venvs/" in prefix or "/pipx/venvs/" in exe:
        return "pipx"
    if "/uv/tools/" in prefix or "/uv/tools/" in exe:
        return "uv"
    return "pip"


def update_command(version: str = "") -> List[str]:
    spec = f"qjarcode=={version}" if version else "qjarcode"
    m = install_method()
    if m == "pipx" and shutil.which("pipx"):
        return ["pipx", "upgrade", "qjarcode"] if not version else ["pipx", "install", "--force", spec]
    if m == "uv" and shutil.which("uv"):
        return ["uv", "tool", "upgrade", "qjarcode"] if not version else ["uv", "tool", "install", "--force", spec]
    cmd = [sys.executable, "-m", "pip", "install", "-U", "--disable-pip-version-check", spec]
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    if not in_venv and not is_termux():
        # system/global interpreter: avoid PEP 668 errors and permission problems
        if not os.access(sys.prefix, os.W_OK):
            cmd.insert(4, "--user")
        if _externally_managed():
            cmd.insert(4, "--break-system-packages")
    return cmd


def _externally_managed() -> bool:
    try:
        import sysconfig

        return os.path.exists(os.path.join(sysconfig.get_paths()["stdlib"], "EXTERNALLY-MANAGED"))
    except Exception:
        return False


def run_update(version: str = "", log: Callable[[str], None] = print, runner: Optional[Callable[[List[str]], int]] = None) -> bool:
    cmd = update_command(version)
    log("$ " + " ".join(cmd))
    if runner is not None:
        return runner(cmd) == 0
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        assert p.stdout is not None
        for line in p.stdout:
            line = line.rstrip()
            if line:
                log(line)
        return p.wait() == 0
    except OSError as e:
        log(f"update failed: {e}")
        return False


def reexec(argv: Optional[List[str]] = None) -> None:  # pragma: no cover - replaces the process
    argv = argv if argv is not None else sys.argv[1:]
    env = dict(os.environ, QJARCODE_SKIP_UPDATE_CHECK="1")
    cmd = [sys.executable, "-m", "qjarcode"] + list(argv)
    if os.name == "nt":
        sys.exit(subprocess.call(cmd, env=env))
    os.execve(sys.executable, cmd, env)


def prompt_text(latest: str, lang: str = "tr") -> str:
    return (f"Yeni sürüm {latest} var (şu an {__version__}), şimdi güncelleyeyim mi? (E/h) " if lang == "tr"
            else f"New version {latest} is available (you have {__version__}). Update now? (Y/n) ")


def yes(answer: str) -> bool:
    return answer.strip().lower() in ("", "e", "evet", "y", "yes", "ok")


def should_skip() -> bool:
    return bool(os.environ.get("QJARCODE_SKIP_UPDATE_CHECK") or os.environ.get("CI") and not os.environ.get("QJARCODE_FORCE_UPDATE_CHECK"))
