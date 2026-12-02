from __future__ import annotations

from datetime import datetime, timezone

from thelawala_search.data_loader import load_catalog
from thelawala_search.models import Availability


def test_catalog_counts(catalog):
    assert len(catalog.products) == 1100
    assert len(catalog.by_sku) == 1100
    assert len(catalog.brands) == 42
    assert len(catalog.categories) == 11
    assert len(catalog.events) == 1000


def test_inventory_audit(catalog):
    audit = catalog.audit
    assert audit["catalog_rows"] == 1100
    assert audit["inventory_rows"] == 1070
    assert audit["inventory_joined"] == 1070
    assert audit["missing_inventory"] == 30
    assert audit["duplicate_skus"] == []
    assert audit["discontinued"] == 20
    assert audit["availability"]["in_stock"] == 856
    assert audit["availability"]["out_of_stock"] == 195
    assert audit["availability"]["unknown"] == 49
    assert audit["unique_queries"] == 25


def test_missing_inventory_is_unknown_and_never_in_stock(catalog):
    missing_skus = set(catalog.audit["missing_inventory_skus"])
    assert len(missing_skus) == 30
    for sku in missing_skus:
        product = catalog.by_sku[sku]
        assert product.availability == Availability.UNKNOWN
        assert product.stock_quantity is None
        assert not product.is_in_stock


def test_discontinued_products_are_flagged(catalog):
    discontinued = [product for product in catalog.products if product.is_discontinued]
    assert len(discontinued) == 20
    for product in discontinued:
        assert product.status == "discontinued"


def test_prices_and_pack_sizes_are_parsed(catalog):
    assert catalog.audit["price_min"] == 5.0
    assert catalog.audit["price_max"] == 2035.0
    assert catalog.audit["invalid_pack_sizes"] == 0
    for product in catalog.products:
        assert product.price > 0
        assert product.pack_size.raw


def test_stale_inventory_is_reported_as_unknown(tmp_path):
    (tmp_path / "catalog.csv").write_text(
        "product_id,product_name,brand,category,pack_size,price,price_unit,description,aliases,is_private_label,status\n"
        "SKU1,Test Milk,Test Brand,Dairy & Eggs,500 ml,50,INR,Test product,,false,active\n",
        encoding="utf-8",
    )
    (tmp_path / "inventory.csv").write_text(
        "product_id,stock_quantity,availability,restock_date,last_updated\n"
        "SKU1,10,in_stock,2026-01-01,2000-01-01T00:00:00Z\n",
        encoding="utf-8",
    )
    catalog = load_catalog(
        tmp_path,
        {"data": {"stale_inventory_days": 14}},
        now=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    product = catalog.products[0]
    assert product.stale
    assert product.availability == Availability.UNKNOWN
    assert product.stock_quantity == 10
