"""Historical query/click/purchase signals with position-bias correction."""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Iterable

from .normalization import normalize_text


@dataclass
class LogSignals:
    popularity: dict[str, float] = field(default_factory=dict)
    affinity: dict[str, dict[str, float]] = field(default_factory=dict)
    stats: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_events(cls, events: Iterable[dict[str, Any]]) -> "LogSignals":
        raw_popularity: dict[str, float] = defaultdict(float)
        raw_affinity: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        event_count = 0

        for event in events:
            event_count += 1
            query = normalize_text(event.get("query", ""))
            results = list(event.get("result_skus") or [])
            clicked = event.get("clicked_sku")
            purchased = event.get("purchased_sku")
            event_type = str(event.get("event_type", ""))

            if clicked:
                position = results.index(clicked) if clicked in results else 0
                discount = 1.0 / math.log2(position + 2.0)
                weight = 2.0 if event_type == "purchase" or purchased == clicked else 1.0
                raw_popularity[clicked] += weight * discount
                if query:
                    raw_affinity[query][clicked] += weight * discount

            if purchased and purchased != clicked:
                position = results.index(purchased) if purchased in results else 0
                discount = 1.0 / math.log2(position + 2.0)
                raw_popularity[purchased] += 2.0 * discount
                if query:
                    raw_affinity[query][purchased] += 2.0 * discount

        max_popularity = max(raw_popularity.values(), default=0.0)
        popularity = {
            sku: (math.log1p(value) / math.log1p(max_popularity) if max_popularity > 0 else 0.0)
            for sku, value in raw_popularity.items()
        }

        affinity: dict[str, dict[str, float]] = {}
        for query, sku_values in raw_affinity.items():
            max_value = max(sku_values.values(), default=0.0)
            affinity[query] = {
                sku: (value / max_value if max_value > 0 else 0.0)
                for sku, value in sku_values.items()
            }

        return cls(
            popularity=popularity,
            affinity=affinity,
            stats={
                "events": event_count,
                "skus_with_popularity": len(popularity),
                "queries_with_affinity": len(affinity),
            },
        )

    def get_popularity(self, sku: str) -> float:
        return float(self.popularity.get(sku, 0.0))

    def get_affinity(self, query: str, sku: str) -> float:
        return float(self.affinity.get(normalize_text(query), {}).get(sku, 0.0))
