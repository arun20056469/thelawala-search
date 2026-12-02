# Synthetic data disclaimer

Everything in this project is a **synthetic demonstration** built from generated
fixtures supplied for the Thelawala exercise.

- `data/raw/catalog.csv`, `inventory.csv` and `search_log.jsonl` are synthetic.
- `evaluation/queries.jsonl` and `evaluation/relevance_judgments.jsonl` are
  synthetic and machine/rule-labelled. They are not human relevance judgments.
- Metrics in `evaluation/reports/` measure performance on those fixtures. They
  are **not** real Thelawala search quality, revenue, conversion, availability or
  customer behaviour.
- The catalogue contains deliberate gaps and quirks (for example, missing
  inventory rows and category placements that do not match the category names).
  The engine reports those limitations rather than inventing stock.
- Do not use these numbers in investor, customer or production claims without a
  real-data evaluation and human review.

The original source dataset at `D:\Two_theta\thelawala_synthetic_dataset` was
not modified.
