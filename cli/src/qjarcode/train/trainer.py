"""/train pipeline: data → tokenizer → llama decoder from scratch → checkpoints → GGUF.

PyTorch is used when installed (CUDA / ROCm / MPS / CPU); otherwise the pure-numpy trainer runs
(Termux-friendly). Model size is auto-scaled to the hardware but the user's choice always wins:
we warn honestly about time and quality and then proceed.
"""
from __future__ import annotations

import json
import math
import os
import re
import threading
import time
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

import numpy as np

from ..config import model_output_dir, models_dir
from .tokenizer import BPETokenizer, SPECIALS, train_tokenizer

TEXT_EXT = {".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".kt", ".kts", ".go", ".rs", ".c", ".h", ".cpp", ".hpp",
            ".cs", ".rb", ".php", ".swift", ".dart", ".lua", ".sh", ".bash", ".zsh", ".ps1", ".sql", ".html", ".css",
            ".scss", ".md", ".txt", ".rst", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".xml", ".gradle",
            ".vue", ".svelte", ".r", ".jl", ".scala", ".m", ".mm", ".pl", ".ex", ".exs", ".hs", ".ml", ".clj", ".csv", ".tex"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".gradle", ".dart_tool", ".idea", "target"}

# name: (dim, layers, heads, kv_heads, ffn, ctx, vocab)
PRESETS: Dict[str, Dict[str, int]] = {
    "nano": dict(dim=64, n_layers=2, n_heads=4, n_kv_heads=4, ffn_dim=192, max_seq=128, vocab_size=1024),
    "tiny": dict(dim=128, n_layers=4, n_heads=4, n_kv_heads=4, ffn_dim=352, max_seq=256, vocab_size=4096),
    "small": dict(dim=288, n_layers=6, n_heads=6, n_kv_heads=6, ffn_dim=768, max_seq=512, vocab_size=8192),
    "medium": dict(dim=512, n_layers=8, n_heads=8, n_kv_heads=8, ffn_dim=1376, max_seq=512, vocab_size=16000),
    "large": dict(dim=768, n_layers=12, n_heads=12, n_kv_heads=12, ffn_dim=2048, max_seq=1024, vocab_size=32000),
    "xl": dict(dim=1024, n_layers=24, n_heads=16, n_kv_heads=8, ffn_dim=2816, max_seq=1024, vocab_size=32000),
    "xxl": dict(dim=2048, n_layers=22, n_heads=32, n_kv_heads=4, ffn_dim=5632, max_seq=2048, vocab_size=32000),
}
PRESET_LABELS = {"nano": "~0.3M", "tiny": "~3M", "small": "~15M", "medium": "~50M", "large": "~125M", "xl": "~350M", "xxl": "~1.1B"}


@dataclass
class TrainSpec:
    name: str = "qjc-model"
    purpose: str = "chat"  # chat | code
    languages: List[str] = field(default_factory=lambda: ["tr", "en"])
    size: str = "auto"  # preset name | auto | custom
    custom: Dict[str, int] = field(default_factory=dict)
    paths: List[str] = field(default_factory=list)
    use_brainkit: bool = True
    use_archive: bool = True
    hf_datasets: List[str] = field(default_factory=list)
    hf_rows: int = 2000
    steps: int = 0  # 0 = derive from time budget
    max_minutes: float = 10.0
    batch_size: int = 0
    lr: float = 0.0
    quant: str = "f16"  # f32 | f16 | q8_0
    backend: str = "auto"  # auto | torch | numpy
    resume: bool = True
    seed: int = 1337
    max_chars: int = 3_000_000
    out_dir: str = ""


