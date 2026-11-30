"""Configuration and on-disk state under ~/.qjarcode (override with QJARCODE_HOME)."""
from __future__ import annotations

import json
import os
import re
import stat
import threading
from pathlib import Path
from typing import Any, Dict

from . import API_BASE

DEFAULTS: Dict[str, Any] = {
    "lang": "tr",
    "name": "",
    "theme": "gece",
    "permission_mode": "ask",  # ask | auto-edit | full-auto
    "model": "",  # empty = server default (gemini-3.5-flash-lite)
    "api_base": API_BASE,
    "onboarded": False,
    "device_id": "",
    "chat_id": "",
    "terminal_id": "",
    "email": "",
    "mascots": True,
    "profile": "coding",
    "auto_update": "ask",  # ask | always | never
}

_lock = threading.RLock()


def home() -> Path:
    p = Path(os.environ.get("QJARCODE_HOME") or (Path.home() / ".qjarcode"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def sub(name: str) -> Path:
    p = home() / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def skills_dir() -> Path:
    return sub("skills")


def brain_dir() -> Path:
    return sub("brain")


def models_dir() -> Path:
    return sub("models")


def chats_dir() -> Path:
    return sub("chats")


def logs_dir() -> Path:
    return sub("logs")


def model_output_dir() -> Path:
    """Where exported GGUF files go: the terminal home directory (overridable for tests)."""
    return Path(os.environ.get("QJARCODE_MODEL_OUT") or Path.home())


# ---------------------------------------------------------------- mini TOML
def _toml_value(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    return json.dumps(str(v), ensure_ascii=False)


def dumps_toml(data: Dict[str, Any]) -> str:
    lines = ["# QJar~Coder configuration", ""]
    tables = {k: v for k, v in data.items() if isinstance(v, dict)}
    for k, v in data.items():
        if not isinstance(v, dict):
            lines.append(f"{k} = {_toml_value(v)}")
    for t, d in tables.items():
        lines += ["", f"[{t}]"]
        for k, v in d.items():
            lines.append(f"{json.dumps(k, ensure_ascii=False) if not re.match(r'^[A-Za-z0-9_-]+$', k) else k} = {_toml_value(v)}")
    return "\n".join(lines) + "\n"


def loads_toml(text: str) -> Dict[str, Any]:
    try:  # Python 3.11+
        import tomllib  # type: ignore

        return tomllib.loads(text)
    except ImportError:
        pass
    out: Dict[str, Any] = {}
    cur = out
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^\[([^\]]+)\]$", line)
        if m:
            cur = out.setdefault(m.group(1).strip(), {})
            continue
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip().strip('"')
        v = v.strip()
        if v in ("true", "false"):
            cur[k] = v == "true"
        elif v.startswith("[") or v.startswith('"'):
            try:
                cur[k] = json.loads(v)
            except Exception:
                cur[k] = v.strip('"')
        else:
            try:
                cur[k] = int(v)
            except ValueError:
                try:
                    cur[k] = float(v)
                except ValueError:
                    cur[k] = v
    return out


class Config:
    def __init__(self) -> None:
        self.path = home() / "config.toml"
        self.data: Dict[str, Any] = dict(DEFAULTS)
        self.load()

    def load(self) -> None:
        if self.path.exists():
            try:
                self.data.update(loads_toml(self.path.read_text(encoding="utf-8")))
            except Exception:
                pass
        if os.environ.get("QJARCODE_API"):
            self.data["api_base"] = os.environ["QJARCODE_API"].rstrip("/")

    def save(self) -> None:
        with _lock:
            data = dict(self.data)
            if os.environ.get("QJARCODE_API") and data.get("api_base") == os.environ["QJARCODE_API"].rstrip("/"):
                data["api_base"] = self._file_api_base()
            self.path.write_text(dumps_toml(data), encoding="utf-8")

    def _file_api_base(self) -> str:
        try:
            return loads_toml(self.path.read_text(encoding="utf-8")).get("api_base", API_BASE)
        except Exception:
            return API_BASE

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, DEFAULTS.get(key, default))

    def set(self, key: str, value: Any, save: bool = True) -> None:
        self.data[key] = value
        if save:
            self.save()

    def __getitem__(self, k: str) -> Any:
        return self.get(k)


# ---------------------------------------------------------------- token store
def token_path() -> Path:
    return home() / "token"


def load_token() -> str:
    p = token_path()
    if p.exists():
        return p.read_text(encoding="utf-8").strip()
    return os.environ.get("QJARCODE_TOKEN", "")


def save_token(token: str) -> None:
    p = token_path()
    p.write_text(token, encoding="utf-8")
    try:
        os.chmod(p, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def clear_token() -> None:
    try:
        token_path().unlink()
    except FileNotFoundError:
        pass


# ---------------------------------------------------------------- local memory
def memory_path() -> Path:
    return home() / "memory.json"


def load_memory() -> Dict[str, str]:
    try:
        return json.loads(memory_path().read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_memory_item(key: str, value: str) -> None:
    m = load_memory()
    m[key] = value
    memory_path().write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
