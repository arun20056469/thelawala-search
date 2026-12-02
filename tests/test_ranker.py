from __future__ import annotations

import copy

from thelawala_search.models import Availability, FusedCandidate
from thelawala_search.normalization import parse_pack_size
from thelawala_search.ranker import BusinessRanker


def test_size_match_exact_and_close(engine):
    product = next(item for item in engine.catalog.products if item.pack_size.quantity == 5000)
    assert engine.ranker._size_match(product, parse_pack_size("5 kg")) == "exact"
    assert engine.ranker._size_match(product, parse_pack_size("4.8 kg")) == "close"
    assert engine.ranker._size_match(product, parse_pack_size("1 kg")) == "none"
    assert engine.ranker._size_match(product, parse_pack_size("5 L")) == "none"


def test_hard_price_filter_removes_product(engine, parser):
    product = max(engine.catalog.products, key=lambda item: item.price)
    parsed = parser.parse("expensive item under 10")
    parsed.price_max = 10
    results = engine.ranker.rank(
        [FusedCandidate(sku=product.sku, score=1.0, contributions={"bm25": 1.0}, best_source="bm25")],
        parsed,
        engine.products_by_sku,
        top_k=5,
    )
    assert results == []


def test_discontinued_is_filtered(engine, parser, catalog):
    product = next(item for item in catalog.products if item.is_discontinued)
    parsed = parser.parse(product.name)
    results = engine.ranker.rank(
        [FusedCandidate(sku=product.sku, score=1.0, contributions={"bm25": 1.0}, best_source="bm25")],
        parsed,
        catalog.by_sku,
        top_k=5,
    )
    assert results == []


def test_brand_boost(engine, parser, catalog):
    product = next(item for item in catalog.products if item.brand == "Godavari Dairy")
    parsed = parser.parse("godavari")
    boost, reason = engine.ranker._brand_boost(product, parsed, 1.0)
    assert boost > 0
    assert "brand" in reason


def test_category_rule_penalty(engine, parser, catalog):
    flavoured = next(
        item
        for item in catalog.products
        if "flavoured milk" in item.name.lower() and item.category == "Dairy & Eggs"
    )
    parsed = parser.parse("milk")
    penalty, reason = engine.ranker._category_rule_penalty(flavoured, parsed)
    assert penalty > 0
    assert reason


def test_category_rule_is_disabled_when_query_is_specific(engine, parser, catalog):
    flavoured = next(
        item
        for item in catalog.products
        if "flavoured milk" in item.name.lower() and item.category == "Dairy & Eggs"
    )
    parsed = parser.parse("flavoured milk")
    penalty, _reason = engine.ranker._category_rule_penalty(flavoured, parsed)
    assert penalty == 0


def test_out_of_stock_can_be_hidden(engine, parser, catalog):
    product = next(
        item for item in catalog.products if item.availability == Availability.OUT_OF_STOCK
    )
    parsed = parser.parse(product.name)
    original = engine.ranker.business.get("out_of_stock_visible", True)
    engine.ranker.business["out_of_stock_visible"] = False
    try:
        results = engine.ranker.rank(
            [FusedCandidate(sku=product.sku, score=1.0, contributions={"bm25": 1.0}, best_source="bm25")],
            parsed,
            catalog.by_sku,
            top_k=1,
        )
    finally:
        engine.ranker.business["out_of_stock_visible"] = original
    assert results == []


def test_availability_score_mode_can_promote_relevant_out_of_stock(engine, parser, catalog):
    in_stock = next(
        item
        for item in catalog.products
        if item.availability == Availability.IN_STOCK and not item.is_discontinued
    )
    out_of_stock = next(
        item
        for item in catalog.products
        if item.availability == Availability.OUT_OF_STOCK and not item.is_discontinued
    )
    parsed = parser.parse("milk")
    candidates = [
        FusedCandidate(sku=in_stock.sku, score=1.0, contributions={"bm25": 1.0}, best_source="bm25"),
        FusedCandidate(
            sku=out_of_stock.sku,
            score=5.0,
            contributions={"bm25": 5.0},
            best_source="bm25",
        ),
    ]

    config = copy.deepcopy(engine.config)
    config["business"]["availability_mode"] = "tier_first"
    tiered = BusinessRanker(config, engine.ranker.log_signals).rank(
        candidates, parsed, catalog.by_sku, top_k=2
    )
    assert tiered[0].sku == in_stock.sku

    config["business"]["availability_mode"] = "score"
    scored = BusinessRanker(config, engine.ranker.log_signals).rank(
        candidates, parsed, catalog.by_sku, top_k=2
    )
    assert scored[0].sku == out_of_stock.sku
