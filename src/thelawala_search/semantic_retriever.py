"""Multilingual dense retrieval using sentence-transformers/E5."""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Iterable, Optional

import numpy as np

from .catalog import product_document
from .models import Candidate, ParsedQuery, Product

logger = logging.getLogger(__name__)


class SemanticRetriever:
    source = "semantic"

    def __init__(self, products: Iterable[Product], config: dict, artifacts_dir: str | Path) -> None:
        self.products = list(products)
        self.skus = [product.sku for product in self.products]
        self.config = config
        sem_cfg = config.get("retrieval", {}).get("semantic", {})
        self.setting = sem_cfg.get("enabled", "auto")
        self.enabled = self.setting is not False
        self.model_name = str(sem_cfg.get("model_name", "intfloat/multilingual-e5-small"))
        self.query_prefix = str(sem_cfg.get("query_prefix", "query: "))
        self.passage_prefix = str(sem_cfg.get("passage_prefix", "passage: "))
        self.batch_size = int(sem_cfg.get("batch_size", 32))
        self.cache_file = str(sem_cfg.get("cache_file", "semantic_e5_small.npz"))
        self.artifacts_dir = Path(artifacts_dir)
        self.cache_path = self.artifacts_dir / self.cache_file
        self.metadata_path = self.artifacts_dir / f"{self.cache_file}.json"

        self.model = None
        self.vectors: Optional[np.ndarray] = None
        self.vector_skus: list[str] = []
        self.status = "not_built"
        self.error: Optional[str] = None
        self.data_hash = self._data_hash()

    def _data_hash(self) -> str:
        digest = hashlib.sha256()
        for product in self.products:
            digest.update(product.sku.encode("utf-8"))
            digest.update(product_document(product).encode("utf-8"))
        return digest.hexdigest()

    def _load_model(self) -> bool:
        if self.model is not None:
            return True
        try:
            from sentence_transformers import SentenceTransformer

            self.model = SentenceTransformer(self.model_name, device="cpu")
            return True
        except Exception as exc:  # model download or runtime failure
            self.error = f"{type(exc).__name__}: {exc}"
            logger.warning("Semantic retriever unavailable: %s", self.error)
            self.status = "unavailable"
            return False

    def _cache_matches(self) -> bool:
        if not self.cache_path.exists() or not self.metadata_path.exists():
            return False
        try:
            with self.metadata_path.open("r", encoding="utf-8") as handle:
                metadata = json.load(handle)
            return (
                metadata.get("model_name") == self.model_name
                and metadata.get("data_hash") == self.data_hash
                and int(metadata.get("count", -1)) == len(self.products)
            )
        except Exception:
            return False

    def _load_cache(self) -> bool:
        try:
            with np.load(self.cache_path, allow_pickle=False) as data:
                vectors = np.asarray(data["vectors"], dtype=np.float32)
                skus = [str(value) for value in data["skus"].tolist()]
            if vectors.shape[0] != len(self.products) or skus != self.skus:
                return False
            self.vectors = vectors
            self.vector_skus = skus
            return True
        except Exception as exc:
            logger.warning("Could not load semantic cache: %s", exc)
            return False

    def _save_cache(self) -> None:
        if self.vectors is None:
            return
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            self.cache_path,
            vectors=self.vectors.astype(np.float32),
            skus=np.asarray(self.vector_skus),
        )
        with self.metadata_path.open("w", encoding="utf-8") as handle:
            json.dump(
                {
                    "model_name": self.model_name,
                    "data_hash": self.data_hash,
                    "count": len(self.products),
                    "dimension": int(self.vectors.shape[1]) if self.vectors.ndim == 2 else None,
                },
                handle,
                indent=2,
            )

    def build(self, force: bool = False) -> None:
        if not self.enabled:
            self.status = "disabled"
            return
        if not self.products:
            self.status = "disabled"
            return

        if not force and self._cache_matches() and self._load_cache():
            if not self._load_model():
                return
            self.status = "cached"
            return

        if not self._load_model():
            return

        assert self.model is not None
        documents = [self.passage_prefix + product_document(product) for product in self.products]
        try:
            vectors = self.model.encode(
                documents,
                batch_size=self.batch_size,
                show_progress_bar=False,
                convert_to_numpy=True,
                normalize_embeddings=True,
            )
            self.vectors = np.asarray(vectors, dtype=np.float32)
            self.vector_skus = list(self.skus)
            self._save_cache()
            self.status = "built"
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"
            logger.warning("Semantic encoding failed: %s", self.error)
            self.status = "unavailable"
            self.vectors = None

    def retrieve(
        self,
        parsed: ParsedQuery,
        depth: int = 100,
        candidate_skus: Optional[set[str]] = None,
    ) -> list[Candidate]:
        if self.model is None or self.vectors is None:
            return []
        query_text = parsed.retrieval_text() or parsed.normalized
        if not query_text.strip():
            return []
        try:
            query_vector = self.model.encode(
                [self.query_prefix + query_text],
                show_progress_bar=False,
                convert_to_numpy=True,
                normalize_embeddings=True,
            )[0]
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"
            self.status = "unavailable"
            return []

        scores = np.asarray(self.vectors @ query_vector, dtype=float)
        order = np.argsort(-scores, kind="stable")
        results: list[Candidate] = []
        for rank, index in enumerate(order, start=1):
            score = float(scores[int(index)])
            if score <= 0:
                break
            sku = self.vector_skus[int(index)]
            if candidate_skus is not None and sku not in candidate_skus:
                continue
            results.append(Candidate(sku=sku, score=score, source=self.source, rank=rank, raw_score=score))
            if len(results) >= depth:
                break
        return results
