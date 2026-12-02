# Thelawala Search — Client Demo Guide

> **Synthetic demo only.** The catalogue, inventory, prices, search log, queries
> and relevance judgments are generated fixtures. Metrics describe this
> generated benchmark, not real Thelawala customers, revenue or availability.
> Product images are illustrative. No runtime generative LLM or paid LLM API is
> used.

This is the client-facing guide for the search demo. It explains what was
built, which requirement each demo scene proves, what to click, what the client
should expect to see, and which claims are safe to make.

For deeper technical details, see
[`SEARCH_IMPLEMENTATION.md`](SEARCH_IMPLEMENTATION.md). For the operator
checklist and recovery steps, see [`DEMO_RUNBOOK.md`](DEMO_RUNBOOK.md).

---

## 1. Demo objective

Show that the search layer can handle real grocery-shopping language:

- messy, short and multilingual queries
- price and pack-size intent
- brand and category intent
- typo and transliteration noise
- hard constraints that must never be violated
- honest empty results when the catalogue genuinely cannot answer
- a storefront experience with typeahead, facets, sorting and pagination
- a documented quality and latency story

The demo should feel like a grocery storefront, not a search debug screen.

### The three messages to leave with the client

1. **Relevant results for messy grocery queries.** The engine combines lexical,
   semantic, character and fuzzy retrieval instead of relying on exact keyword
   matching.
2. **Hard constraints are respected.** Price and discontinued-product rules are
   enforced, not merely used as ranking hints.
3. **The system is honest.** Missing inventory stays unknown, discontinued items
   are excluded, and unsold products return an empty result instead of a
   misleading near-match.

---

## 2. What the client will see

| Area | Demo experience |
|---|---|
| Storefront | Next.js grocery site at `http://127.0.0.1:3000/` |
| Live search | Ten-item typeahead after two characters |
| Search results | Product cards with price, pack size, availability, reasons and score |
| Query understanding | Visible interpreted-query chips for price, size, brand and category |
| Filters | Category, brand, availability, price and private-label facets |
| Sorting | Relevance, popularity, price ascending/descending and name |
| Pagination | 24 products per page in the storefront |
| Product detail | Modal/detail view with synthetic product information |
| API | FastAPI OpenAPI at `http://127.0.0.1:8000/docs` |
| Operations | `/health`, `/api/v1/health/ready`, request IDs and latency fields |
| Alternate interfaces | Python `search(query)`, CLI, batch JSONL and Streamlit app |

The basket is browser-local demo state. There is no checkout, payment, delivery
or account service.

---

## 3. Requirement coverage matrix

| Requirement | What was delivered | How to show it |
|---|---|---|
| Search function returning at most 10 SKU ids | Package-level `search(query)` and `SearchEngine.search_skus()` | Python snippet or API top-10 response |
| Natural-language grocery search | Query parser plus five retrieval sources | `milk`, `doodh under 60`, `atta 5kg` |
| Multilingual and transliterated queries | E5 multilingual embeddings plus curated aliases | `paalu`, `panner`, Devanagari/Telugu examples |
| Budget and price constraints | Hard price filters with parsed min/max | `doodh under 60`, `oil under 200` |
| Pack-size intent | Mass/volume/count parser and exact/close matching | `atta 5kg`, `500 ml`, `12 pcs` |
| Typo tolerance | Character TF-IDF, RapidFuzz and conservative correction | `MILK CHOCOLAATE` |
| Brand and category handling | Brand/category detection and soft boosts | `godavari milk`, `deccan gold oil` |
| Hard constraints | Price and discontinued status enforced before and after ranking | Diagnostics show zero violations |
| Honest no-result behaviour | Confidence gate and no-match reason | `fish`, `xyz123random` |
| Inventory data quality | Missing/stale inventory becomes unknown; discontinued excluded | Product cards and data-quality report |
| Hybrid retrieval and ranking | BM25, E5, character TF-IDF, RapidFuzz, metadata, adaptive RRF | Sidebar retriever status and diagnostics |
| Storefront UX | Typeahead, facets, sort, pagination, product detail, demo basket | Click through the storefront |
| FastAPI service | Versioned endpoints, health, metadata, search, suggest, product | `http://127.0.0.1:8000/docs` |
| Python API | `from thelawala_search import search` | Run the snippet below |
| Batch JSONL | Exact `{"query": ..., "results": [...]}` contract | Run the batch command |
| Streamlit app | Alternate demo interface | `python -m streamlit run app.py` |
| Tests | 114 passing tests | `python -m pytest -q` |
| Business decisions B1–B7 | Documented choices and demo behaviour | Use the examples in this guide |
| Data-quality handling | Audit, unknown/stale semantics and synthetic quirks | `evaluation/reports/data_quality.md` |
| Metrics and latency | P@10, R@10, NDCG@10, zero-result, violations, p50/p95 | Metrics slide in this guide |
| 20,000-product scalability | Documented scaling path | Scaling slide in this guide |
| Synthetic-data labelling | Disclaimer in UI, reports and README | Point to the visible disclaimer |
| AI usage disclosure | `AI_USAGE.md` | Open the file if asked |
| No runtime generative LLM | E5 embeddings only; optional cross-encoder disabled | State it explicitly |

