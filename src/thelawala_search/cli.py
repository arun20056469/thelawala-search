"""Command-line interface for a single search."""

from __future__ import annotations

import argparse
import json
import sys

from .engine import SearchEngine


def _truncate(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 1] + "…"


def _availability_label(value: str) -> str:
    return {
        "in_stock": "in stock",
        "out_of_stock": "out of stock",
        "unknown": "unknown",
    }.get(value, value)


def print_response(response, explain: bool = False) -> None:
    parsed = response.parsed
    print(f"Query: {response.query}")
    print(
        "Parsed: "
        f"brands={parsed.brands or '-'} categories={parsed.categories or '-'} "
        f"price=({parsed.price_min}, {parsed.price_max}) "
        f"size={parsed.size.display if parsed.size else '-'} "
        f"language={parsed.language} confidence={parsed.confidence}"
    )
    if parsed.warnings:
        print(f"Warnings: {'; '.join(parsed.warnings)}")
    print(f"Latency: {response.latency_ms:.1f} ms | Results: {len(response.results)}")
    if not response.results:
        print("No results.")
        return

    header = f"{'#':>2}  {'SKU':<10} {'Product':<38} {'Brand':<18} {'Pack':<10} {'Price':>8}  {'Stock':<14} {'Score':>7}"
    print(header)
    print("-" * len(header))
    for result in response.results:
        print(
            f"{result.rank:>2}  {result.sku:<10} {_truncate(result.name, 38):<38} "
            f"{_truncate(result.brand, 18):<18} {_truncate(result.pack_size, 10):<10} "
            f"₹{result.price:>7.0f}  {_availability_label(result.availability):<14} {result.score:>7.3f}"
        )
        if explain:
            print(f"    reasons: {'; '.join(result.reasons)}")
            print(f"    breakdown: {json.dumps(result.score_breakdown, ensure_ascii=False)}")
    print()
    print(f"Retrievers: {response.diagnostics.get('retriever_status')}")
    print(f"Candidate counts: {response.diagnostics.get('candidate_counts')}")
    if response.diagnostics.get("constraint_violations"):
        print(f"Constraint violations: {response.diagnostics['constraint_violations']}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Search the synthetic Thelawala grocery catalogue")
    parser.add_argument("query", nargs="+", help="Search query")
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--config", default=None)
    parser.add_argument("--root", default=None)
    parser.add_argument("--json", action="store_true", help="Print full JSON response")
    parser.add_argument("--explain", action="store_true", help="Show ranking reasons and score breakdown")
    parser.add_argument("--no-semantic", action="store_true")
    args = parser.parse_args(argv)

    query = " ".join(args.query)
    engine = SearchEngine.from_config(
        config_path=args.config,
        project_root=args.root,
        semantic=False if args.no_semantic else None,
    )
    response = engine.search(query, top_k=args.top_k)
    if args.json:
        print(json.dumps(response.to_dict(), indent=2, ensure_ascii=False))
    else:
        print_response(response, explain=args.explain)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
