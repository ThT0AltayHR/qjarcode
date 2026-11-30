"""Training pipeline: tokenizer, numpy backprop vs torch autograd, tiny model → GGUF → llama.cpp."""
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

from qjarcode.train import gguf_io, tokenizer
from qjarcode.train.infer import Runtime, chat_prompt, load_gguf_numpy
from qjarcode.train.model_numpy import AdamW, NumpyLlama, forward_backward, init_params
from qjarcode.train.trainer import TrainSpec, estimate, model_cfg, run

HAS_TORCH = importlib.util.find_spec("torch") is not None
HAS_LLAMA = importlib.util.find_spec("llama_cpp") is not None
HAS_GGUF = importlib.util.find_spec("gguf") is not None

TEXT = ["Merhaba dünya! QJar~Coder ile kod yazıyoruz. def hello():\n    return 'selam' 123 ağaç çiçek",
        "<|user|>Nasılsın?<|assistant|>İyiyim, teşekkürler!<|eos|>", "The quick brown fox jumps over the lazy dog. ünicode ✓"] * 20


def test_builtin_bpe_roundtrip():
    tok = tokenizer.train_tokenizer(TEXT, 400, prefer_hf=False)
    assert tok.vocab[:6] == tokenizer.SPECIALS and len(tok.vocab) > 262
    for t in TEXT[:3]:
        ids = tok.encode(t)
        assert tok.decode(ids, skip_special=False) == t
    assert tok.encode("<|user|>x")[0] == tokenizer.USER
    assert len(tok.encode("Merhaba dünya")) < len("Merhaba dünya".encode())


@pytest.mark.skipif(importlib.util.find_spec("tokenizers") is None, reason="tokenizers not installed")
def test_hf_bpe_roundtrip():
    tok = tokenizer.train_tokenizer(TEXT, 500, prefer_hf=True)
    for t in TEXT[:3]:
        assert tok.decode(tok.encode(t), skip_special=False) == t
    assert all(bt in tok.token_to_id for bt in tokenizer.BYTE_TOKENS)


CFG = dict(dim=32, n_layers=2, n_heads=4, n_kv_heads=2, ffn_dim=64, max_seq=32, vocab_size=60, norm_eps=1e-5, rope_theta=10000.0)


def test_numpy_gradients_finite_difference():
    cfg = dict(CFG, n_kv_heads=4)
    p = init_params(cfg, 1)
    rng = np.random.default_rng(0)
    for k in p:
        p[k] = p[k].astype(np.float64) if False else p[k]
    idx = rng.integers(0, 60, (1, 6))
    tg = rng.integers(0, 60, (1, 6))
    _, g = forward_backward(p, cfg, idx, tg)
    for name in ("layers.0.wq", "layers.1.w2", "norm", "tok_emb"):
        flat = p[name].reshape(-1)
        i = int(np.argmax(np.abs(g[name]).reshape(-1)))
        old = flat[i]
        eps = 1e-2
        flat[i] = old + eps
        lp, _ = forward_backward(p, cfg, idx, tg, need_grad=False)
        flat[i] = old - eps
        lm, _ = forward_backward(p, cfg, idx, tg, need_grad=False)
        flat[i] = old
        num = (lp - lm) / (2 * eps)
        assert abs(num - g[name].reshape(-1)[i]) < 2e-3 + 0.05 * abs(num), name


@pytest.mark.skipif(not HAS_TORCH, reason="torch not installed")
def test_numpy_backprop_matches_torch_autograd():
    import torch

    from qjarcode.train.model_torch import Llama

    p = init_params(CFG, 0)
    for k in p:
        if p[k].ndim == 1:
            p[k] = (1 + 0.1 * np.random.default_rng(3).standard_normal(p[k].shape)).astype(np.float32)
    m = Llama(CFG)
    m.load_numpy_weights(p)
    rng = np.random.default_rng(1)
    idx = rng.integers(0, 60, (2, 10))
    tg = rng.integers(0, 60, (2, 10))
    loss, g = forward_backward(p, CFG, idx, tg)
    _, tl = m(torch.tensor(idx), torch.tensor(tg))
    tl.backward()
    assert abs(loss - tl.item()) < 1e-4
    named = dict(m.named_parameters())
    for k, v in g.items():
        tk = {"tok_emb": "tok_emb.weight", "norm": "norm.weight", "output": "output.weight"}.get(k, k + ".weight")
        tg_ = named[tk].grad.numpy()
        assert np.abs(tg_ - v).max() <= 1e-4 * max(1.0, np.abs(v).max()), k
    # numpy KV-cache inference equals full forward
    nl = NumpyLlama(CFG, p)
    a = nl.step(list(idx[0, :5]))
    b = nl.step(list(idx[0, 5:7]))
    with torch.no_grad():
        logits, _ = m(torch.tensor(idx[:1, :7]))
    assert np.abs(a - logits[0, 4].numpy()).max() < 1e-3 and np.abs(b - logits[0, 6].numpy()).max() < 1e-3


def test_numpy_adam_learns():
    cfg = dict(CFG, n_kv_heads=4)
    p = init_params(cfg, 0)
    opt = AdamW(p, lr=1e-2)
    seq = np.tile(np.arange(10), 4)[None]
    first = None
    for _ in range(60):
        loss, g = forward_backward(p, cfg, seq[:, :-1], seq[:, 1:])
        first = first or loss
        opt.step(p, g)
    assert loss < first * 0.5