### Python proof of the top-10 contract

```python
from thelawala_search import search

skus = search("doodh under 60")
assert len(skus) <= 10
print(skus)
```

Each value is a real SKU id from the synthetic catalogue.

### Batch proof

```powershell
python -m thelawala_search.batch `
  --input examples\batch_queries.txt `
  --output examples\batch_results.jsonl `
  --top-k 10 `
  --no-semantic
```

The default output is the exact assignment contract:

```jsonl
{"query": "milk", "results": ["SKU0025", "SKU0026", "SKU0017"]}
```

---

## 4. What was built for search

### 4.1 Query understanding

The parser turns shopper language into structured intent before retrieval.

It handles:

- **Normalization:** Unicode NFKC, quote/dash cleanup, case folding and
  multilingual tokenization.
- **Language and script detection:** English, Hindi/Devanagari, Telugu, mixed
  and unknown.
- **Price intent:** `under 200`, `below ₹1500`, `between 100 and 300`,
  `above 200`, `200 se kam`, `₹1200`.
- **Pack-size intent:** `500 g`, `1 kg`, `500ml`, `1 L`, `12 pcs`, `sachet`,
  `4 x 100 g`, `pack of 6`, `2 dozen`.
- **Brand and category intent:** catalogue aliases and grocery synonyms.
- **Typo correction:** conservative whole-string correction, so
  `MILK CHOCOLAATE` becomes the chocolate concept without turning unrelated
  words into false grocery matches.
- **Transliteration detection:** `paalu`, `doodh` and `panner` are treated as
  multilingual signals.
- **Confidence gate:** queries with no recognizable grocery intent return zero
  results rather than coincidental character matches.

Client message:

> “The shopper does not need to type a structured query. We extract price,
> pack size, brand, category and language intent, then use that to filter and
> rank.”

### 4.2 Five retrieval signals

| Signal | Role in plain language |
|---|---|
| **BM25** | Strong exact-word and field-aware matching over name, brand, aliases, category and description |
| **Multilingual E5** | Semantic matching across English, Hindi/Telugu and Romanised grocery terms |
| **Character TF-IDF** | Catches typos, partial words and spelling variants |
| **RapidFuzz** | Fuzzy string matching over a shortlist |
| **Metadata** | Structured pack-size, brand, category and price retrieval for size-only queries |

The default BM25 is field-normalised with weights:

- name `3.0`
- brand `2.0`
- aliases `2.0`
- category `1.0`
- description `1.0`

A BM25F implementation is available as an evaluated option, but the default
remains the field-normalised version because it performed slightly better on
the full synthetic evaluation.

Client message:

> “We do not depend on one retrieval method. Exact words, semantics, spelling
> variants, fuzzy matching and structured metadata all contribute, so a query
> can still work when one signal is weak.”

### 4.3 Adaptive fusion

The independent ranked lists are combined with weighted Reciprocal Rank Fusion:

```text
score(product) = Σ source_weight / (60 + rank_in_source)
```

Small query-adaptive profiles adjust the source weights:

- **Constrained queries** — price, pack size or storefront filters: metadata
  and BM25 get a modest lift.
- **Brand queries** — BM25 gets a modest lift.
- **Typo queries** — character and fuzzy retrieval get a lift.
- **Transliteration/multilingual queries** — E5 gets a lift.

