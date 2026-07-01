"""Policy retriever for RAG grounding.

Chunks the policy markdown by section heading and ranks chunks against a query
using a small, dependency-free TF-IDF cosine implementation. This keeps the demo
runnable offline. In production this is the natural swap point for ChromaDB /
FAISS / Pinecone + sentence-transformer embeddings (see README "Trade-offs").
"""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import List, Tuple

from .config import POLICY_PATH

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> List[str]:
    return _TOKEN_RE.findall(text.lower())


def _chunk_policy(text: str) -> List[Tuple[str, str]]:
    """Split markdown into (title, body) chunks at H2 (##) boundaries."""
    chunks: List[Tuple[str, str]] = []
    current_title = "Overview"
    buffer: List[str] = []
    for line in text.splitlines():
        if line.startswith("## "):
            if buffer:
                chunks.append((current_title, "\n".join(buffer).strip()))
            current_title = line.lstrip("# ").strip()
            buffer = [line]
        else:
            buffer.append(line)
    if buffer:
        chunks.append((current_title, "\n".join(buffer).strip()))
    return chunks


class PolicyRetriever:
    def __init__(self) -> None:
        text = POLICY_PATH.read_text(encoding="utf-8")
        self.chunks = _chunk_policy(text)
        self._doc_tokens = [_tokenize(title + " " + body) for title, body in self.chunks]
        # Inverse document frequency
        df: Counter = Counter()
        for toks in self._doc_tokens:
            for t in set(toks):
                df[t] += 1
        n = len(self._doc_tokens)
        self._idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in df.items()}
        self._doc_vecs = [self._vectorize(toks) for toks in self._doc_tokens]

    def _vectorize(self, tokens: List[str]) -> dict:
        tf = Counter(tokens)
        vec = {t: (cnt / len(tokens)) * self._idf.get(t, 1.0) for t, cnt in tf.items()}
        return vec

    @staticmethod
    def _cosine(a: dict, b: dict) -> float:
        common = set(a) & set(b)
        dot = sum(a[t] * b[t] for t in common)
        na = math.sqrt(sum(v * v for v in a.values()))
        nb = math.sqrt(sum(v * v for v in b.values()))
        return dot / (na * nb) if na and nb else 0.0

    def retrieve(self, query: str, k: int = 3) -> List[Tuple[str, str, float]]:
        """Return top-k (title, body, score) chunks for the query."""
        q_vec = self._vectorize(_tokenize(query))
        scored = [
            (title, body, self._cosine(q_vec, dvec))
            for (title, body), dvec in zip(self.chunks, self._doc_vecs)
        ]
        scored.sort(key=lambda x: x[2], reverse=True)
        return [s for s in scored if s[2] > 0][:k]


# module-level singleton
_retriever: PolicyRetriever | None = None


def get_retriever() -> PolicyRetriever:
    global _retriever
    if _retriever is None:
        _retriever = PolicyRetriever()
    return _retriever
