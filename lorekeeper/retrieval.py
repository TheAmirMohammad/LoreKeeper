"""Hybrid retrieval: BM25 + hashing-embedding cosine, fused with reciprocal rank fusion.

Metadata filters (version, system, doc_type, access) are applied BEFORE scoring, so a chunk
outside the filter can never be returned, however well it matches.
"""

from __future__ import annotations

import math
import re
import zlib
from dataclasses import dataclass, field
from typing import Any

import numpy as np

STOP = set(
    [
        "a",
        "an",
        "the",
        "of",
        "in",
        "on",
        "at",
        "to",
        "is",
        "are",
        "was",
        "were",
        "what",
        "which",
        "who",
        "how",
        "do",
        "does",
        "did",
        "for",
        "and",
        "or",
        "by",
        "with",
        "from",
        "it",
        "its",
        "this",
        "that",
        "be",
        "as",
        "about",
        "me",
        "tell",
        "any",
        "there",
        "their",
        "they",
        "your",
        "you",
        "i",
        "can",
    ]
)
_TOK = re.compile(r"\d+\.\d+|[a-z0-9]+")
DIM = 512


def tokenize(text: str) -> list[str]:
    out = []
    for t in _TOK.findall(text.lower()):
        if t in STOP:
            continue
        if len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]
        # ponytail: tiny suffix stemmer (salvaging/salvage -> salvag); swap for Snowball if recall needs it
        if len(t) > 5 and t.endswith("ing"):
            t = t[:-3]
        if len(t) > 4 and t.endswith("e"):
            t = t[:-1]
        out.append(t)
    return out


def embed(tokens: list[str]) -> np.ndarray:
    """Deterministic hashing embedding: token + char-trigram features, signed, L2-normalised."""
    v = np.zeros(DIM, dtype=np.float32)
    for t in tokens:
        feats = [t] + [f"#{t}#"[i : i + 3] for i in range(max(1, len(t) - 1))]
        for f in feats:
            h = zlib.crc32(f.encode())
            v[h % DIM] += 1.0 if (h >> 16) & 1 else -1.0
    n = np.linalg.norm(v)
    return v / n if n else v


@dataclass
class Filter:
    version: int | None = None
    system: str | None = None
    doc_type: str | None = None
    staff: bool = False  # False = player mode: only access == 'public'


@dataclass
class Hit:
    chunk: dict[str, Any]
    score: float
    bm25: float = 0.0
    dense: float = 0.0
    ranks: dict[str, int] = field(default_factory=dict)


class Index:
    def __init__(self, chunks: list[dict[str, Any]], k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.toks = [tokenize(c["text"]) for c in chunks]
        self.len = np.array([len(t) for t in self.toks], dtype=np.float32)
        self.avg = float(self.len.mean()) if len(chunks) else 1.0
        self.post: dict[str, list[tuple[int, int]]] = {}
        for i, ts in enumerate(self.toks):
            tf: dict[str, int] = {}
            for t in ts:
                tf[t] = tf.get(t, 0) + 1
            for t, n in tf.items():
                self.post.setdefault(t, []).append((i, n))
        self.mat = np.stack([embed(t) for t in self.toks]) if chunks else np.zeros((0, DIM), np.float32)
        self.vf = np.array([c["vf"] for c in chunks])
        self.vt = np.array([c["vt"] for c in chunks])

    def mask(self, f: Filter) -> np.ndarray:
        m = np.ones(len(self.chunks), dtype=bool)
        if f.version is not None:
            m &= (self.vf <= f.version) & (self.vt >= f.version)
        if f.system:
            m &= np.array([c["system"] == f.system for c in self.chunks], dtype=bool)
        if f.doc_type:
            m &= np.array([c["doc_type"] == f.doc_type for c in self.chunks], dtype=bool)
        if not f.staff:
            m &= np.array([c["access"] == "public" for c in self.chunks], dtype=bool)
        return m

    def search(self, query: str, f: Filter, k: int = 8, boost_system: str | None = None) -> list[Hit]:
        n = len(self.chunks)
        if not n:
            return []
        m = self.mask(f)
        q = tokenize(query)
        bm = np.zeros(n, dtype=np.float32)
        for t in set(q):
            plist = self.post.get(t)
            if not plist:
                continue
            idf = math.log(1 + (n - len(plist) + 0.5) / (len(plist) + 0.5))
            for i, tf in plist:
                bm[i] += idf * tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
        dn = self.mat @ embed(q)
        bm = np.where(m, bm, 0.0)
        dn = np.where(m, dn, -1.0)
        fused: dict[int, Hit] = {}
        for name, arr, ok in (("bm25", bm, bm > 0), ("dense", dn, m & (dn > 0.05))):
            idx = [i for i in np.argsort(-arr)[:50] if ok[i]]
            for r, i in enumerate(idx, 1):
                h = fused.setdefault(int(i), Hit(self.chunks[i], 0.0, float(bm[i]), float(dn[i])))
                h.ranks[name] = r
                h.score += 1.0 / (60 + r)
        for h in fused.values():
            if boost_system and h.chunk["system"] == boost_system:
                h.score *= 1.15
        hits = sorted(fused.values(), key=lambda h: (-h.score, h.chunk["id"]))
        return hits[:k]

    def coverage(self, query: str, hits: list[Hit], top: int = 3) -> float:
        """Share of the query's content terms found in the top hits. Low => nothing relevant."""
        q = set(tokenize(query))
        if not q or not hits:
            return 0.0
        seen: set[str] = set()
        for h in hits[:top]:
            seen |= set(tokenize(h.chunk["text"]))
        return len(q & seen) / len(q)