Profiles compose. For example, `doodh under 60` uses both the constrained and
multilingual profiles.

Client message:

> “The fusion is query-aware. A typo needs different evidence from a strict
> budget query, and the system adjusts without hard-coding a different search
> engine for each case.”

### 4.4 Ranking and business rules

The ranker applies:

- **Hard filters:** price bounds, discontinued status and explicit storefront
  filters.
- **Soft boosts:** exact/partial brand, exact/close pack size, category,
  private label, synthetic popularity and affinity.
- **Availability tiers:** in stock, then unknown, then out of stock with a
  restock date when known.
- **Relevance floor:** weak coincidental matches below 35% of the strongest
  fused score are removed before availability tiering.
- **Cheapest-first intent:** `cheap`, `cheapest`, `lowest price` and `budget`
  sort matching product types by price.
- **Variant intent:** `MILK CHOCOLAATE` is corrected toward chocolate/flavoured
  milk, while plain `milk` penalises flavoured milk and milk powder.

Client message:

> “Ranking is not just relevance. It respects price and stock, keeps relevant
> out-of-stock products from being buried by irrelevant in-stock items, and
> handles business intent such as cheapest-first.”

### 4.5 Inventory and data quality

Current synthetic audit:

| Item | Value |
|---|---:|
| Catalogue products | 1,100 |
| Brands | 42 |
| Categories | 11 |
| Inventory rows | 1,070 |
| Products without inventory | 30 |
| Discontinued products | 20 |
| Active products | 1,080 |
| Private-label products | 200 |
| Stale inventory rows | 0 |
| Search events | 1,000 |
| Unique search queries | 25 |

Rules:

- Missing inventory row → `availability=unknown`.
- Inventory older than 14 days → stale, treated as `unknown`.
- Discontinued product → always excluded.
- Out-of-stock product → visible by default, ordered below in-stock products,
  with restock date when known.
- The system never invents stock or price.

Client message:

> “We treat missing data as missing, not as available. That is why some
> products show unknown availability rather than a fake in-stock badge.”

### 4.6 Interfaces

- **Next.js storefront:** primary client demo.
- **FastAPI:** versioned search, suggest, metadata, health and product endpoints.
- **Python API:** `search(query)` returning at most ten SKU ids.
- **CLI:** human-readable or JSON search output.
- **Batch JSONL:** exact assignment output contract.
- **Streamlit:** alternate demo app.

