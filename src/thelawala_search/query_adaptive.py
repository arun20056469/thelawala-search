"""Query-adaptive fusion weights.

The base RRF weights describe the general value of each retriever.  This module
applies small, explainable multipliers when a query has a clear retrieval
profile, for example a typo should lean on character/fuzzy matching while a
price or pack-size constraint should lean on the structured metadata source.

The multipliers are deliberately config-driven and bounded.  They are a
ranking aid, not a hard filter, so a weak or multilingual query still keeps
candidate coverage from every enabled retriever.
"""

from __future__ import annotations

from typing import Any

from .models import ParsedQuery

DEFAULT_ADAPTIVE_GROUPS: dict[str, dict[str, float]] = {
    "constrained": {
        "metadata": 1.25,
        "bm25": 1.10,
        "semantic": 0.95,
        "character": 0.95,
        "fuzzy": 1.0,
    },
    "brand": {
        "bm25": 1.20,
    },
    "typo": {
        "character": 1.25,
        "fuzzy": 1.25,
        "bm25": 0.95,
    },
    "multilingual": {
        "semantic": 1.25,
        "bm25": 0.95,
    },
}


def query_signals(parsed: ParsedQuery) -> list[str]:
    """Return the ordered retrieval profiles that apply to a parsed query."""

    signals: list[str] = []
    if parsed.price_min is not None or parsed.price_max is not None or (parsed.size and parsed.size.known):
        signals.append("constrained")
    if parsed.brands:
        signals.append("brand")
    if parsed.corrected_terms:
        signals.append("typo")
    if parsed.transliterated or parsed.language in {"hi", "te", "mixed"}:
        signals.append("multilingual")
    return signals


def adaptive_fusion_weights(
    parsed: ParsedQuery,
    base_weights: dict[str, float],
    config: dict[str, Any] | None = None,
) -> tuple[dict[str, float], dict[str, Any]]:
    """Return source weights plus a small diagnostic payload.

    Multipliers from every matching profile are composed.  A source that is
    disabled in the base configuration (weight <= 0) stays disabled.
    """

    base = {source: float(weight) for source, weight in (base_weights or {}).items()}
    adaptive_cfg = (config or {}).get("fusion", {}).get("adaptive", {})
    enabled = bool(adaptive_cfg.get("enabled", False))
    if not enabled or not base:
        return base, {"enabled": enabled, "signals": [], "factors": {}}

    groups = adaptive_cfg.get("groups") or DEFAULT_ADAPTIVE_GROUPS
    signals = query_signals(parsed)
    factors = {source: 1.0 for source in base}
    for signal in signals:
        for source, factor in (groups.get(signal) or {}).items():
            if source in factors:
                factors[source] *= float(factor)

    weights = {
        source: round(weight * factors[source], 8)
        for source, weight in base.items()
    }
    diagnostics = {
        "enabled": True,
        "signals": signals,
        "factors": {source: round(factor, 4) for source, factor in factors.items()},
    }
    return weights, diagnostics
