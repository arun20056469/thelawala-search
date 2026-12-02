# Synthetic search evaluation - dev split

> **Synthetic data only.** These numbers come from a generated catalogue and
> machine-labelled judgments. They are not real Thelawala performance.

Top-k: 10

| Variant | P@10 | R@10 | NDCG@10 | MRR | Zero-result | No-match success | Constraint violations | p50 ms | p95 ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bm25 | 0.8217 | 0.5651 | 0.9339 | 0.9833 | 0.00% | 0.00% | 0 | 10.6 | 19.6 |
| bm25_char | 0.8100 | 0.5576 | 0.9231 | 0.9833 | 0.00% | 0.00% | 0 | 15.0 | 20.4 |
| bm25_dense | 0.8117 | 0.5559 | 0.9124 | 0.9567 | 0.00% | 0.00% | 0 | 44.4 | 50.6 |
| hybrid | 0.8000 | 0.5487 | 0.9040 | 0.9567 | 0.00% | 0.00% | 0 | 56.3 | 75.2 |
| hybrid_business | 0.8050 | 0.5498 | 0.9068 | 0.9556 | 0.00% | 0.00% | 0 | 56.3 | 75.6 |
| hybrid_business_adaptive | 0.8083 | 0.5528 | 0.9091 | 0.9556 | 0.00% | 0.00% | 0 | 57.8 | 81.7 |
| hybrid_business_adaptive_bm25f | 0.8067 | 0.5511 | 0.9084 | 0.9556 | 0.00% | 0.00% | 0 | 53.8 | 81.5 |

## Notes

- `hybrid_business_adaptive` is the default full system: BM25 + multilingual E5 + character TF-IDF + RapidFuzz + query-adaptive RRF + business/availability ranking.
- `hybrid_business` keeps static RRF weights; it is the main ablation for the adaptive fusion change.
- `hybrid_business_adaptive_bm25f` uses the optional pre-saturation field-weighted BM25F index instead of per-field score normalisation.
- The other rows ablate retrieval sources or soft business boosts. Hard price/discontinued filters remain on in every variant.
- Judgments are generated from catalogue metadata by `evaluation/build_judgments.py`; they are not human relevance labels.
- `no-match success` is the share of deliberately unanswerable queries that returned zero results.
