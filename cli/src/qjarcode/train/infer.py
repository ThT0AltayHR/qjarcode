"""Run an exported GGUF: llama-cpp-python when importable, otherwise the built-in numpy runtime."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

import numpy as np

from .gguf_io import GGUFFile
from .model_numpy import NumpyLlama, sample
from .tokenizer import BPETokenizer


def load_gguf_numpy(path: Path) -> Tuple[Dict[str, Any], Dict[str, np.ndarray], BPETokenizer]:
    g = GGUFFile(path)
    md = g.metadata
    arch = md.get("general.architecture", "llama")
    if arch != "llama":
        raise ValueError(f"built-in runtime supports llama architecture only (got {arch})")
    cfg = {
        "dim": int(md["llama.embedding_length"]),
        "n_layers": int(md["llama.block_count"]),
        "n_heads": int(md["llama.attention.head_count"]),
        "n_kv_heads": int(md.get("llama.attention.head_count_kv", md["llama.attention.head_count"])),
        "ffn_dim": int(md["llama.feed_forward_length"]),
        "max_seq": int(md.get("llama.context_length", 2048)),
        "norm_eps": float(md.get("llama.attention.layer_norm_rms_epsilon", 1e-5)),
        "rope_theta": float(md.get("llama.rope.freq_base", 10000.0)),
    }
    names = {"token_embd.weight": "tok_emb", "output_norm.weight": "norm", "output.weight": "output"}
    sub = {"attn_norm": "attn_norm", "attn_q": "wq", "attn_k": "wk", "attn_v": "wv", "attn_output": "wo",
           "ffn_norm": "ffn_norm", "ffn_gate": "w1", "ffn_up": "w3", "ffn_down": "w2"}
    params: Dict[str, np.ndarray] = {}
    for tname in g.tensor_infos:
        if tname in names:
            params[names[tname]] = g.tensor(tname)
        elif tname.startswith("blk."):
            _, i, rest = tname.split(".", 2)
            key = rest.rsplit(".", 1)[0]
            if key in sub:
                params[f"layers.{i}.{sub[key]}"] = g.tensor(tname)
    if "output" not in params:
        params["output"] = params["tok_emb"]
    cfg["vocab_size"] = params["tok_emb"].shape[0]
    tokens = list(md["tokenizer.ggml.tokens"])
    merges = [tuple(m.split(" ", 1)) for m in md.get("tokenizer.ggml.merges", [])]
    tok = BPETokenizer(tokens, merges)
    return cfg, params, tok


def chat_prompt(question: str) -> str:
    return f"<|user|>{question}<|assistant|>"


class Runtime:
    def __init__(self, path: Path, prefer: str = "auto", n_ctx: int = 0):
        self.path = Path(path)
        self.kind = ""
        self.llm = None
        self.np_model: Optional[NumpyLlama] = None
        self.tok: Optional[BPETokenizer] = None
        if prefer in ("auto", "llama.cpp"):
            try:
                from llama_cpp import Llama  # type: ignore

                self.llm = Llama(model_path=str(self.path), n_ctx=n_ctx or 0, verbose=False, seed=42)
                self.kind = "llama.cpp (llama-cpp-python)"
            except Exception:
                if prefer == "llama.cpp":
                    raise
        if self.llm is None:
            cfg, params, tok = load_gguf_numpy(self.path)
            self.np_model = NumpyLlama(cfg, params)
            self.tok = tok
            self.cfg = cfg
            self.kind = "qjc numpy runtime"

    def generate(self, prompt: str, max_tokens: int = 64, temperature: float = 0.7, top_k: int = 40,
                 on_token: Optional[Callable[[str], None]] = None, seed: int = 42) -> str:
        if self.llm is not None:
            out = []
            for chunk in self.llm(prompt, max_tokens=max_tokens, temperature=temperature, top_k=top_k,
                                  stream=True, stop=["<|eos|>", "<|user|>"]):
                t = chunk["choices"][0]["text"]
                out.append(t)
                if on_token:
                    on_token(t)
            return "".join(out)
        assert self.np_model is not None and self.tok is not None
        rng = np.random.default_rng(seed)
        self.np_model.reset()
        ids = self.tok.encode(prompt, add_bos=True)
        ids = ids[-(self.cfg["max_seq"] - max_tokens - 1):] if len(ids) + max_tokens >= self.cfg["max_seq"] else ids
        logits = self.np_model.step(ids)
        out_ids = []
        prev = ""
        for _ in range(max_tokens):
            nxt = sample(logits, temperature, top_k, rng)
            if nxt in (self.tok.eos_id, self.tok.special_ids.get("<|user|>")):
                break
            out_ids.append(nxt)
            text = self.tok.decode(out_ids)
            if on_token and len(text) > len(prev):
                on_token(text[len(prev):])
            prev = text
            if self.np_model.pos >= self.cfg["max_seq"]:
                break
            logits = self.np_model.step([nxt])
        return self.tok.decode(out_ids)
