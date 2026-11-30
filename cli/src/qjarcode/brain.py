"""BrainKit 3.7 (bundled) prompt assembly + on-demand brain archives with local retrieval.

* BrainKit ships inside the package (``qjarcode/data/brainkit``) — always-on core skills.
* ``/brain pull`` downloads the large archives from the GitHub release ``brain-3.7`` into
  ``~/.qjarcode/brain`` and builds a SQLite FTS index (falls back to a linear lexical scan,
  a port of the archive's ``qjc_search.py`` weighting: title 7, tags 3.5, keywords 2.6, summary 0.8).
"""
from __future__ import annotations

import json
import math
import os
import re
import sqlite3
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from . import GITHUB
from .config import brain_dir

BRAINKIT = Path(__file__).resolve().parent / "data" / "brainkit"
AGENT_LABEL = "QJar~Coder-3.7-pro-max"

RELEASE_TAG = "brain-3.7"
ARCHIVES = {
    "brain-30k": "QJar-Coder-Brain-Archive-3.7-30000.zip",
    "agent-108k": "QJar-Coder-3.7-Pro-Max-108K-Agent-Training-Archive.zip",
}


def release_url(asset: str) -> str:
    return f"{GITHUB}/releases/download/{RELEASE_TAG}/{asset}"


# ============================================================ BrainKit (port of tools/qjc_brain.py)
def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def profiles() -> Dict[str, Any]:
    return read_json(BRAINKIT / "config" / "profiles.json")


def resolve_profile(name: str, profs: Optional[Dict[str, Any]] = None, seen: Optional[set] = None) -> List[str]:
    profs = profs if profs is not None else profiles()
    seen = seen or set()
    if name in seen:
        raise ValueError(f"Profile inheritance cycle: {name}")
    if name not in profs:
        raise ValueError(f"Unknown profile: {name}")
    seen.add(name)
    p = profs[name]
    files: List[str] = []
    if "extends" in p:
        files.extend(resolve_profile(p["extends"], profs, seen))
    files.extend(p.get("always", []))
    files.extend(p.get("always_extra", []))
    files.extend(p.get("optional", []))
    result: List[str] = []
    for f in files:
        if f not in result:
            result.append(f)
    seen.discard(name)
    return result


def validate() -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    for item in ["brain.md", "README.md", "QUICKSTART.md", "core/INSTRUCTION_MAP.md",
                 "policies/authority_and_scope.md", "config/profiles.json", "tools/qjc_brain.py"]:
        if not (BRAINKIT / item).is_file():
            errors.append(f"Missing required file: {item}")
    try:
        profs = profiles()
        for name in profs:
            try:
                for rel in resolve_profile(name, profs):
                    if not (BRAINKIT / rel).is_file():
                        errors.append(f"Profile {name} references missing file: {rel}")
            except Exception as e:
                errors.append(str(e))
    except Exception as e:
        errors.append(f"Invalid profiles.json: {e}")
    for p in (BRAINKIT / "schemas").glob("*.json"):
        try:
            read_json(p)
        except Exception as e:
            errors.append(f"Invalid JSON schema {p.name}: {e}")
    md = list(BRAINKIT.rglob("*.md"))
    if len(md) < 30:
        warnings.append(f"Only {len(md)} Markdown modules found")
    return errors, warnings


def build_prompt_bundle(profile: str = "coding") -> str:
    files = resolve_profile(profile)
    chunks = [f"# QJar~Coder system prompt bundle\n\nProfile: {profile}\nAgent label: {AGENT_LABEL}\n\n"
              "> Host policies and actual tool permissions always take precedence.\n"]
    for rel in files:
        path = BRAINKIT / rel
        if path.is_file():
            chunks.append(f"\n\n---\n\n<!-- MODULE: {rel} -->\n\n" + path.read_text(encoding="utf-8"))
    return "".join(chunks)


def _clip(text: str, n: int) -> str:
    if len(text) <= n:
        return text
    cut = text[:n]
    k = cut.rfind("\n")
    return (cut[:k] if k > n * 0.6 else cut) + "\n…"


def brain_constitution(max_chars: int = 9000) -> str:
    """The first parts of brain.md (identity, mission, workflow) — compact."""
    txt = (BRAINKIT / "brain.md").read_text(encoding="utf-8")
    m = re.search(r"^# PART III", txt, re.M)
    if m:
        txt = txt[: m.start()]
    return _clip(txt, max_chars)


# -------------------------------------------------- BrainKit module catalog (local retrieval)
_CATALOG: Optional[List[Dict[str, Any]]] = None


def _tok(s: str) -> List[str]:
    s = s.replace("_", " ").lower()
    return re.findall(r"[a-z0-9+#.-]{2,}|[\u00c0-\u024f\w]{2,}", s)


