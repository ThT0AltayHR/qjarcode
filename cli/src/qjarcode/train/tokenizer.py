"""Byte-level BPE tokenizer (GPT-2 style), compatible with llama.cpp's ``gpt2`` tokenizer model.

Uses HuggingFace ``tokenizers`` for training when installed; otherwise a built-in BPE trainer.
Encoding/decoding is always done by this module so both paths behave identically.
"""
from __future__ import annotations

import collections
import json
import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

SPECIALS = ["<|pad|>", "<|bos|>", "<|eos|>", "<|user|>", "<|assistant|>", "<|system|>"]
PAD, BOS, EOS, USER, ASSISTANT, SYSTEM = range(6)

# GPT-2 pre-tokenizer pattern approximated with the stdlib ``re`` module (no \p{L} support):
# [^\W\d_] == unicode letters, \d == digits.
PRETOK = re.compile(r"""'s|'t|'re|'ve|'m|'ll|'d| ?[^\W\d_]+| ?\d+| ?[^\s\w]+|\s+(?!\S)|\s+""", re.UNICODE)


def bytes_to_unicode() -> Dict[int, str]:
    bs = list(range(ord("!"), ord("~") + 1)) + list(range(ord("¡"), ord("¬") + 1)) + list(range(ord("®"), ord("ÿ") + 1))
    cs = bs[:]
    n = 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return dict(zip(bs, (chr(c) for c in cs)))


B2U = bytes_to_unicode()
U2B = {v: k for k, v in B2U.items()}
BYTE_TOKENS = [B2U[b] for b in range(256)]


def pretokenize(text: str) -> List[str]:
    return PRETOK.findall(text)


def to_unicode(word: str) -> str:
    return "".join(B2U[b] for b in word.encode("utf-8"))


