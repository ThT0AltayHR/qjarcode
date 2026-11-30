"""GGUF v3 writer/reader (llama architecture), with F32 / F16 / Q8_0 tensors.

The export prefers the official ``gguf`` package when installed and falls back to this built-in
writer, which produces byte-compatible files (verified by loading them in llama.cpp)."""
from __future__ import annotations

import struct
from pathlib import Path
from typing import Any, BinaryIO, Dict, List, Optional, Tuple

import numpy as np

GGUF_MAGIC = b"GGUF"
GGUF_VERSION = 3
ALIGN = 32

# value types
T_UINT8, T_INT8, T_UINT16, T_INT16, T_UINT32, T_INT32, T_FLOAT32, T_BOOL, T_STRING, T_ARRAY, T_UINT64, T_INT64, T_FLOAT64 = range(13)
# tensor types
GGML_F32, GGML_F16, GGML_Q8_0, GGML_BF16 = 0, 1, 8, 30
QK8_0 = 32

_SCALAR_FMT = {T_UINT8: "<B", T_INT8: "<b", T_UINT16: "<H", T_INT16: "<h", T_UINT32: "<I", T_INT32: "<i",
               T_FLOAT32: "<f", T_BOOL: "<?", T_UINT64: "<Q", T_INT64: "<q", T_FLOAT64: "<d"}


# ============================================================ quantization
def quantize_q8_0(x: np.ndarray) -> bytes:
    flat = np.ascontiguousarray(x, dtype=np.float32).reshape(-1, QK8_0)
    amax = np.abs(flat).max(axis=1)
    d = amax / 127.0
    inv = np.where(d > 0, 1.0 / np.where(d > 0, d, 1), 0.0)
    q = np.clip(np.rint(flat * inv[:, None]), -127, 127).astype(np.int8)
    blocks = np.zeros(flat.shape[0], dtype=[("d", "<f2"), ("qs", "i1", (QK8_0,))])
    blocks["d"] = d.astype(np.float16)
    blocks["qs"] = q
    return blocks.tobytes()


