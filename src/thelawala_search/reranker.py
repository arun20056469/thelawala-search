"""Optional cross-encoder reranking for a small fused shortlist."""

from __future__ import annotations

import logging
from typing import Iterable, Optional

from .catalog import product_document
from .models import FusedCandidate, Product

logger = logging.getLogger(__name__)


class CrossEncoderReranker:
    def __init__(self, config: dict) -> None:
        cfg = config.get("reranker", {})
        self.enabled = bool(cfg.get("enabled", False))
        self.model_name = str(cfg.get("model_name", "BAAI/bge-reranker-base"))
        self.top_n = int(cfg.get("top_n", 30))
        self.alpha = float(cfg.get("alpha", 0.7))
        self.model = None
        self.status = "disabled" if not self.enabled else "not_built"
        self.error: Optional[str] = None

    def _load(self) -> bool:
        if self.model is not None:
            return True
        try:
            from sentence_transformers import CrossEncoder

            self.model = CrossEncoder(self.model_name, device="cpu")
            self.status = "ready"
            return True
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"
            self.status = "unavailable"
            logger.warning("Cross-encoder unavailable: %s", self.error)
            return False

    def rerank(
        self,
        query: str,
        fused: Iterable[FusedCandidate],
        products_by_sku: dict[str, Product],
    ) -> list[FusedCandidate]:
        candidates = list(fused)
        if not self.enabled or not candidates:
            return candidates
        if not self._load():
            return candidates

        head = candidates[: self.top_n]
        tail = candidates[self.top_n :]
        docs = []
        for candidate in head:
            product = products_by_sku.get(candidate.sku)
            docs.append(product_document(product) if product else "")

        try:
            scores = [float(score) for score in self.model.predict([(query, doc) for doc in docs])]
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"
            self.status = "unavailable"
            return candidates

        low, high = min(scores), max(scores)
        span = high - low
        normalized = [(score - low) / span if span > 0 else 0.0 for score in scores]
        max_rrf = max((candidate.score for candidate in head), default=0.0)

        reranked: list[FusedCandidate] = []
        for candidate, ce_score in zip(head, normalized):
            rrf_norm = candidate.score / max_rrf if max_rrf > 0 else 0.0
            blended = self.alpha * rrf_norm + (1.0 - self.alpha) * ce_score
            reranked.append(
                FusedCandidate(
                    sku=candidate.sku,
                    score=blended,
                    contributions=dict(candidate.contributions),
                    source_ranks=dict(candidate.source_ranks),
                    best_source=candidate.best_source,
                )
            )
        reranked.extend(tail)
        return sorted(reranked, key=lambda item: (-item.score, item.sku))
