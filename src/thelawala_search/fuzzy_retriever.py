"""RapidFuzz retrieval for typos and close string matches."""

from __future__ import annotations

from collections import defaultdict
from typing import Iterable, Optional

from rapidfuzz import fuzz, process

from .models import Candidate, ParsedQuery, Product
from .normalization import normalize_text

_SCORERS = {
    "WRatio": fuzz.WRatio,
    "ratio": fuzz.ratio,
    "partial_ratio": fuzz.partial_ratio,
    "token_set_ratio": fuzz.token_set_ratio,
    "token_sort_ratio": fuzz.token_sort_ratio,
}


class FuzzyRetriever:
    source = "fuzzy"

    def __init__(self, products: Iterable[Product], config: dict) -> None:
        self.products = list(products)
        fuzzy_cfg = config.get("retrieval", {}).get("fuzzy", {})
        self.enabled = bool(fuzzy_cfg.get("enabled", True))
        self.scorer = _SCORERS.get(str(fuzzy_cfg.get("scorer", "WRatio")), fuzz.WRatio)
        self.score_cutoff = float(fuzzy_cfg.get("score_cutoff", 70))
        self.limit = int(fuzzy_cfg.get("limit", 50))
        self.restrict_to_shortlist = bool(fuzzy_cfg.get("restrict_to_shortlist", True))

        self.choices: list[str] = []
        self.choice_skus: list[str] = []
        self.sku_choices: dict[str, list[int]] = defaultdict(list)
        for product in self.products:
            texts = {
                normalize_text(product.name),
                normalize_text(f"{product.name} {product.brand}"),
                normalize_text(product.brand),
                *[normalize_text(alias) for alias in product.aliases],
            }
            for text in texts:
                if not text:
                    continue
                index = len(self.choices)
                self.choices.append(text)
                self.choice_skus.append(product.sku)
                self.sku_choices[product.sku].append(index)

    def retrieve(
        self,
        parsed: ParsedQuery,
        depth: int = 100,
        candidate_skus: Optional[set[str]] = None,
    ) -> list[Candidate]:
        if not self.enabled or not self.choices:
            return []
        query_text = parsed.retrieval_text() or parsed.normalized
        if not query_text.strip():
            return []

        restrict = (
            self.restrict_to_shortlist
            and candidate_skus is not None
            and len(candidate_skus) < len(self.products)
        )
        if restrict:
            indices = [index for sku in candidate_skus for index in self.sku_choices.get(sku, ())]
            choices = [self.choices[index] for index in indices]
        else:
            indices = list(range(len(self.choices)))
            choices = self.choices

        matches = process.extract(
            query_text,
            choices,
            scorer=self.scorer,
            limit=max(depth * 3, self.limit),
            score_cutoff=self.score_cutoff,
        )

        best: dict[str, float] = {}
        for _choice, score, local_index in matches:
            sku = self.choice_skus[indices[int(local_index)]]
            if score > best.get(sku, -1.0):
                best[sku] = float(score)

        ordered = sorted(best.items(), key=lambda item: (-item[1], item[0]))
        return [
            Candidate(sku=sku, score=score, source=self.source, rank=rank, raw_score=score)
            for rank, (sku, score) in enumerate(ordered[:depth], start=1)
        ]