def dequantize_q8_0(raw: bytes, n: int) -> np.ndarray:
    blocks = np.frombuffer(raw, dtype=[("d", "<f2"), ("qs", "i1", (QK8_0,))], count=n // QK8_0)
    return (blocks["qs"].astype(np.float32) * blocks["d"].astype(np.float32)[:, None]).reshape(-1)


def tensor_nbytes(ttype: int, n: int) -> int:
    if ttype == GGML_F32:
        return 4 * n
    if ttype in (GGML_F16, GGML_BF16):
        return 2 * n
    if ttype == GGML_Q8_0:
        return (n // QK8_0) * (2 + QK8_0)
    raise ValueError(f"unsupported tensor type {ttype}")


# ============================================================ writer
def _w_str(f: BinaryIO, s: str) -> None:
    b = s.encode("utf-8")
    f.write(struct.pack("<Q", len(b)))
    f.write(b)


def _infer_type(v: Any) -> int:
    if isinstance(v, bool):
        return T_BOOL
    if isinstance(v, int):
        return T_UINT32 if 0 <= v < 2 ** 32 else T_INT64
    if isinstance(v, float):
        return T_FLOAT32
    if isinstance(v, str):
        return T_STRING
    if isinstance(v, (list, tuple)):
        return T_ARRAY
    raise TypeError(f"cannot encode {type(v)}")


def _w_val(f: BinaryIO, v: Any, vtype: Optional[int] = None, elem_type: Optional[int] = None) -> None:
    vtype = _infer_type(v) if vtype is None else vtype
    if vtype == T_STRING:
        _w_str(f, v)
    elif vtype == T_ARRAY:
        et = elem_type if elem_type is not None else (_infer_type(v[0]) if v else T_INT32)
        f.write(struct.pack("<IQ", et, len(v)))
        if et == T_STRING:
            for x in v:
                _w_str(f, x)
        elif et in _SCALAR_FMT:
            f.write(np.asarray(v, dtype=np.dtype(_SCALAR_FMT[et][1:]).newbyteorder("<")).tobytes() if et != T_BOOL
                    else bytes(bool(x) for x in v))
        else:
            raise TypeError("nested arrays unsupported")
    else:
        f.write(struct.pack(_SCALAR_FMT[vtype], v))


class KV:
    """Typed metadata value."""

    def __init__(self, value: Any, vtype: int, elem_type: Optional[int] = None):
        self.value, self.vtype, self.elem_type = value, vtype, elem_type


def write_gguf(path: Path, metadata: Dict[str, Any], tensors: List[Tuple[str, np.ndarray, int]]) -> Path:
    """tensors: list of (name, array shaped like PyTorch (out, in), ggml type)."""
    path = Path(path)
    infos = []
    offset = 0
    payloads = []
    for name, arr, ttype in tensors:
        arr = np.ascontiguousarray(arr)
        n = arr.size
        if ttype == GGML_Q8_0 and arr.shape[-1] % QK8_0:
            ttype = GGML_F16
        if ttype == GGML_F32:
            data = arr.astype("<f4").tobytes()
        elif ttype == GGML_F16:
            data = arr.astype("<f2").tobytes()
        elif ttype == GGML_Q8_0:
            data = quantize_q8_0(arr)
        else:
            raise ValueError(ttype)
        dims = list(reversed(arr.shape))
        infos.append((name, dims, ttype, offset))
        payloads.append(data)
        offset += len(data)
        offset += (-offset) % ALIGN
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "wb") as f:
        f.write(GGUF_MAGIC)
        f.write(struct.pack("<IQQ", GGUF_VERSION, len(infos), len(metadata)))
        for k, v in metadata.items():
            _w_str(f, k)
            if isinstance(v, KV):
                f.write(struct.pack("<I", v.vtype))
                _w_val(f, v.value, v.vtype, v.elem_type)
            else:
                vt = _infer_type(v)
                f.write(struct.pack("<I", vt))
                _w_val(f, v, vt)
        for name, dims, ttype, off in infos:
            _w_str(f, name)
            f.write(struct.pack("<I", len(dims)))
            for d in dims:
                f.write(struct.pack("<Q", d))
            f.write(struct.pack("<IQ", ttype, off))
        pad = (-f.tell()) % ALIGN
        f.write(b"\0" * pad)
        for data in payloads:
            f.write(data)
            f.write(b"\0" * ((-len(data)) % ALIGN))
    tmp.replace(path)
    return path


# ============================================================ reader
class GGUFFile:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.metadata: Dict[str, Any] = {}
        self.tensor_infos: Dict[str, Tuple[List[int], int, int]] = {}
        self._parse()

    def _parse(self) -> None:
        with open(self.path, "rb") as f:
            if f.read(4) != GGUF_MAGIC:
                raise ValueError("not a GGUF file")
            version, nt, nkv = struct.unpack("<IQQ", f.read(20))
            if version not in (2, 3):
                raise ValueError(f"unsupported GGUF version {version}")
            self.version = version

            def r_str() -> str:
                (n,) = struct.unpack("<Q", f.read(8))
                return f.read(n).decode("utf-8", "replace")

            def r_val(t: int) -> Any:
                if t == T_STRING:
                    return r_str()
                if t == T_ARRAY:
                    et, n = struct.unpack("<IQ", f.read(12))
                    if et == T_STRING:
                        return [r_str() for _ in range(n)]
                    fmt = _SCALAR_FMT[et]
                    size = struct.calcsize(fmt)
                    return list(np.frombuffer(f.read(size * n), dtype=np.dtype(fmt[1:]).newbyteorder("<")))
                fmt = _SCALAR_FMT[t]
                return struct.unpack(fmt, f.read(struct.calcsize(fmt)))[0]

            for _ in range(nkv):
                k = r_str()
                (t,) = struct.unpack("<I", f.read(4))
                self.metadata[k] = r_val(t)
            for _ in range(nt):
                name = r_str()
                (nd,) = struct.unpack("<I", f.read(4))
                dims = list(struct.unpack("<" + "Q" * nd, f.read(8 * nd)))
                ttype, off = struct.unpack("<IQ", f.read(12))
                self.tensor_infos[name] = (dims, ttype, off)
            align = int(self.metadata.get("general.alignment", ALIGN))
            pos = f.tell()
            self.data_start = pos + ((-pos) % align)

    def tensor(self, name: str) -> np.ndarray:
        dims, ttype, off = self.tensor_infos[name]
        n = int(np.prod(dims))
        nbytes = tensor_nbytes(ttype, n)
        with open(self.path, "rb") as f:
            f.seek(self.data_start + off)
            raw = f.read(nbytes)
        if ttype == GGML_F32:
            arr = np.frombuffer(raw, dtype="<f4").astype(np.float32)
        elif ttype == GGML_F16:
            arr = np.frombuffer(raw, dtype="<f2").astype(np.float32)
        elif ttype == GGML_BF16:
            arr = (np.frombuffer(raw, dtype="<u2").astype(np.uint32) << 16).view(np.float32)
        elif ttype == GGML_Q8_0:
            arr = dequantize_q8_0(raw, n)
        else:
            raise ValueError(f"unsupported tensor type {ttype} for {name}")
        return arr.reshape(list(reversed(dims)))


# ============================================================ llama export
def llama_metadata(cfg: Dict[str, Any], tok, name: str, file_type: int) -> Dict[str, Any]:
    from .tokenizer import CHAT_TEMPLATE, SPECIALS

    ttypes = [3 if t in SPECIALS else 1 for t in tok.vocab]
    return {
        "general.architecture": "llama",
        "general.name": name,
        "general.author": "QJar~Coder /train",
        "general.description": "Llama-architecture decoder trained from scratch with QJar~Coder (qjarcode).",
        "general.file_type": KV(file_type, T_UINT32),
        "general.alignment": KV(ALIGN, T_UINT32),
        "llama.context_length": KV(int(cfg["max_seq"]), T_UINT32),
        "llama.embedding_length": KV(int(cfg["dim"]), T_UINT32),
        "llama.block_count": KV(int(cfg["n_layers"]), T_UINT32),
        "llama.feed_forward_length": KV(int(cfg["ffn_dim"]), T_UINT32),
        "llama.attention.head_count": KV(int(cfg["n_heads"]), T_UINT32),
        "llama.attention.head_count_kv": KV(int(cfg["n_kv_heads"]), T_UINT32),
        "llama.rope.dimension_count": KV(int(cfg["dim"]) // int(cfg["n_heads"]), T_UINT32),
        "llama.rope.freq_base": KV(float(cfg.get("rope_theta", 10000.0)), T_FLOAT32),
        "llama.attention.layer_norm_rms_epsilon": KV(float(cfg.get("norm_eps", 1e-5)), T_FLOAT32),
        "llama.vocab_size": KV(len(tok.vocab), T_UINT32),
        "tokenizer.ggml.model": "gpt2",
        "tokenizer.ggml.pre": "gpt-2",
        "tokenizer.ggml.tokens": KV(list(tok.vocab), T_ARRAY, T_STRING),
        "tokenizer.ggml.token_type": KV(ttypes, T_ARRAY, T_INT32),
        "tokenizer.ggml.merges": KV([" ".join(m) for m in tok.merges], T_ARRAY, T_STRING),
        "tokenizer.ggml.bos_token_id": KV(int(tok.bos_id), T_UINT32),
        "tokenizer.ggml.eos_token_id": KV(int(tok.eos_id), T_UINT32),
        "tokenizer.ggml.padding_token_id": KV(0, T_UINT32),
        "tokenizer.ggml.add_bos_token": KV(True, T_BOOL),
        "tokenizer.ggml.add_eos_token": KV(False, T_BOOL),
        "tokenizer.chat_template": CHAT_TEMPLATE,
    }


def llama_tensors(weights: Dict[str, np.ndarray], n_layers: int, quant: str = "f16") -> List[Tuple[str, np.ndarray, int]]:
    """weights use our internal names (see model_numpy.PARAM_NAMES)."""
    big = {"f32": GGML_F32, "f16": GGML_F16, "q8_0": GGML_Q8_0}[quant.lower()]
    out = [("token_embd.weight", weights["tok_emb"], big)]
    for i in range(n_layers):
        p = f"layers.{i}."
        out += [
            (f"blk.{i}.attn_norm.weight", weights[p + "attn_norm"], GGML_F32),
            (f"blk.{i}.attn_q.weight", weights[p + "wq"], big),
            (f"blk.{i}.attn_k.weight", weights[p + "wk"], big),
            (f"blk.{i}.attn_v.weight", weights[p + "wv"], big),
            (f"blk.{i}.attn_output.weight", weights[p + "wo"], big),
            (f"blk.{i}.ffn_norm.weight", weights[p + "ffn_norm"], GGML_F32),
            (f"blk.{i}.ffn_gate.weight", weights[p + "w1"], big),
            (f"blk.{i}.ffn_up.weight", weights[p + "w3"], big),
            (f"blk.{i}.ffn_down.weight", weights[p + "w2"], big),
        ]
    out += [("output_norm.weight", weights["norm"], GGML_F32), ("output.weight", weights["output"], big)]
    return out


FILE_TYPES = {"f32": 0, "f16": 1, "q8_0": 7}


def export_llama_gguf(path: Path, cfg: Dict[str, Any], weights: Dict[str, np.ndarray], tok, name: str,
                      quant: str = "f16", prefer_pkg: bool = True) -> Path:
    path = Path(path)
    meta = llama_metadata(cfg, tok, name, FILE_TYPES[quant.lower()])
    tensors = llama_tensors(weights, int(cfg["n_layers"]), quant)
    if prefer_pkg:
        try:
            return _export_with_gguf_pkg(path, meta, tensors)
        except ImportError:
            pass
    return write_gguf(path, meta, tensors)


def _export_with_gguf_pkg(path: Path, meta: Dict[str, Any], tensors: List[Tuple[str, np.ndarray, int]]) -> Path:
    import gguf  # type: ignore

    w = gguf.GGUFWriter(str(path), "llama")
    VT = gguf.GGUFValueType
    tmap = {T_UINT32: VT.UINT32, T_INT32: VT.INT32, T_FLOAT32: VT.FLOAT32, T_BOOL: VT.BOOL, T_STRING: VT.STRING,
            T_UINT64: VT.UINT64}
    for k, v in meta.items():
        if k in ("general.architecture",):
            continue
        if k == "general.alignment":
            continue
        if isinstance(v, KV):
            if v.vtype == T_ARRAY:
                w.add_array(k, list(v.value)) if v.elem_type != T_INT32 else w.add_array(k, [int(x) for x in v.value])
            else:
                w.add_key_value(k, v.value, tmap[v.vtype])
        else:
            w.add_string(k, v)
    QT = gguf.GGMLQuantizationType
    for name, arr, ttype in tensors:
        arr = np.ascontiguousarray(arr, dtype=np.float32)
        if ttype == GGML_Q8_0 and arr.shape[-1] % QK8_0 == 0:
            q = np.frombuffer(quantize_q8_0(arr), dtype=np.uint8)
            q = q.reshape(arr.shape[0] if arr.ndim > 1 else 1, -1) if arr.ndim > 1 else q
            w.add_tensor(name, q, raw_shape=q.shape, raw_dtype=QT.Q8_0)
        elif ttype in (GGML_F16, GGML_Q8_0):
            w.add_tensor(name, arr.astype(np.float16))
        else:
            w.add_tensor(name, arr)
    w.write_header_to_file()
    w.write_kv_data_to_file()
    w.write_tensors_to_file()
    w.close()
    return path
