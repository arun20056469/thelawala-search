"""Evaluate the hybrid search engine on the synthetic benchmark.

The benchmark is intentionally small and machine-labelled.  Treat every number
in the generated report as a synthetic development signal, not as evidence of
real Thelawala customer behaviour or production quality.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from thelawala_search.engine import SearchEngine


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(path)
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _dcg(gains: list[int]) -> float:
    return sum((2**gain - 1) / math.log2(index + 2) for index, gain in enumerate(gains))


def evaluate_query(
    engine: SearchEngine,
    query: str,
    graded: dict[str, int],
    top_k: int,
    expected_empty: bool,
) -> dict[str, Any]:
    started = time.perf_counter()
    response = engine.search(query, top_k=top_k)
    latency_ms = (time.perf_counter() - started) * 1000.0
    skus = [result.sku for result in response.results]
    gains = [int(graded.get(sku, 0)) for sku in skus]
    relevant_skus = {sku for sku, grade in graded.items() if grade >= 2}
    relevant_count = len(relevant_skus)
    retrieved_relevant = sum(1 for sku in skus if graded.get(sku, 0) >= 2)
    precision = retrieved_relevant / top_k if top_k else 0.0
    recall = retrieved_relevant / relevant_count if relevant_count else 0.0
    dcg = _dcg(gains)
    ideal_gains = sorted(graded.values(), reverse=True)[:top_k]
    idcg = _dcg(ideal_gains)
    ndcg = dcg / idcg if idcg > 0 else 0.0
    reciprocal_rank = 0.0
    for index, sku in enumerate(skus, start=1):
        if graded.get(sku, 0) >= 2:
            reciprocal_rank = 1.0 / index
            break

    violations: list[str] = []
    parsed = response.parsed
    for result in response.results:
        if result.status.lower() == "discontinued":
            violations.append(f"{result.sku}: discontinued")
        if parsed.price_min is not None and result.price < parsed.price_min:
            violations.append(f"{result.sku}: below min price")
        if parsed.price_max is not None and result.price > parsed.price_max:
            violations.append(f"{result.sku}: above max price")

    return {
        "query": query,
        "expected_empty": expected_empty,
        "result_count": len(skus),
        "top_skus": skus,
        "top_gains": gains,
        "relevant_count": relevant_count,
        "precision_at_k": round(precision, 4),
        "recall_at_k": round(recall, 4),
        "ndcg_at_k": round(ndcg, 4),
        "mrr": round(reciprocal_rank, 4),
        "constraint_violations": violations,
        "latency_ms": round(latency_ms, 3),
        "diagnostics": response.diagnostics,
    }


def aggregate(records: list[dict[str, Any]], top_k: int) -> dict[str, Any]:
    all_queries = len(records)
    metric_records = [record for record in records if not record["expected_empty"]]
    no_match_records = [record for record in records if record["expected_empty"]]
    latencies = [record["latency_ms"] for record in records]
    violation_count = sum(len(record["constraint_violations"]) for record in records)
    total_results = sum(record["result_count"] for record in records)

    def mean(key: str) -> float:
        return round(statistics.fmean([record[key] for record in metric_records]), 4) if metric_records else 0.0

    p95 = 0.0
    if latencies:
        ordered = sorted(latencies)
        index = min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1)
        p95 = ordered[index]

    return {
        "queries": all_queries,
        "metric_queries": len(metric_records),
        "expected_empty_queries": len(no_match_records),
        "precision_at_k": mean("precision_at_k"),
        "recall_at_k": mean("recall_at_k"),
        "ndcg_at_k": mean("ndcg_at_k"),
        "mrr": mean("mrr"),
        "zero_result_rate": round(
            sum(1 for record in records if record["result_count"] == 0) / all_queries if all_queries else 0.0,
            4,
        ),
        "no_match_success_rate": round(
            sum(1 for record in no_match_records if record["result_count"] == 0) / len(no_match_records)
            if no_match_records
            else 0.0,
            4,
        ),
        "constraint_violation_count": violation_count,
        "constraint_violation_rate": round(violation_count / total_results if total_results else 0.0, 6),
        "latency_p50_ms": round(statistics.median(latencies), 3) if latencies else 0.0,
        "latency_p95_ms": round(p95, 3),
        "top_k": top_k,
    }


def _zero_soft_business() -> dict[str, Any]:
    return {
        "brand_exact_boost": 0.0,
        "brand_partial_boost": 0.0,
        "private_label_boost": 0.0,
        "size_exact_boost": 0.0,
        "size_close_boost": 0.0,
        "category_exact_boost": 0.0,
        "category_related_boost": 0.0,
        "popularity_boost": 0.0,
        "affinity_boost": 0.0,
        "category_rules": [],
    }


def variant_overrides(variant: str) -> dict[str, Any]:
    base_weights = {"bm25": 1.0, "semantic": 1.0, "character": 0.8, "fuzzy": 0.5, "metadata": 0.6}
    static_fusion = {"weights": base_weights, "adaptive": {"enabled": False}}
    adaptive_fusion = {"weights": base_weights, "adaptive": {"enabled": True}}
    bm25_only = {
        "retrieval": {
            "bm25": {"method": "field_norm"},
            "character": {"enabled": False},
            "fuzzy": {"enabled": False},
            "semantic": {"enabled": False},
        },
        "fusion": {
            "weights": {"bm25": 1.0, "semantic": 0.0, "character": 0.0, "fuzzy": 0.0, "metadata": 0.6},
            "adaptive": {"enabled": False},
        },
        "business": _zero_soft_business(),
    }
    bm25_char = {
        "retrieval": {
            "bm25": {"method": "field_norm"},
            "character": {"enabled": True},
            "fuzzy": {"enabled": False},
            "semantic": {"enabled": False},
        },
        "fusion": {
            "weights": {"bm25": 1.0, "semantic": 0.0, "character": 0.8, "fuzzy": 0.0, "metadata": 0.6},
            "adaptive": {"enabled": False},
        },
        "business": _zero_soft_business(),
    }
    bm25_dense = {
        "retrieval": {
            "bm25": {"method": "field_norm"},
            "character": {"enabled": False},
            "fuzzy": {"enabled": False},
            "semantic": {"enabled": True},
        },
        "fusion": {
            "weights": {"bm25": 1.0, "semantic": 1.0, "character": 0.0, "fuzzy": 0.0, "metadata": 0.6},
            "adaptive": {"enabled": False},
        },
        "business": _zero_soft_business(),
    }
    hybrid = {
        "retrieval": {
            "bm25": {"method": "field_norm"},
            "character": {"enabled": True},
            "fuzzy": {"enabled": True},
            "semantic": {"enabled": True},
        },
        "fusion": static_fusion,
        "business": _zero_soft_business(),
    }
    hybrid_business = {
        "retrieval": {
            "bm25": {"method": "field_norm"},
            "character": {"enabled": True},
            "fuzzy": {"enabled": True},
            "semantic": {"enabled": True},
        },
        "fusion": static_fusion,
    }
    hybrid_business_adaptive = {
        "retrieval": {
            "bm25": {"method": "field_norm"},
            "character": {"enabled": True},
            "fuzzy": {"enabled": True},
            "semantic": {"enabled": True},
        },
        "fusion": adaptive_fusion,
    }
    hybrid_business_adaptive_bm25f = {
        "retrieval": {
            "bm25": {"method": "bm25f"},
            "character": {"enabled": True},
            "fuzzy": {"enabled": True},
            "semantic": {"enabled": True},
        },
        "fusion": adaptive_fusion,
    }
    variants = {
        "bm25": bm25_only,
        "bm25_char": bm25_char,
        "bm25_dense": bm25_dense,
        "hybrid": hybrid,
        "hybrid_business": hybrid_business,
        "hybrid_business_adaptive": hybrid_business_adaptive,
        "hybrid_business_adaptive_bm25f": hybrid_business_adaptive_bm25f,
    }
    if variant not in variants:
        raise ValueError(f"Unknown variant {variant!r}; choose from {sorted(variants)}")
    return variants[variant]


def run_variant(
    variant: str,
    root: Path,
    queries: list[dict[str, Any]],
    judgments: dict[str, dict[str, Any]],
    split: str,
    top_k: int,
    use_semantic: bool,
) -> dict[str, Any]:
    needs_semantic = variant in {
        "bm25_dense",
        "hybrid",
        "hybrid_business",
        "hybrid_business_adaptive",
        "hybrid_business_adaptive_bm25f",
    }
    engine = SearchEngine.from_config(
        project_root=root,
        semantic=use_semantic if needs_semantic else False,
        overrides=variant_overrides(variant),
    )
    records = []
    for spec in queries:
        if spec.get("split") != split:
            continue
        judgment = judgments[spec["query"]]
        records.append(
            evaluate_query(
                engine=engine,
                query=spec["query"],
                graded=judgment["graded_relevance"],
                top_k=top_k,
                expected_empty=bool(judgment.get("expected_empty", False)),
            )
        )
    return {
        "variant": variant,
        "split": split,
        "metrics": aggregate(records, top_k),
        "retriever_status": engine.retriever_status,
        "records": records,
    }


def markdown_report(results: list[dict[str, Any]], split: str, top_k: int) -> str:
    show_split = len({result["split"] for result in results}) > 1
    split_header = "| Split " if show_split else ""
    split_rule = "|---" if show_split else ""
    lines = [
        f"# Synthetic search evaluation - {split} split",
        "",
        "> **Synthetic data only.** These numbers come from a generated catalogue and",
        "> machine-labelled judgments. They are not real Thelawala performance.",
        "",
        f"Top-k: {top_k}",
        "",
        f"{split_header}| Variant | P@10 | R@10 | NDCG@10 | MRR | Zero-result | No-match success | Constraint violations | p50 ms | p95 ms |",
        f"{split_rule}|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for result in results:
        metrics = result["metrics"]
        split_cell = f"| {result['split']} " if show_split else ""
        lines.append(
            f"{split_cell}| {result['variant']} | {metrics['precision_at_k']:.4f} | {metrics['recall_at_k']:.4f} | "
            f"{metrics['ndcg_at_k']:.4f} | {metrics['mrr']:.4f} | {metrics['zero_result_rate']:.2%} | "
            f"{metrics['no_match_success_rate']:.2%} | {metrics['constraint_violation_count']} | "
            f"{metrics['latency_p50_ms']:.1f} | {metrics['latency_p95_ms']:.1f} |"
        )
    lines.extend(
        [
            "",
            "## Notes",
            "",
            "- `hybrid_business_adaptive` is the default full system: BM25 + multilingual E5 + character TF-IDF + RapidFuzz + query-adaptive RRF + business/availability ranking.",
            "- `hybrid_business` keeps static RRF weights; it is the main ablation for the adaptive fusion change.",
            "- `hybrid_business_adaptive_bm25f` uses the optional pre-saturation field-weighted BM25F index instead of per-field score normalisation.",
            "- The other rows ablate retrieval sources or soft business boosts. Hard price/discontinued filters remain on in every variant.",
            "- Judgments are generated from catalogue metadata by `evaluation/build_judgments.py`; they are not human relevance labels.",
            "- `no-match success` is the share of deliberately unanswerable queries that returned zero results.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate synthetic search benchmark")
    parser.add_argument("--root", default=None)
    parser.add_argument("--queries", default="evaluation/queries.jsonl")
    parser.add_argument("--judgments", default="evaluation/relevance_judgments.jsonl")
    parser.add_argument("--split", default="test", choices=["dev", "test", "all"])
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument(
        "--variants",
        default="bm25,bm25_char,bm25_dense,hybrid,hybrid_business,hybrid_business_adaptive,hybrid_business_adaptive_bm25f",
        help="Comma-separated variants",
    )
    parser.add_argument("--no-semantic", action="store_true")
    parser.add_argument("--out-dir", default="evaluation/reports")
    args = parser.parse_args()

    from thelawala_search.config import load_config

    config = load_config(project_root=args.root)
    root = Path(config["_project_root"])
    queries = load_jsonl(root / args.queries)
    judgments = {record["query"]: record for record in load_jsonl(root / args.judgments)}
    variants = [item.strip() for item in args.variants.split(",") if item.strip()]
    splits = ["dev", "test"] if args.split == "all" else [args.split]

    all_results: list[dict[str, Any]] = []
    for split in splits:
        for variant in variants:
            print(f"Running {variant} on {split}...", flush=True)
            result = run_variant(
                variant=variant,
                root=root,
                queries=queries,
                judgments=judgments,
                split=split,
                top_k=args.top_k,
                use_semantic=not args.no_semantic,
            )
            all_results.append(result)
            metrics = result["metrics"]
            print(
                f"  P@{args.top_k}={metrics['precision_at_k']:.4f} "
                f"R@{args.top_k}={metrics['recall_at_k']:.4f} "
                f"NDCG@{args.top_k}={metrics['ndcg_at_k']:.4f} "
                f"p50={metrics['latency_p50_ms']:.1f}ms"
            )

    out_dir = root / args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "synthetic_data": True,
        "disclaimer": "Synthetic catalogue and machine-labelled judgments; not production metrics.",
        "top_k": args.top_k,
        "split": args.split,
        "variants": all_results,
    }
    json_path = out_dir / f"evaluation_{args.split}.json"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    md_path = out_dir / f"evaluation_{args.split}.md"
    md_path.write_text(markdown_report(all_results, args.split, args.top_k), encoding="utf-8")
    print(f"Wrote {json_path}")
    print(f"Wrote {md_path}")


if __name__ == "__main__":
    main()
