# Synthetic search evaluation - test split

> **Synthetic data only.** These numbers come from a generated catalogue and
> machine-labelled judgments. They are not real Thelawala performance.

Top-k: 10

| Variant | P@10 | R@10 | NDCG@10 | MRR | Zero-result | No-match success | Constraint violations | p50 ms | p95 ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bm25 | 0.6500 | 0.5747 | 0.9154 | 0.9688 | 20.00% | 100.00% | 0 | 10.0 | 20.4 |
| bm25_char | 0.6625 | 0.6001 | 0.9400 | 1.0000 | 20.00% | 100.00% | 0 | 15.8 | 27.1 |
| bm25_dense | 0.6625 | 0.5949 | 0.9407 | 1.0000 | 20.00% | 100.00% | 0 | 46.1 | 67.7 |
| hybrid | 0.6500 | 0.5890 | 0.9308 | 1.0000 | 20.00% | 100.00% | 0 | 57.7 | 80.0 |
| hybrid_business | 0.6687 | 0.5996 | 0.9452 | 1.0000 | 20.00% | 100.00% | 0 | 64.4 | 104.9 |

## Notes

- `hybrid_business` is the full system: BM25 + multilingual E5 + character TF-IDF + RapidFuzz + RRF + business/availability ranking.
- The other rows ablate retrieval sources or soft business boosts. Hard price/discontinued filters remain on in every variant.
- Judgments are generated from catalogue metadata by `evaluation/build_judgments.py`; they are not human relevance labels.
- `no-match success` is the share of deliberately unanswerable queries that returned zero results.
