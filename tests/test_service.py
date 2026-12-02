from __future__ import annotations

import math

from thelawala_search.models import Availability, SearchFilters


def test_browse_returns_ranked_catalogue_page(service):
    payload = service.search(page=1, page_size=10, sort="popular")

    assert payload["mode"] == "browse"
    assert payload["sort"] == "popular"
    assert payload["query"] == ""
    assert payload["page"] == 1
    assert payload["page_size"] == 10
    assert payload["total"] > 0
    assert payload["total_pages"] == math.ceil(payload["total"] / 10)
    assert 0 < len(payload["results"]) <= 10
    assert payload["synthetic"] is True
    assert all(result["rank"] is None for result in payload["results"])
    assert all(result["status"] != "discontinued" for result in payload["results"])


def test_browse_pagination_is_stable_and_non_overlapping(service):
    first = service.search(page=1, page_size=10, sort="name_asc")
    second = service.search(page=2, page_size=10, sort="name_asc")

    first_skus = {result["sku"] for result in first["results"]}
    second_skus = {result["sku"] for result in second["results"]}
    assert first["total"] == second["total"]
    assert first["total_pages"] == second["total_pages"]
    assert second["page"] == 2
    assert first_skus
    assert second_skus
    assert first_skus.isdisjoint(second_skus)
    assert first["results"][0]["name"].lower() <= second["results"][0]["name"].lower()


def test_browse_sort_and_filters_are_hard_constraints(service):
    category = service.categories()[0]["name"]
    payload = service.search(
        categories=[category],
        availability=["in_stock"],
        max_price=500,
        page_size=20,
        sort="price_asc",
    )

    assert payload["mode"] == "browse"
    assert payload["sort"] == "price_asc"
    prices = [result["price"] for result in payload["results"]]
    assert prices == sorted(prices)
    assert all(result["category"] == category for result in payload["results"])
    assert all(result["availability"] == "in_stock" for result in payload["results"])
    assert all(result["price"] <= 500 for result in payload["results"])


def test_private_label_filter_only_returns_private_label_products(service):
    payload = service.search(private_label_only=True, page_size=20)

    assert payload["results"]
    assert all(result["is_private_label"] for result in payload["results"])


def test_browse_facets_cover_the_eligible_catalogue(service):
    payload = service.search(page_size=5)

    assert payload["total"] > 0
    assert sum(item["count"] for item in payload["facets"]["categories"]) == payload["total"]
    assert sum(item["count"] for item in payload["facets"]["brands"]) == payload["total"]
    assert sum(item["count"] for item in payload["facets"]["availability"]) == payload["total"]
    price_facet = payload["facets"]["price"]
    assert price_facet["min"] <= price_facet["max"]


def test_text_search_honours_storefront_filters(service):
    payload = service.search(
        "milk",
        page_size=20,
        categories=["Dairy & Eggs"],
        availability=["in_stock"],
        max_price=100,
    )

    assert payload["mode"] == "search"
    assert payload["results"]
    assert all(result["category"] == "Dairy & Eggs" for result in payload["results"])
    assert all(result["availability"] == "in_stock" for result in payload["results"])
    assert all(result["price"] <= 100 for result in payload["results"])
    assert payload["diagnostics"]["constraint_violations"] == []


def test_text_search_reports_a_capped_preview_honestly(service):
    original_cap = service.config["search"]["portal_result_cap"]
    service.config["search"]["portal_result_cap"] = 10
    try:
        payload = service.search("milk", page_size=4)
    finally:
        service.config["search"]["portal_result_cap"] = original_cap

    assert payload["truncated"] is True
    assert payload["result_cap"] == 10
    assert payload["total"] > payload["result_cap"]
    assert payload["total_pages"] == math.ceil(payload["result_cap"] / payload["page_size"])
    assert len(payload["results"]) == 4


def test_suggestions_are_cached_and_include_products(service):
    first = service.suggest("paalu", limit=4)
    second = service.suggest("paalu", limit=4)

    assert first["products"]
    assert second["cached"] is True
    assert [item["sku"] for item in first["products"]] == [
        item["sku"] for item in second["products"]
    ]


def test_empty_suggestion_returns_navigation_content(service):
    payload = service.suggest("", limit=5)

    assert payload["queries"]
    assert payload["categories"]
    assert payload["products"] == []


def test_partial_word_suggestions_fill_ten_products(service):
    payload = service.suggest("mil", limit=10)

    assert len(payload["products"]) == 10
    assert payload["total"] >= 10
    assert any("milk" in item["name"].lower() for item in payload["products"])


def test_partial_word_search_uses_prefix_fallback(service):
    payload = service.search("mil", page_size=10)

    assert payload["mode"] == "search"
    assert len(payload["results"]) == 10
    assert payload["total"] >= len(payload["results"])
    assert payload["results"]
    assert payload["interpreted"]["fallback"] == "catalogue_prefix"
    assert payload["diagnostics"]["fallback"] == "catalogue_prefix"
    assert all(product["status"] != "discontinued" for product in payload["results"])


def test_partial_word_search_does_not_invent_unrelated_matches(service):
    payload = service.search("zzzq", page_size=10)

    assert payload["total"] == 0
    assert payload["results"] == []


def test_product_detail_and_discontinued_lookup(service):
    active = next(product for product in service.catalog.products if not product.is_discontinued)
    payload = service.product(active.sku)

    assert payload is not None
    assert payload["sku"] == active.sku
    assert payload["pack_size_display"]
    assert payload["price_display"].startswith("₹")
    assert payload["category_icon"]

    discontinued = next(
        product for product in service.catalog.products if product.is_discontinued
    )
    assert service.product(discontinued.sku) is None
    assert service.product("not-a-real-sku") is None


def test_engine_offset_and_filters_are_applied_before_pagination(engine):
    filters = SearchFilters(
        categories=["Dairy & Eggs"],
        availability=[Availability.IN_STOCK.value],
        price_max=250,
    )
    first = engine.search("milk", top_k=10, filters=filters)
    second = engine.search("milk", top_k=10, offset=10, filters=filters)

    first_skus = {result.sku for result in first.results}
    second_skus = {result.sku for result in second.results}
    assert first.results
    assert first_skus.isdisjoint(second_skus)
    assert first.diagnostics["total_eligible"] == second.diagnostics["total_eligible"]
    assert first.diagnostics["filters"]["categories"] == ["Dairy & Eggs"]
    assert all(result.category == "Dairy & Eggs" for result in first.results)
    assert all(result.availability == "in_stock" for result in first.results)
    assert all(result.price <= 250 for result in first.results)
    assert first.diagnostics["constraint_violations"] == []
