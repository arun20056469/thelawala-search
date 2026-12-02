"""Storefront-facing search service built on top of :class:`SearchEngine`.

The engine is intentionally retrieval/ranking focused.  This module adds the
things a portal needs: browsing an empty query, pagination, storefront filters,
facets, typeahead suggestions and product-detail responses.  It is still a
single-process reference service, but the contract is deliberately API-shaped
so it can be placed behind a real gateway, cache or search cluster later.
"""

from __future__ import annotations

import math
import threading
import time
from collections import Counter, OrderedDict
from typing import Any, Iterable

from rapidfuzz import fuzz

from .engine import SearchEngine
from .models import ParsedQuery, Product, SearchFilters, SearchResult
from .normalization import normalize_text
from .ranker import build_facets, product_matches_filters

SYNTHETIC_DISCLAIMER = (
    "Synthetic catalogue and inventory. This portal is a reference implementation, "
    "not a real Thelawala store or a claim about real customer behaviour."
)

AVAILABILITY_LABELS = {
    "in_stock": "In stock",
    "unknown": "Availability unknown",
    "out_of_stock": "Out of stock",
}

SORT_OPTIONS = {"relevance", "popular", "price_asc", "price_desc", "name_asc"}

CATEGORY_ICONS = {
    "Atta & Flour": "🌾",
    "Beverages": "🧃",
    "Dairy & Eggs": "🥛",
    "Fruits & Vegetables": "🥬",
    "Household Cleaning": "🧼",
    "Oils & Ghee": "🫗",
    "Packaged Foods": "🍜",
    "Personal Care": "🧴",
    "Rice & Dal": "🍚",
    "Snacks & Biscuits": "🍪",
    "Spices & Masala": "🌶️",
}


