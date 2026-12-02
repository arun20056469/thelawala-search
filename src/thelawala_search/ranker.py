"""Business-aware ranking and hard-constraint enforcement."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Iterable

from .log_signals import LogSignals
from .models import (
    Availability,
    FusedCandidate,
    ParsedQuery,
    Product,
    SearchFilters,
    SearchResult,
)
from .normalization import normalize_text, pack_size_match


@dataclass
class RankingOutcome:
    """Ranked page plus the metadata a storefront/API needs for pagination."""

    results: list[SearchResult]
    violations: list[str] = field(default_factory=list)
    total_eligible: int = 0
    facets: dict[str, Any] = field(default_factory=dict)


def product_matches_filters(product: Product, filters: SearchFilters | None) -> bool:
    """Return whether a product passes explicit storefront filters.

    Discontinued products are handled by the ranker, not here, so browse and
    text search can share the same filter semantics without accidentally
    reviving a discontinued item.
    """

    if filters is None or filters.is_empty():
        return True

    if filters.categories:
        requested = {normalize_text(category) for category in filters.categories}
        if normalize_text(product.category) not in requested:
            return False

    if filters.brands:
        requested = {normalize_text(brand) for brand in filters.brands}
        if normalize_text(product.brand) not in requested:
            return False

    if filters.availability and product.availability.value not in set(filters.availability):
        return False

    if filters.private_label_only and not product.is_private_label:
        return False

    if filters.price_min is not None and product.price < float(filters.price_min):
        return False
    if filters.price_max is not None and product.price > float(filters.price_max):
        return False
    return True


def build_facets(items: Iterable[Product | SearchResult]) -> dict[str, Any]:
    """Build lightweight facet counts for the storefront filter rail."""

    materialized = list(items)
    categories = Counter(item.category for item in materialized)
    brands = Counter(item.brand for item in materialized)
    availability = Counter(item.availability.value if isinstance(item.availability, Availability) else item.availability for item in materialized)
    prices = [float(item.price) for item in materialized]

    return {
        "categories": [
            {"name": name, "count": count}
            for name, count in sorted(categories.items(), key=lambda pair: (-pair[1], pair[0].lower()))
        ],
        "brands": [
            {"name": name, "count": count}
            for name, count in sorted(brands.items(), key=lambda pair: (-pair[1], pair[0].lower()))
        ],
        "availability": [
            {"value": value, "count": availability.get(value, 0)}
            for value in ("in_stock", "unknown", "out_of_stock")
            if availability.get(value, 0)
        ],
        "price": {
            "min": min(prices) if prices else None,
            "max": max(prices) if prices else None,
        },
    }


class BusinessRanker:
    def __init__(self, config: dict, log_signals: LogSignals | None = None) -> None:
        self.config = config
        self.business = config.get("business", {})
        self.log_signals = log_signals or LogSignals()
        self.last_violations: list[str] = []
        self.last_total_eligible: int = 0
        self.last_facets: dict[str, Any] = {}

    def rank(
        self,
        fused: Iterable[FusedCandidate],
        parsed: ParsedQuery,
        products_by_sku: dict[str, Product],
        top_k: int = 10,
    ) -> list[SearchResult]:
        """Backwards-compatible list-only API used by the CLI and tests."""

        return self.rank_with_meta(
            fused,
            parsed,
            products_by_sku,
            top_k=top_k,
        ).results

    def eligible_skus(
        self,
        parsed: ParsedQuery,
        products_by_sku: dict[str, Product],
        filters: SearchFilters | None = None,
    ) -> set[str]:
        """Return SKUs that can survive the hard filters.

        Candidate generators should not spend their depth budget on products
        that the ranker will discard.  This is especially important for a
        strict price query: the top 100 lexical hits might otherwise contain
        only a handful of products under the requested budget.
        """

        return {
            sku
            for sku, product in products_by_sku.items()
            if self._passes_hard_filters(product, parsed, filters)
        }

    def rank_with_meta(
        self,
        fused: Iterable[FusedCandidate],
        parsed: ParsedQuery,
        products_by_sku: dict[str, Product],
        top_k: int = 10,
        offset: int = 0,
        filters: SearchFilters | None = None,
    ) -> RankingOutcome:
        candidates = list(fused)
        if not candidates:
            self.last_violations = []
            self.last_total_eligible = 0
            self.last_facets = build_facets([])
            return RankingOutcome(
                results=[],
                violations=[],
                total_eligible=0,
                facets=build_facets([]),
            )

        max_fused = max((candidate.score for candidate in candidates), default=0.0)
        ranked: list[tuple[tuple[float, float, str], SearchResult]] = []
        violations: list[str] = []

        for candidate in candidates:
            product = products_by_sku.get(candidate.sku)
            if product is None:
                continue
            if not self._passes_hard_filters(product, parsed, filters):
                continue
            if (
                product.availability == Availability.OUT_OF_STOCK
                and not bool(self.business.get("out_of_stock_visible", True))
            ):
                continue

            base = candidate.score / max_fused if max_fused > 0 else 0.0
            # A coincidental character/fuzzy match should not jump ahead of a
            # relevant out-of-stock or unknown-availability product merely
            # because it happens to be in stock.  The floor is relative to the
            # strongest fused candidate, and is disabled for low-confidence
            # queries where every candidate is weak.
            min_relative = float(self.business.get("min_relative_relevance", 0.0))
            if (
                min_relative > 0
                and len(candidates) >= 5
                and parsed.confidence >= 0.2
                and base < min_relative
            ):
                continue

            breakdown: dict[str, float] = {"base": base}
            reasons: list[str] = []

            if candidate.best_source:
                reasons.append(f"retrieved by {candidate.best_source}")

            brand_boost, brand_reason = self._brand_boost(product, parsed, base)
            breakdown["brand"] = brand_boost
            if brand_reason:
                reasons.append(brand_reason)

            private_boost = self._private_label_boost(product, parsed, base)
            breakdown["private_label"] = private_boost
            if private_boost:
                reasons.append("private-label preference")

            size_boost, size_reason = self._size_boost(product, parsed)
            breakdown["size"] = size_boost
            if size_reason:
                reasons.append(size_reason)

            category_boost, category_reason = self._category_boost(product, parsed)
            breakdown["category"] = category_boost
            if category_reason:
                reasons.append(category_reason)

            penalty, penalty_reason = self._category_rule_penalty(product, parsed)
            breakdown["rule_penalty"] = -penalty
            if penalty_reason:
                reasons.append(penalty_reason)

            intent_boost, intent_reason = self._intent_boost(product, parsed)
            breakdown["intent"] = intent_boost
            if intent_reason:
                reasons.append(intent_reason)

            popularity = float(self.business.get("popularity_boost", 0.05)) * self.log_signals.get_popularity(product.sku)
            affinity = float(self.business.get("affinity_boost", 0.05)) * self.log_signals.get_affinity(
                parsed.normalized, product.sku
            )
            breakdown["popularity"] = popularity
            breakdown["affinity"] = affinity
            if popularity:
                reasons.append("popular with shoppers")
            if affinity:
                reasons.append("previously interacted with this query")

            availability_mode = str(self.business.get("availability_mode", "tier_first"))
            availability_boost = 0.0
            if availability_mode == "score":
                availability_boost = {
                    Availability.IN_STOCK: 0.15,
                    Availability.UNKNOWN: 0.05,
                    Availability.OUT_OF_STOCK: 0.0,
                }[product.availability]
            breakdown["availability"] = availability_boost

            total = (
                base
                + brand_boost
                + private_boost
                + size_boost
                + category_boost
                - penalty
                + intent_boost
                + popularity
                + affinity
                + availability_boost
            )
            breakdown["final"] = total

            availability_reason = self._availability_reason(product)
            if availability_reason:
                reasons.append(availability_reason)
            if product.stale:
                reasons.append("inventory is stale; availability unknown")
            if (
                product.availability == Availability.IN_STOCK
                and product.stock_quantity is not None
                and product.stock_quantity <= 5
            ):
                reasons.append(f"low stock ({product.stock_quantity} left)")

            if parsed.price_max is not None and product.price > parsed.price_max:
                violations.append(f"{product.sku}: price above max")
            if parsed.price_min is not None and product.price < parsed.price_min:
                violations.append(f"{product.sku}: price below min")
            if product.is_discontinued:
                violations.append(f"{product.sku}: discontinued product returned")

            tier = {
                Availability.IN_STOCK: 0,
                Availability.UNKNOWN: 1,
                Availability.OUT_OF_STOCK: 2,
            }[product.availability]
            sort_score = -total
            availability_key = 0 if availability_mode == "score" else tier
            if parsed.price_sort == "asc":
                # "cheap rice" means matching products cheapest first, not the
                # cheapest item in the broad "Rice & Dal" category.  Keep
                # products whose name/aliases match the actual query terms in
                # the first band, then order that band by price.  A product
                # penalised as a different variant (for example, flavoured milk
                # for a plain "milk" query) stays in the later band.
                intent_terms = [normalize_text(term) for term in parsed.retrieval_terms() if term]
                product_text = normalize_text(" ".join([product.name, *product.aliases]))
                name_match = any(term in product_text for term in intent_terms)
                relevance_priority = (
                    0
                    if (not intent_terms or (name_match and penalty <= 0 and intent_boost >= 0))
                    else 1
                )
                category_priority = (
                    0
                    if not parsed.categories or product.category in parsed.categories
                    else 1
                )
                sort_key = (
                    availability_key,
                    relevance_priority,
                    category_priority,
                    float(product.price),
                    sort_score,
                    product.sku,
                )
            else:
                sort_key = (availability_key, 0, 0, 0.0, sort_score, product.sku)
            ranked.append(
                (
                    sort_key,
                    SearchResult(
                        rank=0,
                        sku=product.sku,
                        name=product.name,
                        brand=product.brand,
                        category=product.category,
                        pack_size=product.pack_size.display or product.pack_size.raw,
                        price=product.price,
                        price_unit=product.price_unit,
                        availability=product.availability.value,
                        stock_quantity=product.stock_quantity,
                        restock_date=product.restock_date,
                        score=total,
                        reasons=reasons,
                        score_breakdown=breakdown,
                        is_private_label=product.is_private_label,
                        status=product.status,
                        stale=product.stale,
                    ),
                )
            )

        ranked.sort(key=lambda pair: pair[0])
        all_results = [result for _key, result in ranked]
        start = max(0, int(offset))
        stop = start + max(0, int(top_k))
        results = all_results[start:stop]
        for index, result in enumerate(results, start=start + 1):
            result.rank = index
            if result.availability == "in_stock":
                result.reasons.insert(0, "in stock")
            elif result.availability == "unknown":
                result.reasons.insert(0, "availability unknown")
            else:
                result.reasons.insert(0, "out of stock")

        facets = build_facets(all_results)
        self.last_violations = violations
        self.last_total_eligible = len(all_results)
        self.last_facets = facets
        return RankingOutcome(
            results=results,
            violations=violations,
            total_eligible=len(all_results),
            facets=facets,
        )

    def _passes_hard_filters(
        self,
        product: Product,
        parsed: ParsedQuery,
        filters: SearchFilters | None = None,
    ) -> bool:
        if product.is_discontinued:
            return False
        if not product_matches_filters(product, filters):
            return False
        if bool(self.business.get("hard_price_filter", True)):
            if parsed.price_min is not None and product.price < parsed.price_min:
                return False
            if parsed.price_max is not None and product.price > parsed.price_max:
                return False
        if bool(self.business.get("hard_brand_filter", False)) and parsed.brands:
            if normalize_text(product.brand) not in {normalize_text(brand) for brand in parsed.brands}:
                return False
        if bool(self.business.get("hard_size_filter", False)) and parsed.size and parsed.size.known:
            if self._size_match(product, parsed.size) == "none":
                return False
        return True

    def _brand_boost(self, product: Product, parsed: ParsedQuery, base: float) -> tuple[float, str]:
        if not parsed.brands:
            return 0.0, ""
        product_brand = normalize_text(product.brand)
        exact = float(self.business.get("brand_exact_boost", 0.20))
        partial = float(self.business.get("brand_partial_boost", 0.10))
        for brand in parsed.brands:
            requested = normalize_text(brand)
            if product_brand == requested:
                return exact, "exact brand match"
            if requested and (requested in product_brand or product_brand in requested):
                return partial, "partial brand match"
            if set(requested.split()) & set(product_brand.split()):
                return partial, "partial brand match"
        return 0.0, ""

    def _private_label_boost(self, product: Product, parsed: ParsedQuery, base: float) -> float:
        if parsed.brands or not product.is_private_label:
            return 0.0
        if base < float(self.business.get("private_label_min_relevance", 0.15)):
            return 0.0
        return float(self.business.get("private_label_boost", 0.03))

    def _size_boost(self, product: Product, parsed: ParsedQuery) -> tuple[float, str]:
        if not parsed.size or not parsed.size.known:
            return 0.0, ""
        match = self._size_match(product, parsed.size)
        if match == "exact":
            return float(self.business.get("size_exact_boost", 0.15)), f"exact {parsed.size.display} pack match"
        if match == "close":
            return float(self.business.get("size_close_boost", 0.07)), f"close {parsed.size.display} pack match"
        return 0.0, ""

    def _size_match(self, product: Product, query_size) -> str:
        return pack_size_match(
            product.pack_size,
            query_size,
            tolerance=float(self.business.get("size_close_tolerance", 0.10)),
        )

    def _category_boost(self, product: Product, parsed: ParsedQuery) -> tuple[float, str]:
        if not parsed.categories:
            return 0.0, ""
        if product.category in parsed.categories:
            return float(self.business.get("category_exact_boost", 0.08)), "category match"
        product_terms = set(normalize_text(product.category).replace("&", " ").split())
        for category in parsed.categories:
            if product_terms & set(normalize_text(category).replace("&", " ").split()):
                return float(self.business.get("category_related_boost", 0.04)), "related category"
        return 0.0, ""

    def _intent_boost(self, product: Product, parsed: ParsedQuery) -> tuple[float, str]:
        """Apply explicit positive/negative variant intent rules.

        The rules are deliberately data/config driven: a plain ``milk`` query
        should not accidentally prefer flavoured milk, while ``milk chocolate``
        should surface the flavoured variants.
        """

        query_text = normalize_text(" ".join([parsed.normalized, *parsed.corrected_terms]))
        product_text = normalize_text(
            " ".join([product.name, product.brand, product.description, *product.aliases])
        )
        for rule in self.business.get("intent_rules", []) or []:
            query_terms = [normalize_text(term) for term in rule.get("query_terms", [])]
            if not any(term and term in query_text for term in query_terms):
                continue
            product_terms = [normalize_text(term) for term in rule.get("product_terms", [])]
            if any(term and term in product_text for term in product_terms):
                return float(rule.get("boost", 0.0)), str(
                    rule.get("reason", "requested product variant matched")
                )
            mismatch_terms = [normalize_text(term) for term in rule.get("mismatch_terms", [])]
            if any(term and term in product_text for term in mismatch_terms):
                return -float(rule.get("mismatch_penalty", 0.0)), (
                    "different product variant than requested"
                )
        return 0.0, ""

    def _category_rule_penalty(self, product: Product, parsed: ParsedQuery) -> tuple[float, str]:
        query_text = normalize_text(" ".join([parsed.raw, *parsed.corrected_terms]))
        product_name = normalize_text(product.name)
        for rule in self.business.get("category_rules", []) or []:
            query_terms = [normalize_text(term) for term in rule.get("query_terms", [])]
            product_terms = [normalize_text(term) for term in rule.get("product_terms", [])]
            unless_terms = [normalize_text(term) for term in rule.get("unless_query_terms", [])]
            if not any(term in query_text for term in query_terms):
                continue
            if any(term in query_text for term in unless_terms):
                continue
            if any(term in product_name for term in product_terms):
                return float(rule.get("penalty", 0.0)), "specific-product preference applied"
        return 0.0, ""

    @staticmethod
    def _availability_reason(product: Product) -> str:
        if product.availability == Availability.IN_STOCK:
            return ""
        if product.availability == Availability.OUT_OF_STOCK:
            if product.restock_date:
                return f"out of stock; restock {product.restock_date}"
            return "out of stock"
        return "inventory unknown"