API endpoints to show:

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/search` | Hybrid search with filters and pagination |
| `GET /api/v1/suggest` | Typeahead products, query ideas and categories |
| `GET /api/v1/meta` | Categories, brands, sort options and labels |
| `GET /api/v1/health` | Runtime, catalogue and retriever status |
| `GET /health` | Root health alias for probes |
| `GET /api/v1/health/ready` | Readiness; `503` until the engine is built |
| `GET /api/v1/products/{sku}` | Active product detail |
| `GET /docs` | OpenAPI documentation |

### 4.7 Evaluation

Test split, full adaptive system, top 10:

| Metric | Result |
|---|---:|
| P@10 | 0.6750 |
| R@10 | 0.6044 |
| NDCG@10 | 0.9496 |
| MRR | 1.0000 |
| Zero-result rate | 20.00% |
| No-match success | 100.00% |
| Constraint violations | 0 |
| p50 latency | 56.0 ms |
| p95 latency | 83.1 ms |

The 20% zero-result rate is expected: 8 of the 40 test queries are deliberately
unanswerable, and the system correctly returned zero for all 8.

The full storefront smoke test, which includes API overhead, faceting and JSON
serialization, recorded p50 68 ms and p95 280 ms with E5 enabled in this local
environment. Both are below the 300 ms warm p95 target, but they are local
measurements, not an SLA.

Client message:

> “We measure both ranking quality and constraint safety. The zero-result rate
> is not a failure here because the benchmark deliberately contains
> unanswerable queries; the system returns them honestly.”

### 4.8 Scalability to 20,000 products

The current build is a single-process, in-memory reference implementation.
At roughly 20,000 SKUs (about 18x the current catalogue), BM25 and character
indexes still fit on one development machine, but cold build time, per-worker
memory and E5 startup become the practical constraints.

The production path:

- Move BM25 and dense retrieval to a shared search service or vector index
  (OpenSearch/Elasticsearch, vector database or managed search product).
- Precompute or share the catalogue index instead of rebuilding it in every
  worker.
- Move E5 embedding generation out of the request process and cache query
  embeddings.
- Use cursor/search-after pagination and bounded candidate depth.
- Cache typeahead and popular browse pages.
- Add authentication, rate limiting, restricted CORS, tracing and dashboards.
- Treat catalogue, price, stock and discontinued status as feeds with
  freshness SLAs.
- Run a sized 20k load test before making capacity claims.

Client message:

> “The architecture is API-shaped and paginated so it can move behind a
> shared search service without changing the browser contract. We are not
> claiming a 20k benchmark yet; we have a concrete path and the next test to
> run.”

---

## 5. Live demo flow — core 8 minutes

Use this sequence for a focused client demo. Optional scenes can be added if
the client asks for more detail.

| Time | Screen | Action | Expected result | What to say |
|---:|---|---|---|---|
| 0:00 | Storefront home | Open `http://127.0.0.1:3000/` | Grocery storefront with categories, search bar and synthetic-data notice | “This is a search-first grocery storefront. The search layer is the focus of today’s demo.” |
| 0:45 | Search bar | Type `mil` slowly | Live typeahead shows milk products before Enter | “Typeahead is debounced and returns up to ten products. It works while the query is incomplete.” |
| 1:15 | Search bar | Type `sunfl` | Sunflower oil suggestions | “If the complete query has no exact grocery term, the storefront can fall back to a conservative catalogue-prefix match and labels it clearly.” |
| 1:45 | Results | Search `milk` | Milk products; no flavoured milk or milk powder in the top results | “A generic query uses name, aliases and category context. Adjacent products are penalised unless the shopper asks for them.” |
| 2:30 | Results | Search `doodh under 60` | All results at or below ₹60; interpreted chip shows the budget | “This is transliterated Hindi plus a hard price bound. The system parses both, filters first, then ranks eligible products.” |
| 3:15 | Results | Search `paalu` | Godavari/Amul milk products | “`paalu` is Telugu transliteration. E5 and curated aliases pull it toward milk.” |
| 3:45 | Results | Search `panner` | Paneer products | “Spelling variants and transliteration do not require the shopper to type the exact catalogue spelling.” |
| 4:15 | Results | Search `atta 5kg` | 5 kg atta products | “Pack size is parsed into grams and matched exactly or within tolerance. It is a preference unless a storefront filter is applied.” |
| 4:45 | Results | Search `MILK CHOCOLAATE` | Flavoured/chocolate milk variants | “The typo is corrected conservatively, and the chocolate intent is boosted toward flavoured milk.” |
| 5:15 | Results | Search `deccan gold oil` | Oils shown with a visible warning that the brand does not sell oil | “If the requested brand has no product in the category, we do not hide useful products behind an impossible filter. The category intent wins, and the warning is visible.” |
| 5:45 | Results | Search `oil under 200` | All results at or below ₹200 | “Price is a hard filter. This is not a ranking hint.” |
| 6:15 | Results | Search `cheap rice` | Matching rice products ordered by price ascending | “Cheapest-first intent keeps the requested product type ahead of unrelated cheap items, then sorts by price.” |
| 6:45 | Results | Search `fish` | Honest empty state with no invented product | “The catalogue has no fish. We return zero instead of a misleading near-match.” |
| 7:15 | Results | Search `xyz123random` | Honest empty state | “No recognizable grocery intent. The confidence gate prevents coincidental character matches.” |
| 7:45 | Results | Use category/brand/availability facets, sort and pagination | Filtered, sorted, paginated results | “The storefront contract supports facets, sorting and pagination without changing the search semantics.” |
| 8:00 | API docs | Open `http://127.0.0.1:8000/docs` | OpenAPI page | “The browser is not special-cased. The same search is available through versioned API endpoints.” |

### Optional scenes

