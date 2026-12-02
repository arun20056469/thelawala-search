"""Generate a human-readable data-quality report for the synthetic dataset."""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from thelawala_search.config import load_config
from thelawala_search.data_loader import load_catalog


def generate_report(root: Path) -> str:
    config = load_config(project_root=root)
    catalog = load_catalog(config["data_dir_path"], config)
    audit = catalog.audit

    availability = audit.get("availability", {})
    top_queries = Counter(str(event.get("query", "")) for event in catalog.events).most_common(10)
    pack_formats = Counter(product.pack_size.unit for product in catalog.products)

    lines = [
        "# Synthetic data-quality report",
        "",
        "> **Synthetic data only.** This report describes generated files in `data/raw/`.",
        "",
        "## Source counts",
        "",
        "| Item | Value |",
        "|---|---:|",
        f"| Catalogue rows | {audit['catalog_rows']} |",
        f"| Inventory rows | {audit['inventory_rows']} |",
        f"| Inventory rows joined | {audit['inventory_joined']} |",
        f"| Products without inventory | {audit['missing_inventory']} |",
        f"| Discontinued products | {audit['discontinued']} |",
        f"| Active products | {audit['active']} |",
        f"| Private-label products | {audit['private_label']} |",
        f"| Stale inventory rows | {audit['stale_inventory']} |",
        f"| Brands | {len(catalog.brands)} |",
        f"| Categories | {len(catalog.categories)} |",
        f"| Search events | {audit['events']} |",
        f"| Unique search queries | {audit['unique_queries']} |",
        f"| Price range | ₹{audit['price_min']:.0f}-₹{audit['price_max']:.0f} |",
        "",
        "## Availability",
        "",
        "| Status | Products |",
        "|---|---:|",
    ]
    for key, value in sorted(availability.items()):
        lines.append(f"| {key} | {value} |")

    lines.extend(
        [
            "",
            "## Pack formats",
            "",
            "| Unit | Products |",
            "|---|---:|",
        ]
    )
    for unit, count in sorted(pack_formats.items()):
        lines.append(f"| {unit} | {count} |")

    lines.extend(
        [
            "",
            "## Most frequent synthetic search events",
            "",
            "| Query | Events |",
            "|---|---:|",
        ]
    )
    for query, count in top_queries:
        lines.append(f"| {query} | {count} |")

    missing = audit["missing_inventory_skus"]
    lines.extend(
        [
            "",
            "## Products without inventory rows",
            "",
            "These SKUs are kept in the catalogue but reported as `unknown` availability.",
            "",
            ", ".join(missing),
            "",
            "## Known synthetic-data quirks",
            "",
            "- No egg products exist, despite `Dairy & Eggs` being a category.",
            "- All ghee products are filed under `Dairy & Eggs`, not `Oils & Ghee`.",
            "- Peanut butter is filed under `Packaged Foods`.",
            "- Fortune has no groundnut oil; Saffola has no sunflower oil.",
            "- Search-log vocabulary is thin: 1,000 events contain only 25 unique queries.",
            "- Some price ranges overlap heavily across brands and pack sizes.",
            "- Content filters are hard; brand and pack-size preferences are soft boosts.",
            "",
            "## Integrity checks",
            "",
            f"- Duplicate SKUs: {audit['duplicate_skus'] or 'none'}",
            f"- Invalid pack sizes: {audit['invalid_pack_sizes']}",
            f"- Invalid catalogue rows: {audit['invalid_rows']}",
            f"- Invalid search events: {audit['invalid_events']}",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit the synthetic catalogue")
    parser.add_argument("--root", default=None)
    parser.add_argument("--output", default="evaluation/reports/data_quality.md")
    args = parser.parse_args()

    config = load_config(project_root=args.root)
    root = Path(config["_project_root"])
    report = generate_report(root)
    output = root / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    print(report)
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