def test_q8_roundtrip():
    x = np.random.default_rng(0).standard_normal((4, 64)).astype(np.float32)
    y = gguf_io.dequantize_q8_0(gguf_io.quantize_q8_0(x), x.size).reshape(x.shape)
    assert np.abs(x - y).max() < np.abs(x).max() / 100


@pytest.mark.parametrize("quant,prefer_pkg", [("f32", False), ("f16", False), ("q8_0", False), ("f16", True), ("q8_0", True)])
def test_gguf_write_read_roundtrip(tmp_path, quant, prefer_pkg):
    if prefer_pkg and not HAS_GGUF:
        pytest.skip("gguf package missing")
    cfg = dict(CFG, n_kv_heads=4, vocab_size=300)
    tok = tokenizer.train_tokenizer(TEXT, 300, prefer_hf=False)
    cfg["vocab_size"] = tok.vocab_size
    p = init_params(cfg, 0)
    path = gguf_io.export_llama_gguf(tmp_path / f"m-{quant}.gguf", cfg, p, tok, "unit", quant, prefer_pkg=prefer_pkg)
    g = gguf_io.GGUFFile(path)
    assert g.metadata["general.architecture"] == "llama" and g.metadata["tokenizer.ggml.model"] == "gpt2"
    assert int(g.metadata["llama.block_count"]) == 2
    c2, p2, tok2 = load_gguf_numpy(path)
    assert tok2.vocab == tok.vocab and tok2.merges == tok.merges
    tol = {"f32": 1e-6, "f16": 1e-3, "q8_0": 2e-3}[quant]
    assert np.abs(p2["layers.1.w2"] - p["layers.1.w2"]).max() < tol
    assert np.abs(p2["norm"] - p["norm"]).max() < 1e-6


def _llama_check(path: Path, text: str = "<|user|>Merhaba<|assistant|>"):
    """Load the GGUF in real llama.cpp, compare tokenization + logits to our numpy runtime, and generate."""
    from llama_cpp import Llama

    cfg, params, tok = load_gguf_numpy(path)
    ids = tok.encode(text, add_bos=True)
    ours = NumpyLlama(cfg, params).step(ids)
    L = Llama(model_path=str(path), n_ctx=128, logits_all=True, verbose=False)
    assert L.tokenize(text.encode(), add_bos=True, special=True) == ids
    L.eval(ids)
    theirs = np.array(L.scores[len(ids) - 1])
    out = L(text, max_tokens=12, temperature=0.0)
    return float(np.abs(theirs - ours).max()), out["choices"][0]["text"]


@pytest.mark.slow
def test_train_numpy_backend_to_gguf(qjc_home, tmp_path):
    spec = TrainSpec(name="np-tiny", size="nano", steps=25, backend="numpy", quant="f16", use_archive=False,
                     max_chars=80_000, resume=False)
    res = run(spec, log=lambda s: None)
    assert res["backend"] == "numpy" and Path(res["gguf"]).exists() and res["steps"] == 25
    assert Path(res["gguf"]).parent == Path(os.environ["QJARCODE_MODEL_OUT"])
    rt = Runtime(Path(res["gguf"]), prefer="numpy")
    assert rt.kind == "qjc numpy runtime"
    assert isinstance(rt.generate(chat_prompt("Merhaba"), max_tokens=8), str)
    if HAS_LLAMA:
        diff, text = _llama_check(Path(res["gguf"]))
        assert diff < 0.05
        print("llama.cpp numpy-trained diff", diff, repr(text))


@pytest.mark.slow
@pytest.mark.skipif(not HAS_TORCH, reason="torch not installed")
def test_train_torch_tiny_resume_and_llama_cpp(qjc_home, tmp_path):
    spec = TrainSpec(name="tq-tiny", size="nano", steps=30, backend="torch", quant="q8_0", use_archive=False,
                     max_chars=120_000, resume=True)
    r1 = run(spec, log=lambda s: None)
    assert r1["steps"] == 30
    spec.steps = 45  # resume from checkpoint and continue
    logs = []
    r2 = run(spec, log=logs.append)
    assert r2["steps"] == 45 and any("devam" in l for l in logs)
    assert r2["val_loss"] < 7.0
    if HAS_LLAMA:
        diff, text = _llama_check(Path(r2["gguf"]))
        assert diff < 0.05, diff
        rt = Runtime(Path(r2["gguf"]))
        assert rt.kind.startswith("llama.cpp")
        print("llama.cpp torch-trained diff", diff, repr(text))


def test_estimate_and_never_refuse():
    hw = {"cpu_cores": 2, "ram_gb": 2, "torch": None}
    cfg = model_cfg(TrainSpec(size="xxl"), hw)  # far too big for this hardware: still configured, never refused
    est = estimate(cfg, hw, 1_000_000, "numpy")
    assert est["params"] > 5e8 and est["train_mem_gb"] > 2
    assert model_cfg(TrainSpec(size="auto"), hw)["preset"] in ("nano", "tiny")


def test_cli_train_and_test_model(qjc_home, capsys):
    from qjarcode import main

    rc = main.main(["train", "--name", "cli-mini", "--size", "nano", "--steps", "6", "--backend", "numpy",
                    "--no-archive", "--fresh", "--test"])
    out = capsys.readouterr().out
    assert rc == 0 and "cli-mini.gguf" in out and "Artık istediğin gibi kullanabilirsin." in out
