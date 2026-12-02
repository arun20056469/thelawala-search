"""Alias and synonym expansion for multilingual grocery queries."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable, Optional

import yaml

from .catalog import build_brand_aliases, build_category_aliases
from .models import Product
from .normalization import normalize_text, tokenize

try:  # RapidFuzz is a core dependency, but keep a graceful fallback.
    from rapidfuzz import fuzz, process
except Exception:  # pragma: no cover - only used when dependency is absent
    fuzz = None
    process = None


_CONCEPT_CATEGORIES = {
    "milk": "Dairy & Eggs",
    "curd": "Dairy & Eggs",
    "paneer": "Dairy & Eggs",
    "butter": "Dairy & Eggs",
    "ghee": "Oils & Ghee",
    "rice": "Rice & Dal",
    "dal": "Rice & Dal",
    "toor_dal": "Rice & Dal",
    "chana_dal": "Rice & Dal",
    "atta": "Atta & Flour",
    "besan": "Atta & Flour",
    "maida": "Atta & Flour",
    "ragi": "Atta & Flour",
    "oil": "Oils & Ghee",
    "groundnut_oil": "Oils & Ghee",
    "sunflower_oil": "Oils & Ghee",
    "coconut_oil": "Oils & Ghee",
    "mustard_oil": "Oils & Ghee",
    "turmeric": "Spices & Masala",
    "chilli": "Spices & Masala",
    "coriander": "Spices & Masala",
    "cumin": "Spices & Masala",
    "tea": "Beverages",
    "coffee": "Beverages",
    "shampoo": "Personal Care",
    "toothpaste": "Personal Care",
    "detergent": "Household Cleaning",
    "biscuits": "Snacks & Biscuits",
    "chips": "Snacks & Biscuits",
    "noodles": "Packaged Foods",
    "tomato": "Fruits & Vegetables",
    "potato": "Fruits & Vegetables",
    "onion": "Fruits & Vegetables",
    "banana": "Fruits & Vegetables",
}


class SynonymManager:
    def __init__(
        self,
        products: Iterable[Product],
        brands: Iterable[str],
        categories: Iterable[str],
        synonyms_path: Optional[str | Path] = None,
        vocabulary: Optional[Iterable[str]] = None,
    ) -> None:
        product_list = list(products)
        self.brands = list(brands)
        self.categories = list(categories)
        self.brand_aliases = build_brand_aliases(self.brands)
        self.category_aliases = build_category_aliases(self.categories)

        # Product categories available per brand.  Query parsing uses this to
        # avoid prioritising a brand's unrelated catalogue when the customer
        # explicitly asks for a product type the brand does not sell.
        self.brand_categories: dict[str, set[str]] = {}
        for product in product_list:
            self.brand_categories.setdefault(normalize_text(product.brand), set()).add(product.category)

        self.concepts: dict[str, list[str]] = {}
        if synonyms_path and Path(synonyms_path).exists():
            with Path(synonyms_path).open("r", encoding="utf-8") as handle:
                data = yaml.safe_load(handle) or {}
            for concept, terms in (data.get("concepts") or {}).items():
                cleaned = [normalize_text(term) for term in terms if normalize_text(term)]
                if cleaned:
                    self.concepts[str(concept)] = cleaned

        self.alias_to_concepts: dict[str, set[str]] = {}
        for concept, terms in self.concepts.items():
            for term in terms:
                self.alias_to_concepts.setdefault(term, set()).add(concept)

        # Single-token Latin aliases that are not the canonical English
        # concept name are useful transliteration signals ("paalu", "doodh",
        # "panner").  Multi-word English phrases are deliberately excluded.
        concept_names = {concept.replace("_", " ") for concept in self.concepts}
        self.transliterated_aliases = {
            term
            for terms in self.concepts.values()
            for term in terms
            if term.isascii() and " " not in term and term not in concept_names and len(term) > 2
        }
        self.concept_categories: dict[str, str] = {
            concept: category
            for concept, category in _CONCEPT_CATEGORIES.items()
            if category in set(categories)
        }

        # Add catalogue aliases as vocabulary for spell correction, even when
        # they are not part of a curated concept group.
        self.vocabulary: set[str] = set(vocabulary or [])
        for product in product_list:
            self.vocabulary.update(product.aliases)
            self.vocabulary.update(tokenize(product.name))
            self.vocabulary.update(tokenize(product.brand))
            self.vocabulary.update(tokenize(product.category))
        for terms in self.concepts.values():
            for term in terms:
                self.vocabulary.update(tokenize(term))
        self.vocabulary = {term for term in self.vocabulary if term}

    def expand_text(self, text: str) -> tuple[list[str], list[str]]:
        """Return (expanded terms, matched concept names)."""
        normalized = normalize_text(text)
        terms: list[str] = []
        matched: list[str] = []
        # Longest phrases first so "groundnut oil" wins over "oil".
        for alias in sorted(self.alias_to_concepts, key=len, reverse=True):
            if not alias:
                continue
            if re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", normalized):
                for concept in self.alias_to_concepts[alias]:
                    if concept not in matched:
                        matched.append(concept)
                    for term in self.concepts.get(concept, []):
                        if term not in terms:
                            terms.append(term)
        return terms, matched

    def expand_tokens(self, tokens: Iterable[str]) -> list[str]:
        terms: list[str] = []
        for token in tokens:
            for concept in self.alias_to_concepts.get(token, ()):  # unigram aliases
                for term in self.concepts.get(concept, []):
                    if term not in terms:
                        terms.append(term)
        return terms

    def correct_token(self, token: str, score_cutoff: int = 82) -> Optional[str]:
        if process is None or fuzz is None or len(token) < 4:
            return None
        if token.isdigit() or any(char.isdigit() for char in token):
            return None
        if token in self.vocabulary:
            return None
        # Use whole-string ratio rather than WRatio/partial matching so that a
        # long unknown token is not "corrected" to a short generic word that
        # happens to be a substring (e.g. dragonfruit -> fruit).
        match = process.extractOne(
            token,
            self.vocabulary,
            scorer=fuzz.ratio,
            score_cutoff=score_cutoff,
        )
        if not match:
            return None
        corrected = match[0]
        if corrected == token or corrected.isdigit() or len(corrected) < 3:
            return None
        return corrected
