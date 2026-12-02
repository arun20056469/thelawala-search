"""Field-aware BM25 retrieval."""

from __future__ import annotations

import math
from collections import Counter
from typing import Iterable, Optional

import numpy as np

from .catalog import FIELD_NAMES, product_tokens
from .models import Candidate, ParsedQuery, Product

try:
    from rank_bm25 import BM25Okapi
except Exception:  # pragma: no cover
    BM25Okapi = None


class _FallbackBM25:
    """Small BM25 implementation used only if rank-bm25 is unavailable."""

    def __init__(self, corpus: list[list[str]], k1: float = 1.5, b: float = 0.75) -> None:
        self.corpus = corpus
        self.k1 = k1
        self.b = b
        self.n_docs = len(corpus)
        self.doc_len = np.array([len(doc) for doc in corpus], dtype=float)
        self.avgdl = float(self.doc_len.mean()) if self.n_docs else 0.0
        self.term_freqs = [Counter(doc) for doc in corpus]
        df: Counter = Counter()
        for doc in corpus:
            df.update(set(doc))
        self.idf = {
            term: math.log((self.n_docs - freq + 0.5) / (freq + 0.5) + 1.0)
            for term, freq in df.items()
        }

    def get_scores(self, query: list[str]) -> np.ndarray:
        scores = np.zeros(self.n_docs, dtype=float)
        if not self.n_docs:
            return scores
        for term in query:
            idf = self.idf.get(term)
            if idf is None:
                continue
            for index, freqs in enumerate(self.term_freqs):
                tf = freqs.get(term, 0)
                if not tf:
                    continue
                norm = 1.0 - self.b + self.b * (self.doc_len[index] / (self.avgdl or 1.0))
                scores[index] += idf * (tf * (self.k1 + 1.0)) / (tf + self.k1 * norm)
        return scores


class _BM25FIndex:
    """Field-weighted BM25 that combines term frequencies before saturation.

    The original implementation scored every field separately, divided each
    field by its own maximum and summed the normalised scores.  That makes a
    weak description match look as strong as a title match on some queries.
    BM25F instead builds one weighted term-frequency value per document, then
    applies the usual BM25 saturation.  The field weights therefore retain
    their intended meaning: title/brand evidence dominates without discarding
    description or category evidence.
    """

    def __init__(
        self,
        tokens_by_sku: dict[str, dict[str, list[str]]],
        skus: list[str],
        field_weights: dict[str, float],
        k1: float,
        b: float,
    ) -> None:
        self.skus = skus
        self.field_weights = {field: float(field_weights.get(field, 1.0)) for field in FIELD_NAMES}
        self.k1 = float(k1)
        self.b = float(b)
        self.n_docs = len(skus)
        self.term_freqs: dict[str, list[Counter]] = {}
        self.lengths: dict[str, np.ndarray] = {}
        self.avg_lengths: dict[str, float] = {}

        doc_terms: list[set[str]] = [set() for _ in skus]
        for field in FIELD_NAMES:
            corpus = [tokens_by_sku[sku].get(field, []) for sku in skus]
            counters = [Counter(document) for document in corpus]
            lengths = np.asarray([len(document) for document in corpus], dtype=float)
            self.term_freqs[field] = counters
            self.lengths[field] = lengths
            self.avg_lengths[field] = float(lengths.mean()) if lengths.size else 0.0
            if self.field_weights.get(field, 1.0) > 0:
                for index, counter in enumerate(counters):
                    doc_terms[index].update(counter)

        df: Counter = Counter()
        for terms in doc_terms:
            df.update(terms)
        self.idf = {
            term: math.log((self.n_docs - frequency + 0.5) / (frequency + 0.5) + 1.0)
            for term, frequency in df.items()
        }

    def get_scores(self, query: list[str]) -> np.ndarray:
        scores = np.zeros(self.n_docs, dtype=float)
        if not self.n_docs:
            return scores

        for term in query:
            idf = self.idf.get(term)
            if idf is None:
                continue
            weighted_tf = np.zeros(self.n_docs, dtype=float)
            for field in FIELD_NAMES:
                weight = self.field_weights.get(field, 1.0)
                if weight <= 0:
                    continue
                term_freq = np.fromiter(
                    (counter.get(term, 0) for counter in self.term_freqs[field]),
                    dtype=float,
                    count=self.n_docs,
                )
                if not bool(term_freq.any()):
                    continue
                avg_length = self.avg_lengths[field] or 1.0
                length_norm = 1.0 - self.b + self.b * (self.lengths[field] / avg_length)
                weighted_tf += weight * (term_freq / np.maximum(length_norm, 1e-9))

            if bool(weighted_tf.any()):
                scores += idf * (weighted_tf * (self.k1 + 1.0)) / (weighted_tf + self.k1)
        return scores


class BM25Retriever:
    source = "bm25"

    def __init__(self, products: Iterable[Product], config: dict) -> None:
        self.products = list(products)
        self.skus = [product.sku for product in self.products]
        self.config = config
        bm25_cfg = config.get("retrieval", {}).get("bm25", {})
        self.enabled = bool(bm25_cfg.get("enabled", True))
        self.method = str(bm25_cfg.get("method", "field_norm")).lower()
        self.field_weights: dict[str, float] = dict(
            bm25_cfg.get(
                "field_weights",
                {"name": 3.0, "brand": 2.0, "aliases": 2.0, "category": 1.0, "description": 1.0},
            )
        )
        self.k1 = float(bm25_cfg.get("k1", 1.5))
        self.b = float(bm25_cfg.get("b", 0.75))
        self.indexes: dict[str, object] = {}
        self.bm25f: _BM25FIndex | None = None

        tokens_by_sku = {product.sku: product_tokens(product) for product in self.products}
        if self.method == "bm25f":
            self.bm25f = _BM25FIndex(tokens_by_sku, self.skus, self.field_weights, self.k1, self.b)
            return

        for field in FIELD_NAMES:
            corpus = [tokens_by_sku[sku].get(field, []) or ["_empty_"] for sku in self.skus]
            if BM25Okapi is not None:
                self.indexes[field] = BM25Okapi(corpus, k1=self.k1, b=self.b)
            else:
                self.indexes[field] = _FallbackBM25(corpus, k1=self.k1, b=self.b)

    def retrieve(
        self,
        parsed: ParsedQuery,
        depth: int = 100,
        candidate_skus: Optional[set[str]] = None,
    ) -> list[Candidate]:
        if not self.enabled or not self.skus:
            return []
        query_tokens = parsed.retrieval_terms()
        if not query_tokens:
            return []

        if self.bm25f is not None:
            combined = self.bm25f.get_scores(query_tokens)
        else:
            combined = np.zeros(len(self.skus), dtype=float)
            for field, index in self.indexes.items():
                weight = float(self.field_weights.get(field, 1.0))
                if weight <= 0:
                    continue
                scores = np.asarray(index.get_scores(query_tokens), dtype=float)
                max_score = float(scores.max()) if scores.size else 0.0
                if max_score > 0:
                    combined += weight * (scores / max_score)

        order = np.argsort(-combined, kind="stable")
        results: list[Candidate] = []
        for rank, index in enumerate(order, start=1):
            score = float(combined[index])
            if score <= 0:
                break
            sku = self.skus[int(index)]
            if candidate_skus is not None and sku not in candidate_skus:
                continue
            results.append(Candidate(sku=sku, score=score, source=self.source, rank=rank, raw_score=score))
            if len(results) >= depth:
                break
        return results