class SearchService:
    def __init__(self, engine: SearchEngine) -> None:
        self.engine = engine
        self.config = engine.config
        self.catalog = engine.catalog
        self._suggest_cache: OrderedDict[tuple[str, int], dict[str, Any]] = OrderedDict()
        self._cache_lock = threading.Lock()
        self._query_suggestions = self._build_query_suggestions()
        self._categories = self._build_categories()

    # ------------------------------------------------------------------
    # Search and browse
    # ------------------------------------------------------------------
    def search(
        self,
        query: str = "",
        page: int = 1,
        page_size: int | None = None,
        categories: Iterable[str] | None = None,
        brands: Iterable[str] | None = None,
        availability: Iterable[str] | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        sort: str = "relevance",
        private_label_only: bool = False,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        search_cfg = self.config.get("search", {})
        default_page_size = int(search_cfg.get("portal_page_size", 24))
        max_page_size = int(search_cfg.get("portal_max_page_size", 60))
        page_size = int(page_size or default_page_size)
        page_size = max(1, min(page_size, max_page_size))
        page = max(1, int(page))
        sort = sort if sort in SORT_OPTIONS else "relevance"

        filters = SearchFilters(
            categories=_clean_values(categories),
            brands=_clean_values(brands),
            availability=_clean_values(availability),
            price_min=min_price,
            price_max=max_price,
            private_label_only=private_label_only,
        )

        raw_query = str(query or "").strip()
        if raw_query:
            cap = int(search_cfg.get("portal_result_cap", 500))
            response = self.engine.search(raw_query, top_k=cap, filters=filters)
            ranked = list(response.results)
            total_eligible = int(response.diagnostics.get("total_eligible", len(ranked)))
            interpreted = response.parsed.to_dict()
            diagnostics = _compact_diagnostics(response.diagnostics)

            # Typeahead-friendly fallback: a partially typed word such as
            # "mil" has low parser confidence even though it is an obvious
            # prefix of "milk".  Only use this after the real hybrid engine
            # has returned nothing, so ranking behaviour and evaluation
            # labels stay untouched for complete queries.
            if not ranked:
                prefix_products = self._prefix_products(
                    raw_query, filters=filters, parsed=response.parsed
                )
                if prefix_products:
                    ranked = prefix_products  # type: ignore[assignment]
                    total_eligible = len(prefix_products)
                    interpreted["warnings"] = [
                        *interpreted.get("warnings", []),
                        "no exact grocery term matched; showing catalogue prefix matches",
                    ]
                    interpreted["fallback"] = "catalogue_prefix"
                    diagnostics["fallback"] = "catalogue_prefix"

            if sort != "relevance":
                if ranked and isinstance(ranked[0], Product):
                    ranked = self._sort_products(ranked, sort)  # type: ignore[assignment]
                else:
                    ranked = self._sort_results(ranked, sort)
            facets = response.diagnostics.get("facets") or build_facets(ranked)
            mode = "search"
            search_latency_ms = float(response.latency_ms)
            truncated = total_eligible > len(ranked)
        else:
            products = [product for product in self.catalog.products if not product.is_discontinued]
            if not bool(self.engine.ranker.business.get("out_of_stock_visible", True)):
                products = [
                    product
                    for product in products
                    if product.availability.value != "out_of_stock"
                ]
            products = [
                product for product in products if product_matches_filters(product, filters)
            ]
            if sort == "relevance":
                sort = "popular"
            products = self._sort_products(products, sort)
            total_eligible = len(products)
            facets = build_facets(products)
            ranked = products  # type: ignore[assignment]
            mode = "browse"
            search_latency_ms = 0.0
            interpreted = {
                "raw": "",
                "normalized": "",
                "tokens": [],
                "language": "en",
                "brands": [],
                "categories": list(filters.categories),
                "price_min": filters.price_min,
                "price_max": filters.price_max,
                "size": None,
                "expanded_terms": [],
                "corrected_terms": [],
                "warnings": [],
                "confidence": 0.0,
            }
            diagnostics = {
                "candidate_counts": {},
                "fused_candidates": 0,
                "retriever_status": self.engine.retriever_status,
                "constraint_violations": [],
                "parsed_warnings": [],
                "data_audit": _data_audit(self.catalog),
            }
            truncated = False

        # The result cap protects a single request from materialising an
        # unbounded ranked list.  Keep the advertised total exact, but only
        # paginate across candidates that were actually returned.
        pagination_total = min(total_eligible, len(ranked)) if mode == "search" else total_eligible
        total_pages = max(1, math.ceil(pagination_total / page_size))
        page = min(page, total_pages)
        start = (page - 1) * page_size
        page_items = list(ranked[start : start + page_size])

        results: list[dict[str, Any]] = []
        for item in page_items:
            if isinstance(item, SearchResult):
                results.append(self._result_card(item))
            else:
                results.append(self._product_card(item))

        latency_ms = (time.perf_counter() - started) * 1000.0
        return {
            "query": raw_query,
            "mode": mode,
            "sort": sort,
            "page": page,
            "page_size": page_size,
            "total": total_eligible,
            "total_pages": total_pages,
            "results": results,
            "facets": facets,
            "interpreted": interpreted,
            "diagnostics": diagnostics,
            "latency_ms": round(latency_ms, 3),
            "search_latency_ms": round(search_latency_ms, 3),
            "truncated": truncated,
            "result_cap": len(ranked) if truncated else None,
            "synthetic": True,
            "disclaimer": SYNTHETIC_DISCLAIMER,
        }

    # ------------------------------------------------------------------
    # Typeahead
    # ------------------------------------------------------------------
    def suggest(self, query: str, limit: int = 6) -> dict[str, Any]:
        started = time.perf_counter()
        raw_query = str(query or "").strip()
        limit = max(1, min(int(limit), 10))
        cache_key = (normalize_text(raw_query), limit)

        with self._cache_lock:
            cached = self._suggest_cache.get(cache_key)
            if cached is not None:
                self._suggest_cache.move_to_end(cache_key)
                payload = dict(cached)
                payload["took_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
                payload["cached"] = True
                return payload

        if not raw_query:
            queries = [item["query"] for item in self._query_suggestions[:limit]]
            payload = {
                "query": "",
                "products": [],
                "queries": queries,
                "categories": self._categories[:limit],
                "total": 0,
                "took_ms": 0.0,
                "cached": False,
            }
        else:
            response = self.engine.search(raw_query, top_k=limit)
            products = [self._result_card(result) for result in response.results[:limit]]
            total = int(response.diagnostics.get("total_eligible", len(products)))
            if not products:
                prefix_products = self._prefix_products(raw_query)
                if prefix_products:
                    products = [
                        self._product_card(product) for product in prefix_products[:limit]
                    ]
                    total = len(prefix_products)
            payload = {
                "query": raw_query,
                "products": products,
                "queries": self._rank_query_suggestions(raw_query, limit=5),
                "categories": self._rank_categories(raw_query, limit=3),
                "total": total,
                "took_ms": round((time.perf_counter() - started) * 1000.0, 3),
                "cached": False,
            }

        with self._cache_lock:
            self._suggest_cache[cache_key] = payload
            self._suggest_cache.move_to_end(cache_key)
            while len(self._suggest_cache) > 512:
                self._suggest_cache.popitem(last=False)
        return dict(payload)

    # ------------------------------------------------------------------
    # Catalogue metadata and product detail
    # ------------------------------------------------------------------
    def meta(self) -> dict[str, Any]:
        app_cfg = self.config.get("app", {})
        audit = self.catalog.audit
        return {
            "app": {
                "title": app_cfg.get("portal_title") or app_cfg.get("title", "Thelawala Groceries"),
                "examples": list(app_cfg.get("examples", [])),
                "api_version": "v1",
            },
            "catalog": {
                "products": len(self.catalog.products),
                "brands": len(self.catalog.brands),
                "categories": len(self.catalog.categories),
                "availability": audit.get("availability", {}),
                "missing_inventory": audit.get("missing_inventory", 0),
                "discontinued": audit.get("discontinued", 0),
                "price_min": audit.get("price_min"),
                "price_max": audit.get("price_max"),
            },
            "categories": self.categories(),
            "brands": [
                {"name": brand}
                for brand in self.catalog.brands
            ],
            "sort_options": [
                {"value": "relevance", "label": "Best match"},
                {"value": "popular", "label": "Popular"},
                {"value": "price_asc", "label": "Price: low to high"},
                {"value": "price_desc", "label": "Price: high to low"},
                {"value": "name_asc", "label": "Name: A to Z"},
            ],
            "availability_labels": AVAILABILITY_LABELS,
            "synthetic": True,
            "disclaimer": SYNTHETIC_DISCLAIMER,
        }

    def categories(self) -> list[dict[str, Any]]:
        return [dict(category) for category in self._categories]

    def product(self, sku: str) -> dict[str, Any] | None:
        product = self.catalog.by_sku.get(str(sku).strip())
        if product is None or product.is_discontinued:
            return None
        payload = product.to_dict()
        payload["pack_size_display"] = product.pack_size.display or product.pack_size.raw
        payload["category_icon"] = _category_icon(product.category)
        payload["price_display"] = _format_price(product.price)
        return payload

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _build_query_suggestions(self) -> list[dict[str, Any]]:
        counts: Counter[str] = Counter()
        display: dict[str, str] = {}
        for event in self.catalog.events:
            raw = str(event.get("query", "")).strip()
            normalized = normalize_text(raw)
            if not normalized:
                continue
            counts[normalized] += 1
            display.setdefault(normalized, raw)

        examples = self.config.get("app", {}).get("examples", [])
        for example in examples:
            raw = str(example).strip()
            normalized = normalize_text(raw)
            if not normalized:
                continue
            counts[normalized] += 1
            display.setdefault(normalized, raw)

        return [
            {"normalized": normalized, "query": display[normalized], "count": count}
            for normalized, count in sorted(
                counts.items(), key=lambda pair: (-pair[1], len(pair[0]), pair[0])
            )
        ]

    def _build_categories(self) -> list[dict[str, Any]]:
        counts: Counter[str] = Counter()
        in_stock: Counter[str] = Counter()
        for product in self.catalog.products:
            if product.is_discontinued:
                continue
            counts[product.category] += 1
            if product.availability.value == "in_stock":
                in_stock[product.category] += 1
        return [
            {
                "name": name,
                "count": counts[name],
                "in_stock": in_stock.get(name, 0),
                "icon": _category_icon(name),
            }
            for name in sorted(counts, key=lambda value: value.lower())
        ]

    def _rank_query_suggestions(self, query: str, limit: int) -> list[str]:
        normalized = normalize_text(query)
        if not normalized:
            return []
        ranked: list[tuple[float, int, str]] = []
        for item in self._query_suggestions:
            candidate = item["normalized"]
            if not candidate:
                continue
            if candidate == normalized:
                score = 120.0
            elif candidate.startswith(normalized):
                score = 105.0 - min(len(candidate), 80) * 0.01
            elif normalized in candidate:
                score = 88.0
            else:
                score = fuzz.WRatio(normalized, candidate) * 0.75
            if score >= 60:
                ranked.append((score, -item["count"], item["query"]))
        ranked.sort(key=lambda row: (-row[0], row[1], row[2].lower()))
        return [row[2] for row in ranked[:limit]]

    def _rank_categories(self, query: str, limit: int) -> list[dict[str, Any]]:
        normalized = normalize_text(query)
        if not normalized:
            return []
        ranked: list[tuple[float, dict[str, Any]]] = []
        for category in self._categories:
            name = normalize_text(category["name"])
            if name == normalized or name.startswith(normalized):
                score = 100.0
            elif normalized in name:
                score = 85.0
            else:
                score = fuzz.WRatio(normalized, name) * 0.7
            if score >= 65:
                ranked.append((score, category))
        ranked.sort(key=lambda row: -row[0])
        return [dict(category) for _score, category in ranked[:limit]]

    def _sort_results(self, results: list[SearchResult], sort: str) -> list[SearchResult]:
        if sort == "price_asc":
            return sorted(results, key=lambda result: (result.price, result.rank))
        if sort == "price_desc":
            return sorted(results, key=lambda result: (-result.price, result.rank))
        if sort == "name_asc":
            return sorted(results, key=lambda result: (result.name.lower(), result.rank))
        if sort == "popular":
            return sorted(
                results,
                key=lambda result: (
                    -self.engine.ranker.log_signals.get_popularity(result.sku),
                    result.rank,
                ),
            )
        return results

    def _sort_products(self, products: list[Product], sort: str) -> list[Product]:
        if sort == "price_asc":
            return sorted(products, key=lambda product: (product.price, product.name.lower()))
        if sort == "price_desc":
            return sorted(products, key=lambda product: (-product.price, product.name.lower()))
        if sort == "name_asc":
            return sorted(products, key=lambda product: (product.name.lower(), product.sku))
        if sort == "popular":
            return sorted(
                products,
                key=lambda product: (
                    -self.engine.ranker.log_signals.get_popularity(product.sku),
                    product.name.lower(),
                ),
            )
        return sorted(products, key=lambda product: product.name.lower())

    def _prefix_products(
        self,
        query: str,
        filters: SearchFilters | None = None,
        parsed: ParsedQuery | None = None,
    ) -> list[Product]:
        """Find catalogue products for an incomplete word such as ``mil``.

        This intentionally runs only after the hybrid engine returns no
        results.  It is a storefront convenience for live typeahead, not a
        replacement for the evaluated retrieval stack.
        """

        normalized = normalize_text(query)
        tokens = [token for token in normalized.split() if len(token) >= 2]
        if not tokens:
            return []

        out_of_stock_visible = bool(
            self.engine.ranker.business.get("out_of_stock_visible", True)
        )
        scored: list[tuple[float, str, str, Product]] = []
        for product in self.catalog.products:
            if product.is_discontinued:
                continue
            if not product_matches_filters(product, filters):
                continue
            if not out_of_stock_visible and product.availability.value == "out_of_stock":
                continue
            if parsed is not None:
                if parsed.price_min is not None and product.price < parsed.price_min:
                    continue
                if parsed.price_max is not None and product.price > parsed.price_max:
                    continue

            name = normalize_text(product.name)
            name_words = name.split()
            brand = normalize_text(product.brand)
            brand_words = brand.split()
            category = normalize_text(product.category)
            category_words = category.split()
            pack = normalize_text(product.pack_size.display or product.pack_size.raw)

            score = 0.0
            for token in tokens:
                if any(word.startswith(token) for word in name_words):
                    score += 8.0
                    if name.startswith(token):
                        score += 2.0
                elif token in name:
                    score += 4.0
                elif len(token) >= 3 and name_words:
                    best = max(fuzz.ratio(token, word) for word in name_words)
                    if best >= 84:
                        score += 2.5 * (best / 100.0)

                if any(word.startswith(token) for word in brand_words):
                    score += 2.2
                if any(word.startswith(token) for word in category_words):
                    score += 1.4
                if token in pack:
                    score += 0.8

            if normalized in name:
                score += 3.0
            if name.startswith(normalized):
                score += 4.0
            if score <= 1.5:
                continue

            if product.availability.value == "in_stock":
                score += 1.2
            elif product.availability.value == "unknown":
                score += 0.2
            else:
                score -= 2.4
            scored.append((score, product.name.lower(), product.sku, product))

        scored.sort(key=lambda item: (-item[0], item[1], item[2]))
        return [item[3] for item in scored]

    def _result_card(self, result: SearchResult) -> dict[str, Any]:
        payload = result.to_dict()
        payload["category_icon"] = _category_icon(result.category)
        payload["price_display"] = _format_price(result.price)
        payload["availability_label"] = AVAILABILITY_LABELS.get(
            result.availability, result.availability
        )
        return payload

    def _product_card(self, product: Product) -> dict[str, Any]:
        return {
            "rank": None,
            "sku": product.sku,
            "name": product.name,
            "brand": product.brand,
            "category": product.category,
            "category_icon": _category_icon(product.category),
            "pack_size": product.pack_size.display or product.pack_size.raw,
            "price": product.price,
            "price_display": _format_price(product.price),
            "price_unit": product.price_unit,
            "availability": product.availability.value,
            "availability_label": AVAILABILITY_LABELS.get(
                product.availability.value, product.availability.value
            ),
            "stock_quantity": product.stock_quantity,
            "restock_date": product.restock_date,
            "score": None,
            "reasons": [],
            "score_breakdown": {},
            "is_private_label": product.is_private_label,
            "status": product.status,
            "stale": product.stale,
        }


def _clean_values(values: Iterable[str] | None) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for value in values or []:
        for part in str(value).split(","):
            item = part.strip()
            if not item:
                continue
            key = item.lower()
            if key in seen:
                continue
            seen.add(key)
            cleaned.append(item)
    return cleaned


def _category_icon(category: str) -> str:
    return CATEGORY_ICONS.get(category, "🛒")


def _format_price(value: float) -> str:
    if float(value).is_integer():
        return f"₹{int(value):,}"
    return f"₹{value:,.2f}"


def _data_audit(catalog) -> dict[str, Any]:
    return {
        "products": catalog.audit.get("products_loaded"),
        "missing_inventory": catalog.audit.get("missing_inventory"),
        "discontinued": catalog.audit.get("discontinued"),
        "stale_inventory": catalog.audit.get("stale_inventory"),
    }


def _compact_diagnostics(diagnostics: dict[str, Any]) -> dict[str, Any]:
    keep = {
        "candidate_counts",
        "fused_candidates",
        "result_count",
        "total_eligible",
        "retriever_status",
        "constraint_violations",
        "parsed_warnings",
        "no_results_reason",
        "data_audit",
        "filters",
    }
    return {key: value for key, value in diagnostics.items() if key in keep}
