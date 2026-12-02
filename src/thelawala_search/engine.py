"""End-to-end hybrid search engine orchestration."""

from __future__ import annotations

import copy
import logging
import time
from pathlib import Path
from typing import Any, Optional

from .bm25_retriever import BM25Retriever
from .catalog import build_vocabulary
from .character_retriever import CharacterRetriever
from .config import load_config, resolve_path
from .data_loader import CatalogData, load_catalog
from .fusion import reciprocal_rank_fusion
from .fuzzy_retriever import FuzzyRetriever
from .log_signals import LogSignals
from .metadata_retriever import MetadataRetriever
from .models import SearchFilters, SearchResponse
from .query_parser import QueryParser
from .ranker import BusinessRanker
from .reranker import CrossEncoderReranker
from .semantic_retriever import SemanticRetriever
from .synonym_manager import SynonymManager

logger = logging.getLogger(__name__)


class SearchEngine:
    def __init__(
        self,
        config: dict[str, Any],
        catalog: CatalogData,
        synonyms: SynonymManager,
        parser: QueryParser,
        bm25: BM25Retriever,
        character: CharacterRetriever,
        fuzzy: FuzzyRetriever,
        semantic: SemanticRetriever,
        metadata: MetadataRetriever,
        ranker: BusinessRanker,
        reranker: CrossEncoderReranker,
    ) -> None:
        self.config = config
        self.catalog = catalog
        self.synonyms = synonyms
        self.parser = parser
        self.bm25 = bm25
        self.character = character
        self.fuzzy = fuzzy
        self.semantic = semantic
        self.metadata = metadata
        self.ranker = ranker
        self.reranker = reranker
        self.products_by_sku = catalog.by_sku

    @classmethod
    def from_config(
        cls,
        config_path: str | Path | None = None,
        project_root: str | Path | None = None,
        semantic: bool | None = None,
        build_semantic: bool = True,
        overrides: dict[str, Any] | None = None,
    ) -> "SearchEngine":
        config = load_config(config_path, project_root=project_root)
        config = copy.deepcopy(config)

        if overrides:
            config = _merge_override(config, overrides)
        if semantic is not None:
            config["retrieval"]["semantic"]["enabled"] = bool(semantic)

        data_dir = Path(config["data_dir_path"])
        artifacts_dir = Path(config["artifacts_dir_path"])
        artifacts_dir.mkdir(parents=True, exist_ok=True)

        catalog = load_catalog(data_dir, config)
        vocabulary = build_vocabulary(
            catalog.products,
            extra_terms=[
                term
                for terms in (load_synonym_terms(Path(config["_project_root"]) / "configs" / "synonyms.yaml"))
                for term in terms
            ],
        )
        synonyms = SynonymManager(
            catalog.products,
            catalog.brands,
            catalog.categories,
            Path(config["_project_root"]) / "configs" / "synonyms.yaml",
            vocabulary,
        )
        parser = QueryParser(synonyms)

        bm25 = BM25Retriever(catalog.products, config)
        character = CharacterRetriever(catalog.products, config)
        fuzzy = FuzzyRetriever(catalog.products, config)
        metadata = MetadataRetriever(catalog.products, config)
        semantic_retriever = SemanticRetriever(catalog.products, config, artifacts_dir)
        if build_semantic:
            semantic_retriever.build()

        log_signals = LogSignals.from_events(catalog.events)
        ranker = BusinessRanker(config, log_signals)
        reranker = CrossEncoderReranker(config)

        return cls(
            config=config,
            catalog=catalog,
            synonyms=synonyms,
            parser=parser,
            bm25=bm25,
            character=character,
            fuzzy=fuzzy,
            semantic=semantic_retriever,
            metadata=metadata,
            ranker=ranker,
            reranker=reranker,
        )

    @property
    def retriever_status(self) -> dict[str, Any]:
        return {
            "bm25": "enabled" if self.bm25.enabled else "disabled",
            "character": "enabled" if self.character.enabled else "disabled",
            "fuzzy": "enabled" if self.fuzzy.enabled else "disabled",
            "metadata": "enabled" if self.metadata.enabled else "disabled",
            "semantic": self.semantic.status,
            "semantic_error": self.semantic.error,
            "reranker": self.reranker.status,
        }

    def search(
        self,
        query: str,
        top_k: int | None = None,
        offset: int = 0,
        filters: SearchFilters | None = None,
    ) -> SearchResponse:
        started = time.perf_counter()
        max_length = int(self.config.get("search", {}).get("max_query_length", 200))
        raw_query = str(query or "").strip()
        truncated = len(raw_query) > max_length
        if truncated:
            raw_query = raw_query[:max_length]

        parsed = self.parser.parse(raw_query)
        if truncated:
            parsed.warnings.append(f"query truncated to {max_length} characters")

        search_cfg = self.config.get("search", {})
        top_k = int(top_k or search_cfg.get("top_k", 10))
        top_k = max(0, min(top_k, int(search_cfg.get("max_top_k", 200))))
        offset = max(0, int(offset))
        depth = int(self.config.get("retrieval", {}).get("candidate_depth", 100))

        # A query with no recognizable grocery intent should not return
        # coincidental character-ngram matches.
        if parsed.confidence < 0.2 and not (parsed.brands or parsed.categories or parsed.size):
            latency_ms = (time.perf_counter() - started) * 1000.0
            return SearchResponse(
                query=query,
                parsed=parsed,
                results=[],
                latency_ms=latency_ms,
                diagnostics={
                    "candidate_counts": {
                        "bm25": 0,
                        "character": 0,
                        "semantic": 0,
                        "metadata": 0,
                        "fuzzy": 0,
                    },
                    "fused_candidates": 0,
                    "result_count": 0,
                    "total_eligible": 0,
                    "offset": offset,
                    "facets": {},
                    "filters": filters.to_dict() if filters else {},
                    "retriever_status": self.retriever_status,
                    "constraint_violations": [],
                    "parsed_warnings": list(parsed.warnings),
                    "no_results_reason": "no recognizable grocery intent",
                },
            )

        ranked_lists: dict[str, list] = {}
        ranked_lists["bm25"] = self.bm25.retrieve(parsed, depth)
        ranked_lists["character"] = self.character.retrieve(parsed, depth)
        ranked_lists["semantic"] = self.semantic.retrieve(parsed, depth)
        ranked_lists["metadata"] = self.metadata.retrieve(parsed, depth)

        shortlist: set[str] = set()
        for source in ("bm25", "character", "semantic", "metadata"):
            shortlist.update(candidate.sku for candidate in ranked_lists[source])
        ranked_lists["fuzzy"] = self.fuzzy.retrieve(
            parsed,
            depth,
            candidate_skus=shortlist if shortlist else None,
        )

        fusion_cfg = self.config.get("fusion", {})
        fused = reciprocal_rank_fusion(
            ranked_lists,
            k=int(fusion_cfg.get("k", 60)),
            weights=dict(fusion_cfg.get("weights", {})),
        )
        fused = self.reranker.rerank(parsed.raw, fused, self.products_by_sku)
        outcome = self.ranker.rank_with_meta(
            fused,
            parsed,
            self.products_by_sku,
            top_k=top_k,
            offset=offset,
            filters=filters,
        )
        results = outcome.results

        latency_ms = (time.perf_counter() - started) * 1000.0
        diagnostics = {
            "candidate_counts": {source: len(items) for source, items in ranked_lists.items()},
            "fused_candidates": len(fused),
            "result_count": len(results),
            "total_eligible": outcome.total_eligible,
            "offset": offset,
            "facets": outcome.facets,
            "filters": filters.to_dict() if filters else {},
            "retriever_status": self.retriever_status,
            "constraint_violations": list(outcome.violations),
            "parsed_warnings": list(parsed.warnings),
            "data_audit": {
                "products": self.catalog.audit.get("products_loaded"),
                "missing_inventory": self.catalog.audit.get("missing_inventory"),
                "discontinued": self.catalog.audit.get("discontinued"),
            },
        }
        if not results:
            diagnostics["no_results_reason"] = "no eligible products after retrieval/filtering"

        return SearchResponse(
            query=query,
            parsed=parsed,
            results=results,
            latency_ms=latency_ms,
            diagnostics=diagnostics,
        )

    def search_skus(
        self,
        query: str,
        top_k: int | None = None,
        offset: int = 0,
        filters: SearchFilters | None = None,
    ) -> list[str]:
        """Return only the ranked SKU ids for the assignment's simple API."""

        response = self.search(query, top_k=top_k, offset=offset, filters=filters)
        return [result.sku for result in response.results]


def _merge_override(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            base[key] = _merge_override(base[key], value)
        else:
            base[key] = value
    return base


def load_synonym_terms(path: Path) -> list[str]:
    if not path.exists():
        return []
    try:
        import yaml

        with path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        terms: list[str] = []
        for values in (data.get("concepts") or {}).values():
            terms.extend(str(value) for value in values)
        return terms
    except Exception:
        return []