| Scene | Action | Purpose |
|---|---|---|
| Health | Open `http://127.0.0.1:8000/health` | Show `status: ok`, engine loaded and semantic status |
| Python API | Run `search("doodh under 60")` | Prove the at-most-10-SKU contract |
| Batch | Run the batch command | Prove exact JSONL output |
| Streamlit | `python -m streamlit run app.py` | Show the alternate assignment interface |
| Metrics | Show the evaluation table | Discuss quality, latency and caveats |
| Scaling | Show the scaling path | Discuss 20k readiness |

---

## 6. Query script and representative outcomes

These are representative top results from the current synthetic build. Small
differences after a rebuild are acceptable; use the behaviour, not the exact
SKU order, as the demo point.

| Query | What it proves | Representative top results |
|---|---|---|
| `milk` | Generic grocery query, category context | Amul Toned Milk (1 L, ₹40), Godavari Dairy Cow Milk (500 ml, ₹55), Aavin Cow Milk Family Pack (200 ml, ₹35) |
| `doodh under 60` | Transliteration + hard price filter | Godavari Dairy Cow Milk (₹55), Amul Cow Milk Daily Pack (₹55), Thela Fresh Cow Milk Select (₹50); all ≤ ₹60 |
| `paalu` | Telugu transliteration | Godavari Dairy Cow Milk, Amul Cow Milk Daily Pack, Godavari Dairy Cow Milk 1 L |
| `panner` | Transliteration / spelling variant | Amul Paneer (200 g, ₹155), Aavin Paneer Premium (200 g, ₹145), Godavari Dairy Paneer Select (200 g, ₹85) |
| `atta 5kg` | Pack-size intent | Thela Select Whole Wheat Atta (5 kg, ₹345), Aashirvaad Whole Wheat Atta (5 kg, ₹430) |
| `MILK CHOCOLAATE` | Typo + variant intent | Godavari Dairy Flavoured Milk Select, Thela Fresh Flavoured Milk Family Pack, Heritage Flavoured Milk Daily Pack |
| `deccan gold oil` | Impossible brand/category combination | Oils shown; warning says brand preference was ignored because the brand has no products in the category |
| `oil under 200` | Hard price filter | Gold Winner Sunflower Oil (1 L, ₹195), Thela Select Coconut Oil (200 ml, ₹125), Saffola Coconut Oil (1 L, ₹95) |
| `cheap rice` | Cheapest-first intent | Deccan Gold Sona Masoori Rice Select (1 kg, ₹60), Deccan Gold Sona Masoori (₹90), Deccan Gold Basmati (₹95) |
| `godavari milk` | Brand + category | Godavari Dairy Cow Milk 500 ml, 1 L and 200 ml |
| `fish` | Honest no-result | Zero results; no recognizable grocery intent in this catalogue |
| `xyz123random` | Confidence gate | Zero results; no recognizable grocery intent |
| `sachet` | Size-only metadata retrieval | Shampoo sachets in the synthetic catalogue; use only as an optional metadata example |
| `1 pc` | Count-based pack size | 1-piece products such as toothbrushes; optional |

### Query to use carefully

`Fortune sunflower oil 1L under 200` is a known limitation. The synthetic
catalogue has no Fortune sunflower oil at that price, so the engine surfaces
price-eligible alternatives because brand and pack size are soft preferences.
Do not present this as a success case. If the client asks, explain that hard
price is respected, soft brand/size preferences yield near alternatives, and
the strict benchmark label treats those alternatives as irrelevant. It is a
useful example of the difference between “hard constraint” and “soft
preference”.

---

## 7. Metrics slide

### Test split, top 10, synthetic

| Variant | P@10 | R@10 | NDCG@10 | MRR | Zero-result | Violations | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BM25 baseline | 0.6500 | 0.5747 | 0.9154 | 0.9688 | 20.00% | 0 | 8.1 | 17.9 |
| BM25 + character | 0.6625 | 0.6001 | 0.9399 | 1.0000 | 20.00% | 0 | 12.8 | 21.2 |
| BM25 + E5 | 0.6656 | 0.5973 | 0.9427 | 1.0000 | 20.00% | 0 | 41.6 | 67.2 |
| Hybrid retrieval | 0.6500 | 0.5890 | 0.9309 | 1.0000 | 20.00% | 0 | 53.5 | 85.9 |
| Full system, static RRF | 0.6719 | 0.6020 | 0.9472 | 1.0000 | 20.00% | 0 | 55.1 | 90.0 |
| **Full system, adaptive RRF** | **0.6750** | **0.6044** | **0.9496** | **1.0000** | 20.00% | **0** | **56.0** | **83.1** |
| Full system, adaptive + BM25F | 0.6719 | 0.6020 | 0.9473 | 1.0000 | 20.00% | 0 | 54.4 | 80.5 |

