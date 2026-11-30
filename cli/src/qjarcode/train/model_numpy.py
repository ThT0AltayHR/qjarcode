"""Pure-numpy llama decoder: forward, manual backward, AdamW — the no-torch / Termux fallback.

Architecture (identical to the PyTorch model and to llama.cpp's LLM_ARCH_LLAMA):
RMSNorm → MHA with interleaved-pair RoPE (Meta layout) → residual → RMSNorm → SwiGLU FFN → residual,
final RMSNorm, untied output projection. Weights are stored PyTorch-style as (out_features, in_features).
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

F = np.float32


def param_shapes(cfg: Dict[str, Any]) -> Dict[str, Tuple[int, ...]]:
    D, V, Fd, L = cfg["dim"], cfg["vocab_size"], cfg["ffn_dim"], cfg["n_layers"]
    hd = D // cfg["n_heads"]
    KVD = hd * cfg["n_kv_heads"]
    s: Dict[str, Tuple[int, ...]] = {"tok_emb": (V, D)}
    for i in range(L):
        p = f"layers.{i}."
        s.update({p + "attn_norm": (D,), p + "wq": (D, D), p + "wk": (KVD, D), p + "wv": (KVD, D), p + "wo": (D, D),
                  p + "ffn_norm": (D,), p + "w1": (Fd, D), p + "w3": (Fd, D), p + "w2": (D, Fd)})
    s.update({"norm": (D,), "output": (V, D)})
    return s


def init_params(cfg: Dict[str, Any], seed: int = 0) -> Dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    out = {}
    L = cfg["n_layers"]
    for k, shp in param_shapes(cfg).items():
        if len(shp) == 1:
            out[k] = np.ones(shp, F)
        else:
            std = 0.02
            if k.endswith(("wo", "w2")):
                std = 0.02 / math.sqrt(2 * L)
            out[k] = (rng.standard_normal(shp) * std).astype(F)
    return out


def count_params(cfg: Dict[str, Any]) -> int:
    return int(sum(int(np.prod(s)) for s in param_shapes(cfg).values()))


# ------------------------------------------------------------ building blocks
def rope_tables(T: int, hd: int, theta: float = 10000.0, offset: int = 0) -> Tuple[np.ndarray, np.ndarray]:
    inv = 1.0 / (theta ** (np.arange(0, hd, 2, dtype=np.float64) / hd))
    t = np.arange(offset, offset + T, dtype=np.float64)
    ang = np.outer(t, inv)  # (T, hd/2)
    return np.cos(ang).astype(F), np.sin(ang).astype(F)


def rope(x: np.ndarray, cos: np.ndarray, sin: np.ndarray, inverse: bool = False) -> np.ndarray:
    """x: (B, T, H, hd); rotate adjacent pairs (x0,x1),(x2,x3)…"""
    x0 = x[..., 0::2]
    x1 = x[..., 1::2]
    c = cos[None, :, None, :]
    s = sin[None, :, None, :]
    if inverse:
        s = -s
    out = np.empty_like(x)
    out[..., 0::2] = x0 * c - x1 * s
    out[..., 1::2] = x0 * s + x1 * c
    return out


def rmsnorm(x: np.ndarray, g: np.ndarray, eps: float) -> Tuple[np.ndarray, np.ndarray]:
    r = 1.0 / np.sqrt(np.mean(x * x, axis=-1, keepdims=True) + eps)
    return x * r * g, r


def rmsnorm_back(dy: np.ndarray, x: np.ndarray, g: np.ndarray, r: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    dg = np.sum(dy * x * r, axis=tuple(range(dy.ndim - 1)))
    dxh = dy * g
    D = x.shape[-1]
    dx = r * dxh - x * (r ** 3) * np.sum(dxh * x, axis=-1, keepdims=True) / D
    return dx, dg


def silu(x: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    sg = 1.0 / (1.0 + np.exp(-x))
    return x * sg, sg


def softmax(x: np.ndarray, axis: int = -1) -> np.ndarray:
    m = np.max(x, axis=axis, keepdims=True)
    e = np.exp(x - m)
    return e / np.sum(e, axis=axis, keepdims=True)


# ------------------------------------------------------------ forward / backward
def forward_backward(params: Dict[str, np.ndarray], cfg: Dict[str, Any], idx: np.ndarray, targets: np.ndarray,
                     need_grad: bool = True) -> Tuple[float, Optional[Dict[str, np.ndarray]]]:
    B, T = idx.shape
    D, H, KH = cfg["dim"], cfg["n_heads"], cfg["n_kv_heads"]
    hd = D // H
    rep = H // KH
    eps = cfg.get("norm_eps", 1e-5)
    L = cfg["n_layers"]
    cos, sin = rope_tables(T, hd, cfg.get("rope_theta", 10000.0))
    mask = np.triu(np.full((T, T), -1e9, F), 1)
    scale = 1.0 / math.sqrt(hd)

    x = params["tok_emb"][idx]  # (B,T,D)
    cache: List[Dict[str, np.ndarray]] = []
    for i in range(L):
        p = f"layers.{i}."
        c: Dict[str, np.ndarray] = {"x_in": x}
        a, c["r1"] = rmsnorm(x, params[p + "attn_norm"], eps)
        c["a"] = a
        q = (a @ params[p + "wq"].T).reshape(B, T, H, hd)
        k = (a @ params[p + "wk"].T).reshape(B, T, KH, hd)
        v = (a @ params[p + "wv"].T).reshape(B, T, KH, hd)
        q = rope(q, cos, sin)
        k = rope(k, cos, sin)
        if rep > 1:
            k = np.repeat(k, rep, axis=2)
            v = np.repeat(v, rep, axis=2)
        qh, kh, vh = q.transpose(0, 2, 1, 3), k.transpose(0, 2, 1, 3), v.transpose(0, 2, 1, 3)  # (B,H,T,hd)
        att = softmax(qh @ kh.transpose(0, 1, 3, 2) * scale + mask)
        oh = att @ vh
        o = oh.transpose(0, 2, 1, 3).reshape(B, T, D)
        c.update(qh=qh, kh=kh, vh=vh, att=att, o=o)
        x = x + o @ params[p + "wo"].T
        c["x_mid"] = x
        h2, c["r2"] = rmsnorm(x, params[p + "ffn_norm"], eps)
        g = h2 @ params[p + "w1"].T
        u = h2 @ params[p + "w3"].T
        sg_out, sg = silu(g)
        s = sg_out * u
        c.update(h2=h2, g=g, u=u, sg=sg, sg_out=sg_out, s=s)
        x = x + s @ params[p + "w2"].T
        cache.append(c)
    xf, rf = rmsnorm(x, params["norm"], eps)
    logits = xf @ params["output"].T  # (B,T,V)
    lg = logits.reshape(B * T, -1)
    probs = softmax(lg)
    tflat = targets.reshape(-1)
    valid = tflat >= 0
    nvalid = max(1, int(valid.sum()))
    loss = float(-np.log(probs[np.arange(B * T), np.where(valid, tflat, 0)] + 1e-12)[valid].sum() / nvalid)
    if not need_grad:
        return loss, None

    grads: Dict[str, np.ndarray] = {}
    dlog = probs
    dlog[np.arange(B * T), np.where(valid, tflat, 0)] -= 1.0
    dlog[~valid] = 0.0
    dlog = (dlog / nvalid).reshape(B, T, -1).astype(F)
    grads["output"] = np.einsum("btv,btd->vd", dlog, xf)
    dxf = dlog @ params["output"]
    dx, grads["norm"] = rmsnorm_back(dxf, x, params["norm"], rf)
    for i in reversed(range(L)):
        p = f"layers.{i}."
        c = cache[i]
        # FFN
        ds = dx @ params[p + "w2"]
        grads[p + "w2"] = np.einsum("btd,btf->df", dx, c["s"])
        du = ds * c["sg_out"]
        dsg_out = ds * c["u"]
        dg = dsg_out * c["sg"] * (1.0 + c["g"] * (1.0 - c["sg"]))
        grads[p + "w1"] = np.einsum("btf,btd->fd", dg, c["h2"])
        grads[p + "w3"] = np.einsum("btf,btd->fd", du, c["h2"])
        dh2 = dg @ params[p + "w1"] + du @ params[p + "w3"]
        dxm, grads[p + "ffn_norm"] = rmsnorm_back(dh2, c["x_mid"], params[p + "ffn_norm"], c["r2"])
        dx = dx + dxm
        # attention
        grads[p + "wo"] = np.einsum("btd,bte->de", dx, c["o"])
        do = (dx @ params[p + "wo"]).reshape(B, T, H, hd).transpose(0, 2, 1, 3)
        att = c["att"]
        dvh = att.transpose(0, 1, 3, 2) @ do
        datt = do @ c["vh"].transpose(0, 1, 3, 2)
        dsc = att * (datt - np.sum(datt * att, axis=-1, keepdims=True)) * scale
        dqh = dsc @ c["kh"]
        dkh = dsc.transpose(0, 1, 3, 2) @ c["qh"]
        dq = dqh.transpose(0, 2, 1, 3)
        dk = dkh.transpose(0, 2, 1, 3)
        dv = dvh.transpose(0, 2, 1, 3)
        if rep > 1:
            dk = dk.reshape(B, T, KH, rep, hd).sum(3)
            dv = dv.reshape(B, T, KH, rep, hd).sum(3)
        dq = rope(dq, cos, sin, inverse=True).reshape(B, T, D)
        dk = rope(dk, cos, sin, inverse=True).reshape(B, T, KH * hd)
        dv = dv.reshape(B, T, KH * hd)
        a = c["a"]
        grads[p + "wq"] = np.einsum("bto,btd->od", dq, a)
        grads[p + "wk"] = np.einsum("bto,btd->od", dk, a)
        grads[p + "wv"] = np.einsum("bto,btd->od", dv, a)
        da = dq @ params[p + "wq"] + dk @ params[p + "wk"] + dv @ params[p + "wv"]
        dxa, grads[p + "attn_norm"] = rmsnorm_back(da, c["x_in"], params[p + "attn_norm"], c["r1"])
        dx = dx + dxa
    gemb = np.zeros_like(params["tok_emb"])
    np.add.at(gemb, idx.reshape(-1), dx.reshape(B * T, D))
    grads["tok_emb"] = gemb
    return loss, {k: v.astype(F) for k, v in grads.items()}


class AdamW:
    def __init__(self, params: Dict[str, np.ndarray], lr: float = 3e-3, betas=(0.9, 0.95), eps: float = 1e-8,
                 weight_decay: float = 0.1):
        self.lr, self.b1, self.b2, self.eps, self.wd = lr, betas[0], betas[1], eps, weight_decay
        self.m = {k: np.zeros_like(v) for k, v in params.items()}
        self.v = {k: np.zeros_like(v) for k, v in params.items()}
        self.t = 0

    def step(self, params: Dict[str, np.ndarray], grads: Dict[str, np.ndarray], lr: Optional[float] = None,
             clip: float = 1.0) -> float:
        lr = self.lr if lr is None else lr
        gnorm = math.sqrt(sum(float(np.sum(g * g)) for g in grads.values()))
        sc = min(1.0, clip / (gnorm + 1e-6)) if clip else 1.0
        self.t += 1
        b1t = 1 - self.b1 ** self.t
        b2t = 1 - self.b2 ** self.t
        for k, g in grads.items():
            g = g * sc
            self.m[k] = self.b1 * self.m[k] + (1 - self.b1) * g
            self.v[k] = self.b2 * self.v[k] + (1 - self.b2) * g * g
            if params[k].ndim > 1 and self.wd:
                params[k] *= (1 - lr * self.wd)
            params[k] -= (lr * (self.m[k] / b1t) / (np.sqrt(self.v[k] / b2t) + self.eps)).astype(F)
        return gnorm

    def state(self) -> Dict[str, Any]:
        return {"t": self.t, "m": self.m, "v": self.v}


# ------------------------------------------------------------ inference with KV cache (works on GGUF weights)
class NumpyLlama:
    def __init__(self, cfg: Dict[str, Any], params: Dict[str, np.ndarray]):
        self.cfg = cfg
        self.p = params
        self.reset()

    def reset(self) -> None:
        L = self.cfg["n_layers"]
        self.k_cache: List[List[np.ndarray]] = [[] for _ in range(L)]
        self.v_cache: List[List[np.ndarray]] = [[] for _ in range(L)]
        self.pos = 0

    def step(self, tokens: List[int]) -> np.ndarray:
        """Feed tokens, return logits of the last position."""
        cfg, P = self.cfg, self.p
        D, H, KH = cfg["dim"], cfg["n_heads"], cfg["n_kv_heads"]
        hd = D // H
        rep = H // KH
        eps = cfg.get("norm_eps", 1e-5)
        T = len(tokens)
        cos, sin = rope_tables(T, hd, cfg.get("rope_theta", 10000.0), offset=self.pos)
        x = P["tok_emb"][np.asarray(tokens)][None]  # (1,T,D)
        S0 = self.pos
        for i in range(cfg["n_layers"]):
            p = f"layers.{i}."
            a, _ = rmsnorm(x, P[p + "attn_norm"], eps)
            q = rope((a @ P[p + "wq"].T).reshape(1, T, H, hd), cos, sin)
            k = rope((a @ P[p + "wk"].T).reshape(1, T, KH, hd), cos, sin)
            v = (a @ P[p + "wv"].T).reshape(1, T, KH, hd)
            self.k_cache[i].append(k)
            self.v_cache[i].append(v)
            K = np.concatenate(self.k_cache[i], axis=1)
            Vv = np.concatenate(self.v_cache[i], axis=1)
            if rep > 1:
                K = np.repeat(K, rep, axis=2)
                Vv = np.repeat(Vv, rep, axis=2)
            S = K.shape[1]
            sc = q.transpose(0, 2, 1, 3) @ K.transpose(0, 2, 3, 1) / math.sqrt(hd)  # (1,H,T,S)
            qpos = np.arange(S0, S0 + T)[:, None]
            kpos = np.arange(S)[None, :]
            sc = sc + np.where(kpos > qpos, -1e9, 0.0).astype(F)
            o = (softmax(sc) @ Vv.transpose(0, 2, 1, 3)).transpose(0, 2, 1, 3).reshape(1, T, D)
            x = x + o @ P[p + "wo"].T
            h2, _ = rmsnorm(x, P[p + "ffn_norm"], eps)
            g, _sg = silu(h2 @ P[p + "w1"].T)
            x = x + (g * (h2 @ P[p + "w3"].T)) @ P[p + "w2"].T
        self.pos += T
        xf, _ = rmsnorm(x[:, -1], P["norm"], eps)
        return (xf @ P["output"].T)[0]


def sample(logits: np.ndarray, temperature: float = 0.8, top_k: int = 40, rng: Optional[np.random.Generator] = None) -> int:
    if temperature <= 0:
        return int(np.argmax(logits))
    rng = rng or np.random.default_rng()
    lg = logits.astype(np.float64) / temperature
    if top_k and top_k < lg.size:
        kth = np.partition(lg, -top_k)[-top_k]
        lg = np.where(lg < kth, -np.inf, lg)
    pr = np.exp(lg - lg.max())
    pr /= pr.sum()
    return int(rng.choice(lg.size, p=pr))
