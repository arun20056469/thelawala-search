"""Reciprocal Rank Fusion of independent retrieval lists."""

from __future__ import annotations

from typing import Iterable

from .models import Candidate, FusedCandidate


def reciprocal_rank_fusion(
    ranked_lists: dict[str, Iterable[Candidate]],
    k: int = 60,
    weights: dict[str, float] | None = None,
) -> list[FusedCandidate]:
    weights = weights or {}
    fused: dict[str, FusedCandidate] = {}

    for source, candidates in ranked_lists.items():
        weight = float(weights.get(source, 1.0))
        if weight <= 0:
            continue
        seen_in_source: set[str] = set()
        for rank, candidate in enumerate(candidates, start=1):
            if candidate.sku in seen_in_source:
                continue
            seen_in_source.add(candidate.sku)
            contribution = weight / float(k + rank)
            item = fused.get(candidate.sku)
            if item is None:
                item = FusedCandidate(sku=candidate.sku, score=0.0)
                fused[candidate.sku] = item
            item.score += contribution
            item.contributions[source] = item.contributions.get(source, 0.0) + contribution
            item.source_ranks[source] = rank

    for item in fused.values():
        if item.contributions:
            item.best_source = max(item.contributions.items(), key=lambda pair: pair[1])[0]

    return sorted(fused.values(), key=lambda item: (-item.score, item.sku))
