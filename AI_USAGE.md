# AI usage

## Tools used

- **OpenCode coding agent** (the assistant used to build and review this
  repository). It was used for architecture, Python implementation, Next.js UI
  work, debugging, test authoring and documentation.
- **Local Python tooling** for validation: pytest, the FastAPI test client, the
  evaluation runner, the data audit script, the load smoke test and a
  Chrome DevTools Protocol browser check.
- **No generative LLM API is called by the product at runtime.** Search uses
  BM25, TF-IDF, RapidFuzz, reciprocal rank fusion, deterministic business rules
  and the local multilingual E5 embedding model (`intfloat/multilingual-e5-small`).
  E5 is an embedding model, not a chat/completion dependency.
- **No DeepSeek key or other paid LLM key is required or configured.** No API
  key is committed to the repository.

## What AI assistance was used for

- Scaffolding the Python package, FastAPI service, Streamlit app, evaluation
  runner and Next.js storefront.
- Drafting and refactoring the query parser, retrievers, ranker, batch runner,
  tests and documentation.
- Adding query-adaptive RRF profiles, constrained-query candidate overfetch,
  filter-aware eligible-SKU prechecks and the optional BM25F index.
- Debugging the typeahead image mapping, prefix fallback, Unicode aliases,
  brand/category fallback, cheapest-first ordering and chocolate-variant
  ranking.
- Explaining trade-offs and writing the synthetic-data/business-rule notes.

## What was checked independently

AI output was not accepted as evidence by itself. The final build was checked
with:

```powershell
python -m pytest -q
python -m thelawala_search.batch --input examples\batch_queries.txt --output examples\batch_results.jsonl --top-k 10 --no-semantic
python evaluation\evaluate.py --split test --top-k 10
python scripts\audit_data.py
python scripts\load_test.py --base-url http://127.0.0.1:8000 --requests 60 --concurrency 4
```

Additional checks:

- Manual inspection of the generated catalogue, inventory joins, missing
  inventory rows, stale rows and discontinued products.
- API smoke tests for search, suggestions, facets, pagination, product detail
  and error cases.
- Browser end-to-end checks for home, live typeahead, product modal, filters,
  cart, URL state and mobile layout, including console-error checks.
- Spot checks of the example query set (`paalu`, `दूध`, `kandi pappu`,
  `panner`, `MILK CHOCOLAATE`, `oil under 200`, `cheap rice`, `godavari milk`,
  `deccan gold oil`, `fish`, `phone recharge`, `xyz123random`).
- Review of every reported metric against the synthetic benchmark and the
  generated judgments.

## Human responsibility

- All synthetic data, benchmark judgments and metrics are development fixtures.
  They are not claims about real Thelawala traffic, inventory, revenue or
  conversion.
- AI-written code and prose still require human review before production use.
- The checked-in `AI_USAGE.md`, `README.md`, `DATA_DISCLAIMER.md` and generated
  reports should be reviewed by the candidate/team submitting the assignment.
- If any tool or assistant used outside this repository is added later, record
  it here and re-run the verification commands above.
