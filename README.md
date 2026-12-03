# Thelawala Grocery Search (synthetic demo)

A local hybrid grocery-search reference implementation built for the Two Theta
take-home assignment. It includes the Python search engine, Streamlit app,
FastAPI service, exact batch JSONL runner and a Next.js storefront.

> **Synthetic data only.** The catalogue, inventory, search log, relevance
> judgments and all reported metrics are generated fixtures. They do not describe
> real Thelawala traffic, inventory, revenue, conversion or customer behaviour.
> Do not present the numbers below as production performance. AI tools and the
> independent checks used during development are recorded in
> [`AI_USAGE.md`](AI_USAGE.md).

For the client demo, see
[`docs/CLIENT_DEMO_GUIDE.md`](docs/CLIENT_DEMO_GUIDE.md) and
[`docs/DEMO_RUNBOOK.md`](docs/DEMO_RUNBOOK.md). For recording, publishing and
the Render/Vercel deployment path, see
[`docs/DEMO_VIDEO_SCRIPT.md`](docs/DEMO_VIDEO_SCRIPT.md) and
[`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md). For a detailed technical
walkthrough of the search pipeline, ranking rules, evaluation and a Google
research map, see
[`docs/SEARCH_IMPLEMENTATION.md`](docs/SEARCH_IMPLEMENTATION.md).

## What is implemented

- **Query understanding**: Unicode normalization, English/Hindi/Telugu
  transliteration aliases plus Devanagari and Telugu script aliases,
  brand/category detection, price range and cheapest-first parsing, pack-size
  parsing, conservative spell correction and no-match gating.
- **Retrieval**: BM25 over product fields (with an optional BM25F index that
  combines weighted field term frequencies before saturation), multilingual E5
  dense retrieval (`intfloat/multilingual-e5-small`), character TF-IDF,
  RapidFuzz over a shortlist, and a metadata retriever for size-only and
  structured queries.
- **Fusion**: query-adaptive weighted Reciprocal Rank Fusion (RRF). Typo,
  transliteration, brand and price/pack-size profiles adjust the source
  weights per query; the base weights remain the fallback.
- **Ranking**: hard price and discontinued-product filters applied before
  candidate ranking; a deeper eligible candidate pool for constrained queries;
  soft brand, pack-size, category, private-label, popularity and affinity
  boosts; explicit availability tiers.
- **Interfaces**: a Next.js grocery storefront with ten-item live typeahead,
  versioned FastAPI endpoints, command-line search, a package-level
  `search(query)` that returns SKU ids, exact JSONL batch search, a Streamlit
  demo, and a synthetic benchmark with P@10, R@10, NDCG@10, zero-result rate,
  constraint violations and p50/p95 latency.
- **Honest inventory handling**: products without inventory rows stay
  `unknown`; out-of-stock products can be shown with restock dates but are
  ordered below in-stock products.
- **Tests**: pytest coverage for normalization, parsing, script aliases,
  cheapest-first intent, data joins, retrieval, adaptive fusion, BM25F,
  filter-aware candidate eligibility, ranking, constraints, chocolate-variant
  intent, batch output, evaluation metrics, storefront service/API pagination,
  facets, typeahead prefix fallback and static portal assets. The suite
  currently has 114 passing tests.

## Quick start

From `D:\Two_theta\thelawala-search`:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# or: pip install -e ".[dev]"

# Optional but recommended: warm/validate indexes and build the E5 cache.
python scripts\build_indexes.py

# Recommended: start the Next.js storefront and FastAPI search service together.
python run_platform.py
# open http://127.0.0.1:3000

# Faster local run without loading E5
python run_platform.py --no-semantic

# Production-style Next.js server (builds unless --no-build is passed)
python run_platform.py --prod --no-semantic
python run_platform.py --prod --no-build --no-semantic   # reuse last build

# API and legacy static portal only
python portal.py --port 8000 --no-semantic

# Single query
python -m thelawala_search.cli "godavari milk" --top-k 5

# Assignment-style Python API: at most 10 SKU ids
python -c "from thelawala_search import search; print(search('paalu'))"

# Exact batch contract: {"query": "...", "results": ["SKU...", ...]}
python -m thelawala_search.batch --input examples\batch_queries.txt --output examples\batch_results.jsonl --top-k 10 --no-semantic

# Streamlit app
python -m streamlit run app.py

# Tests
python -m pytest
```

The Next.js storefront requires Node.js 20+ and npm; `run_platform.py` installs
the frontend dependencies automatically when `frontend/node_modules` is missing.
The first E5 build downloads and embeds the catalogue (roughly two minutes on a
CPU laptop in this environment). Later runs load
`artifacts/semantic_e5_small.npz`. If the model or cache is unavailable, the
engine reports dense retrieval as disabled rather than substituting an
English-only model.

## CLI

```powershell
python -m thelawala_search.cli "paalu"
python -m thelawala_search.cli "oil under 200" --top-k 10 --explain
python -m thelawala_search.cli "atta 5kg" --json
python -m thelawala_search.cli "panner" --no-semantic
```

Useful flags:

| Flag | Meaning |
|---|---|
| `--top-k` | Number of results (default 10). |
| `--explain` | Show ranking reasons and score breakdown. |
| `--json` | Emit the full response object as JSON. |
| `--no-semantic` | Disable E5 for a fast lexical-only run. |
| `--config` | Use a different `search_config.yaml`. |
| `--root` | Point at another project root. |

## Python API

The assignment-style entry point returns at most ten ranked SKU ids:

```python
from thelawala_search import search

skus = search("paalu")
assert len(skus) <= 10
```

`search()` builds and caches the default engine on first use. Pass
`semantic=False` for a fast lexical-only engine, or use the richer engine when
parsed intent, ranking reasons and diagnostics are needed:

```python
from thelawala_search.engine import SearchEngine

engine = SearchEngine.from_config()
response = engine.search("oil under 200", top_k=10)
print(response.parsed.price_max)
print(response.diagnostics)
print(engine.search_skus("oil under 200"))
```

## Batch JSONL

`batch.py` accepts either plain text lines or JSONL objects with a `query` field.
The default output is the exact assignment contract, one valid JSON object per
line, with at most ten real SKU ids:

```jsonl
{"query": "milk", "results": ["SKU0025", "SKU0026", "SKU0017"]}
```

```powershell
python -m thelawala_search.batch `
  --input examples\batch_queries.txt `
  --output examples\batch_results.jsonl `
  --top-k 10 `
  --no-semantic
```

A checked-in sample input/output pair is in `examples/`. Blank lines are
skipped, an unanswerable query returns `[]`, and a single failed query does not
stop the batch. The stderr summary reports query count, errors, zero-result
count and average latency.

Use `--format full` when tuning. That richer format adds parsed constraints,
ranked result objects, latency, diagnostics, the input `id` and an `error`
field. The default `ids` format deliberately contains only `query` and
`results` so it matches the requested batch schema exactly.

The checked-in `examples/batch_results.jsonl` was generated with
`--no-semantic` for a fast, deterministic sample. Omit that flag to run the full
hybrid engine.

## Streamlit demo

```powershell
python -m streamlit run app.py
```

If `streamlit` is not recognized as a command, use the `python -m streamlit`
form above; it does not depend on the user-site `Scripts` directory being on
`PATH`.

The sidebar exposes result count, E5 enable/disable, index status and example
queries. The results show price, pack size, availability, restock date when
known, score, ranking reasons and diagnostics. The UI keeps the synthetic-data
disclaimer visible.

## Next.js storefront and API

The primary interface is a Next.js App Router storefront in `frontend/`,
backed by the existing FastAPI `/api/v1` contract. It behaves like a grocery
buying site rather than a search debug screen: category navigation, a live
ten-item typeahead, product imagery, faceted filters, sorting, pagination,
product details and a local demo basket. The original static portal remains
available at FastAPI `/` as a fallback.

```powershell
python run_platform.py                       # dev server, both processes
python run_platform.py --no-semantic          # faster lexical-only demo
python run_platform.py --prod --no-semantic   # production Next.js server
python run_platform.py --backend-port 8001 --frontend-port 3001
python portal.py --port 8000                 # API + legacy static portal only
python -m thelawala_search.api               # equivalent API module entry point
```

Open `http://127.0.0.1:3000/` for the Next.js storefront and
`http://127.0.0.1:8000/docs` for the generated OpenAPI documentation. Set
`THELAWALA_SEMANTIC=0` to disable E5, or `THELAWALA_HOST`/`THELAWALA_PORT` to
change the API bind address. The frontend proxies `/api/:path*` to
`BACKEND_URL` (or `THELAWALA_API_URL`), defaulting to
`http://127.0.0.1:8000`.

### Public demo deployment

The repository includes a one-service Render Blueprint for the API
([`render.yaml`](render.yaml)) and a lightweight
[`requirements-deploy.txt`](requirements-deploy.txt). The public demo runs
without E5 so it fits on a small free instance; the full local demo keeps E5
enabled. For a free 24/7 public URL (Vercel storefront + Render API + a free
keep-alive monitor), follow
[`docs/FREE_24_7_DEPLOYMENT.md`](docs/FREE_24_7_DEPLOYMENT.md). See
[`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) for the other deployment options and
temporary Cloudflare-tunnel instructions.

For a captioned demo video, install Playwright and run:

```powershell
cd frontend
npm install --no-save playwright
npx playwright install chromium
cd ..
node frontend/scripts/record-demo.mjs
```

The output is written to `artifacts/demo/thelawala-search-demo.webm` with
screenshots beside it. See
[`docs/DEMO_VIDEO_SCRIPT.md`](docs/DEMO_VIDEO_SCRIPT.md) for the storyboard,
manual screen-recording commands and Google Drive upload checklist.

### Search-as-you-type

Typing at least two characters triggers a debounced
`GET /api/v1/suggest?q=...&limit=10`. Up to ten real product recommendations
appear while the query is still incomplete; pressing Enter is not required.
Recent searches and category shortcuts fill the panel before the first
keystroke.

The hybrid engine handles complete grocery queries. If it finds no exact
grocery term, the storefront service uses a conservative catalogue-prefix
fallback so `mil` finds milk and `sunfl` finds sunflower oil. The UI labels
these results as **prefix matches, not exact terms**. Unrelated input still
returns zero results. This fallback only runs after normal retrieval has
failed; it does not alter the evaluated ranking or benchmark labels.

### Product imagery

Product images are illustrative and are stored locally under
`frontend/public/images/catalog`. Images are mapped deterministically by
product name/category and are credited in
`frontend/public/images/catalog/credits.json`. **Product images are
illustrative; catalogue, inventory, prices, badges and delivery promises are
synthetic.** No image depicts an actual Thelawala product.

API endpoints:

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/health` | Runtime, catalogue and retriever status. |
| `GET /health` | Root alias for `/api/v1/health`, for simple probes. |
| `GET /api/v1/health/live` | Process liveness. |
| `GET /api/v1/health/ready` | Readiness; `503` until the engine is built. |
| `GET /api/v1/meta` | Portal metadata, categories, brands, sort options and labels. |
| `GET /api/v1/categories` | Category counts, in-stock counts and icons. |
| `GET /api/v1/search` | Hybrid search or catalogue browse with filters and pagination. |
| `GET /api/v1/suggest` | Typeahead products, query ideas and category suggestions. |
| `GET /api/v1/products/{sku}` | Active product detail; discontinued/unknown SKUs return `404`. |

`/api/v1/search` parameters:

| Parameter | Meaning |
|---|---|
| `q` | Free-text query. Empty means browse the catalogue. |
| `page`, `page_size` | Page number and page size; API maximum is 60. |
| `category`, `brand` | Repeatable or comma-separated hard filters. |
| `availability` | `in_stock`, `unknown` or `out_of_stock`; repeatable. |
| `min_price`, `max_price` | Hard storefront price bounds. |
| `sort` | `relevance`, `popular`, `price_asc`, `price_desc` or `name_asc`. |
| `private_label` | Restrict to Thelawala private-label products. |

Text search keeps the query's parsed price limits, brand/size preferences and
discontinued-product exclusion, then applies the explicit storefront filters.
Response bodies include `request_id`, `latency_ms`, `total`, `total_pages`,
`facets`, `interpreted` query state and a compact diagnostics block. Every
response is marked `synthetic: true`.

The basket is browser-local and intentionally does not call a checkout,
payment, delivery or account service. The portal is a reference
implementation, not a production storefront.

### Warm latency

On this environment the full hybrid benchmark remains below the 300 ms warm
p95 target (see the evaluation table above). The portal API adds service,
faceting and JSON serialization overhead. Cold start is dominated by loading
the catalogue and, when enabled, the E5 model/cache; `/health/ready` stays
`503` until that work completes. In a local mixed smoke test with E5 enabled
(60 requests, concurrency 4), the portal recorded p50 68 ms and p95 280 ms.
Latency varies with CPU contention, so rerun the load script rather than
treating one number as an SLO.

## Scaling path

The current service is deliberately a single-process, in-memory reference
implementation. It is API-shaped and paginated so it can be replaced behind a
gateway without changing the browser contract, but it is not production
certified.

At roughly **20,000 SKUs**, in-memory BM25 and character indexes still fit on a
single development box, but cold index build time, per-worker memory and E5
startup become the practical constraints (about 18x the current catalogue).
Keep a prebuilt/shared index, precompute or cache embeddings, cap candidate
depth, cache typeahead pages and move to a shared search service before running
multiple API workers. The current code does not claim a 20k benchmark; run a
sized load test before using that number as a capacity plan.

For a larger catalogue:

- Put BM25/dense retrieval in a shared search service or vector index
  (OpenSearch/Elasticsearch, a vector database, or a managed search product)
  instead of rebuilding in-memory indexes inside each API worker.
- Serve embeddings from a dedicated batch/online embedding service and cache
  query embeddings; keep the E5 model out of the request process.
- Use cursor/search-after pagination and a bounded candidate depth rather than
  materialising a ranked preview. The current
  `search.portal_result_cap: 500` protects a request but means a text query's
  exact total can exceed the accessible preview; the UI labels this as a capped
  ranked preview.
- Cache typeahead suggestions and popular browse pages at the edge. The
  in-process suggestion cache is a local optimisation, not a distributed
  cache.
- Add authentication/authorization, rate limiting, restricted CORS, request
  quotas, structured tracing, dashboards and load tests. The demo CORS policy
  is intentionally open for local use only.
- Treat price, stock and discontinued status as feeds with freshness SLAs.
  Missing or stale inventory must remain visibly uncertain rather than being
  promoted to "in stock".

Tuning knobs live in `configs/search_config.yaml`: `retrieval.candidate_depth`,
`search.portal_page_size`, `search.portal_max_page_size`,
`search.portal_result_cap` and `business.out_of_stock_visible`.

### Local load smoke test

With a portal running, measure mixed search/browse/typeahead traffic:

```powershell
python scripts\load_test.py --base-url http://127.0.0.1:8000 --requests 60 --concurrency 4
```

The script reports p50/p95/p99 latency and the HTTP error rate. It is a local
smoke test, not a capacity-planning benchmark or a production SLO claim. Use
`--max-p95-ms 300` if you want it to fail a CI-style latency check.

## Pipeline

```text
query
  -> normalization + transliteration/alias expansion
  -> price / pack-size / brand / category parsing
  -> hard-filter eligibility set (price, discontinued, storefront filters)
  -> BM25 | E5 dense | character TF-IDF | RapidFuzz | metadata
  -> query-adaptive weighted RRF
  -> hard filters re-checked in the ranker
  -> business/availability ranking
  -> top-k results + diagnostics
```

### Adaptive fusion and constrained retrieval

RRF is still the fusion method, but source weights now have small
multiplicative profiles:

- **Constrained** (`price`, `pack size`, storefront filters): metadata and BM25
  get a modest lift; broad dense/character evidence is slightly damped.
- **Brand**: BM25 gets a modest lift because exact brand tokens are strong.
- **Typo**: character TF-IDF and RapidFuzz get a lift, while BM25 is slightly
  damped.
- **Transliteration**: E5 gets a lift for curated Latin transliterations
  (`paalu`, `doodh`) and non-Latin scripts.

Profiles compose, so `doodh under 60` uses both the constrained and
transliteration profiles. The configured multipliers are deliberately small,
bounded and data-driven; the base RRF weights remain the fallback when no
profile applies.

Constrained queries also retrieve a deeper candidate pool
(`retrieval.constrained_candidate_depth`, default 300) and pre-compute the
eligible SKU set before retrieval. Discontinued and hard-filtered products
therefore cannot consume the top-100 candidate budget and create a false
zero-result. The ranker still re-checks every hard constraint before returning a
result.

BM25 has two implementations:

- `field_norm` (default): per-field BM25 scores, each normalised by its field
  maximum and summed with field weights.
- `bm25f`: combines weighted field term frequencies before BM25 saturation.
  It is available and benchmarked, but the default remains `field_norm` because
  it performed slightly better on the full synthetic E5 run.

### Query parsing details

- Price phrases supported include `under 200`, `below ₹500`,
  `between 100 and 300`, `above 200`, `200 se kam`, `₹200`, and
  `₹100 se kam`.
- Cheapest intent supports `cheap`, `cheapest`, `lowest price` and `budget`.
- Pack sizes supported include `500 g`, `1 kg`, `500ml`, `1 L`, `12 pcs`,
  `sachet`, `4 x 100 g`, `pack of 6`, and `2 dozen`.
- Script aliases include Devanagari and Telugu forms such as `दूध`, `पेरुगु`
  and `నూనె` alongside romanised `paalu`, `doodh` and `panner`.
- A brand that does not sell the requested category is recorded as a warning
  and removed from the active brand preference; the category still drives the
  result (see `deccan gold oil`).
- Typos are corrected only when a whole-string match is strong. This prevents
  `dragonfruit` from being "corrected" to `fruit`.
- Queries with no recognizable grocery intent and confidence below the gate
  return zero results instead of coincidental character matches.

### Ranking details

- **Hard constraints**: price bounds and `status=discontinued` are removed
  before ranking. Price and discontinued status are not soft preferences.
- **Soft constraints**: brand and pack-size matches receive strong boosts, but
  near alternatives remain visible when the exact combination is unavailable.
- **Brand + product type**: if the requested brand has no product in the
  requested category (for example `deccan gold oil` when Deccan Gold sells rice
  and dal), the impossible brand preference is ignored with a visible warning
  and the product category wins.
- **Cheapest-first**: `cheap`, `cheapest`, `lowest price` and `budget` set
  `price_sort=asc`. Matching product types stay ahead of unrelated cheap
  candidates, then price ascending is applied.
- **Variant intent**: `MILK CHOCOLAATE` is corrected to the chocolate concept
  and boosted toward the flavoured-milk variants. A plain `milk` query still
  penalises flavoured milk and milk powder unless the customer asks for them.
- **Availability order**: in-stock, then unknown availability, then
  out-of-stock with restock ETA. Out-of-stock results can be hidden with
  `business.out_of_stock_visible: false`.
- **Coincidental-match floor**: weak character/fuzzy candidates below 35% of
  the strongest fused candidate are removed before availability tiering. This
  stops an unrelated in-stock item from outranking a relevant out-of-stock or
  unknown-availability product. The floor is skipped for tiny candidate sets
  and low-confidence queries.
- **Private label**: a small boost applies only when the product is already
  relevant.
- **Popularity/affinity**: only weak log-derived signals from the supplied
  synthetic search log; no claim of real-world learning.

### Business decisions (B1-B7)

| Decision | Choice and reason |
|---|---|
| **B1. Private label vs customer brand** | An explicit brand is a soft preference and receives an exact/partial boost. Thelawala private-label products get only a small boost when they are already relevant and no brand was requested. If the brand has no product in the requested category, the category intent wins rather than hiding useful products behind an impossible brand filter. |
| **B2. Out-of-stock products** | Show in-stock first, then unknown availability, then out-of-stock with the restock date when it exists. Out-of-stock products remain visible by default because a customer may want to restock later; `business.out_of_stock_visible: false` hides them. Never invent stock. |
| **B3. Budget and cheapest requests** | Price limits (`under`, `below`, `between`, regional phrases) are hard filters. `cheap`/`cheapest` sorts matching product types by price ascending; it does not let an unrelated cheap item outrank the requested product type. |
| **B4. Pack-size preference** | Exact pack size is boosted, a close size within 10% is boosted less, and other sizes remain visible. Pack size is a preference unless the storefront applies an explicit filter. |
| **B5. Generic vs specific products** | Generic `milk` or `oil` queries use names, aliases and category context, and penalise adjacent products such as milk powder, flavoured milk or hair oil unless the query asks for them. Explicit variant terms (for example chocolate) add a positive intent boost. Queries with no grocery intent return zero. |
| **B6. Discontinued and missing inventory** | Discontinued products are always excluded. Missing inventory rows become `availability=unknown`; stale inventory is flagged rather than promoted to in-stock. Data-quality gaps stay visible in the response. |
| **B7. Historical log signals** | The synthetic search log contributes only weak popularity and query/click affinity. Clicks and purchases are position-discounted; sponsored or unverified events are not used to force ranking. The log is too small for real learning-to-rank, so it is not presented as production personalisation. |

## Evaluation

The benchmark contains 100 queries: 60 `dev` and 40 `test`. Relevance grades
are generated by `evaluation/build_judgments.py` from catalogue metadata and
structured constraints. They are **AI/rule-derived, not human judgments**. Spot
check them before using any metric for a decision.

Final test-split table (top-10, synthetic):

| Variant | P@10 | R@10 | NDCG@10 | MRR | Zero-result | No-match success | Constraint violations | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bm25 | 0.6500 | 0.5747 | 0.9154 | 0.9688 | 20.00% | 100.00% | 0 | 8.1 | 17.9 |
| bm25_char | 0.6625 | 0.6001 | 0.9399 | 1.0000 | 20.00% | 100.00% | 0 | 12.8 | 21.2 |
| bm25_dense | 0.6656 | 0.5973 | 0.9427 | 1.0000 | 20.00% | 100.00% | 0 | 41.6 | 67.2 |
| hybrid | 0.6500 | 0.5890 | 0.9309 | 1.0000 | 20.00% | 100.00% | 0 | 53.5 | 85.9 |
| hybrid_business | 0.6719 | 0.6020 | 0.9472 | 1.0000 | 20.00% | 100.00% | 0 | 55.1 | 90.0 |
| **hybrid_business_adaptive** | **0.6750** | **0.6044** | **0.9496** | **1.0000** | 20.00% | 100.00% | **0** | **56.0** | **83.1** |
| hybrid_business_adaptive_bm25f | 0.6719 | 0.6020 | 0.9473 | 1.0000 | 20.00% | 100.00% | 0 | 54.4 | 80.5 |

`hybrid_business_adaptive` is the default full system. `hybrid_business` keeps
static RRF weights and is the main ablation for the adaptive-fusion change.
`hybrid_business_adaptive_bm25f` uses the optional BM25F index; on this small
synthetic set it did not beat the default field-normalised BM25, so BM25F is
available but not the default. The other rows ablate retrieval sources or soft
business boosts while keeping hard filters enabled.

The 20% zero-result rate is expected: 8 of 40 test queries are deliberately
unanswerable, and the full system correctly returns zero for all 8. The warm
p95 is below the 300 ms target in this environment; latency varies a little
between runs. Gains from the V2 changes are modest and synthetic: P@10 moved
from 0.6687 to 0.6750 and NDCG@10 from 0.9452 to 0.9496 versus the previous
full-system report, with zero constraint violations.

Reproduce:

```powershell
python evaluation\evaluate.py --split test --top-k 10
python evaluation\evaluate.py --split dev --top-k 10
python evaluation\evaluate.py --split all --no-semantic
```

Reports are written to `evaluation/reports/`. See
`evaluation/reports/EVALUATION_REPORT.md` for the narrative report and
`evaluation/README.md` for metric definitions. `evaluation/build_judgments.py`
regenerates the machine-labelled judgments.

### Interpretation caveats

- The catalogue has 1,100 products, 42 brands and 11 categories; it is small.
- The search log has 1,000 events but only 25 unique queries; it is not enough
  for real learning-to-rank.
- The benchmark was used iteratively during development, so the test split is
  not a pristine held-out set. Treat all numbers as synthetic development
  signals, not evidence of production quality.
- One dev query (`Fortune sunflower oil 1L under 200`) has no matching product.
  Because brand and pack size are soft preferences, the engine surfaces price-
  eligible alternatives; the strict judgment gives those alternatives zero
  relevance. This is a known limitation of combining soft brand/size behaviour
  with an over-constrained benchmark label.
- Missing inventory rows are intentionally not treated as "in stock". Look for
  `availability: unknown` in the output.
- Stale inventory is flagged when the inventory date is more than
  `data.stale_inventory_days` old; staleness does not silently become stock.

## Configuration

Main settings live in `configs/search_config.yaml`:

- retrieval depths, constrained-query overfetch and BM25 field weights /
  `method: field_norm|bm25f`;
- E5 model name, prefixes and cache filename;
- character n-gram range and TF-IDF feature limit;
- fuzzy scorer, cutoff and shortlist size;
- RRF `k`, base source weights and query-adaptive profile multipliers;
- business hard/soft constraints and availability mode;
- app examples and default top-k.

`configs/business_rules.yaml` contains category-specific ranking rules.
`configs/synonyms.yaml` contains curated transliteration and grocery synonyms.

## Project layout

```text
thelawala-search/
  README.md                      Setup, decisions, metrics and limitations
  AI_USAGE.md                    AI tools, usage and independent checks
  DATA_DISCLAIMER.md             Synthetic-data statement
  run_platform.py                Starts FastAPI + Next.js together
  portal.py                      API + legacy static portal launcher
  app.py                         Streamlit app
  examples/                      Sample batch input and exact JSONL output
  frontend/                      Next.js App Router grocery storefront
    app/                         Routes, layout and design system
    components/                  Header, typeahead, cards, filters, cart, modal
    lib/                         API client, URL state, formatting, images
    public/images/catalog/       Local illustrative product imagery + credits
  web/                           Legacy static storefront fallback
  configs/                       Search, business and synonym configuration
  data/raw/                      Copied synthetic catalogue/inventory/log
  evaluation/                    Query set, judgments, evaluator and reports
  scripts/                       Index warm-up, data audit and load smoke test
  src/thelawala_search/          Engine, retrievers, parser, ranker, service, API,
                                 CLI, batch and package-level search() API
  tests/                         Pytest suite
  artifacts/                     Cached E5 embeddings
```

## Known limitations

- The synthetic catalogue has deliberate quirks: no eggs, no brinjal/eggplant,
  no drumstick (munagakaya), no masoor/red lentils, no fish, ghee filed under
  `Dairy & Eggs`, peanut butter under `Packaged Foods`, and several impossible
  brand/product combinations. Those unsold-item queries return `[]` rather than
  inventing a related product. Category aliases are adapted to the data rather
  than pretending the catalogue is clean.
- BM25 and character TF-IDF are in-memory; the E5 cache is the only persisted
  index. This is intentional for a local reference build, not a production
  serving design.
- The Next.js storefront and legacy portal have no authentication, checkout,
  payments, delivery integration or multi-user basket. The cart is browser-local
  demo state, and checkout shows a demo-only notice.
- Product photography is illustrative and not a claim that the synthetic
  catalogue corresponds to real products or packaging.
- The portal API is a single-process reference service. It is paginated and
  versioned, but a large catalogue needs an external search index, shared cache
  and load testing before serving real traffic.
- The optional cross-encoder reranker is disabled by default and not part of the
  reported metrics. It exists as an extension point.
- The transliteration layer is curated, not a complete language model. It
  covers the query patterns in the synthetic benchmark and common grocery terms.
- No real user feedback, click model, stock feed or price feed is connected.

## Submission checklist

| Requirement | Where |
|---|---|
| Working search function returning at most 10 SKU ids | `from thelawala_search import search`; also `SearchEngine.search_skus()` |
| Streamlit app | `app.py`; `python -m streamlit run app.py` |
| FastAPI service | `src/thelawala_search/api.py`; `python -m thelawala_search.api` or `portal.py` |
| Exact JSONL batch output | `python -m thelawala_search.batch ...`; default `--format ids` |
| Small batch input and result | `examples/batch_queries.txt`, `examples/batch_results.jsonl` |
| Tests | `tests/`; `python -m pytest` (114 tests) |
| Business decisions B1-B7 | `README.md`, section **Business decisions (B1-B7)** |
| AI usage disclosure | `AI_USAGE.md` |
| Dependencies | `requirements.txt`; optional editable install in `pyproject.toml` |
| Data-quality handling | `evaluation/reports/data_quality.md`; unknown/stale/discontinued handling in `data_loader.py` and `ranker.py` |
| Metrics and latency | `evaluation/reports/evaluation_test.md`; P@10, R@10, NDCG@10, zero-result, violations, p50/p95 |
| 20,000-product consideration | `README.md`, section **Scaling path** |
| Public deployment config | `render.yaml`, `requirements-deploy.txt`, `docs/DEPLOYMENT.md` |
| Demo recording script | `frontend/scripts/record-demo.mjs`, `docs/DEMO_VIDEO_SCRIPT.md` |
| Synthetic-data labelling | `DATA_DISCLAIMER.md`, every report and the UI |

## Source data

The original dataset at `D:\Two_theta\thelawala_synthetic_dataset` was copied
into `data/raw/` and left untouched. See `data/SOURCE_DATA_README.md` and
`evaluation/reports/data_quality.md` for the audit.
