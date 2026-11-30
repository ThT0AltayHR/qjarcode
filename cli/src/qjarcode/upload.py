"""Anonymous file hosting with fallbacks: catbox (≤200 MB) → litterbox (≤1 GB, 72h) → gofile → pixeldrain → 0x0.st → tmpfiles."""
from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

UA = "qjarcode-cli/1.0 (+https://qjc.qjarcode.workers.dev)"
MB = 1024 * 1024


class _Multipart:
    """Streaming multipart/form-data body (file is not loaded into memory)."""

    def __init__(self, fields: Dict[str, str], file_field: str, path: Path,
                 progress: Optional[Callable[[int, int], None]] = None):
        self.boundary = "----qjc" + uuid.uuid4().hex
        b = self.boundary
        head = b""
        for k, v in fields.items():
            head += f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        head += (f"--{b}\r\nContent-Disposition: form-data; name=\"{file_field}\"; filename=\"{path.name}\"\r\n"
                 f"Content-Type: {mime}\r\n\r\n").encode()
        self.head = head
        self.tail = f"\r\n--{b}--\r\n".encode()
        self.path = path
        self.size = path.stat().st_size
        self.length = len(head) + self.size + len(self.tail)
        self.progress = progress
        self._stage = 0
        self._f = None
        self._sent = 0

    @property
    def content_type(self) -> str:
        return f"multipart/form-data; boundary={self.boundary}"

    def read(self, n: int = -1) -> bytes:
        if n is None or n < 0:
            n = 1 << 20
        if self._stage == 0:
            self._stage = 1
            return self.head
        if self._stage == 1:
            if self._f is None:
                self._f = open(self.path, "rb")
            chunk = self._f.read(n)
            if chunk:
                self._sent += len(chunk)
                if self.progress:
                    self.progress(self._sent, self.size)
                return chunk
            self._f.close()
            self._stage = 2
            return self.tail
        return b""


def _post_multipart(url: str, fields: Dict[str, str], file_field: str, path: Path, progress=None,
                    timeout: int = 600, method: str = "POST") -> str:
    body = _Multipart(fields, file_field, path, progress)
    req = urllib.request.Request(url, data=body, method=method, headers={
        "Content-Type": body.content_type, "Content-Length": str(body.length), "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace").strip()


def up_catbox(path: Path, progress=None) -> str:
    out = _post_multipart("https://catbox.moe/user/api.php", {"reqtype": "fileupload"}, "fileToUpload", path, progress)
    if not out.startswith("http"):
        raise RuntimeError(out[:200])
    return out


def up_litterbox(path: Path, progress=None) -> str:
    out = _post_multipart("https://litterbox.catbox.moe/resources/internals/api.php",
                          {"reqtype": "fileupload", "time": "72h"}, "fileToUpload", path, progress)
    if not out.startswith("http"):
        raise RuntimeError(out[:200])
    return out


def up_gofile(path: Path, progress=None) -> str:
    server = "store1"
    try:
        with urllib.request.urlopen(urllib.request.Request("https://api.gofile.io/servers", headers={"User-Agent": UA}), timeout=30) as r:
            j = json.loads(r.read())
            servers = (j.get("data") or {}).get("servers") or []
            if servers:
                server = servers[0]["name"]
    except Exception:
        pass
    out = _post_multipart(f"https://{server}.gofile.io/contents/uploadfile", {}, "file", path, progress)
    j = json.loads(out)
    if j.get("status") != "ok":
        raise RuntimeError(out[:200])
    d = j["data"]
    return d.get("downloadPage") or d.get("link")


def up_pixeldrain(path: Path, progress=None) -> str:
    out = _post_multipart("https://pixeldrain.com/api/file", {"anonymous": "true"}, "file", path, progress)
    j = json.loads(out)
    if not j.get("id"):
        raise RuntimeError(out[:200])
    return f"https://pixeldrain.com/u/{j['id']}"


def up_0x0(path: Path, progress=None) -> str:
    out = _post_multipart("https://0x0.st", {}, "file", path, progress)
    if not out.startswith("http"):
        raise RuntimeError(out[:200])
    return out


def up_tmpfiles(path: Path, progress=None) -> str:
    out = _post_multipart("https://tmpfiles.org/api/v1/upload", {}, "file", path, progress)
    j = json.loads(out)
    url = (j.get("data") or {}).get("url")
    if not url:
        raise RuntimeError(out[:200])
    return url.replace("tmpfiles.org/", "tmpfiles.org/dl/", 1)


HOSTS: List[Tuple[str, int, Callable[..., str]]] = [
    ("catbox.moe", 200 * MB, up_catbox),
    ("litterbox.catbox.moe", 1024 * MB, up_litterbox),
    ("gofile.io", 1 << 62, up_gofile),
    ("pixeldrain.com", 20 * 1024 * MB, up_pixeldrain),
    ("0x0.st", 512 * MB, up_0x0),
    ("tmpfiles.org", 100 * MB, up_tmpfiles),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def upload(path: os.PathLike, progress: Optional[Callable[[str, int, int], None]] = None,
           log: Optional[Callable[[str], None]] = None, hosts: Optional[List[Tuple[str, int, Callable[..., str]]]] = None) -> Dict[str, Any]:
    """Try each host in order (skipping ones whose size limit is too small). Returns kind=file meta."""
    p = Path(path)
    size = p.stat().st_size
    errors = []
    for name, limit, fn in hosts or HOSTS:
        if size > limit:
            continue
        try:
            if log:
                log(f"→ {name}")
            url = fn(p, (lambda d, t, n=name: progress(n, d, t)) if progress else None)
            return {"name": p.name, "size": size, "url": url, "host": name, "sha256": sha256_file(p),
                    "mime": mimetypes.guess_type(p.name)[0] or "application/octet-stream"}
        except Exception as e:
            errors.append(f"{name}: {type(e).__name__}: {str(e)[:120]}")
            if log:
                log(f"✗ {name}: {str(e)[:120]}")
    raise RuntimeError("all upload hosts failed:\n" + "\n".join(errors))
