"""Permission system: ask / auto-edit / full-auto.

Categories
* ``read``  – reading files, listing, searching, fetching web pages: always allowed.
* ``write`` – creating/editing files: auto in ``auto-edit`` and ``full-auto``.
* ``exec``  – shell commands, Python code, mutating git: auto only in ``full-auto``.

Every request that needs a decision is mirrored to the cloud chat (kind=permission) so the
mobile app can approve/deny; whichever answer arrives first (terminal or phone) wins.
"""
from __future__ import annotations

import threading
import uuid
from typing import Callable, Dict, List, Optional

MODES = ("ask", "auto-edit", "full-auto")
MODE_LABELS = {
    "ask": {"tr": "Sor (her yazma/çalıştırmada onay)", "en": "Ask (confirm writes & commands)"},
    "auto-edit": {"tr": "Otomatik düzenle (komutlar için sor)", "en": "Auto-edit (ask for commands)"},
    "full-auto": {"tr": "Tam otomatik (hiç sorma)", "en": "Full-auto (never ask)"},
}


class PermissionRequest:
    def __init__(self, category: str, action: str, detail: str, command: str = "", path: str = ""):
        self.id = "perm_" + uuid.uuid4().hex[:16]
        self.category = category
        self.action = action
        self.detail = detail
        self.command = command
        self.path = path
        self.decision: Optional[str] = None  # approve | deny | always
        self.source = ""
        self._ev = threading.Event()

    def resolve(self, decision: str, source: str = "terminal") -> bool:
        if self._ev.is_set():
            return False
        d = decision.lower()
        self.decision = "approve" if d in ("approve", "approved", "allow", "yes", "y", "evet") else (
            "always" if d == "always" else "deny")
        self.source = source
        self._ev.set()
        return True

    def wait(self, timeout: Optional[float] = None) -> Optional[str]:
        self._ev.wait(timeout)
        return self.decision

    @property
    def done(self) -> bool:
        return self._ev.is_set()


class PermissionManager:
    def __init__(self, mode: str = "ask", asker: Optional[Callable[[PermissionRequest], None]] = None,
                 mirror: Optional[Callable[[PermissionRequest], None]] = None,
                 on_resolved: Optional[Callable[[PermissionRequest], None]] = None, timeout: float = 900.0):
        self.mode = mode if mode in MODES else "ask"
        self.asker = asker  # UI hook: shows prompt, eventually calls req.resolve()
        self.mirror = mirror  # cloud hook: posts kind=permission message
        self.on_resolved = on_resolved
        self.timeout = timeout
        self.session_always: Dict[str, bool] = {}
        self.pending: Dict[str, PermissionRequest] = {}
        self.history: List[PermissionRequest] = []
        self._lock = threading.Lock()

    def needs_prompt(self, category: str) -> bool:
        if category == "read":
            return False
        if self.mode == "full-auto":
            return False
        if self.mode == "auto-edit" and category == "write":
            return False
        if self.session_always.get(category):
            return False
        return True

    def request(self, category: str, action: str, detail: str, command: str = "", path: str = "") -> bool:
        if not self.needs_prompt(category):
            return True
        req = PermissionRequest(category, action, detail, command, path)
        with self._lock:
            self.pending[req.id] = req
            self.history.append(req)
        if self.mirror:
            try:
                self.mirror(req)
            except Exception:
                pass
        if self.asker:
            try:
                self.asker(req)
            except Exception:
                req.resolve("deny", "error")
        elif not self.mirror:
            req.resolve("deny", "no-ui")
        decision = req.wait(self.timeout) or "deny"
        if not req.done:
            req.resolve("deny", "timeout")
            decision = "deny"
        with self._lock:
            self.pending.pop(req.id, None)
        if decision == "always":
            self.session_always[category] = True
        if self.on_resolved:
            try:
                self.on_resolved(req)
            except Exception:
                pass
        return decision in ("approve", "always")

    def resolve_remote(self, request_id: str, decision: str) -> bool:
        with self._lock:
            req = self.pending.get(request_id)
        if not req:
            return False
        return req.resolve(decision, "mobile")
