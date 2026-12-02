# Synthetic search evaluation - test split

> **Synthetic data only.** These numbers come from a generated catalogue and
> machine-labelled judgments. They are not real Thelawala performance.

Top-k: 10

| Variant | P@10 | R@10 | NDCG@10 | MRR | Zero-result | No-match success | Constraint violations | p50 ms | p95 ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bm25 | 0.6500 | 0.5747 | 0.9154 | 0.9688 | 20.00% | 100.00% | 0 | 8.1 | 17.9 |
| bm25_char | 0.6625 | 0.6001 | 0.9399 | 1.0000 | 20.00% | 100.00% | 0 | 12.8 | 21.2 |
| bm25_dense | 0.6656 | 0.5973 | 0.9427 | 1.0000 | 20.00% | 100.00% | 0 | 41.6 | 67.2 |
| hybrid | 0.6500 | 0.5890 | 0.9309 | 1.0000 | 20.00% | 100.00% | 0 | 53.5 | 85.9 |
| hybrid_business | 0.6719 | 0.6020 | 0.9472 | 1.0000 | 20.00% | 100.00% | 0 | 55.1 | 90.0 |
| hybrid_business_adaptive | 0.6750 | 0.6044 | 0.9496 | 1.0000 | 20.00% | 100.00% | 0 | 56.0 | 83.1 |
| hybrid_business_adaptive_bm25f | 0.6719 | 0.6020 | 0.9473 | 1.0000 | 20.00% | 100.00% | 0 | 54.4 | 80.5 |

## Notes

- `hybrid_business_adaptive` is the default full system: BM25 + multilingual E5 + character TF-IDF + RapidFuzz + query-adaptive RRF + business/availability ranking.
- `hybrid_business` keeps static RRF weights; it is the main ablation for the adaptive fusion change.
- `hybrid_business_adaptive_bm25f` uses the optional pre-saturation field-weighted BM25F index instead of per-field score normalisation.
- The other rows ablate retrieval sources or soft business boosts. Hard price/discontinued filters remain on in every variant.
- Judgments are generated from catalogue metadata by `evaluation/build_judgments.py`; they are not human relevance labels.
- `no-match success` is the share of deliberately unanswerable queries that returned zero results.
