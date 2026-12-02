"""Configuration loading with sensible project defaults."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

DEFAULT_CONFIG: dict[str, Any] = {
    "project": {
        "name": "Thelawala Grocery Search",
        "data_dir": "data/raw",
        "artifacts_dir": "artifacts",
    },
    "data": {
        "catalog_file": "catalog.csv",
        "inventory_file": "inventory.csv",
        "search_log_file": "search_log.jsonl",
        "stale_inventory_days": 14,
    },
    "retrieval": {
        "candidate_depth": 100,
        "bm25": {
            "enabled": True,
            "k1": 1.5,
            "b": 0.75,
            "field_weights": {
                "name": 3.0,
                "brand": 2.0,
                "aliases": 2.0,
                "category": 1.0,
                "description": 1.0,
            },
        },
        "semantic": {
            "enabled": "auto",
            "model_name": "intfloat/multilingual-e5-small",
            "fallback_model": None,
            "query_prefix": "query: ",
            "passage_prefix": "passage: ",
            "batch_size": 32,
            "cache_file": "semantic_e5_small.npz",
        },
        "character": {
            "enabled": True,
            "ngram_min": 2,
            "ngram_max": 5,
            "max_features": 200000,
            "sublinear_tf": True,
        },
        "fuzzy": {
            "enabled": True,
            "scorer": "WRatio",
            "score_cutoff": 70,
            "limit": 50,
            "restrict_to_shortlist": True,
            "shortlist_size": 200,
        },
        "metadata": {"enabled": True},
    },
    "fusion": {
        "method": "rrf",
        "k": 60,
        "weights": {
            "bm25": 1.0,
            "semantic": 1.0,
            "character": 0.8,
            "fuzzy": 0.5,
            "metadata": 0.6,
        },
    },
    "reranker": {
        "enabled": False,
        "model_name": "BAAI/bge-reranker-base",
        "top_n": 30,
        "alpha": 0.7,
    },
    "business": {
        "hard_price_filter": True,
        "hard_brand_filter": False,
        "hard_size_filter": False,
        "brand_exact_boost": 0.20,
        "brand_partial_boost": 0.10,
        "private_label_boost": 0.03,
        "private_label_min_relevance": 0.15,
        "size_exact_boost": 0.15,
        "size_close_boost": 0.07,
        "size_close_tolerance": 0.10,
        "category_exact_boost": 0.08,
        "category_related_boost": 0.04,
        "popularity_boost": 0.05,
        "affinity_boost": 0.05,
        "availability_mode": "tier_first",
        "out_of_stock_visible": True,
        "min_relative_relevance": 0.35,
        "category_rules": [],
        "intent_rules": [],
    },
    "search": {
        "top_k": 10,
        "max_top_k": 500,
        "max_query_length": 200,
        "portal_page_size": 24,
        "portal_max_page_size": 60,
        "portal_result_cap": 500,
    },
    "app": {
        "title": "Thelawala Grocery Search",
        "portal_title": "Thelawala Groceries",
        "examples": ["paalu", "godavari milk", "oil under 200", "atta 5kg"],
    },
    "evaluation": {
        "queries_file": "queries.jsonl",
        "judgments_file": "relevance_judgments.jsonl",
        "split": "test",
        "top_k": 10,
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def find_project_root(start: Path | None = None) -> Path:
    """Find the nearest ancestor containing configs/search_config.yaml."""
    current = (start or Path(__file__)).resolve()
    if current.is_file():
        current = current.parent
    for candidate in [current, *current.parents]:
        if (candidate / "configs" / "search_config.yaml").exists():
            return candidate
    # src/thelawala_search/config.py -> project root is parents[2]
    return Path(__file__).resolve().parents[2]


def load_config(path: str | Path | None = None, project_root: str | Path | None = None) -> dict[str, Any]:
    root = Path(project_root).resolve() if project_root else find_project_root()
    config_path = Path(path) if path else root / "configs" / "search_config.yaml"
    if not config_path.is_absolute():
        config_path = root / config_path

    loaded: dict[str, Any] = {}
    if config_path.exists():
        with config_path.open("r", encoding="utf-8") as handle:
            loaded = yaml.safe_load(handle) or {}

    config = _deep_merge(DEFAULT_CONFIG, loaded)

    # Optional separate business rules file.
    rules_path = config_path.parent / "business_rules.yaml"
    if rules_path.exists():
        with rules_path.open("r", encoding="utf-8") as handle:
            rules = yaml.safe_load(handle) or {}
        if "category_rules" in rules:
            config["business"]["category_rules"] = rules["category_rules"]
        if "intent_rules" in rules:
            config["business"]["intent_rules"] = rules["intent_rules"]

    config["_project_root"] = str(root)
    config["_config_path"] = str(config_path)
    config["data_dir_path"] = str(root / config["project"]["data_dir"])
    config["artifacts_dir_path"] = str(root / config["project"]["artifacts_dir"])
    return config


def resolve_path(config: dict[str, Any], path: str | Path) -> Path:
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate
    return Path(config["_project_root"]) / candidate
