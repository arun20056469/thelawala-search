"""Load, validate, normalize and join the Thelawala data files."""

from __future__ import annotations

import csv
import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from .models import Availability, PackSize, Product
from .normalization import normalize_text, parse_pack_size, safe_float, safe_int

CATALOG_REQUIRED = {
    "product_id",
    "product_name",
    "brand",
    "category",
    "pack_size",
    "price",
    "price_unit",
    "description",
    "aliases",
    "is_private_label",
    "status",
}
INVENTORY_REQUIRED = {
    "product_id",
    "stock_quantity",
    "availability",
    "restock_date",
    "last_updated",
}
LOG_REQUIRED = {
    "event_id",
    "query",
    "timestamp",
    "result_skus",
    "clicked_sku",
    "purchased_sku",
    "event_type",
}


class DataValidationError(ValueError):
    """Raised when a required input column or field is missing."""


@dataclass
class CatalogData:
    products: list[Product]
    by_sku: dict[str, Product]
    brands: list[str]
    categories: list[str]
    aliases: list[str]
    events: list[dict[str, Any]] = field(default_factory=list)
    audit: dict[str, Any] = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.products)


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    if not path.exists():
        raise FileNotFoundError(f"Data file not found: {path}")
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        return list(reader.fieldnames or []), rows


def _require_columns(fieldnames: list[str], required: set[str], label: str) -> None:
    missing = sorted(required - set(fieldnames))
    if missing:
        raise DataValidationError(f"{label} is missing required columns: {missing}")


def _parse_bool(value: object) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def _parse_timestamp(value: object) -> Optional[datetime]:
    if value is None or str(value).strip() == "":
        return None
    text = str(value).strip()
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _availability_state(raw: object) -> Availability:
    value = normalize_text(raw)
    if value in {"in_stock", "in stock", "available"}:
        return Availability.IN_STOCK
    if value in {"out_of_stock", "out of stock", "unavailable"}:
        return Availability.OUT_OF_STOCK
    return Availability.UNKNOWN


