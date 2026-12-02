"""Build searchable documents, tokens and alias dictionaries from products."""

from __future__ import annotations

import re
from collections import Counter, OrderedDict
from typing import Iterable

from .models import Product
from .normalization import normalize_text, tokenize

FIELD_NAMES = ("name", "brand", "aliases", "category", "description")

_GENERIC_BRAND_WORDS = {
    "the",
    "farm",
    "local",
    "fresh",
    "select",
    "dairy",
    "gold",
    "house",
    "care",
    "india",
    "winner",
    "premium",
    "daily",
    "family",
    "pack",
    "foods",
    "products",
}

_CATEGORY_ALIASES = {
    "Dairy & Eggs": ["dairy", "eggs", "egg", "milk", "milk products", "curd", "paneer", "butter", "yogurt"],
    "Atta & Flour": ["atta", "flour", "wheat flour", "besan", "maida", "ragi"],
    "Rice & Dal": ["rice", "dal", "daal", "pulses", "pappu"],
    "Oils & Ghee": ["oil", "oils", "ghee", "cooking oil"],
    "Fruits & Vegetables": ["fruits", "vegetables", "produce", "fresh produce", "tomato", "potato", "onion", "banana"],
    "Snacks & Biscuits": ["snacks", "biscuits", "cookies", "chips"],
    "Beverages": ["beverages", "drinks", "tea", "coffee", "juice"],
    "Personal Care": ["personal care", "shampoo", "toothpaste", "soap", "hygiene"],
    "Household Cleaning": ["household", "cleaning", "detergent", "dishwash", "cleaner", "washing powder"],
    "Spices & Masala": ["spices", "masala", "condiments", "turmeric", "haldi", "chilli", "coriander", "cumin"],
    "Packaged Foods": ["packaged foods", "instant food", "noodles", "cereals"],
}


def product_field_texts(product: Product) -> dict[str, str]:
    pack = product.pack_size.display or product.pack_size.raw
    return {
        "name": f"{product.name} {pack}",
        "brand": product.brand,
        "aliases": " ".join(product.aliases),
        "category": product.category,
        "description": product.description,
    }


def product_document(product: Product) -> str:
    fields = product_field_texts(product)
    return " | ".join(
        [
            fields["name"],
            fields["brand"],
            fields["category"],
            fields["aliases"],
            fields["description"],
        ]
    )


def product_tokens(product: Product) -> dict[str, list[str]]:
    return {field: tokenize(text) for field, text in product_field_texts(product).items()}


def build_vocabulary(products: Iterable[Product], extra_terms: Iterable[str] = ()) -> list[str]:
    vocab: set[str] = set()
    for product in products:
        for values in product_tokens(product).values():
            vocab.update(values)
        vocab.update(tokenize(product.brand))
        vocab.update(tokenize(product.category))
        vocab.update(tokenize(product.name))
    for term in extra_terms:
        vocab.update(tokenize(term))
    return sorted(vocab)


def build_brand_aliases(brands: Iterable[str]) -> dict[str, str]:
    """Map query strings to canonical brand names.

    Full brand names are always included. Distinctive first tokens are also
    included so that a query such as "godavari milk" resolves to
    "Godavari Dairy" without matching generic words.
    """
    aliases: dict[str, str] = {}
    brand_list = list(brands)
    first_tokens: dict[str, str] = {}
    token_counts: Counter = Counter()
    for brand in brand_list:
        normalized = normalize_text(brand)
        if not normalized:
            continue
        aliases[normalized] = brand
        tokens = tokenize(normalized)
        if tokens:
            first_tokens[brand] = tokens[0]
            token_counts[tokens[0]] += 1

    for brand, first in first_tokens.items():
        if (
            len(first) >= 5
            and first not in _GENERIC_BRAND_WORDS
            and not first.isdigit()
            and token_counts[first] == 1
            and first not in aliases
        ):
            aliases[first] = brand
    return OrderedDict(sorted(aliases.items(), key=lambda item: len(item[0]), reverse=True))


def build_category_aliases(categories: Iterable[str]) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for category in categories:
        normalized = normalize_text(category)
        aliases[normalized] = category
        for part in re.split(r"\s*&\s*", normalized):
            if part:
                aliases.setdefault(part, category)
        for alias in _CATEGORY_ALIASES.get(category, []):
            aliases.setdefault(normalize_text(alias), category)
    return OrderedDict(sorted(aliases.items(), key=lambda item: len(item[0]), reverse=True))
