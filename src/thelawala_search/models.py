"""Core data models used across the search engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class Availability(str, Enum):
    IN_STOCK = "in_stock"
    OUT_OF_STOCK = "out_of_stock"
    UNKNOWN = "unknown"


@dataclass
class PackSize:
    """A normalized pack size.

    quantity is expressed in base units: g for mass, ml for volume,
    pcs for count.  unknown sizes have quantity=None and unit='unknown'.
    """

    raw: str
    quantity: Optional[float] = None
    unit: str = "unknown"
    pack_count: int = 1
    is_multi_pack: bool = False
    display: str = ""

    def __post_init__(self) -> None:
        if not self.display:
            self.display = self.raw

    @property
    def known(self) -> bool:
        return self.quantity is not None and self.unit != "unknown"

    def to_dict(self) -> dict[str, Any]:
        return {
            "raw": self.raw,
            "quantity": self.quantity,
            "unit": self.unit,
            "pack_count": self.pack_count,
            "is_multi_pack": self.is_multi_pack,
            "display": self.display,
        }


@dataclass
class Product:
    sku: str
    name: str
    brand: str
    category: str
    pack_size: PackSize
    price: float
    price_unit: str
    description: str
    aliases: list[str] = field(default_factory=list)
    is_private_label: bool = False
    status: str = "active"

    # Inventory fields
    stock_quantity: Optional[int] = None
    availability: Availability = Availability.UNKNOWN
    restock_date: Optional[str] = None
    last_updated: Optional[str] = None
    stale: bool = False
    raw_availability: Optional[str] = None

    @property
    def is_discontinued(self) -> bool:
        return self.status.lower() == "discontinued" or self.raw_availability == "discontinued"

    @property
    def is_in_stock(self) -> bool:
        return self.availability == Availability.IN_STOCK

    def to_dict(self) -> dict[str, Any]:
        return {
            "sku": self.sku,
            "name": self.name,
            "brand": self.brand,
            "category": self.category,
            "pack_size": self.pack_size.to_dict(),
            "price": self.price,
            "price_unit": self.price_unit,
            "description": self.description,
            "aliases": list(self.aliases),
            "is_private_label": self.is_private_label,
            "status": self.status,
            "stock_quantity": self.stock_quantity,
            "availability": self.availability.value,
            "restock_date": self.restock_date,
            "last_updated": self.last_updated,
            "stale": self.stale,
            "raw_availability": self.raw_availability,
        }


@dataclass
class ParsedQuery:
    raw: str
    normalized: str
    tokens: list[str] = field(default_factory=list)
    language: str = "en"
    brands: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    price_min: Optional[float] = None
    price_max: Optional[float] = None
    size: Optional[PackSize] = None
    expanded_terms: list[str] = field(default_factory=list)
    corrected_terms: list[str] = field(default_factory=list)
    # True when the query is in a non-Latin script or contains an expanded
    # transliterated grocery term.  This routes fusion weight toward E5 without
    # treating ordinary English synonym expansion as multilingual.
    transliterated: bool = False
    warnings: list[str] = field(default_factory=list)
    confidence: float = 0.0
    # ``asc`` means the customer asked for a cheapest-first result order
    # (for example, "cheap rice" or "cheapest milk").
    price_sort: Optional[str] = None

    def retrieval_terms(self) -> list[str]:
        seen: set[str] = set()
        out: list[str] = []
        for token in [*self.tokens, *self.expanded_terms, *self.corrected_terms]:
            if token and token not in seen:
                seen.add(token)
                out.append(token)
        return out

    def retrieval_text(self) -> str:
        return " ".join(self.retrieval_terms())

    def to_dict(self) -> dict[str, Any]:
        return {
            "raw": self.raw,
            "normalized": self.normalized,
            "tokens": list(self.tokens),
            "language": self.language,
            "brands": list(self.brands),
            "categories": list(self.categories),
            "price_min": self.price_min,
            "price_max": self.price_max,
            "size": self.size.to_dict() if self.size else None,
            "expanded_terms": list(self.expanded_terms),
            "corrected_terms": list(self.corrected_terms),
            "transliterated": self.transliterated,
            "warnings": list(self.warnings),
            "confidence": self.confidence,
            "price_sort": self.price_sort,
        }


@dataclass
class Candidate:
    sku: str
    score: float
    source: str
    rank: int = 0
    raw_score: float = 0.0


@dataclass
class FusedCandidate:
    sku: str
    score: float
    contributions: dict[str, float] = field(default_factory=dict)
    source_ranks: dict[str, int] = field(default_factory=dict)
    best_source: str = ""


@dataclass
class SearchResult:
    rank: int
    sku: str
    name: str
    brand: str
    category: str
    pack_size: str
    price: float
    price_unit: str
    availability: str
    stock_quantity: Optional[int]
    restock_date: Optional[str]
    score: float
    reasons: list[str] = field(default_factory=list)
    score_breakdown: dict[str, float] = field(default_factory=dict)
    is_private_label: bool = False
    status: str = "active"
    stale: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "rank": self.rank,
            "sku": self.sku,
            "name": self.name,
            "brand": self.brand,
            "category": self.category,
            "pack_size": self.pack_size,
            "price": self.price,
            "price_unit": self.price_unit,
            "availability": self.availability,
            "stock_quantity": self.stock_quantity,
            "restock_date": self.restock_date,
            "score": round(self.score, 6),
            "reasons": list(self.reasons),
            "score_breakdown": {k: round(v, 6) for k, v in self.score_breakdown.items()},
            "is_private_label": self.is_private_label,
            "status": self.status,
            "stale": self.stale,
        }


@dataclass
class SearchFilters:
    """Optional storefront filters applied after retrieval.

    These are deliberately separate from the constraints parsed out of the
    query text (for example, ``under 200``).  Both sets are hard filters, but
    keeping the storefront filters explicit makes the API and ranker easier to
    reason about and test.
    """

    categories: list[str] = field(default_factory=list)
    brands: list[str] = field(default_factory=list)
    availability: list[str] = field(default_factory=list)
    price_min: Optional[float] = None
    price_max: Optional[float] = None
    private_label_only: bool = False

    def is_empty(self) -> bool:
        return not any(
            [
                self.categories,
                self.brands,
                self.availability,
                self.price_min is not None,
                self.price_max is not None,
                self.private_label_only,
            ]
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "categories": list(self.categories),
            "brands": list(self.brands),
            "availability": list(self.availability),
            "price_min": self.price_min,
            "price_max": self.price_max,
            "private_label_only": self.private_label_only,
        }


@dataclass
class SearchResponse:
    query: str
    parsed: ParsedQuery
    results: list[SearchResult]
    latency_ms: float
    diagnostics: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "parsed": self.parsed.to_dict(),
            "results": [r.to_dict() for r in self.results],
            "latency_ms": round(self.latency_ms, 3),
            "diagnostics": self.diagnostics,
        }