def model_cfg(spec: TrainSpec, hw: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    size = spec.size
    if size == "auto":
        size = auto_size(hw or {}, spec)
    base = dict(PRESETS.get(size, PRESETS["tiny"]))
    base.update({k: int(v) for k, v in (spec.custom or {}).items()})
    base["ffn_dim"] = int(math.ceil(base["ffn_dim"] / 32) * 32)
    if base["dim"] % base["n_heads"]:
        base["n_heads"] = max(1, base["dim"] // 64)
    if base["n_heads"] % base["n_kv_heads"]:
        base["n_kv_heads"] = base["n_heads"]
    base.update(norm_eps=1e-5, rope_theta=10000.0, preset=size)
    return base


def auto_size(hw: Dict[str, Any], spec: Optional[TrainSpec] = None) -> str:
    if hw.get("cuda"):
        v = hw.get("vram_gb", 0)
        return "large" if v >= 12 else "medium" if v >= 6 else "small"
    if hw.get("mps"):
        return "small"
    ram = hw.get("ram_gb", 4) or 4
    if hw.get("termux") or not hw.get("torch"):
        return "tiny" if ram >= 3 else "nano"
    return "small" if ram >= 16 and (hw.get("cpu_cores") or 1) >= 8 else "tiny"


def n_params(cfg: Dict[str, Any]) -> int:
    from .model_numpy import count_params

    return count_params(cfg)


def estimate(cfg: Dict[str, Any], hw: Dict[str, Any], tokens: int, backend: str) -> Dict[str, Any]:
    """Rough honest estimate: FLOPs ≈ 6·N·tokens at an assumed sustained throughput."""
    N = n_params(cfg)
    if backend == "numpy":
        flops = 4e9 * max(1, min(hw.get("cpu_cores", 1), 8)) / 4
    elif hw.get("cuda"):
        flops = 8e12
    elif hw.get("mps"):
        flops = 1.5e12
    else:
        flops = 2.5e10 * max(1, hw.get("cpu_cores", 1))
    secs = 6 * N * tokens / flops
    mem_gb = N * 16 / 1024 ** 3 + 0.3
    gguf_mb = N * 2 / 1024 ** 2
    quality = ("çok küçük: sadece kalıp/biçim öğrenir, anlamlı sohbet beklenmemeli" if N < 5e6 else
               "küçük: basit cümleler ve kod parçaları" if N < 60e6 else
               "orta: yeterli veriyle tutarlı metin" if N < 400e6 else "büyük: ciddi veri ve GPU gerekir")
    return {"params": N, "seconds_per_epoch_est": secs, "train_mem_gb": round(mem_gb, 2), "gguf_mb_f16": round(gguf_mb, 1),
            "quality_tr": quality}


# ------------------------------------------------------------ data
def _iter_files(paths: Iterable[str]) -> Iterable[Path]:
    for raw in paths:
        p = Path(os.path.expanduser(raw))
        if p.is_file():
            yield p
        elif p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file() and f.suffix.lower() in TEXT_EXT and not any(s in f.parts for s in SKIP_DIRS):
                    if f.stat().st_size < 2_000_000:
                        yield f


def hf_rows(dataset: str, n: int = 2000, log: Optional[Callable[[str], None]] = None) -> List[str]:
    """Fetch rows from a HuggingFace dataset via `datasets` if installed, else the public datasets-server API."""
    out: List[str] = []
    name, _, cfgname = dataset.partition(":")
    try:
        import datasets  # type: ignore

        ds = datasets.load_dataset(name, cfgname or None, split="train", streaming=True)
        for i, row in enumerate(ds):
            out.append(_row_text(row))
            if i + 1 >= n:
                break
        return [t for t in out if t]
    except Exception:
        pass
    config = cfgname or "default"
    try:
        u = "https://datasets-server.huggingface.co/splits?dataset=" + urllib.parse.quote(name)
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "qjarcode"}), timeout=30) as r:
            splits = json.loads(r.read()).get("splits", [])
        if splits:
            config = cfgname or splits[0]["config"]
            split = next((s["split"] for s in splits if s["config"] == config and s["split"] == "train"), splits[0]["split"])
        else:
            split = "train"
    except Exception:
        split = "train"
    off = 0
    while len(out) < n:
        u = ("https://datasets-server.huggingface.co/rows?dataset=" + urllib.parse.quote(name) +
             f"&config={urllib.parse.quote(config)}&split={split}&offset={off}&length=100")
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "qjarcode"}), timeout=60) as r:
                rows = json.loads(r.read()).get("rows", [])
        except Exception as e:
            if log:
                log(f"HF {dataset}: {e}")
            break
        if not rows:
            break
        out += [_row_text(x.get("row", {})) for x in rows]
        off += 100
    return [t for t in out if t][:n]


