"""Character n-gram TF-IDF retrieval for spelling variants and partial words."""

from __future__ import annotations

from typing import Iterable, Optional

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from .catalog import product_document
from .models import Candidate, ParsedQuery, Product


class CharacterRetriever:
    source = "character"

    def __init__(self, products: Iterable[Product], config: dict) -> None:
        self.products = list(products)
        self.skus = [product.sku for product in self.products]
        char_cfg = config.get("retrieval", {}).get("character", {})
        self.enabled = bool(char_cfg.get("enabled", True))
        self.vectorizer = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(
                int(char_cfg.get("ngram_min", 2)),
                int(char_cfg.get("ngram_max", 5)),
            ),
            max_features=int(char_cfg.get("max_features", 200000)),
            sublinear_tf=bool(char_cfg.get("sublinear_tf", True)),
            lowercase=True,
        )
        self.matrix = None
        if self.enabled and self.products:
            documents = [product_document(product) for product in self.products]
            self.matrix = self.vectorizer.fit_transform(documents)

    def retrieve(
        self,
        parsed: ParsedQuery,
        depth: int = 100,
        candidate_skus: Optional[set[str]] = None,
    ) -> list[Candidate]:
        if not self.enabled or self.matrix is None:
            return []
        query_text = parsed.retrieval_text() or parsed.normalized
        if not query_text.strip():
            return []
        query_vector = self.vectorizer.transform([query_text])
        scores = (self.matrix @ query_vector.T).toarray().ravel()
        order = np.argsort(-scores, kind="stable")
        results: list[Candidate] = []
        for rank, index in enumerate(order, start=1):
            score = float(scores[int(index)])
            if score <= 0:
                break
            sku = self.skus[int(index)]
            if candidate_skus is not None and sku not in candidate_skus:
                continue
            results.append(Candidate(sku=sku, score=score, source=self.source, rank=rank, raw_score=score))
            if len(results) >= depth:
                break
        return results