### Metric definitions in client language

- **P@10:** of the ten results shown, how many are relevant.
- **R@10:** of all relevant products, how many appear in the top ten.
- **NDCG@10:** quality of the ranking order, weighted toward relevant items
  appearing earlier.
- **MRR:** how early the first relevant result appears.
- **Zero-result rate:** share of queries with no results. The 20% test figure is
  expected because 8 of 40 test queries are deliberately unanswerable.
- **Constraint violations:** returned items that break price or discontinued
  rules. The target is zero.
- **p50/p95 latency:** median and tail response time. Warm p95 is below the
  300 ms target in this environment.

### Caveats to state clearly

- All data and judgments are synthetic.
- The benchmark is small: 1,100 products and 100 queries.
- The test split was used iteratively during development; it is not a pristine
  held-out set.
- E5 adds roughly 35–50 ms to p50 latency in this environment.
- The figures are development signals, not production performance or revenue
  impact.
- The V2 gains are modest: P@10 moved from 0.6687 to 0.6750 and NDCG@10 from
  0.9452 to 0.9496 versus the previous full-system report.

---

## 8. Business decisions B1–B7

| Decision | Client-facing behaviour |
|---|---|
| **B1. Private label vs customer brand** | An explicit brand is a soft preference. Private label gets only a small boost when already relevant and no brand was requested. An impossible brand/category combination does not hide useful products. |
| **B2. Out-of-stock products** | In stock first, then unknown, then out of stock with restock date. Out-of-stock products stay visible by default; they can be hidden by configuration. Stock is never invented. |
| **B3. Budget and cheapest requests** | Price bounds are hard filters. “Cheap”/“cheapest” sorts matching product types by price ascending without letting unrelated cheap items outrank the requested product type. |
| **B4. Pack-size preference** | Exact size is boosted, close size within 10% is boosted less, other sizes remain visible. Pack size is a preference unless the storefront applies an explicit filter. |
| **B5. Generic vs specific products** | Generic `milk` or `oil` uses names, aliases and category context and penalises adjacent products such as milk powder, flavoured milk or hair oil unless requested. |
| **B6. Discontinued and missing inventory** | Discontinued products are always excluded. Missing inventory becomes unknown; stale inventory is flagged, not promoted to in stock. Data gaps stay visible. |
| **B7. Historical log signals** | The synthetic search log contributes only weak popularity and query/click affinity. Clicks and purchases are position-discounted; sponsored or unverified events are not used to force ranking. This is not production personalisation. |

---

## 9. What not to claim

Do not say:

- “These metrics prove production quality or revenue impact.”
- “This is trained on real Thelawala customer behaviour.”
- “Inventory and prices are live.”
- “This is a production checkout or payment system.”
- “This is a complete Hindi/Telugu language model.”
- “This handles 20,000 products at production scale today.”
- “The system uses a generative LLM at runtime.”

Do say:

- “This is a synthetic reference implementation with a production-shaped API.”
- “The search combines lexical, semantic, character, fuzzy and structured
  retrieval, then ranks with business and availability rules.”
- “Hard price and discontinued constraints are enforced, and the evaluation
  reports zero violations.”
- “The system returns honest empty results when the catalogue cannot answer.”
- “The next step is to connect client catalogue, inventory and price feeds, then
  run human relevance review and a sized load test.”

---

## 10. Client Q&A prep

**How is this different from keyword search?**

> Keyword search needs the exact catalogue word. This system combines exact
> field-aware BM25 with multilingual embeddings, character n-grams, fuzzy
> matching and structured metadata, so it can handle transliteration, typos,
> pack sizes and semantic grocery intent.

**Why use both BM25 and embeddings?**

> BM25 is strong on exact brand and product words. Embeddings help when the
> shopper uses a different language, transliteration or phrasing. Fusion lets
> both contribute instead of choosing one.