def _row_text(row: Dict[str, Any]) -> str:
    if "messages" in row and isinstance(row["messages"], list):
        parts = []
        for m in row["messages"]:
            if isinstance(m, dict):
                role = m.get("role", "user")
                tag = "<|user|>" if role in ("user", "human") else "<|system|>" if role == "system" else "<|assistant|>"
                parts.append(tag + str(m.get("content", "")) + ("<|eos|>" if tag == "<|assistant|>" else ""))
        return "".join(parts)
    q = row.get("instruction") or row.get("question") or row.get("prompt") or row.get("input")
    a = row.get("output") or row.get("answer") or row.get("response") or row.get("completion")
    if q and a:
        return f"<|user|>{q}<|assistant|>{a}<|eos|>"
    for k in ("text", "content", "code", "body"):
        if isinstance(row.get(k), str):
            return row[k]
    return " ".join(str(v) for v in row.values() if isinstance(v, str))


def md_to_dialogues(text: str) -> List[str]:
    """Turn markdown sections into pseudo Q/A pairs: heading → question, section body → answer."""
    out = []
    parts = re.split(r"^#{1,4}\s+(.+)$", text, flags=re.M)
    for i in range(1, len(parts) - 1, 2):
        head = parts[i].strip()
        body = parts[i + 1].strip()
        if len(body) > 40:
            out.append(f"<|user|>{head}?<|assistant|>{body[:1500]}<|eos|>")
    return out


def collect_documents(spec: TrainSpec, log: Callable[[str], None] = lambda s: None) -> List[str]:
    docs: List[str] = []
    total = 0

    def add(t: str) -> bool:
        nonlocal total
        if not t or not t.strip():
            return True
        docs.append(t)
        total += len(t)
        return total < spec.max_chars

    nfiles = 0
    for f in _iter_files(spec.paths):
        try:
            t = f.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        nfiles += 1
        if spec.purpose == "chat" and f.suffix.lower() in (".md", ".txt", ".rst"):
            dl = md_to_dialogues(t)
            for d in dl:
                add(d)
        if not add(t if spec.purpose == "code" else t[:20000]):
            break
    if spec.paths:
        log(f"Kullanıcı dosyaları: {nfiles} dosya")
    if spec.use_brainkit or spec.use_archive:
        from .. import brain

        n = 0
        for t in brain.bundled_training_text(max_chars=max(200_000, spec.max_chars - total)):
            if not spec.use_archive and "Kart ID" in t[:300]:
                continue
            if spec.purpose == "chat":
                for d in md_to_dialogues(t):
                    add(d)
            n += 1
            if not add(t):
                break
        log(f"BrainKit/arşiv kartları: {n} belge")
    for ds in spec.hf_datasets:
        rows = hf_rows(ds, spec.hf_rows, log)
        log(f"HF {ds}: {len(rows)} satır")
        for r in rows:
            if not add(r):
                break
    if not docs:
        docs = ["<|user|>Merhaba<|assistant|>Merhaba! Ben QJar~Coder ile eğitilmiş küçük bir modelim.<|eos|>"] * 50
    return docs


# ------------------------------------------------------------ helpers
def _lr_at(step: int, total: int, base: float, warmup: int) -> float:
    if step < warmup:
        return base * (step + 1) / warmup
    prog = (step - warmup) / max(1, total - warmup)
    return base * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * min(1.0, prog))))


