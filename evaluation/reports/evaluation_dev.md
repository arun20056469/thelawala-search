# Synthetic search evaluation - dev split

> **Synthetic data only.** These numbers come from a generated catalogue and
> machine-labelled judgments. They are not real Thelawala performance.

Top-k: 10

| Variant | P@10 | R@10 | NDCG@10 | MRR | Zero-result | No-match success | Constraint violations | p50 ms | p95 ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bm25 | 0.8217 | 0.5651 | 0.9339 | 0.9833 | 0.00% | 0.00% | 0 | 11.1 | 18.9 |
| bm25_char | 0.8100 | 0.5576 | 0.9231 | 0.9833 | 0.00% | 0.00% | 0 | 15.9 | 23.4 |
| bm25_dense | 0.8117 | 0.5559 | 0.9124 | 0.9567 | 0.00% | 0.00% | 0 | 56.8 | 68.1 |
| hybrid | 0.8000 | 0.5487 | 0.9040 | 0.9567 | 0.00% | 0.00% | 0 | 66.0 | 80.3 |
| hybrid_business | 0.8050 | 0.5498 | 0.9068 | 0.9556 | 0.00% | 0.00% | 0 | 67.7 | 81.8 |

## Notes

- `hybrid_business` is the full system: BM25 + multilingual E5 + character TF-IDF + RapidFuzz + RRF + business/availability ranking.
- The other rows ablate retrieval sources or soft business boosts. Hard price/discontinued filters remain on in every variant.
- Judgments are generated from catalogue metadata by `evaluation/build_judgments.py`; they are not human relevance labels.
- `no-match success` is the share of deliberately unanswerable queries that returned zero results.
