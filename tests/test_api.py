from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(project_root):
    from thelawala_search.api import create_app

    app = create_app(
        project_root=project_root,
        semantic=False,
        warm_engine=True,
    )
    with TestClient(app) as test_client:
        yield test_client


def test_health_and_metadata_endpoints(client):
    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    payload = health.json()
    assert payload["status"] == "ok"
    assert client.get("/health").status_code == 200
    assert payload["engine_loaded"] is True
    assert payload["synthetic"] is True
    assert payload["catalog"]["products"] == 1100
    assert payload["request_id"]
    assert health.headers["X-Request-ID"] == payload["request_id"]
    assert health.headers["Cache-Control"] == "no-store"

    meta = client.get("/api/v1/meta")
    assert meta.status_code == 200
    meta_payload = meta.json()
    assert meta_payload["app"]["api_version"] == "v1"
    assert len(meta_payload["categories"]) == 11
    assert meta_payload["categories"][0]["icon"]
    assert meta_payload["sort_options"]

    categories = client.get("/api/v1/categories")
    assert categories.status_code == 200
    assert len(categories.json()["categories"]) == 11


def test_search_endpoint_supports_query_browse_filters_and_pagination(client):
    search = client.get("/api/v1/search", params={"q": "paalu", "page_size": 5})
    assert search.status_code == 200
    payload = search.json()
    assert payload["mode"] == "search"
    assert payload["sort"] == "relevance"
    assert payload["results"]
    assert len(payload["results"]) <= 5
    assert payload["request_id"]

    browse = client.get(
        "/api/v1/search",
        params=[
            ("category", "Dairy & Eggs"),
            ("availability", "in_stock"),
            ("max_price", "100"),
            ("sort", "price_asc"),
            ("page_size", "5"),
        ],
    )
    assert browse.status_code == 200
    browse_payload = browse.json()
    assert browse_payload["mode"] == "browse"
    assert browse_payload["sort"] == "price_asc"
    assert browse_payload["total_pages"] >= 1
    assert all(item["category"] == "Dairy & Eggs" for item in browse_payload["results"])
    assert all(item["availability"] == "in_stock" for item in browse_payload["results"])
    prices = [item["price"] for item in browse_payload["results"]]
    assert prices == sorted(prices)

    second_page = client.get(
        "/api/v1/search",
        params={"page": 2, "page_size": 5, "sort": "name_asc"},
    )
    assert second_page.status_code == 200
    assert second_page.json()["page"] == 2
    first_skus = {item["sku"] for item in browse_payload["results"]}
    second_skus = {item["sku"] for item in second_page.json()["results"]}
    assert first_skus.isdisjoint(second_skus)


def test_suggest_and_product_detail_endpoints(client, catalog):
    suggestions = client.get("/api/v1/suggest", params={"q": "paalu", "limit": 4})
    assert suggestions.status_code == 200
    payload = suggestions.json()
    assert payload["products"]
    assert len(payload["products"]) <= 4
    assert payload["products"][0]["price_display"].startswith("₹")

    cached = client.get("/api/v1/suggest", params={"q": "paalu", "limit": 4})
    assert cached.status_code == 200
    assert cached.json()["cached"] is True

    active = next(product for product in catalog.products if not product.is_discontinued)
    detail = client.get(f"/api/v1/products/{active.sku}")
    assert detail.status_code == 200
    detail_payload = detail.json()
    assert detail_payload["sku"] == active.sku
    assert detail_payload["pack_size_display"]
    assert detail_payload["synthetic"] is True

    missing = client.get("/api/v1/products/not-a-real-sku")
    assert missing.status_code == 404
    assert "Unknown or discontinued SKU" in missing.json()["detail"]


def test_search_validation_errors_are_clear(client):
    bad_price = client.get(
        "/api/v1/search",
        params={"min_price": 100, "max_price": 50},
    )
    assert bad_price.status_code == 400
    assert "min_price" in bad_price.json()["detail"]

    bad_sort = client.get("/api/v1/search", params={"sort": "recent"})
    assert bad_sort.status_code == 400
    assert "Unknown sort" in bad_sort.json()["detail"]

    bad_availability = client.get("/api/v1/search", params={"availability": "maybe"})
    assert bad_availability.status_code == 400
    assert "Unknown availability" in bad_availability.json()["detail"]

    oversized_page = client.get("/api/v1/search", params={"page_size": 61})
    assert oversized_page.status_code == 422


def test_static_portal_is_served(client):
    index = client.get("/")
    assert index.status_code == 200
    assert "text/html" in index.headers["content-type"]
    assert "Thelawala" in index.text
    assert 'id="searchInput"' in index.text
    assert 'id="suggestPanel"' in index.text

    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert "javascript" in script.headers["content-type"]
    assert "loadSuggestions" in script.text

    styles = client.get("/assets/styles.css")
    assert styles.status_code == 200
    assert "text/css" in styles.headers["content-type"]

    favicon = client.get("/favicon.svg")
    assert favicon.status_code == 200
    assert "svg" in favicon.headers["content-type"]
