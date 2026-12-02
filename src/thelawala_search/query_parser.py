"""Rule-based query understanding for grocery search."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Optional

from .models import PackSize, ParsedQuery
from .normalization import (
    _GENERIC_PACK_RE,
    _MULTI_PACK_RE,
    _PACK_OF_RE,
    _SACHET_RE,
    clamp,
    detect_language,
    normalize_text,
    parse_pack_size,
    tokenize,
)
from .synonym_manager import SynonymManager

_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "for",
    "from",
    "in",
    "is",
    "of",
    "on",
    "or",
    "please",
    "the",
    "to",
    "with",
    "want",
    "need",
    "show",
    "me",
    "some",
    "any",
}

_PRICE_RANGE_RE = re.compile(
    r"\bbetween\s+(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d+)?)\s*(?:and|to|-)\s*(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
_PRICE_MAX_RE = re.compile(
    r"(?:\bunder\b|\bbelow\b|\bless\s+than\b|\bupto\b|\bup\s+to\b|\bwithin\b|"
    r"\bmax(?:imum)?\b|\bat\s+most\b|<=|<)\s*(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
_PRICE_MIN_RE = re.compile(
    r"(?:\bover\b|\babove\b|\bmore\s+than\b|\bgreater\s+than\b|\bfrom\b|"
    r"\bmin(?:imum)?\b|\bat\s+least\b|>=|>)\s*(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
_PRICE_CURRENCY_RE = re.compile(
    r"(?:rs\.?|inr|₹)\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(?:rupees?|rs\.?|/-)",
    re.IGNORECASE,
)
_PRICE_REGIONAL_MAX_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:se\s+kam|se\s+kum|kante\s+takkuva|lopu|andar|ke\s+andar)",
    re.IGNORECASE,
)
_PRICE_REGIONAL_MIN_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:se\s+zyada|se\s+jyada|kante\s+ekkuva|paina|upari)",
    re.IGNORECASE,
)
_PRICE_SORT_RE = re.compile(
    r"\b(?:cheap|cheapest|lowest(?:\s+price)?|budget)\b",
    re.IGNORECASE,
)
_PRICE_SORT_WORDS = {"cheap", "cheapest", "lowest", "budget"}

_PACK_PATTERNS = (_MULTI_PACK_RE, _PACK_OF_RE, _GENERIC_PACK_RE, _SACHET_RE)


@dataclass
class _PriceHit:
    start: int
    end: int
    kind: str
    value: float
    value_high: Optional[float] = None


def _mask_spans(text: str, spans: Iterable[tuple[int, int]]) -> str:
    chars = list(text)
    for start, end in spans:
        for index in range(max(0, start), min(len(chars), end)):
            chars[index] = " "
    return "".join(chars)


def _non_overlapping(hits: list[_PriceHit]) -> list[_PriceHit]:
    hits = sorted(hits, key=lambda hit: (hit.start, -(hit.end - hit.start)))
    selected: list[_PriceHit] = []
    last_end = -1
    for hit in hits:
        if hit.start >= last_end:
            selected.append(hit)
            last_end = hit.end
    return selected


def extract_price(text: str) -> tuple[Optional[float], Optional[float], list[tuple[int, int]], list[str]]:
    """Extract a price range and return the spans consumed by price parsing."""
    hits: list[_PriceHit] = []
    warnings: list[str] = []

    for match in _PRICE_RANGE_RE.finditer(text):
        low, high = float(match.group(1)), float(match.group(2))
        if low > high:
            low, high = high, low
            warnings.append("price range endpoints were swapped")
        hits.append(_PriceHit(match.start(), match.end(), "range", low, value_high=high))

    for pattern, kind in (
        (_PRICE_MAX_RE, "max"),
        (_PRICE_MIN_RE, "min"),
        (_PRICE_REGIONAL_MAX_RE, "max"),
        (_PRICE_REGIONAL_MIN_RE, "min"),
    ):
        for match in pattern.finditer(text):
            hits.append(_PriceHit(match.start(), match.end(), kind, float(match.group(1))))

    # Currency-only amounts are treated as a maximum budget when no comparator
    # was supplied.  This is a documented heuristic, not an exact-price filter.
    for match in _PRICE_CURRENCY_RE.finditer(text):
        value = float(match.group(1) or match.group(2))
        hits.append(_PriceHit(match.start(), match.end(), "currency", value))

    selected = _non_overlapping(hits)
    ranges = [hit for hit in selected if hit.kind == "range"]
    maxes = [hit for hit in selected if hit.kind == "max"]
    mins = [hit for hit in selected if hit.kind == "min"]
    currencies = [hit for hit in selected if hit.kind == "currency"]

    price_min: Optional[float] = None
    price_max: Optional[float] = None

    if ranges:
        price_min = min(hit.value for hit in ranges)
        price_max = max(hit.value_high if hit.value_high is not None else hit.value for hit in ranges)
    else:
        if mins:
            price_min = min(hit.value for hit in mins)
        if maxes:
            price_max = max(hit.value for hit in maxes)
        if currencies and price_min is None and price_max is None:
            price_max = max(hit.value for hit in currencies)
            warnings.append("currency amount was treated as a maximum budget")

    if price_min is not None and price_max is not None and price_min > price_max:
        price_min, price_max = price_max, price_min
        warnings.append("price minimum and maximum were swapped")

    if price_max is not None and price_max <= 0:
        price_max = None
        warnings.append("ignored non-positive price maximum")

    spans = [(hit.start, hit.end) for hit in selected]
    return price_min, price_max, spans, warnings


def extract_pack_size(text: str) -> tuple[Optional[PackSize], Optional[tuple[int, int]], list[str]]:
    warnings: list[str] = []
    for pattern in _PACK_PATTERNS:
        match = pattern.search(text)
        if match:
            pack = parse_pack_size(match.group(0))
            if pack and pack.known:
                return pack, (match.start(), match.end()), warnings
    return None, None, warnings


class QueryParser:
    def __init__(self, synonyms: SynonymManager) -> None:
        self.synonyms = synonyms

    def parse(self, query: str) -> ParsedQuery:
        raw = str(query or "").strip()
        normalized = normalize_text(raw)
        parsed = ParsedQuery(raw=raw, normalized=normalized)
        parsed.language = detect_language(normalized)

        if not normalized:
            parsed.warnings.append("empty query")
            return parsed

        if _PRICE_SORT_RE.search(normalized):
            parsed.price_sort = "asc"

        # 1. Price constraints.
        price_min, price_max, price_spans, price_warnings = extract_price(normalized)
        parsed.price_min = price_min
        parsed.price_max = price_max
        parsed.warnings.extend(price_warnings)

        # 2. Pack-size constraints on the text with price spans masked.
        size_text = _mask_spans(normalized, price_spans)
        size, size_span, size_warnings = extract_pack_size(size_text)
        parsed.size = size
        parsed.warnings.extend(size_warnings)

        # 3. Mask price and size before tokenization/brand/category detection.
        spans = list(price_spans)
        if size_span:
            spans.append(size_span)
        working = _mask_spans(normalized, spans)

        # 4. Brands and categories.
        parsed.brands = self._detect_brands(working)
        parsed.categories = self._detect_categories(working)

        # 5. Tokens and alias expansion.
        tokens = [
            token
            for token in tokenize(working)
            if token not in _STOPWORDS and token not in _PRICE_SORT_WORDS
        ]
        parsed.tokens = tokens

        expanded, concepts = self.synonyms.expand_text(working)
        # Add concept names themselves; they are useful retrieval terms.
        for concept in concepts:
            readable = concept.replace("_", " ")
            if readable not in expanded:
                expanded.append(readable)
            category = self.synonyms.concept_categories.get(concept)
            if category and category not in parsed.categories:
                parsed.categories.append(category)
        parsed.expanded_terms = [term for term in expanded if term and term not in tokens]

        # 5b. Brand + category sanity check.  Some synthetic combinations are
        # impossible (for example, "deccan gold oil" but Deccan Gold only sells
        # rice and dal).  If the requested brand has no product in the requested
        # category, keep the category intent and treat the brand as
        # unsatisfiable rather than ranking unrelated brand products first.
        if parsed.brands and parsed.categories and not self._brand_has_category(parsed.brands, parsed.categories):
            parsed.warnings.append(
                "requested brand has no products in the requested category; brand preference ignored"
            )
            brand_tokens = {
                token
                for brand in parsed.brands
                for token in tokenize(brand)
            }
            parsed.tokens = [token for token in parsed.tokens if token not in brand_tokens]
            parsed.brands = []

        # 6. Lightweight spell correction, recorded but never applied to
        #    brands, prices or units.
        corrected: list[str] = []
        for token in tokens:
            if token in self.synonyms.vocabulary or token.isdigit():
                continue
            correction = self.synonyms.correct_token(token)
            if correction and correction not in tokens and correction not in corrected:
                corrected.append(correction)
        parsed.corrected_terms = corrected

        # A non-Latin script or a curated Latin transliteration alias such as
        # "paalu" or "doodh" is treated as transliterated.  Ordinary English
        # synonym expansion (for example "oil" -> "cooking oil") is not.
        has_transliterated_alias = any(
            re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", normalized)
            for alias in self.synonyms.transliterated_aliases
        )
        parsed.transliterated = parsed.language in {"hi", "te", "mixed"} or has_transliterated_alias

        # 7. Confidence and no-match hint.
        signals = sum(
            [
                bool(parsed.brands),
                bool(parsed.categories),
                parsed.price_min is not None or parsed.price_max is not None,
                parsed.size is not None,
                bool(parsed.expanded_terms),
                bool(parsed.corrected_terms),
            ]
        )
        parsed.confidence = round(clamp(0.35 + 0.1 * signals, 0.0, 0.99), 2)

        known_tokens = [
            token
            for token in tokens
            if token in self.synonyms.vocabulary or token.isdigit()
        ]
        if (
            not known_tokens
            and not (parsed.brands or parsed.categories or parsed.size)
            and not parsed.expanded_terms
            and not parsed.corrected_terms
        ):
            parsed.warnings.append("no known grocery term detected")
            parsed.confidence = 0.1

        return parsed

    def _brand_has_category(self, brands: Iterable[str], categories: Iterable[str]) -> bool:
        requested_categories = set(categories)
        for brand in brands:
            available = self.synonyms.brand_categories.get(normalize_text(brand), set())
            if available & requested_categories:
                return True
        return False

    def _detect_brands(self, text: str) -> list[str]:
        brands: list[str] = []
        for alias, brand in self.synonyms.brand_aliases.items():
            if re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", text):
                if brand not in brands:
                    brands.append(brand)
        return brands

    def _detect_categories(self, text: str) -> list[str]:
        categories: list[str] = []
        for alias, category in self.synonyms.category_aliases.items():
            if re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", text):
                if category not in categories:
                    categories.append(category)
        return categories
