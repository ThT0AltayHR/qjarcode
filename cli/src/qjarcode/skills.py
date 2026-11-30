"""Skills: bundled BrainKit, website catalog (/api/skills) and git-installed skill repos.

Any Claude Code / Codex style skill repo works: ``SKILL.md`` (with optional YAML front matter),
``AGENTS.md`` / ``CLAUDE.md`` or plain ``*.md``. Installed under ``~/.qjarcode/skills/<name>``;
the registry rescans on every call so new skills are hot-loaded without restarting.
"""
from __future__ import annotations

import io
import re
import shutil
import subprocess
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import brain
from .config import skills_dir


def parse_front_matter(text: str) -> Tuple[Dict[str, str], str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if not m:
        return {}, text
    meta: Dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t", "-")):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, m.group(2)


def _slug(s: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", s.strip().lower()).strip("-")
    return s or "skill"


class Skill:
    def __init__(self, slug: str, title: str, summary: str, source: str, path: Optional[Path] = None,
                 body: Optional[str] = None, category: str = ""):
        self.slug = slug
        self.title = title
        self.summary = summary
        self.source = source  # builtin | git | local | community
        self.path = path
        self._body = body
        self.category = category

    def body(self) -> str:
        if self._body is not None:
            return self._body
        if self.path and self.path.is_file():
            return self.path.read_text(encoding="utf-8", errors="replace")
        return ""

    def as_dict(self) -> Dict[str, Any]:
        return {"slug": self.slug, "title": self.title, "summary": self.summary, "source": self.source,
                "category": self.category}


def builtin_skills() -> List[Skill]:
    out = []
    for kind in ("commands", "workflows", "modules"):
        for p in sorted((brain.BRAINKIT / kind).glob("*.md")):
            text = p.read_text(encoding="utf-8")
            title = (text.splitlines() or [p.stem])[0].lstrip("# ").strip()
            body_lines = [l for l in text.splitlines()[1:] if l.strip() and not l.startswith("#")]
            summary = body_lines[0][:140] if body_lines else ""
            out.append(Skill(f"{kind[:-1]}-{p.stem}" if kind != "commands" else f"cmd-{p.stem}", title, summary,
                             "builtin", p, category=kind))
    return out


def _skill_files(root: Path) -> List[Path]:
    found = sorted(root.rglob("SKILL.md")) + sorted(root.rglob("skill.md"))
    if found:
        return found
    for name in ("AGENTS.md", "CLAUDE.md", "GEMINI.md"):
        found = sorted(root.rglob(name))
        if found:
            return found
    mds = [p for p in sorted(root.rglob("*.md")) if p.name.lower() not in ("license.md", "changelog.md", "contributing.md", "code_of_conduct.md")]
    return mds[:50]


def installed_skills() -> List[Skill]:
    out: List[Skill] = []
    root = skills_dir()
    for repo in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")):
        files = _skill_files(repo)
        for f in files:
            text = f.read_text(encoding="utf-8", errors="replace")
            meta, body = parse_front_matter(text)
            if f.name.lower() == "skill.md":
                name = meta.get("name") or f.parent.name
            elif f.name in ("AGENTS.md", "CLAUDE.md", "GEMINI.md"):
                name = repo.name if f.parent == repo else f"{repo.name}-{f.parent.name}"
            else:
                name = f"{repo.name}-{f.stem}"
            lines = [l for l in body.splitlines() if l.strip() and not l.startswith("#")]
            summary = meta.get("description") or (lines[0][:160] if lines else "")
            out.append(Skill(_slug(name), meta.get("name") or name, summary, "git", f, category=repo.name))
    return out


def all_skills(include_builtin: bool = True) -> List[Skill]:
    s = installed_skills()
    if include_builtin:
        s += builtin_skills()
    return s


def find(slug: str) -> Optional[Skill]:
    slug_l = slug.lower()
    cands = all_skills()
    for s in cands:
        if s.slug == slug_l:
            return s
    for s in cands:
        if slug_l in s.slug or slug_l in s.title.lower():
            return s
    return None


def summary_for_prompt(limit: int = 40) -> str:
    inst = installed_skills()
    lines = [f"- {s.slug}: {s.summary[:120]}" for s in inst[:limit]]
    lines.append("- BrainKit built-ins: " + ", ".join("cmd-" + c for c in brain.command_names()) +
                 " and workflow-*/module-* (e.g. workflow-bug_investigation, module-debugging)")
    return "\n".join(lines)


# ------------------------------------------------------------ install from git
def parse_git_url(url: str) -> Dict[str, str]:
    url = url.strip()
    info = {"url": url, "owner": "", "repo": "", "branch": "", "subdir": ""}
    m = re.match(r"^(?:https?://)?(?:www\.)?github\.com/([^/]+)/([^/#?]+?)(?:\.git)?(?:/(?:tree|blob)/([^/]+)(?:/(.*))?)?/?$", url)
    if m:
        info.update(owner=m.group(1), repo=m.group(2), branch=m.group(3) or "", subdir=(m.group(4) or "").strip("/"))
        info["clone"] = f"https://github.com/{m.group(1)}/{m.group(2)}.git"
    elif re.match(r"^[\w.-]+/[\w.-]+$", url):
        o, r = url.split("/")
        info.update(owner=o, repo=r, clone=f"https://github.com/{o}/{r}.git")
    else:
        info["clone"] = url
        info["repo"] = re.sub(r"\.git$", "", url.rstrip("/").split("/")[-1])
    return info


def _git_available() -> bool:
    return shutil.which("git") is not None


def _download_zip(info: Dict[str, str], dest: Path) -> None:
    branches = [info["branch"]] if info.get("branch") else ["HEAD", "main", "master"]
    last: Optional[Exception] = None
    for b in branches:
        for url in (f"https://codeload.github.com/{info['owner']}/{info['repo']}/zip/{'refs/heads/' + b if b != 'HEAD' else 'HEAD'}",
                    f"https://github.com/{info['owner']}/{info['repo']}/archive/{b}.zip"):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "qjarcode"}), timeout=60) as r:
                    data = r.read()
                z = zipfile.ZipFile(io.BytesIO(data))
                tmp = dest.with_name(dest.name + ".unzip")
                if tmp.exists():
                    shutil.rmtree(tmp)
                z.extractall(tmp)
                kids = [p for p in tmp.iterdir()]
                top = kids[0] if len(kids) == 1 and kids[0].is_dir() else tmp
                shutil.move(str(top), str(dest))
                shutil.rmtree(tmp, ignore_errors=True)
                return
            except Exception as e:  # try next
                last = e
    raise RuntimeError(f"download failed: {last}")