def brainkit_catalog() -> List[Dict[str, Any]]:
    global _CATALOG
    if _CATALOG is None:
        cat = []
        for d in ("modules", "workflows", "commands", "policies", "core", "templates", "integrations", "runtime", "memory"):
            for p in sorted((BRAINKIT / d).glob("*.md")):
                text = p.read_text(encoding="utf-8")
                title = text.splitlines()[0].lstrip("# ").strip() if text else p.stem
                heads = " ".join(re.findall(r"^#+\s*(.+)$", text, re.M))
                cat.append({"rel": f"{d}/{p.name}", "kind": d, "title": title,
                            "name_tokens": set(_tok(p.stem + " " + title)),
                            "head_tokens": set(_tok(heads)), "body_tokens": set(_tok(text[:4000]))})
        _CATALOG = cat
    return _CATALOG


def search_brainkit(query: str, limit: int = 4, kinds: Optional[Iterable[str]] = None) -> List[Dict[str, Any]]:
    q = set(_tok(query))
    if not q:
        return []
    out = []
    for c in brainkit_catalog():
        if kinds and c["kind"] not in kinds:
            continue
        score = 6 * len(q & c["name_tokens"]) + 2 * len(q & c["head_tokens"]) + 0.5 * len(q & c["body_tokens"])
        if score > 0:
            out.append((score, c))
    out.sort(key=lambda x: -x[0])
    return [dict(rel=c["rel"], title=c["title"], kind=c["kind"], score=s) for s, c in out[:limit]]


def read_module(rel: str) -> str:
    p = (BRAINKIT / rel).resolve()
    if BRAINKIT.resolve() not in p.parents or not p.is_file():
        raise FileNotFoundError(rel)
    return p.read_text(encoding="utf-8")


def command_names() -> List[str]:
    return sorted(p.stem for p in (BRAINKIT / "commands").glob("*.md"))


