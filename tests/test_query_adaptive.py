from __future__ import annotations

from thelawala_search.models import SearchFilters
from thelawala_search.query_adaptive import adaptive_fusion_weights, query_signals


def test_price_query_favours_metadata(parser, config):
    parsed = parser.parse("oil under 200")
    weights, diagnostics = adaptive_fusion_weights(
        parsed,
        config["fusion"]["weights"],
        config,
    )
    assert "constrained" in query_signals(parsed)
    assert "constrained" in diagnostics["signals"]
    assert weights["metadata"] > config["fusion"]["weights"]["metadata"]
    assert weights["semantic"] < config["fusion"]["weights"]["semantic"]


def test_typo_query_favours_character_and_fuzzy(parser, config):
    parsed = parser.parse("choclate")
    weights, diagnostics = adaptive_fusion_weights(
        parsed,
        config["fusion"]["weights"],
        config,
    )
    assert "typo" in diagnostics["signals"]
    assert weights["character"] > config["fusion"]["weights"]["character"]
    assert weights["fuzzy"] > config["fusion"]["weights"]["fuzzy"]


def test_multilingual_query_favours_dense(parser, config):
    parsed = parser.parse("paalu")
    weights, diagnostics = adaptive_fusion_weights(
        parsed,
        config["fusion"]["weights"],
        config,
    )
    assert "multilingual" in diagnostics["signals"]
    assert weights["semantic"] > config["fusion"]["weights"]["semantic"]


def test_adaptive_can_be_disabled(parser, config):
    parsed = parser.parse("oil under 200")
    config = {
        **config,
        "fusion": {
            **config["fusion"],
            "adaptive": {"enabled": False},
        },
    }
    weights, diagnostics = adaptive_fusion_weights(
        parsed,
        config["fusion"]["weights"],
        config,
    )
    assert weights == config["fusion"]["weights"]
    assert diagnostics == {"enabled": False, "signals": [], "factors": {}}


def test_engine_overfetches_and_filters_before_ranking(engine, catalog):
    response = engine.search("oil under 200", top_k=10)
    assert response.results
    assert all(result.price <= 200 for result in response.results)
    assert response.diagnostics["candidate_depth"] > engine.config["retrieval"]["candidate_depth"]
    assert response.diagnostics["eligible_products"] < len(catalog.products)
    assert response.diagnostics["adaptive_fusion"]["enabled"] is True
    assert "constrained" in response.diagnostics["adaptive_fusion"]["signals"]


def test_storefront_filter_reduces_eligible_pool(engine, catalog):
    response = engine.search("milk", top_k=20, filters=SearchFilters(price_max=50))
    assert all(result.price <= 50 for result in response.results)
    assert response.diagnostics["eligible_products"] < len(catalog.products)
    assert response.diagnostics["filters"]["price_max"] == 50
