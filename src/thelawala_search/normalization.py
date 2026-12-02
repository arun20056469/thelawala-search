"""Text, unit, price and pack-size normalization helpers."""

from __future__ import annotations

import re
import unicodedata
from typing import Optional

from .models import PackSize

_MASS_UNITS = {
    "kg": ("g", 1000.0),
    "kgs": ("g", 1000.0),
    "kilogram": ("g", 1000.0),
    "kilograms": ("g", 1000.0),
    "g": ("g", 1.0),
    "gm": ("g", 1.0),
    "gms": ("g", 1.0),
    "gram": ("g", 1.0),
    "grams": ("g", 1.0),
    "mg": ("g", 0.001),
}

_VOLUME_UNITS = {
    "l": ("ml", 1000.0),
    "lt": ("ml", 1000.0),
    "ltr": ("ml", 1000.0),
    "litre": ("ml", 1000.0),
    "litres": ("ml", 1000.0),
    "liter": ("ml", 1000.0),
    "liters": ("ml", 1000.0),
    "ml": ("ml", 1.0),
    "millilitre": ("ml", 1.0),
    "millilitres": ("ml", 1.0),
    "milliliter": ("ml", 1.0),
    "milliliters": ("ml", 1.0),
}

_COUNT_UNITS = {
    "pc": ("pcs", 1.0),
    "pcs": ("pcs", 1.0),
    "piece": ("pcs", 1.0),
    "pieces": ("pcs", 1.0),
    "pack": ("pcs", 1.0),
    "packs": ("pcs", 1.0),
    "dozen": ("pcs", 12.0),
}

_UNIT_MAP = {**_MASS_UNITS, **_VOLUME_UNITS, **_COUNT_UNITS}
_UNIT_PATTERN = "|".join(sorted((re.escape(u) for u in _UNIT_MAP), key=len, reverse=True))

_MULTI_PACK_RE = re.compile(
    rf"(?<![\d.])(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\s*({_UNIT_PATTERN})\b",
    re.IGNORECASE,
)
_PACK_OF_RE = re.compile(r"\b(?:pack|set)\s+of\s+(\d+)\b", re.IGNORECASE)
_SACHET_RE = re.compile(r"\bsachets?\b", re.IGNORECASE)
_GENERIC_PACK_RE = re.compile(
    rf"(?<![\d.])(\d+(?:\.\d+)?)\s*({_UNIT_PATTERN})\b",
    re.IGNORECASE,
)

_WHITESPACE_RE = re.compile(r"\s+")
# \w does not include combining marks in every Python build, so explicitly
# keep the Latin, Devanagari and Telugu mark ranges inside a token.
_TOKEN_RE = re.compile(
    r"[^\W_](?:[^\W_]|[\u0300-\u036f\u0900-\u097F\u0C00-\u0C7F])*",
    re.UNICODE,
)
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")


def normalize_text(value: object) -> str:
    """Normalize user/catalogue text while preserving script characters."""
    if value is None:
        return ""
    text = str(value)
    text = unicodedata.normalize("NFKC", text)
    text = (
        text.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u00a0", " ")
    )
    text = text.lower().strip()
    text = _WHITESPACE_RE.sub(" ", text)
    return text


def tokenize(text: object) -> list[str]:
    return [t for t in _TOKEN_RE.findall(normalize_text(text)) if t]


def detect_language(text: str) -> str:
    has_telugu = bool(_TELUGU_RE.search(text))
    has_devanagari = bool(_DEVANAGARI_RE.search(text))
    has_latin = bool(re.search(r"[a-zA-Z]", text))
    scripts = sum((has_telugu, has_devanagari, has_latin))
    if scripts > 1:
        return "mixed"
    if has_telugu:
        return "te"
    if has_devanagari:
        return "hi"
    if has_latin:
        return "en"
    return "unknown"


def _convert(quantity: float, unit: str) -> tuple[float, str]:
    base_unit, factor = _UNIT_MAP[unit.lower()]
    return quantity * factor, base_unit


def parse_pack_size(value: object) -> Optional[PackSize]:
    """Parse a human pack size into a normalized PackSize.

    Supports forms such as 500 g, 1 kg, 500ml, 1 L, 12 pcs, sachet,
    4 x 100 g and pack of 6.
    """
    raw = str(value or "").strip()
    if not raw:
        return None
    text = normalize_text(raw)

    match = _MULTI_PACK_RE.search(text)
    if match:
        count = float(match.group(1))
        each = float(match.group(2))
        unit_raw = match.group(3)
        quantity, unit = _convert(each * count, unit_raw)
        return PackSize(
            raw=raw,
            quantity=quantity,
            unit=unit,
            pack_count=int(count),
            is_multi_pack=True,
            display=match.group(0).strip(),
        )

    match = _PACK_OF_RE.search(text)
    if match:
        count = int(match.group(1))
        return PackSize(
            raw=raw,
            quantity=float(count),
            unit="pcs",
            pack_count=count,
            is_multi_pack=count > 1,
            display=match.group(0).strip(),
        )

    match = _GENERIC_PACK_RE.search(text)
    if match:
        quantity = float(match.group(1))
        unit_raw = match.group(2)
        quantity, unit = _convert(quantity, unit_raw)
        return PackSize(
            raw=raw,
            quantity=quantity,
            unit=unit,
            pack_count=1,
            display=match.group(0).strip(),
        )

    match = _SACHET_RE.search(text)
    if match:
        return PackSize(
            raw=raw,
            quantity=1.0,
            unit="pcs",
            pack_count=1,
            display=match.group(0).strip(),
        )

    return PackSize(raw=raw, quantity=None, unit="unknown", display=raw)


def pack_size_match(product_pack: PackSize, query_pack: Optional[PackSize], tolerance: float = 0.10) -> str:
    """Return 'exact', 'close' or 'none' for two normalized pack sizes."""
    if not query_pack or not query_pack.known or not product_pack.known:
        return "none"
    if "sachet" in query_pack.raw.lower() and "sachet" in product_pack.raw.lower():
        return "exact"
    if product_pack.unit != query_pack.unit:
        return "none"
    query_value = float(query_pack.quantity)
    product_value = float(product_pack.quantity)
    if query_pack.unit == "pcs":
        return "exact" if int(query_value) == int(product_value) else "none"
    diff = abs(product_value - query_value)
    if diff <= max(1.0, query_value * 0.01):
        return "exact"
    if query_value > 0 and diff <= query_value * tolerance:
        return "close"
    return "none"


def format_quantity(value: Optional[float], unit: str) -> str:
    if value is None:
        return "unknown"
    if unit == "g" and value >= 1000:
        return f"{value / 1000:g} kg"
    if unit == "ml" and value >= 1000:
        return f"{value / 1000:g} L"
    if unit in {"g", "ml"}:
        return f"{value:g} {unit}"
    if unit == "pcs":
        return f"{value:g} pcs"
    return f"{value:g} {unit}"


def safe_float(value: object, default: Optional[float] = None) -> Optional[float]:
    try:
        if value is None or str(value).strip() == "":
            return default
        return float(str(value).replace(",", "").replace("₹", "").strip())
    except (TypeError, ValueError):
        return default


def safe_int(value: object, default: Optional[int] = None) -> Optional[int]:
    try:
        if value is None or str(value).strip() == "":
            return default
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return default


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))
