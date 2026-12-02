from __future__ import annotations

from evaluation.evaluate import aggregate, evaluate_query, variant_overrides


def test_evaluate_query_metrics(engine):
    first = engine.search("paalu", top_k=10).results[0]
    record = evaluate_query(
        engine=engine,
        query="paalu",
        graded={first.sku: 3},
        top_k=10,
        expected_empty=False,
    )
    assert record["precision_at_k"] > 0
    assert record["recall_at_k"] == 1.0
    assert record["ndcg_at_k"] > 0
    assert record["mrr"] == 1.0
    assert record["constraint_violations"] == []


def test_aggregate_handles_empty_and_expected_empty():
    records = [
        {
            "expected_empty": False,
            "result_count": 2,
            "precision_at_k": 0.2,
            "recall_at_k": 0.5,
            "ndcg_at_k": 0.6,
            "mrr": 1.0,
            "constraint_violations": [],
            "latency_ms": 10.0,
        },
        {
            "expected_empty": True,
            "result_count": 0,
            "precision_at_k": 0.0,
            "recall_at_k": 0.0,
            "ndcg_at_k": 0.0,
            "mrr": 0.0,
            "constraint_violations": [],
            "latency_ms": 20.0,
        },
    ]
    metrics = aggregate(records, top_k=10)
    assert metrics["queries"] == 2
    assert metrics["metric_queries"] == 1
    assert metrics["no_match_success_rate"] == 1.0
    assert metrics["zero_result_rate"] == 0.5


def test_variant_overrides_are_consistent():
    assert variant_overrides("bm25")["retrieval"]["semantic"]["enabled"] is False
    assert variant_overrides("hybrid_business")["fusion"]["weights"]["fuzzy"] == 0.5
    assert variant_overrides("hybrid_business")["fusion"]["adaptive"]["enabled"] is False
    assert variant_overrides("hybrid_business_adaptive")["fusion"]["adaptive"]["enabled"] is True
    assert variant_overrides("hybrid_business_adaptive_bm25f")["retrieval"]["bm25"]["method"] == "bm25f"