def choose_backend(spec: TrainSpec) -> str:
    if spec.backend in ("torch", "numpy"):
        return spec.backend
    try:
        import torch  # noqa: F401

        return "torch"
    except Exception:
        return "numpy"


class TrainResult(dict):
    pass


def run(spec: TrainSpec, hw: Optional[Dict[str, Any]] = None,
        progress: Callable[[Dict[str, Any]], None] = lambda d: None,
        log: Callable[[str], None] = lambda s: None,
        stop: Optional[threading.Event] = None) -> TrainResult:
    from ..hardware import detect

    hw = hw or detect()
    stop = stop or threading.Event()
    backend = choose_backend(spec)
    cfg = model_cfg(spec, hw)
    wdir = Path(spec.out_dir) if spec.out_dir else models_dir() / spec.name
    wdir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    # ---- tokenizer + data (cached for resume)
    tok_path = wdir / "tokenizer.json"
    data_path = wdir / "tokens.npy"
    if spec.resume and tok_path.exists() and data_path.exists():
        tok = BPETokenizer.load(tok_path)
        data = np.load(data_path)
        log(f"Önbellekten devam: {len(data):,} token")
    else:
        log("Veri toplanıyor…")
        docs = collect_documents(spec, log)
        log(f"Tokenizer eğitiliyor (byte-level BPE, hedef {cfg['vocab_size']} token)…")
        sample_docs = docs if sum(map(len, docs)) < 4_000_000 else docs[: max(50, len(docs) // 3)]
        tok = train_tokenizer(sample_docs, cfg["vocab_size"])
        tok.save(tok_path)
        ids: List[int] = []
        for d in docs:
            ids.append(tok.bos_id)
            ids.extend(tok.encode(d))
            ids.append(tok.eos_id)
        data = np.asarray(ids, dtype=np.int32)
        np.save(data_path, data)
        log(f"Veri: {len(docs)} belge, {len(data):,} token")
    cfg["vocab_size"] = tok.vocab_size
    if len(data) < cfg["max_seq"] + 2:
        data = np.tile(data, (cfg["max_seq"] + 2) // max(1, len(data)) + 2)
    nval = max(cfg["max_seq"] + 2, len(data) // 20)
    train_data, val_data = (data[:-nval], data[-nval:]) if len(data) > 3 * nval else (data, data)

    est = estimate(cfg, hw, len(train_data), backend)
    log(f"Model: llama · {cfg['n_layers']} katman · dim {cfg['dim']} · {est['params'] / 1e6:.2f}M parametre · backend {backend}")
    log(f"Tahmin: 1 epoch ≈ {est['seconds_per_epoch_est'] / 60:.1f} dk · bellek ≈ {est['train_mem_gb']} GB · kalite: {est['quality_tr']}")
    (wdir / "config.json").write_text(json.dumps({"cfg": cfg, "spec": asdict(spec)}, ensure_ascii=False, indent=1))

    if backend == "torch":
        weights, info = _train_torch(spec, cfg, hw, train_data, val_data, wdir, progress, log, stop)
    else:
        weights, info = _train_numpy(spec, cfg, train_data, val_data, wdir, progress, log, stop)

    from .gguf_io import export_llama_gguf

    out_dir = model_output_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    gguf_path = out_dir / f"{spec.name}.gguf"
    log(f"GGUF dışa aktarılıyor ({spec.quant.upper()}) → {gguf_path}")
    export_llama_gguf(gguf_path, cfg, weights, tok, spec.name, spec.quant)
    res = TrainResult(gguf=str(gguf_path), size=gguf_path.stat().st_size, params=est["params"], backend=backend,
                      seconds=round(time.time() - t0, 1), cfg=cfg, tokens=int(len(data)), **info)
    (wdir / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str))
    return res


def _derive_steps(spec: TrainSpec, measure_step: Callable[[], float], done: int) -> int:
    if spec.steps:
        return spec.steps
    dt = measure_step()
    budget = max(0.2, spec.max_minutes) * 60
    return max(done + 10, int(budget / max(dt, 1e-4)))


def _train_torch(spec, cfg, hw, train_data, val_data, wdir, progress, log, stop):
    import torch

    from .model_torch import Llama

    torch.manual_seed(spec.seed)
    dev = "cuda" if hw.get("cuda") else ("mps" if hw.get("mps") else "cpu")
    if dev == "cpu":
        torch.set_num_threads(max(1, os.cpu_count() or 1))
    model = Llama(cfg).to(dev)
    model.rc = model.rc.to(dev)
    bs = spec.batch_size or (32 if dev == "cuda" else 8 if dev == "mps" else 4 if cfg["dim"] <= 288 else 2)
    T = min(cfg["max_seq"], 256 if dev == "cpu" else cfg["max_seq"])
    lr = spec.lr or (3e-3 if cfg["dim"] <= 128 else 1e-3 if cfg["dim"] <= 512 else 4e-4)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, betas=(0.9, 0.95), weight_decay=0.1)
    use_amp = dev == "cuda"
    scaler = torch.cuda.amp.GradScaler(enabled=use_amp) if use_amp else None
    step = 0
    ck = wdir / "ckpt.pt"
    total_steps = spec.steps
    if spec.resume and ck.exists():
        try:
            st = torch.load(ck, map_location=dev)
            if st.get("cfg") == cfg:
                model.load_state_dict(st["model"])
                opt.load_state_dict(st["opt"])
                step = int(st["step"])
                total_steps = spec.steps or st.get("total_steps", 0)
                log(f"Checkpoint'ten devam ediliyor: adım {step}")
        except Exception as e:
            log(f"Checkpoint okunamadı ({e}); sıfırdan başlıyor")
    rng = np.random.default_rng(spec.seed + step)
    tdata = torch.from_numpy(train_data.astype(np.int64))
    vdata = torch.from_numpy(val_data.astype(np.int64))

    def batch(d):
        ix = rng.integers(0, len(d) - T - 1, size=bs)
        x = torch.stack([d[i:i + T] for i in ix]).to(dev)
        y = torch.stack([d[i + 1:i + T + 1] for i in ix]).to(dev)
        return x, y

    def train_step(lr_now):
        for g in opt.param_groups:
            g["lr"] = lr_now
        x, y = batch(tdata)
        with torch.autocast(device_type="cuda", dtype=torch.bfloat16, enabled=use_amp):
            _, loss = model(x, y)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        return float(loss.item())

    model.train()
    if not total_steps:
        t1 = time.time()
        first_loss = train_step(lr * 0.1)
        step += 1
        dt = time.time() - t1
        t1 = time.time()
        train_step(lr * 0.2)
        step += 1
        dt = min(dt, time.time() - t1)
        total_steps = _derive_steps(spec, lambda: dt, step)
        log(f"Zaman bütçesi {spec.max_minutes:g} dk → {total_steps} adım (≈{dt * 1000:.0f} ms/adım)")
    warm = max(1, min(100, total_steps // 10))
    t_start = time.time()
    loss_v = float("nan")
    last_ck = time.time()
    while step < total_steps and not stop.is_set():
        loss_v = train_step(_lr_at(step, total_steps, lr, warm))
        step += 1
        if step % 10 == 0 or step == total_steps:
            el = time.time() - t_start
            progress({"step": step, "total": total_steps, "loss": loss_v, "tok_s": bs * T * 10 / max(1e-6, el) if el else 0})
            t_start = time.time()
        if time.time() - last_ck > 120:
            torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "step": step, "cfg": cfg, "total_steps": total_steps}, ck)
            last_ck = time.time()
    model.eval()
    with torch.no_grad():
        vl = []
        for _ in range(4):
            x, y = batch(vdata)
            vl.append(float(model(x, y)[1].item()))
    torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "step": step, "cfg": cfg, "total_steps": total_steps}, ck)
    log(f"Eğitim bitti: adım {step}/{total_steps}, train loss {loss_v:.3f}, val loss {np.mean(vl):.3f}")
    return model.to("cpu").to_numpy_weights(), {"steps": step, "total_steps": total_steps, "train_loss": loss_v,
                                                "val_loss": float(np.mean(vl)), "stopped": stop.is_set()}