class BPETokenizer:
    def __init__(self, vocab: Sequence[str], merges: Sequence[Tuple[str, str]]):
        self.vocab = list(vocab)
        self.merges = [tuple(m) for m in merges]
        self.token_to_id = {t: i for i, t in enumerate(self.vocab)}
        self.ranks = {m: i for i, m in enumerate(self.merges)}
        self.special_ids = {t: self.token_to_id[t] for t in SPECIALS if t in self.token_to_id}
        self._special_rx = re.compile("(" + "|".join(re.escape(s) for s in SPECIALS) + ")")
        self._cache: Dict[str, List[int]] = {}

    @property
    def vocab_size(self) -> int:
        return len(self.vocab)

    @property
    def bos_id(self) -> int:
        return self.special_ids.get("<|bos|>", BOS)

    @property
    def eos_id(self) -> int:
        return self.special_ids.get("<|eos|>", EOS)

    def _bpe(self, word: str) -> List[str]:
        parts = list(word)
        if len(parts) < 2:
            return parts
        while True:
            best = None
            best_rank = None
            for i in range(len(parts) - 1):
                r = self.ranks.get((parts[i], parts[i + 1]))
                if r is not None and (best_rank is None or r < best_rank):
                    best, best_rank = i, r
            if best is None:
                return parts
            parts = parts[:best] + [parts[best] + parts[best + 1]] + parts[best + 2:]

    def encode(self, text: str, add_bos: bool = False, add_eos: bool = False) -> List[int]:
        ids: List[int] = [self.bos_id] if add_bos else []
        for seg in self._special_rx.split(text):
            if not seg:
                continue
            if seg in self.special_ids:
                ids.append(self.special_ids[seg])
                continue
            for w in pretokenize(seg):
                cached = self._cache.get(w)
                if cached is None:
                    cached = [self.token_to_id[p] for p in self._bpe(to_unicode(w))]
                    if len(self._cache) < 200_000:
                        self._cache[w] = cached
                ids.extend(cached)
        if add_eos:
            ids.append(self.eos_id)
        return ids

    def decode(self, ids: Iterable[int], skip_special: bool = True) -> str:
        out = bytearray()
        for i in ids:
            if i < 0 or i >= len(self.vocab):
                continue
            t = self.vocab[i]
            if t in self.special_ids:
                if not skip_special:
                    out += t.encode()
                continue
            out += bytes(U2B.get(c, 63) for c in t)
        return out.decode("utf-8", "replace")

    # ------------------------------------------------------------ persistence
    def to_dict(self) -> dict:
        return {"type": "qjc-bytelevel-bpe", "vocab": self.vocab, "merges": [" ".join(m) for m in self.merges]}

    def save(self, path: Path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "BPETokenizer":
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(d["vocab"], [tuple(m.split(" ", 1)) for m in d["merges"]])


# ------------------------------------------------------------ training
def _train_builtin(texts: Iterable[str], vocab_size: int, max_words: int = 400_000,
                   progress=None) -> BPETokenizer:
    counts: collections.Counter = collections.Counter()
    for t in texts:
        for w in pretokenize(t):
            counts[to_unicode(w)] += 1
        if len(counts) > max_words:
            break
    words = [list(w) for w in counts]
    freqs = [counts[w] for w in counts]
    vocab = list(SPECIALS) + BYTE_TOKENS
    merges: List[Tuple[str, str]] = []
    target = max(vocab_size - len(vocab), 0)
    # pair statistics with incremental updates
    pair_counts: collections.Counter = collections.Counter()
    where: Dict[Tuple[str, str], set] = collections.defaultdict(set)
    for wi, w in enumerate(words):
        f = freqs[wi]
        for a, b in zip(w, w[1:]):
            pair_counts[(a, b)] += f
            where[(a, b)].add(wi)
    for step in range(target):
        if not pair_counts:
            break
        best, c = max(pair_counts.items(), key=lambda kv: (kv[1], kv[0]))
        if c < 2:
            break
        a, b = best
        new = a + b
        merges.append(best)
        vocab.append(new)
        for wi in list(where.get(best, ())):
            w = words[wi]
            f = freqs[wi]
            for x, y in zip(w, w[1:]):
                pair_counts[(x, y)] -= f
                if pair_counts[(x, y)] <= 0:
                    del pair_counts[(x, y)]
            i = 0
            nw = []
            while i < len(w):
                if i < len(w) - 1 and w[i] == a and w[i + 1] == b:
                    nw.append(new)
                    i += 2
                else:
                    nw.append(w[i])
                    i += 1
            words[wi] = nw
            for x, y in zip(nw, nw[1:]):
                pair_counts[(x, y)] += f
                where[(x, y)].add(wi)
        where.pop(best, None)
        if progress and step % 200 == 0:
            progress(step, target)
    return BPETokenizer(vocab, merges)


def _train_hf(texts: Iterable[str], vocab_size: int) -> Optional[BPETokenizer]:
    try:
        from tokenizers import Tokenizer, models, pre_tokenizers, trainers, decoders  # type: ignore
    except Exception:
        return None
    tok = Tokenizer(models.BPE())
    tok.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False, use_regex=True)
    tok.decoder = decoders.ByteLevel()
    trainer = trainers.BpeTrainer(vocab_size=vocab_size, special_tokens=list(SPECIALS),
                                  initial_alphabet=pre_tokenizers.ByteLevel.alphabet(), show_progress=False, min_frequency=2)
    tok.train_from_iterator(texts, trainer=trainer)
    d = json.loads(tok.to_str())
    v = d["model"]["vocab"]
    vocab = [None] * len(v)
    for t, i in v.items():
        vocab[i] = t
    for at in d.get("added_tokens", []):
        if at["id"] < len(vocab):
            vocab[at["id"]] = at["content"]
        else:
            vocab.extend([None] * (at["id"] - len(vocab) + 1))
            vocab[at["id"]] = at["content"]
    merges = []
    for m in d["model"]["merges"]:
        merges.append(tuple(m.split(" ", 1)) if isinstance(m, str) else tuple(m))
    if any(t is None for t in vocab):
        return None
    # Make sure every byte token exists (required for byte-level fallback in llama.cpp)
    have = set(vocab)
    for bt in BYTE_TOKENS:
        if bt not in have:
            vocab.append(bt)
    return BPETokenizer(vocab, merges)


def train_tokenizer(texts: Sequence[str], vocab_size: int = 4096, prefer_hf: bool = True, progress=None) -> BPETokenizer:
    vocab_size = max(vocab_size, len(SPECIALS) + 256 + 8)
    if prefer_hf:
        tok = _train_hf(texts, vocab_size)
        if tok is not None:
            return tok
    return _train_builtin(texts, vocab_size, progress=progress)


CHAT_TEMPLATE = (
    "{% for message in messages %}{% if message['role'] == 'user' %}<|user|>{{ message['content'] }}"
    "{% elif message['role'] == 'system' %}<|system|>{{ message['content'] }}"
    "{% else %}<|assistant|>{{ message['content'] }}<|eos|>{% endif %}{% endfor %}"
    "{% if add_generation_prompt %}<|assistant|>{% endif %}"
)