def load_catalog(
    data_dir: str | Path,
    config: Optional[dict[str, Any]] = None,
    now: Optional[datetime] = None,
) -> CatalogData:
    """Load the catalog, inventory and search logs, then join them.

    Invalid rows are skipped and recorded in ``audit`` rather than crashing the
    whole application, except for missing required columns which are fatal.
    """
    cfg = config or {}
    data_path = Path(data_dir)
    data_cfg = cfg.get("data", {})
    stale_days = int(data_cfg.get("stale_inventory_days", 14))
    current_time = now or datetime.now(timezone.utc)

    catalog_fields, catalog_rows = _read_csv(data_path / data_cfg.get("catalog_file", "catalog.csv"))
    _require_columns(catalog_fields, CATALOG_REQUIRED, "catalog.csv")

    inventory_fields, inventory_rows = _read_csv(
        data_path / data_cfg.get("inventory_file", "inventory.csv")
    )
    _require_columns(inventory_fields, INVENTORY_REQUIRED, "inventory.csv")

    warnings: list[str] = []
    duplicates: list[str] = []
    invalid_rows = 0
    invalid_pack_sizes = 0

    inventory: dict[str, dict[str, str]] = {}
    for row in inventory_rows:
        sku = str(row.get("product_id", "")).strip()
        if not sku:
            invalid_rows += 1
            continue
        if sku in inventory:
            duplicates.append(sku)
        inventory[sku] = row

    products: list[Product] = []
    seen: set[str] = set()
    for row in catalog_rows:
        sku = str(row.get("product_id", "")).strip()
        name = str(row.get("product_name", "")).strip()
        if not sku or not name:
            invalid_rows += 1
            continue
        if sku in seen:
            duplicates.append(sku)
            invalid_rows += 1
            continue

        price = safe_float(row.get("price"))
        if price is None:
            warnings.append(f"{sku}: invalid price {row.get('price')!r}; row skipped")
            invalid_rows += 1
            continue

        pack = parse_pack_size(row.get("pack_size"))
        if pack is None or not pack.known:
            invalid_pack_sizes += 1
            pack = pack or PackSize(raw=str(row.get("pack_size", "")), display=str(row.get("pack_size", "")))

        aliases = [
            normalize_text(alias)
            for alias in str(row.get("aliases", "")).split(";")
            if normalize_text(alias)
        ]

        status = normalize_text(row.get("status")) or "active"
        if status not in {"active", "discontinued"}:
            warnings.append(f"{sku}: unknown catalogue status {status!r}")
            status = "active"

        inv = inventory.get(sku)
        stock_quantity: Optional[int] = None
        restock_date: Optional[str] = None
        last_updated: Optional[str] = None
        raw_availability: Optional[str] = None
        availability = Availability.UNKNOWN
        stale = False

        if inv:
            stock_quantity = safe_int(inv.get("stock_quantity"))
            raw_availability = normalize_text(inv.get("availability"))
            restock_date = str(inv.get("restock_date") or "").strip() or None
            last_updated = str(inv.get("last_updated") or "").strip() or None
            availability = _availability_state(raw_availability)

            updated_at = _parse_timestamp(last_updated)
            if updated_at is not None:
                age_days = (current_time - updated_at).total_seconds() / 86400.0
                if age_days > stale_days:
                    stale = True
                    availability = Availability.UNKNOWN

            if raw_availability == "discontinued" or status == "discontinued":
                availability = Availability.UNKNOWN

        products.append(
            Product(
                sku=sku,
                name=name,
                brand=str(row.get("brand", "")).strip(),
                category=str(row.get("category", "")).strip(),
                pack_size=pack,
                price=price,
                price_unit=str(row.get("price_unit", "INR")).strip() or "INR",
                description=str(row.get("description", "")).strip(),
                aliases=aliases,
                is_private_label=_parse_bool(row.get("is_private_label")),
                status=status,
                stock_quantity=stock_quantity,
                availability=availability,
                restock_date=restock_date,
                last_updated=last_updated,
                stale=stale,
                raw_availability=raw_availability,
            )
        )
        seen.add(sku)

    products.sort(key=lambda product: product.sku)

    events, invalid_events, event_types = _load_events(
        data_path / data_cfg.get("search_log_file", "search_log.jsonl")
    )

    brands = sorted({p.brand for p in products if p.brand}, key=str.lower)
    categories = sorted({p.category for p in products if p.category}, key=str.lower)
    aliases = sorted({alias for p in products for alias in p.aliases})

    missing_inventory = [p.sku for p in products if p.sku not in inventory]
    availability_counts = Counter(p.availability.value for p in products)

    audit: dict[str, Any] = {
        "catalog_rows": len(catalog_rows),
        "products_loaded": len(products),
        "inventory_rows": len(inventory_rows),
        "inventory_joined": len(products) - len(missing_inventory),
        "missing_inventory": len(missing_inventory),
        "missing_inventory_skus": missing_inventory,
        "duplicate_skus": sorted(set(duplicates)),
        "invalid_rows": invalid_rows,
        "invalid_pack_sizes": invalid_pack_sizes,
        "warnings": warnings,
        "brands": len(brands),
        "categories": len(categories),
        "private_label": sum(1 for p in products if p.is_private_label),
        "active": sum(1 for p in products if not p.is_discontinued),
        "discontinued": sum(1 for p in products if p.is_discontinued),
        "stale_inventory": sum(1 for p in products if p.stale),
        "availability": dict(availability_counts),
        "events": len(events),
        "invalid_events": invalid_events,
        "event_types": dict(event_types),
        "unique_queries": len({normalize_text(e.get("query", "")) for e in events}),
        "price_min": min((p.price for p in products), default=None),
        "price_max": max((p.price for p in products), default=None),
        "pack_size_formats": len({p.pack_size.raw for p in products}),
    }

    return CatalogData(
        products=products,
        by_sku={p.sku: p for p in products},
        brands=brands,
        categories=categories,
        aliases=aliases,
        events=events,
        audit=audit,
    )


def _load_events(path: Path) -> tuple[list[dict[str, Any]], int, Counter]:
    events: list[dict[str, Any]] = []
    invalid = 0
    types: Counter = Counter()
    if not path.exists():
        return events, invalid, types
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                invalid += 1
                continue
            if not LOG_REQUIRED.issubset(event):
                invalid += 1
                continue
            events.append(event)
            types[str(event.get("event_type", ""))] += 1
    return events, invalid, types