**How do you prevent irrelevant results?**

> We pre-compute the eligible SKU set from hard filters, use a confidence gate
> for queries with no grocery intent, remove weak coincidental matches below a
> relevance floor, and re-check every hard constraint before returning results.

**What happens when nothing matches?**

> We return an empty result with a no-results reason. We do not invent a
> related product or relax a hard price bound. For example, `fish` returns zero
> because the synthetic catalogue has no fish.

**How do you handle out-of-stock products?**

> In-stock products rank first, then unknown availability, then out-of-stock
> products with a restock date when known. The storefront can hide
> out-of-stock products by configuration.

**How do you measure quality?**

> We report P@10, R@10, NDCG@10, MRR, zero-result rate, no-match success,
> constraint violations and p50/p95 latency. The judgments are machine-derived
> and synthetic, so we present them as development signals, not production
> proof.

**Can it scale to 20,000 products?**

> The current build is a single-process, in-memory reference implementation.
> The API shape and pagination are ready for a shared search service or vector
> index. The next step is a sized 20k load test with a shared index and an
> embedding service, not a claim based on today’s small catalogue.

**Does this use an LLM?**

> No runtime generative LLM and no paid LLM API. E5 is an embedding model used
> for retrieval. A cross-encoder reranker exists as an optional extension point
> but is disabled by default.

**What do you need from the client for production?**

> A catalogue feed, inventory feed, price feed, discontinued-status feed,
> search logs, and a human-reviewed relevance set. Then we can tune fusion
> weights, validate data freshness, and run A/B tests against the current search.

---

## 11. Production path and next steps

1. **Connect real feeds.** Catalogue, price, inventory, discontinued status and
   storefront filters with freshness SLAs.
2. **Create a shared index.** Move BM25 and dense retrieval to
   OpenSearch/Elasticsearch, a vector database or a managed search service.
3. **Separate embeddings.** Run E5/embedding generation as a service and cache
   query embeddings.
4. **Harden operations.** Authentication, rate limiting, restricted CORS,
   request tracing, dashboards and alerts.
5. **Improve evaluation.** Human relevance judgments, click models with position
   bias handling, A/B testing and guardrail metrics.
6. **Load test 20k.** Measure cold build, memory, p95 latency and failure modes
   before making capacity claims.
7. **Tune business rules.** Validate availability visibility, private-label
   policy and cheapest-first behaviour with the client.

---

## 12. Appendix

### Key documents

| Document | Purpose |
|---|---|
| [`SEARCH_IMPLEMENTATION.md`](SEARCH_IMPLEMENTATION.md) | Full technical notes and Google research map |
| [`DEMO_RUNBOOK.md`](DEMO_RUNBOOK.md) | Pre-demo checklist, exact sequence, recovery steps |
| [`../README.md`](../README.md) | Setup, decisions, metrics and limitations |
| [`../evaluation/reports/EVALUATION_REPORT.md`](../evaluation/reports/EVALUATION_REPORT.md) | Synthetic evaluation narrative |
| [`../evaluation/reports/data_quality.md`](../evaluation/reports/data_quality.md) | Data audit and quirks |
| [`../AI_USAGE.md`](../AI_USAGE.md) | AI usage disclosure |

### Commands

```powershell
# Full stack with E5 enabled
python run_platform.py

# Faster lexical-only fallback
python run_platform.py --no-semantic

# Production Next.js build
python run_platform.py --prod --no-semantic

# Tests
python -m pytest -q

# Batch JSONL
python -m thelawala_search.batch `
  --input examples\batch_queries.txt `
  --output examples\batch_results.jsonl `
  --top-k 10 `
  --no-semantic

# Evaluation
python evaluation\evaluate.py --split test --top-k 10
```

### URLs

- Storefront: `http://127.0.0.1:3000/`
- API docs: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/health`
- Readiness: `http://127.0.0.1:8000/api/v1/health/ready`

### One-sentence summary

Thelawala Search is a synthetic hybrid grocery-search reference implementation
that combines query understanding, field-aware BM25, multilingual E5
embeddings, character TF-IDF, RapidFuzz and structured metadata with
query-adaptive RRF and business/availability ranking, while enforcing hard
price and discontinued constraints and reporting honest offline metrics.