def add_from_git(url: str, name: str = "", use_git: Optional[bool] = None) -> Tuple[Path, List[Skill]]:
    info = parse_git_url(url)
    name = _slug(name or (info["repo"] + (("-" + info["subdir"].split("/")[-1]) if info.get("subdir") else "")))
    dest = skills_dir() / name
    if dest.exists():
        shutil.rmtree(dest)
    work = skills_dir() / f".tmp-{name}"
    if work.exists():
        shutil.rmtree(work)
    use_git = _git_available() if use_git is None else use_git
    ok = False
    if use_git:
        cmd = ["git", "clone", "--depth", "1"]
        if info.get("branch"):
            cmd += ["--branch", info["branch"]]
        cmd += [info["clone"], str(work)]
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=180)
            ok = True
        except Exception:
            shutil.rmtree(work, ignore_errors=True)
    if not ok:
        if not info.get("owner"):
            raise RuntimeError("git is not installed and the URL is not a GitHub URL")
        _download_zip(info, work)
    src = work / info["subdir"] if info.get("subdir") else work
    if not src.exists():
        shutil.rmtree(work, ignore_errors=True)
        raise RuntimeError(f"path not found in repo: {info['subdir']}")
    shutil.move(str(src), str(dest))
    shutil.rmtree(work, ignore_errors=True)
    shutil.rmtree(dest / ".git", ignore_errors=True)
    loaded = [s for s in installed_skills() if s.path and dest in s.path.parents]
    if not loaded:
        shutil.rmtree(dest, ignore_errors=True)
        raise RuntimeError("no SKILL.md / AGENTS.md / *.md found in that repository")
    return dest, loaded


def remove(name: str) -> bool:
    d = skills_dir() / _slug(name)
    if d.is_dir():
        shutil.rmtree(d)
        return True
    return False


def save_new_skill(name: str, description: str, body: str) -> Path:
    slug = _slug(name)
    d = skills_dir() / slug
    d.mkdir(parents=True, exist_ok=True)
    text = body
    if not text.lstrip().startswith("---"):
        text = f"---\nname: {slug}\ndescription: {description.strip()}\n---\n\n" + body.strip() + "\n"
    p = d / "SKILL.md"
    p.write_text(text, encoding="utf-8")
    return p