def _train_numpy(spec, cfg, train_data, val_data, wdir, progress, log, stop):
    from .model_numpy import AdamW, forward_backward, init_params

    if cfg["n_kv_heads"] != cfg["n_heads"]:
        cfg["n_kv_heads"] = cfg["n_heads"]
    params = init_params(cfg, spec.seed)
    lr = spec.lr or 3e-3
    opt = AdamW(params, lr=lr)
    bs = spec.batch_size or 4
    T = min(cfg["max_seq"], 128)
    step = 0
    total_steps = spec.steps
    ck = wdir / "ckpt.npz"
    if spec.resume and ck.exists():
        try:
            z = np.load(ck, allow_pickle=True)
            meta = json.loads(str(z["__meta__"]))
            if meta["cfg"] == cfg:
                for k in params:
                    params[k] = z["p:" + k]
                    opt.m[k] = z["m:" + k]
                    opt.v[k] = z["v:" + k]
                opt.t = meta["t"]
                step = meta["step"]
                total_steps = spec.steps or meta.get("total_steps", 0)
                log(f"Checkpoint'ten devam ediliyor: adım {step}")
        except Exception as e:
            log(f"Checkpoint okunamadı ({e}); sıfırdan başlıyor")
    rng = np.random.default_rng(spec.seed + step)

    def batch(d):
        ix = rng.integers(0, len(d) - T - 1, size=bs)
        return np.stack([d[i:i + T] for i in ix]), np.stack([d[i + 1:i + T + 1] for i in ix])

    def save():
        arrs = {"p:" + k: v for k, v in params.items()}
        arrs.update({"m:" + k: v for k, v in opt.m.items()})
        arrs.update({"v:" + k: v for k, v in opt.v.items()})
        arrs["__meta__"] = np.array(json.dumps({"cfg": cfg, "t": opt.t, "step": step, "total_steps": total_steps}))
        np.savez(wdir / "ckpt.tmp.npz", **arrs)
        os.replace(wdir / "ckpt.tmp.npz", ck)

    if not total_steps:
        t1 = time.time()
        x, y = batch(train_data)
        loss, g = forward_backward(params, cfg, x, y)
        opt.step(params, g, lr * 0.1)
        step += 1
        dt = time.time() - t1
        total_steps = _derive_steps(spec, lambda: dt, step)
        log(f"Zaman bütçesi {spec.max_minutes:g} dk → {total_steps} adım (≈{dt * 1000:.0f} ms/adım, numpy)")
    warm = max(1, min(50, total_steps // 10))
    loss = float("nan")
    t_start = time.time()
    last_ck = time.time()
    while step < total_steps and not stop.is_set():
        x, y = batch(train_data)
        loss, g = forward_backward(params, cfg, x, y)
        opt.step(params, g, _lr_at(step, total_steps, lr, warm))
        step += 1
        if step % 5 == 0 or step == total_steps:
            el = time.time() - t_start
            progress({"step": step, "total": total_steps, "loss": loss, "tok_s": bs * T * 5 / max(1e-6, el)})
            t_start = time.time()
        if time.time() - last_ck > 120:
            save()
            last_ck = time.time()
    vx, vy = batch(val_data)
    vloss, _ = forward_backward(params, cfg, vx, vy, need_grad=False)
    save()
    log(f"Eğitim bitti (numpy): adım {step}/{total_steps}, train loss {loss:.3f}, val loss {vloss:.3f}")
    return params, {"steps": step, "total_steps": total_steps, "train_loss": float(loss), "val_loss": float(vloss),
                    "stopped": stop.is_set()}
