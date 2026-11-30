"""PyTorch llama decoder (Meta layout: interleaved-pair RoPE) — matches llama.cpp LLM_ARCH_LLAMA exactly,
so weights export to GGUF without any permutation."""
from __future__ import annotations

import math
from typing import Any, Dict

import torch
import torch.nn as nn
import torch.nn.functional as Fn


class RMSNorm(nn.Module):
    def __init__(self, dim: int, eps: float):
        super().__init__()
        self.eps = eps
        self.weight = nn.Parameter(torch.ones(dim))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        xf = x.float()
        return (xf * torch.rsqrt(xf.pow(2).mean(-1, keepdim=True) + self.eps)).type_as(x) * self.weight


def rope_cache(T: int, hd: int, theta: float, device) -> torch.Tensor:
    inv = 1.0 / (theta ** (torch.arange(0, hd, 2, device=device, dtype=torch.float64) / hd))
    t = torch.arange(T, device=device, dtype=torch.float64)
    ang = torch.outer(t, inv)
    return torch.stack([torch.cos(ang), torch.sin(ang)], -1).float()  # (T, hd/2, 2)


def apply_rope(x: torch.Tensor, rc: torch.Tensor) -> torch.Tensor:
    # x: (B, T, H, hd) ; rotate adjacent pairs
    B, T, H, hd = x.shape
    xs = x.float().reshape(B, T, H, hd // 2, 2)
    c = rc[:T, None, :, 0]
    s = rc[:T, None, :, 1]
    x0, x1 = xs[..., 0], xs[..., 1]
    out = torch.stack([x0 * c - x1 * s, x0 * s + x1 * c], -1)
    return out.reshape(B, T, H, hd).type_as(x)


class Block(nn.Module):
    def __init__(self, cfg: Dict[str, Any]):
        super().__init__()
        D, H, KH, Fd = cfg["dim"], cfg["n_heads"], cfg["n_kv_heads"], cfg["ffn_dim"]
        self.H, self.KH, self.hd = H, KH, D // H
        eps = cfg.get("norm_eps", 1e-5)
        self.attn_norm = RMSNorm(D, eps)
        self.wq = nn.Linear(D, D, bias=False)
        self.wk = nn.Linear(D, KH * self.hd, bias=False)
        self.wv = nn.Linear(D, KH * self.hd, bias=False)
        self.wo = nn.Linear(D, D, bias=False)
        self.ffn_norm = RMSNorm(D, eps)
        self.w1 = nn.Linear(D, Fd, bias=False)
        self.w3 = nn.Linear(D, Fd, bias=False)
        self.w2 = nn.Linear(Fd, D, bias=False)

    def forward(self, x: torch.Tensor, rc: torch.Tensor) -> torch.Tensor:
        B, T, D = x.shape
        a = self.attn_norm(x)
        q = apply_rope(self.wq(a).view(B, T, self.H, self.hd), rc)
        k = apply_rope(self.wk(a).view(B, T, self.KH, self.hd), rc)
        v = self.wv(a).view(B, T, self.KH, self.hd)
        if self.KH != self.H:
            k = k.repeat_interleave(self.H // self.KH, dim=2)
            v = v.repeat_interleave(self.H // self.KH, dim=2)
        o = Fn.scaled_dot_product_attention(q.transpose(1, 2), k.transpose(1, 2), v.transpose(1, 2), is_causal=True)
        x = x + self.wo(o.transpose(1, 2).reshape(B, T, D))
        h = self.ffn_norm(x)
        return x + self.w2(Fn.silu(self.w1(h)) * self.w3(h))


class Llama(nn.Module):
    def __init__(self, cfg: Dict[str, Any]):
        super().__init__()
        self.cfg = cfg
        self.tok_emb = nn.Embedding(cfg["vocab_size"], cfg["dim"])
        self.layers = nn.ModuleList(Block(cfg) for _ in range(cfg["n_layers"]))
        self.norm = RMSNorm(cfg["dim"], cfg.get("norm_eps", 1e-5))
        self.output = nn.Linear(cfg["dim"], cfg["vocab_size"], bias=False)
        self.register_buffer("rc", rope_cache(cfg["max_seq"], cfg["dim"] // cfg["n_heads"], cfg.get("rope_theta", 10000.0), "cpu"), persistent=False)
        self.apply(self._init)
        for n, p in self.named_parameters():
            if n.endswith(("wo.weight", "w2.weight")):
                nn.init.normal_(p, 0.0, 0.02 / math.sqrt(2 * cfg["n_layers"]))

    @staticmethod
    def _init(m: nn.Module) -> None:
        if isinstance(m, (nn.Linear, nn.Embedding)):
            nn.init.normal_(m.weight, 0.0, 0.02)

    def forward(self, idx: torch.Tensor, targets: torch.Tensor = None):
        x = self.tok_emb(idx)
        for b in self.layers:
            x = b(x, self.rc)
        logits = self.output(self.norm(x))
        loss = None
        if targets is not None:
            loss = Fn.cross_entropy(logits.float().view(-1, logits.size(-1)), targets.view(-1), ignore_index=-1)
        return logits, loss

    def to_numpy_weights(self) -> Dict[str, Any]:
        """Map to the internal names used by model_numpy / gguf_io."""
        out = {}
        sd = {k: v.detach().float().cpu().numpy() for k, v in self.state_dict().items()}
        out["tok_emb"] = sd["tok_emb.weight"]
        for i in range(self.cfg["n_layers"]):
            p = f"layers.{i}."
            out[p + "attn_norm"] = sd[p + "attn_norm.weight"]
            out[p + "ffn_norm"] = sd[p + "ffn_norm.weight"]
            for w in ("wq", "wk", "wv", "wo", "w1", "w2", "w3"):
                out[p + w] = sd[p + w + ".weight"]
        out["norm"] = sd["norm.weight"]
        out["output"] = sd["output.weight"]
        return out

    def load_numpy_weights(self, w: Dict[str, Any]) -> None:
        sd = {"tok_emb.weight": w["tok_emb"], "norm.weight": w["norm"], "output.weight": w["output"]}
        for i in range(self.cfg["n_layers"]):
            p = f"layers.{i}."
            sd[p + "attn_norm.weight"] = w[p + "attn_norm"]
            sd[p + "ffn_norm.weight"] = w[p + "ffn_norm"]
            for n in ("wq", "wk", "wv", "wo", "w1", "w2", "w3"):
                sd[p + n + ".weight"] = w[p + n]
        self.load_state_dict({k: torch.as_tensor(v) for k, v in sd.items()}, strict=False)