def command_doc(name: str) -> str:
    p = BRAINKIT / "commands" / f"{name}.md"
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def system_prompt(user_name: str = "", lang: str = "tr", profile: str = "coding", memory: Optional[Dict[str, str]] = None,
                  query: str = "", skills_summary: str = "", tools_doc: str = "", extra: str = "",
                  budget: int = 30000) -> str:
    """Assemble the agent system prompt from the bundled BrainKit (compact, budgeted)."""
    parts: List[str] = []
    who = user_name.strip() or ("kullanıcı" if lang == "tr" else "the user")
    parts.append(
        f"You are QJar~Coder (QJC), agent profile {AGENT_LABEL}, a terminal AI coding companion by QJarCode. "
        f"The user's name is {who}; address them by name naturally (not in every sentence). "
        + ("Reply in Turkish unless the user writes in another language. " if lang == "tr" else
           "Reply in English unless the user writes in another language. ")
        + "Be concise, answer first, inspect before changing, test what you build, and report evidence honestly. "
        "Never claim a command, test or build succeeded unless you saw its output."
    )
    if tools_doc:
        parts.append(tools_doc)
    if memory:
        mem = "\n".join(f"- {k}: {v}" for k, v in list(memory.items())[:60])
        parts.append(f"## Things {who} asked you to remember\n{mem}")
    if skills_summary:
        parts.append("## Available skills (load with the skill_load tool when relevant)\n" + skills_summary)
    if extra:
        parts.append(extra)
    used = sum(len(p) for p in parts)
    remaining = max(4000, budget - used)
    # constitution + always-on core/policies of the profile
    core_budget = int(remaining * 0.75)
    core_chunks = ["# BrainKit 3.7 constitution (excerpt)\n" + brain_constitution(min(9000, core_budget // 2))]
    try:
        always = [f for f in profiles().get(profile, profiles()["coding"]).get("always", []) if f != "brain.md"]
    except Exception:
        always = []
    left = core_budget - len(core_chunks[0])
    for rel in always:
        try:
            txt = read_module(rel)
        except FileNotFoundError:
            continue
        piece = f"\n<!-- {rel} -->\n" + _clip(txt, 1600)
        if len(piece) > left:
            break
        core_chunks.append(piece)
        left -= len(piece)
    parts.append("\n".join(core_chunks))
    if query:
        rel_budget = remaining - core_budget
        hits = search_brainkit(query, limit=3, kinds=("modules", "workflows"))
        sel = []
        for h in hits:
            piece = f"\n<!-- {h['rel']} -->\n" + _clip(read_module(h["rel"]), max(800, rel_budget // 3))
            if len(piece) > rel_budget:
                break
            sel.append(piece)
            rel_budget -= len(piece)
        if sel:
            parts.append("## Relevant BrainKit modules\n" + "\n".join(sel))
    return "\n\n".join(parts)


# ============================================================ Archives: pull + index + search
def archive_path(key: str) -> Path:
    return brain_dir() / ARCHIVES[key]


def index_path() -> Path:
    return brain_dir() / "index.sqlite"


def download(url: str, dest: Path, progress: Optional[Callable[[int, int], None]] = None, chunk: int = 1 << 20) -> Path:
    """Resumable streaming download (HTTP Range)."""
    tmp = dest.with_suffix(dest.suffix + ".part")
    have = tmp.stat().st_size if tmp.exists() else 0
    headers = {"User-Agent": "qjarcode-cli"}
    if have:
        headers["Range"] = f"bytes={have}-"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        status = getattr(r, "status", 200)
        if have and status != 206:
            have = 0
        total = int(r.headers.get("Content-Length") or 0) + have
        mode = "ab" if have else "wb"
        done = have
        with open(tmp, mode) as f:
            while True:
                b = r.read(chunk)
                if not b:
                    break
                f.write(b)
                done += len(b)
                if progress:
                    progress(done, total)
    os.replace(tmp, dest)
    return dest


def pull(keys: Optional[List[str]] = None, progress: Optional[Callable[[str, int, int], None]] = None,
         urls: Optional[Dict[str, str]] = None) -> List[Path]:
    keys = keys or list(ARCHIVES)
    out = []
    for k in keys:
        dest = archive_path(k)
        if dest.exists() and zipfile.is_zipfile(dest):
            out.append(dest)
            continue
        url = (urls or {}).get(k) or release_url(ARCHIVES[k])
        download(url, dest, (lambda d, t, k=k: progress(k, d, t)) if progress else None)
        out.append(dest)
    build_index(progress=(lambda d, t: progress("index", d, t)) if progress else None)
    return out


def _fts_ok(con: sqlite3.Connection) -> bool:
    try:
        con.execute("CREATE VIRTUAL TABLE IF NOT EXISTS _t USING fts5(x)")
        con.execute("DROP TABLE _t")
        return True
    except sqlite3.OperationalError:
        return False


def _norm_card(r: Dict[str, Any], archive: str, root: str) -> Dict[str, Any]:
    tags = r.get("tags") or [r.get(k, "") for k in ("domain", "task", "stage", "environment") if r.get(k)]
    return {
        "id": r.get("id", ""),
        "title": (r.get("title", "") + " " + r.get("topic_title", "")).strip(),
        "tags": " ".join(str(t) for t in tags).replace("_", " ").replace("-", " "),
        "keywords": " ".join(str(k) for k in r.get("keywords", [])),
        "summary": r.get("summary", ""),
        "category": r.get("category") or r.get("domain", ""),
        "member": root + r.get("path", ""),
        "archive": archive,
    }


def iter_archive_cards(path: Path) -> Iterable[Dict[str, Any]]:
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.endswith("index/catalog.jsonl")]
        if not names:
            return
        cat = names[0]
        root = cat[: -len("index/catalog.jsonl")]
        with z.open(cat) as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        yield _norm_card(json.loads(line), path.name, root)
                    except ValueError:
                        continue


def build_index(progress: Optional[Callable[[int, int], None]] = None, paths: Optional[List[Path]] = None) -> Path:
    paths = paths or [archive_path(k) for k in ARCHIVES if archive_path(k).exists()]
    ip = index_path()
    tmp = ip.with_suffix(".tmp")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(str(tmp))
    fts = _fts_ok(con)
    if fts:
        con.execute("CREATE VIRTUAL TABLE cards USING fts5(title, tags, keywords, summary, id UNINDEXED, "
                    "category UNINDEXED, member UNINDEXED, archive UNINDEXED, tokenize='unicode61 remove_diacritics 2')")
    else:
        con.execute("CREATE TABLE cards(title, tags, keywords, summary, id, category, member, archive)")
    n = 0
    batch = []
    for p in paths:
        for c in iter_archive_cards(p):
            batch.append((c["title"], c["tags"], c["keywords"], c["summary"], c["id"], c["category"], c["member"], c["archive"]))
            n += 1
            if len(batch) >= 5000:
                con.executemany("INSERT INTO cards VALUES (?,?,?,?,?,?,?,?)", batch)
                batch.clear()
                if progress:
                    progress(n, 0)
    if batch:
        con.executemany("INSERT INTO cards VALUES (?,?,?,?,?,?,?,?)", batch)
    con.execute("CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT)")
    con.execute("INSERT INTO meta VALUES('fts', ?)", ("1" if fts else "0",))
    con.execute("INSERT INTO meta VALUES('count', ?)", (str(n),))
    con.execute("INSERT INTO meta VALUES('built', ?)", (str(int(time.time())),))
    con.commit()
    con.close()
    os.replace(tmp, ip)
    return ip


STOP = set("the and for with from into this that then when where what which how why your you are was were can could "
           "should would about over under bir ve ile için de da bu şu nasıl ne".split())
EXPAND = {
    "gguf": ["gguf", "model", "inference", "çıkarım", "format"],
    "training": ["training", "eğitim", "train", "pretraining"],
    "eğitim": ["training", "eğitim"],
    "subagent": ["subagent", "ajan", "alt"],
    "agent": ["agent", "ajan", "orchestrator"],
    "test": ["test", "testing", "doğrulama", "qa"],
    "web": ["web", "search", "araştırma", "kaynak"],
}


def query_tokens(q: str) -> List[str]:
    raw = [t for t in re.findall(r"[a-z0-9+]{2,}|[\u00c0-\u024f\w]{2,}", q.replace("_", " ").lower()) if t not in STOP]
    out: List[str] = []
    for t in raw:
        out.append(t)
        out.extend(EXPAND.get(t, []))
    return list(dict.fromkeys(out))


def archive_ready() -> bool:
    return index_path().exists()


def search_archive(query: str, limit: int = 6, category: str = "") -> List[Dict[str, Any]]:
    ip = index_path()
    if not ip.exists():
        return []
    toks = query_tokens(query)
    if not toks:
        return []
    con = sqlite3.connect(str(ip))
    try:
        fts = con.execute("SELECT v FROM meta WHERE k='fts'").fetchone()[0] == "1"
        rows = []
        if fts:
            match = " OR ".join('"' + t.replace('"', "") + '"' for t in toks)
            sql = ("SELECT id, title, category, member, archive, summary, bm25(cards, 7.0, 3.5, 2.6, 0.8) AS s "
                   "FROM cards WHERE cards MATCH ?")
            args: List[Any] = [match]
            if category:
                sql += " AND category = ?"
                args.append(category)
            sql += " ORDER BY s LIMIT ?"
            args.append(limit)
            for r in con.execute(sql, args):
                rows.append({"id": r[0], "title": r[1], "category": r[2], "member": r[3], "archive": r[4],
                             "summary": r[5], "score": round(-r[6], 2)})
        else:
            qset = set(toks)
            res = []
            for r in con.execute("SELECT title, tags, keywords, summary, id, category, member, archive FROM cards"):
                if category and r[5] != category:
                    continue
                title, tags, kw, summ = (set(query_tokens(x)) for x in r[:4])
                score = 0.0
                matched = 0
                for t in qset:
                    w = (7.0 if t in title else 0) + (3.5 if t in tags else 0) + (2.6 if t in kw else 0) + (0.8 if t in summ else 0)
                    if w:
                        score += w
                        matched += 1
                if score:
                    score *= 1 + matched / max(1, len(qset))
                    res.append((score, r))
            res.sort(key=lambda x: -x[0])
            for s, r in res[:limit]:
                rows.append({"id": r[4], "title": r[0], "category": r[5], "member": r[6], "archive": r[7],
                             "summary": r[3], "score": round(s, 2)})
        return rows
    finally:
        con.close()


def read_card(hit: Dict[str, Any], max_chars: int = 6000) -> str:
    p = brain_dir() / hit["archive"]
    with zipfile.ZipFile(p) as z:
        return z.read(hit["member"]).decode("utf-8", "replace")[:max_chars]


def archive_status() -> Dict[str, Any]:
    st: Dict[str, Any] = {"index": archive_ready()}
    for k, name in ARCHIVES.items():
        p = brain_dir() / name
        st[k] = p.stat().st_size if p.exists() else 0
    if st["index"]:
        con = sqlite3.connect(str(index_path()))
        try:
            st["cards"] = int(con.execute("SELECT v FROM meta WHERE k='count'").fetchone()[0])
        finally:
            con.close()
    return st


def bundled_training_text(max_chars: int = 2_000_000) -> Iterable[str]:
    """BrainKit markdown + pulled archive cards as plain training text (for /train)."""
    total = 0
    for p in sorted(BRAINKIT.rglob("*.md")):
        t = p.read_text(encoding="utf-8")
        total += len(t)
        yield t
        if total > max_chars:
            return
    for k in ARCHIVES:
        ap = archive_path(k)
        if not ap.exists():
            continue
        with zipfile.ZipFile(ap) as z:
            for n in z.namelist():
                if "/knowledge/" in n and n.endswith(".md"):
                    t = z.read(n).decode("utf-8", "replace")
                    total += len(t)
                    yield t
                    if total > max_chars:
                        return
