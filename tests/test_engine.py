from __future__ import annotations

import json

from thelawala_search.models import Availability, FusedCandidate


def test_basic_search(engine):
    response = engine.search("paalu", top_k=5)
    assert response.results
    assert len(response.results) <= 5
    assert all(result.rank == index for index, result in enumerate(response.results, start=1))
    assert all(result.name and result.sku for result in response.results)
    assert response.latency_ms >= 0
    assert response.diagnostics["candidate_counts"]["bm25"] > 0


def test_price_constraint_is_hard(engine):
    response = engine.search("oil under 200", top_k=20)
    assert response.results
    assert all(result.price <= 200 for result in response.results)
    assert response.diagnostics["constraint_violations"] == []


def test_discontinued_product_is_never_returned(engine, catalog, parser):
    discontinued = next(product for product in catalog.products if product.is_discontinued)
    response = engine.search(discontinued.name, top_k=20)
    assert discontinued.sku not in {result.sku for result in response.results}
    assert all(result.status != "discontinued" for result in response.results)


def test_no_match_query_returns_no_results(engine):
    response = engine.search("xyz123random", top_k=10)
    assert response.results == []
    assert response.diagnostics["no_results_reason"] == "no recognizable grocery intent"


def test_size_only_queries_use_metadata_retriever(engine):
    for query, marker in [("1 pc", "1 pc"), ("sachet", "sachet")]:
        response = engine.search(query, top_k=5)
        assert response.results
        assert response.diagnostics["candidate_counts"]["metadata"] > 0
        assert response.results[0].pack_size.lower() == marker


def test_availability_tiers_are_ordered(engine):
    response = engine.search("milk", top_k=30)
    assert response.results
    tiers = [
        {Availability.IN_STOCK: 0, Availability.UNKNOWN: 1, Availability.OUT_OF_STOCK: 2}[
            Availability(result.availability)
        ]
        for result in response.results
    ]
    assert tiers == sorted(tiers)


def test_missing_inventory_is_unknown_when_ranked(engine, catalog, parser):
    missing_sku = catalog.audit["missing_inventory_skus"][0]
    product = catalog.by_sku[missing_sku]
    parsed = parser.parse(product.name)
    results = engine.ranker.rank(
        [FusedCandidate(sku=missing_sku, score=1.0, contributions={"bm25": 1.0}, best_source="bm25")],
        parsed,
        catalog.by_sku,
        top_k=1,
    )
    assert results
    assert results[0].availability == "unknown"
    assert results[0].stock_quantity is None


def test_out_of_stock_is_labelled_with_restock_when_ranked(engine, catalog, parser):
    product = next(
        item for item in catalog.products if item.availability == Availability.OUT_OF_STOCK
    )
    parsed = parser.parse(product.name)
    results = engine.ranker.rank(
        [FusedCandidate(sku=product.sku, score=1.0, contributions={"bm25": 1.0}, best_source="bm25")],
        parsed,
        catalog.by_sku,
        top_k=1,
    )
    assert results
    assert results[0].availability == "out_of_stock"
    if product.restock_date:
        assert any("restock" in reason for reason in results[0].reasons)


def test_brand_query_prefers_exact_brand(engine):
    response = engine.search("godavari milk", top_k=5)
    assert response.results
    assert response.results[0].brand == "Godavari Dairy"


def test_size_query_prefers_exact_pack(engine):
    response = engine.search("atta 5kg", top_k=5)
    assert response.results
    assert response.results[0].pack_size.replace(" ", "").lower() in {"5kg", "5000g"}


def test_top_k_is_respected(engine):
    response = engine.search("rice", top_k=3)
    assert len(response.results) <= 3


def test_response_is_json_serializable(engine):
    response = engine.search("tea 500g", top_k=5)
    payload = response.to_dict()
    text = json.dumps(payload, ensure_ascii=False)
    assert '"results"' in text
    assert payload["parsed"]["size"]["quantity"] == 500


def test_empty_query_returns_empty(engine):
    response = engine.search("", top_k=5)
    assert response.results == []


def test_script_multilingual_queries_return_the_right_product_type(engine):
    cases = [("दूध", "milk"), ("పెరుగు", "curd"), ("నూనె", "oil")]
    for query, marker in cases:
        response = engine.search(query, top_k=5)
        assert response.results, query
        assert all(marker in result.name.lower() for result in response.results)


def test_cheapest_intent_sorts_matching_product_type_by_price(engine):
    response = engine.search("cheap rice", top_k=10)
    assert response.results
    assert response.parsed.price_sort == "asc"
    assert all("rice" in result.name.lower() for result in response.results)
    prices = [result.price for result in response.results]
    assert prices == sorted(prices)


def test_cheapest_milk_prefers_plain_milk_over_flavoured(engine):
    response = engine.search("cheapest milk", top_k=10)
    assert response.results
    assert all("flavoured" not in result.name.lower() for result in response.results)
    prices = [result.price for result in response.results]
    assert prices == sorted(prices)


def test_chocolate_typo_surfaces_flavoured_milk(engine):
    response = engine.search("MILK CHOCOLAATE", top_k=5)
    assert response.results
    assert "chocolate" in response.parsed.corrected_terms
    assert all("flavoured milk" in result.name.lower() for result in response.results)


def test_impossible_brand_plus_category_still_returns_requested_category(engine):
    response = engine.search("deccan gold oil", top_k=5)
    assert response.results
    assert all(result.category == "Oils & Ghee" for result in response.results)


def test_public_search_api_returns_at_most_ten_sku_ids():
    from thelawala_search import search

    skus = search("paalu", top_k=10, semantic=False)
    assert 0 < len(skus) <= 10
    assert all(isinstance(sku, str) and sku.startswith("SKU") for sku in skus)
