"""Build graded relevance judgments for the synthetic evaluation queries.

The judgments are derived from catalogue metadata (name, brand, category,
price and pack size) and are explicitly a development benchmark, not a claim
of human or company relevance.  They are deterministic, so the same query set
can be re-judged after data changes.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from thelawala_search.config import load_config
from thelawala_search.data_loader import CatalogData, load_catalog
from thelawala_search.models import Product


def _size_match(product: Product, spec: dict[str, Any]) -> str:
    pack = product.pack_size
    raw = spec.get("size_raw")
    if raw:
        return "exact" if raw.lower() in pack.raw.lower() else "none"
    value = spec.get("size_value")
    unit = spec.get("size_unit")
    if value is None or not unit or not pack.known:
        return "none"
    if pack.unit != unit:
        return "none"
    tolerance = float(spec.get("size_tolerance", 0.10))
    diff = abs(float(pack.quantity) - float(value))
    if diff <= max(1.0, float(value) * 0.01):
        return "exact"
    if float(value) > 0 and diff <= float(value) * tolerance:
        return "close"
    return "none"


def judge(spec: dict[str, Any], catalog: CatalogData) -> dict[str, Any]:
    if spec.get("expect_empty"):
        return {
            "query": spec["query"],
            "split": spec.get("split", "test"),
            "graded_relevance": {},
            "constraints": {},
            "notes": spec.get("notes", ""),
            "relevant_count": 0,
            "expected_empty": True,
        }

    match_terms = [term.lower() for term in spec.get("match_terms", [])]
    required_terms = [term.lower() for term in spec.get("required_terms", [])]
    exclude_terms = [term.lower() for term in spec.get("exclude_terms", [])]
    brand = spec.get("brand")
    category = spec.get("category")
    price_min = spec.get("price_min")
    price_max = spec.get("price_max")
    has_size = bool(spec.get("size_raw") or spec.get("size_value") is not None)

    graded: dict[str, int] = {}
    for product in catalog.products:
        if product.is_discontinued:
            continue
        name = product.name.lower()
        if any(term in name for term in exclude_terms):
            continue
        if match_terms and not any(term in name for term in match_terms):
            continue
        if required_terms and not all(term in name for term in required_terms):
            continue
        if brand and product.brand != brand:
            continue
        if category and product.category != category:
            continue
        if price_min is not None and product.price < float(price_min):
            continue
        if price_max is not None and product.price > float(price_max):
            continue

        size_state = _size_match(product, spec) if has_size else "not_requested"
        if has_size and size_state == "none":
            continue

        if not match_terms and not has_size and brand:
            grade = 3
        elif not match_terms and not has_size and category:
            grade = 2
        elif has_size and not match_terms:
            grade = 3 if size_state == "exact" else 2
        else:
            grade = 3
            if has_size:
                grade = 3 if size_state == "exact" else 2
            if spec.get("max_grade") is not None:
                grade = min(grade, int(spec["max_grade"]))

        if grade > 0:
            graded[product.sku] = grade

    return {
        "query": spec["query"],
        "split": spec.get("split", "test"),
        "graded_relevance": dict(sorted(graded.items())),
        "constraints": {
            key: spec[key]
            for key in ("brand", "category", "price_min", "price_max", "size_value", "size_unit", "size_raw")
            if key in spec
        },
        "notes": spec.get("notes", ""),
        "relevant_count": len(graded),
        "expected_empty": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build synthetic graded relevance judgments")
    parser.add_argument("--root", default=None, help="Project root")
    parser.add_argument("--queries", default="evaluation/queries.jsonl")
    parser.add_argument("--out", default="evaluation/relevance_judgments.jsonl")
    args = parser.parse_args()

    config = load_config(project_root=args.root)
    root = Path(config["_project_root"])
    catalog = load_catalog(config["data_dir_path"], config)

    queries_path = root / args.queries
    out_path = root / args.out
    specs = [json.loads(line) for line in queries_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    records = [judge(spec, catalog) for spec in specs]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    for split in ("dev", "test"):
        subset = [record for record in records if record["split"] == split]
        print(
            f"{split}: {len(subset)} queries, "
            f"{sum(1 for r in subset if r['expected_empty'])} expected-empty, "
            f"{sum(r['relevant_count'] for r in subset)} graded relevance pairs"
        )
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
