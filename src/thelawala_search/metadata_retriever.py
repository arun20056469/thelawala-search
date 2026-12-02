"""Metadata/structured retrieval for size-only, brand-only and category-only queries."""

from __future__ import annotations

from typing import Iterable, Optional

from .models import Candidate, ParsedQuery, Product
from .normalization import pack_size_match


class MetadataRetriever:
    """Return candidates that satisfy explicit structured constraints.

    Text retrievers cannot retrieve a query such as ``sachet`` or ``1 pc``
    because it has no lexical product terms.  This source fills that gap and
    also tops up size-constrained queries with products whose pack size matches
    even when the product name does not contain the size string.
    """

    source = "metadata"

    def __init__(self, products: Iterable[Product], config: dict) -> None:
        self.products = list(products)
        cfg = config.get("retrieval", {}).get("metadata", {})
        self.enabled = bool(cfg.get("enabled", True))
        self.tolerance = float(config.get("business", {}).get("size_close_tolerance", 0.10))

    def retrieve(
        self,
        parsed: ParsedQuery,
        depth: int = 100,
        candidate_skus: Optional[set[str]] = None,
    ) -> list[Candidate]:
        if not self.enabled:
            return []
        if parsed.size is None and (parsed.tokens or not (parsed.brands or parsed.categories)):
            return []

        results: list[tuple[float, float, str]] = []
        for product in self.products:
            if product.is_discontinued:
                continue
            if parsed.brands and product.brand not in parsed.brands:
                continue
            if parsed.categories and product.category not in parsed.categories:
                continue
            if parsed.price_min is not None and product.price < parsed.price_min:
                continue
            if parsed.price_max is not None and product.price > parsed.price_max:
                continue
            if candidate_skus is not None and product.sku not in candidate_skus:
                continue

            if parsed.size is not None:
                match = pack_size_match(product.pack_size, parsed.size, tolerance=self.tolerance)
                if match == "none":
                    continue
                score = 1.0 if match == "exact" else 0.8
            else:
                score = 0.6
            results.append((score, product.price, product.sku))

        results.sort(key=lambda item: (-item[0], item[1], item[2]))
        return [
            Candidate(sku=sku, score=score, source=self.source, rank=rank, raw_score=score)
            for rank, (score, _price, sku) in enumerate(results[:depth], start=1)
        ]
