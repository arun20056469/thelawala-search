# Search Implementation — Technical Notes and Research Map

> **Synthetic demo only.** The catalogue, inventory, search log, queries and
> relevance judgments in this project are synthetic. Metrics describe this
> generated benchmark, not real Thelawala customers, revenue or availability.
> No runtime generative LLM or paid LLM API is used.

This document explains what the search system does, how the pieces fit
together, and which technical terms to search for if you want to study or
rebuild each part.

---

## 1. What the search system does

The search layer accepts a shopper query such as:

```text
paalu
godavari milk
oil under 200
atta 5kg
panner
doodh under 60
MILK CHOCOLAATE
Fortune sunflower oil 1L under 200
```

It returns a ranked list of grocery products, at most 10 SKUs through the
assignment-style `search(query)` API, with richer cards, facets and pagination
in the storefront.

It supports:

- English, Hindi/Devanagari, Telugu and Romanised Indian grocery terms
  (`paalu`, `doodh`, `panner`).
- Price intent: `under 200`, `below ₹1500`, `between 100 and 300`,
  `above 200`, `200 se kam`, `₹1200`, `₹1100 se kam`.
- Pack-size intent: `500 g`, `1 kg`, `500ml`, `1 L`, `12 pcs`, `sachet`,
  `4 x 100 g`, `pack of 6`, `2 dozen`.
- Brand and category intent, typo correction, cheapest-first intent and
  product-variant intent.
- Hard price/discontinued constraints plus soft brand/pack-size preferences.
- Honest inventory states: in stock, unknown, out of stock, stale and
  discontinued.

The default ranking path is:

```text
BM25 + multilingual E5 + character TF-IDF + RapidFuzz + metadata
  -> query-adaptive weighted RRF
  -> optional cross-encoder reranker (disabled by default)
  -> hard-filter re-check
  -> business/availability ranking
  -> top-k results + diagnostics
```

---

## 2. End-to-end pipeline

```text
raw query
  -> Unicode normalization / tokenization
  -> language detection
  -> price extraction
  -> pack-size extraction
  -> brand / category detection
  -> synonym and alias expansion
  -> typo correction
  -> transliteration detection
  -> confidence / no-match gate
  -> eligible-SKU set from hard filters
  -> candidate generation
       BM25
       E5 dense retrieval
       character n-gram TF-IDF
       RapidFuzz
       metadata/structured retrieval
  -> weighted Reciprocal Rank Fusion (RRF)
  -> optional cross-encoder rerank
  -> hard constraints re-checked
  -> business boosts, availability tiers, relevance floor
  -> top-k results, facets, diagnostics
```

Important configuration defaults:

| Setting | Default |
|---|---:|
| `retrieval.candidate_depth` | 100 |
| `retrieval.constrained_candidate_depth` | 300 |
| `retrieval.max_candidate_depth` | 500 |
| `fusion.method` | `rrf` |
| `fusion.k` | 60 |
| `search.top_k` | 10 |
| `search.portal_page_size` | 24 |
| `search.portal_result_cap` | 500 |
| `business.min_relative_relevance` | 0.35 |

Constrained queries (price, pack size or storefront filters) retrieve a deeper
eligible pool. The eligible SKU set is computed once before retrieval, so
discontinued and hard-filtered products do not waste the candidate budget and
cannot create a false zero-result.

---

## 3. Query understanding

The parser is rule-based and lives in `src/thelawala_search/query_parser.py`,
with normalization helpers in `normalization.py` and aliases in
`synonym_manager.py`.

### 3.1 Normalization

- Unicode **NFKC** normalization.
- Curly quotes and en/em dashes normalized to ASCII equivalents.
- Case folding and whitespace cleanup.
- Tokenization preserves Latin, Devanagari (`U+0900–U+097F`) and Telugu
  (`U+0C00–U+0C7F`) combining marks.
- Script detection returns `en`, `hi`, `te`, `mixed` or `unknown`.

Search terms to Google:

- `Unicode NFKC normalization`
- `Unicode text normalization search`
- `Devanagari Unicode range`
- `Telugu Unicode range`
- `multilingual tokenization`

### 3.2 Price parsing

Supported patterns include:

- `under`, `below`, `less than`, `up to`, `within`, `max`, `at most`, `<`
- `over`, `above`, `more than`, `greater than`, `from`, `min`, `at least`, `>`
- `between 100 and 300`, `100 to 300`, `100-300`
- `₹1200`, `Rs 1200`, `INR 1200`, `1200 rupees`, `1200/-`
- Regional phrases: `200 se kam`, `200 se zyada`, `200 kante takkuva`,
  `200 kante ekkuva`, `200 lopu`, `200 paina`

A currency amount without a comparator is treated as a maximum budget. Price
limits parsed from the query are **hard filters**.

Search terms:

- `query parsing price constraints e-commerce`
- `regular expression price extraction`
- `Hinglish query understanding`

### 3.3 Pack-size parsing

The parser normalizes mass, volume and count units into `g`, `ml` or `pcs`.

Examples:

| Input | Normalized meaning |
|---|---|
| `500 g` | 500 g |
| `1 kg` | 1000 g |
| `500ml` | 500 ml |
| `1 L` | 1000 ml |
| `12 pcs` | 12 pcs |
| `4 x 100 g` | 400 g multi-pack |
| `pack of 6` | 6 pcs |
| `2 dozen` | 24 pcs |
| `sachet` | count-based sachet match |

Pack-size matching returns:

- `exact` when the difference is within 1% (or exact count).
- `close` when the difference is within the configured 10% tolerance.
- `none` otherwise.

Pack size is a **soft preference** unless an explicit storefront filter is
applied.

Search terms:

- `pack size normalization e-commerce`
- `unit conversion grams milliliters`
- `multi-pack parsing`

### 3.4 Brand, category and synonyms

- Brand aliases are built from the catalogue. Distinctive first tokens are
  included so `godavari milk` can resolve to `Godavari Dairy`.
- Category aliases map words such as `milk`, `doodh`, `paneer`, `atta`, `dal`
  and `oil` to catalogue categories.
- Synonym expansion adds related grocery terms to retrieval while preserving
  the original tokens.
- If a brand does not sell the requested category (for example
  `deccan gold oil`), the impossible brand preference is removed with a warning
  and the category intent still drives results.

Search terms:

- `synonym expansion information retrieval`
- `query rewriting e-commerce search`
- `brand alias resolution`

### 3.5 Typo correction and transliteration

- Typos are corrected only when the whole-string match is strong. This avoids
  incorrectly turning `dragonfruit` into `fruit`.
- Curated Latin transliteration aliases (`paalu`, `doodh`, `panner`) and
  non-Latin scripts mark the query as `transliterated`.
- That signal gives E5 a modest fusion-weight boost.

Search terms:

- `RapidFuzz WRatio`
- `fuzzy string matching typo correction`
- `transliteration search`
- `Hinglish search query`

### 3.6 Confidence and no-match gate

The parser assigns a confidence score from recognized signals: brand, category,
price, pack size, known tokens and alias expansion.

If confidence is below `0.2` and there is no brand, category or pack-size
signal, the engine returns zero results instead of coincidental character
matches. This is why deliberately unanswerable queries such as
`xyz123random`, `qwertyuiop` and `glutenfreebread` return an honest empty
result.

Search terms:

- `query confidence threshold search`
- `no-result handling e-commerce search`
- `zero-result rate`

---

## 4. Candidate generation / retrieval sources

The engine combines five independent retrieval signals. Each returns a ranked
list of candidates for the same eligible SKU set.

| Source | Technique | Main configuration |
|---|---|---|
| `bm25` | Okapi BM25 over catalogue fields | `k1=1.5`, `b=0.75`, field weights |
| `semantic` | multilingual E5 dense embeddings | `intfloat/multilingual-e5-small` |
| `character` | character n-gram TF-IDF | `char_wb`, 2–5 grams, 200k features |
| `fuzzy` | RapidFuzz string similarity | `WRatio`, cutoff 70 |
| `metadata` | structured size/brand/category/price retrieval | exact/close pack-size scores |

### 4.1 BM25 (`field_norm`, default)

The default implementation builds one BM25 index per field:

- `name` (includes normalized pack size), weight `3.0`
- `brand`, weight `2.0`
- `aliases`, weight `2.0`
- `category`, weight `1.0`
- `description`, weight `1.0`

For each field, BM25 scores are divided by that field’s maximum score and then
summed with the field weights. This keeps a strong title match ahead of a weak
description match while still allowing any field to contribute evidence.

The BM25 formula uses:

- term frequency saturation controlled by `k1`
- document-length normalization controlled by `b`
- inverse document frequency (IDF)

Search terms:

- `Okapi BM25 formula`
- `BM25 k1 b parameters`
- `rank_bm25 BM25Okapi`
- `field-weighted BM25`

### 4.2 BM25F (optional, evaluated)

`retrieval.bm25.method: bm25f` enables an alternative field-weighted BM25F
index. It combines weighted term frequencies from all fields before applying
BM25 saturation, so field weights retain their intended meaning.

It is implemented and benchmarked, but the default remains `field_norm`
because BM25F did not beat it on the small synthetic evaluation set.

Search terms:

- `BM25F field-weighted retrieval`
- `BM25F vs BM25`

### 4.3 E5 multilingual dense retrieval

- Model: `intfloat/multilingual-e5-small`.
- Passage prefix: `passage: ` for catalogue documents.
- Query prefix: `query: ` for shopper queries.
- Embeddings are L2-normalized, so dot product equals cosine similarity.
- Catalogue embeddings are cached in `artifacts/semantic_e5_small.npz` with a
  metadata file containing model name, data hash and product count.
- If the model or cache cannot be loaded, the engine reports semantic retrieval
  as unavailable instead of silently substituting an English-only model.

Search terms:

- `intfloat multilingual-e5-small`
- `E5 embeddings query passage prefix`
- `sentence-transformers SentenceTransformer`
- `normalized embeddings cosine similarity`
- `multilingual dense retrieval`
- `bi-encoder dense retrieval`

### 4.4 Character n-gram TF-IDF

- `sklearn.feature_extraction.text.TfidfVectorizer`
- `analyzer="char_wb"` (character n-grams within word boundaries)
- n-gram range `(2, 5)`
- `max_features=200000`
- `sublinear_tf=True`
- Similarity is the dot product of the catalogue TF-IDF matrix and the query
  vector.

This catches spelling variants, partial words and some transliteration noise
that word-level BM25 misses.

Search terms:

- `scikit-learn TfidfVectorizer char_wb`
- `character n-gram TF-IDF`
- `sublinear tf-idf`
- `cosine similarity sparse matrix`

### 4.5 RapidFuzz

- Scorer: `fuzz.WRatio`
- Score cutoff: `70`
- Limit: `50`
- Restricts to a shortlist (default 200 candidates) when the eligible set is
  smaller than the full catalogue.
- Keeps the best score per SKU across product name, name + brand, brand and
  aliases.

Search terms:

- `RapidFuzz WRatio`
- `fuzzy string matching e-commerce`
- `Levenshtein distance search`

### 4.6 Metadata / structured retrieval

Text retrievers cannot retrieve a query such as `sachet` or `1 pc` if the query
contains no lexical product term. The metadata retriever fills that gap.

It:

- Filters by brand, category and price.
- Requires an exact or close pack-size match when a size is present.
- Scores exact size `1.0`, close size `0.8`, and size-only generic matches
  `0.6`.
- Sorts ties by price and SKU.

Search terms:

- `structured retrieval e-commerce`
- `metadata filtering search`
- `faceted search filtering`

---

## 5. Fusion: weighted Reciprocal Rank Fusion

The fusion method is **Reciprocal Rank Fusion (RRF)**:

```text
score(product) = Σ source_weight[source] / (k + rank_in_source)
```

Defaults:

- `k = 60`
- base weights: BM25 `1.0`, E5 `1.0`, character `0.8`, fuzzy `0.5`,
  metadata `0.6`

RRF is rank-based, so it does not require the raw scores from BM25, cosine
similarity, TF-IDF and RapidFuzz to be on the same scale.

### 5.1 Query-adaptive multipliers

Small config-driven profiles adjust the base weights:

| Profile | Trigger | Multipliers |
|---|---|---|
| `constrained` | price, pack size or storefront filter | metadata `1.25`, BM25 `1.10`, semantic `0.95`, character `0.95` |
| `brand` | brand detected | BM25 `1.20` |
| `typo` | corrected terms present | character `1.25`, fuzzy `1.25`, BM25 `0.95` |
| `multilingual` | non-Latin script or transliteration alias | semantic `1.25`, BM25 `0.95` |

Profiles compose. For example, `doodh under 60` combines `constrained` and
`multilingual`.

The multipliers are deliberately bounded; base RRF weights remain the fallback
when no profile applies.

Search terms:

- `Reciprocal Rank Fusion formula`
- `RRF k=60`
- `hybrid search rank fusion`
- `query-adaptive retrieval weights`

### 5.2 Optional cross-encoder reranker

A cross-encoder reranker is implemented but **disabled by default**:

- Model option: `BAAI/bge-reranker-base`
- `top_n=30`
- `alpha=0.7`

It is not enabled because of CPU latency and reproducibility cost for this
demo. No runtime generative LLM is involved.

Search terms:

- `cross-encoder reranking`
- `BAAI bge-reranker-base`
- `bi-encoder vs cross-encoder`
- `two-stage retrieval reranking`

---

## 6. Ranking and business rules

The ranker lives in `src/thelawala_search/ranker.py`.

### 6.1 Hard constraints

These are enforced before ranking and re-checked afterwards:

- Price below/above parsed bounds.
- Discontinued catalogue status.
- Storefront filters: category, brand, availability, price range and
  private-label-only.
- Out-of-stock visibility when configured off.

Discontinued products are never returned. Price limits are not soft
preferences.

### 6.2 Soft boosts

Configured business boosts:

| Signal | Boost |
|---|---:|
| Exact brand | `+0.20` |
| Partial brand | `+0.10` |
| Exact pack size | `+0.15` |
| Close pack size (within 10%) | `+0.07` |
| Exact category | `+0.08` |
| Related category | `+0.04` |
| Private label (only when already relevant) | `+0.03` |
| Popularity from synthetic log | `+0.05` |
| Query/click affinity from synthetic log | `+0.05` |

Brand, pack size and category remain visible as near alternatives when an exact
combination is unavailable.

### 6.3 Availability tiers

Default order:

1. In stock
2. Unknown availability
3. Out of stock (with restock date when available)

Missing inventory rows become `unknown`; inventory older than 14 days becomes
stale and is also treated as `unknown`. The system never invents stock.

### 6.4 Relevance floor

Weak character/fuzzy candidates below 35% of the strongest fused candidate
score are removed before availability tiering. This prevents an unrelated
in-stock product from outranking a relevant out-of-stock or unknown product.

The floor is skipped for tiny candidate sets and low-confidence queries.

### 6.5 Cheapest-first intent

`cheap`, `cheapest`, `lowest price` and `budget` set `price_sort=asc`.
Products matching the requested product type stay ahead of unrelated cheap
items, then price ascending is applied.

### 6.6 Variant intent

`MILK CHOCOLAATE` is corrected to the chocolate concept and boosted toward
flavoured-milk variants. A plain `milk` query still penalises flavoured milk
and milk powder unless the shopper asks for them.

### 6.7 Business decisions B1–B7

| Decision | Behaviour |
|---|---|
| B1 private label vs customer brand | Explicit brand is a soft preference; private label only gets a small boost when already relevant and no brand was requested. |
| B2 out of stock | Show in stock, then unknown, then out of stock with restock date; `out_of_stock_visible: false` hides them. |
| B3 budget/cheapest | Price bounds are hard filters; cheapest intent sorts matching product types by price. |
| B4 pack size | Exact and close matches are boosted; other sizes remain visible unless a storefront filter is applied. |
| B5 generic vs specific | Generic queries use name, aliases and category context; adjacent products are penalised unless explicitly requested. |
| B6 discontinued/missing inventory | Discontinued always excluded; missing/stale inventory becomes unknown. |
| B7 historical log signals | Only weak synthetic popularity/affinity; no production personalisation claim. |

Search terms:

- `business rules reranking e-commerce search`
- `hard filters vs soft boosts`
- `availability-aware ranking`
- `learning to rank`
- `online controlled experiment search ranking`

---

## 7. Data quality and inventory semantics

Current synthetic audit:

- 1,100 products
- 42 brands
- 11 categories
- 1,070 inventory rows
- 30 products without inventory
- 20 discontinued products
- stale threshold: 14 days

Handling:

- Missing inventory -> `availability=unknown`.
- Stale inventory -> `availability=unknown` and a stale-inventory reason.
- Discontinued -> excluded from all search and browse results.
- Unknown status in source data -> warning and treated as active, but still
  subject to inventory rules.

Search terms:

- `inventory data freshness SLA`
- `stale inventory e-commerce`
- `data quality search index`
- `missing values recommendation inventory`

---

## 8. API and storefront behaviour

| Endpoint | Purpose |
|---|---|
| `GET /health` | Root alias for runtime health. |
| `GET /api/v1/health` | Runtime, catalogue and retriever status. |
| `GET /api/v1/health/live` | Process liveness. |
| `GET /api/v1/health/ready` | Readiness; `503` until the engine is built. |
| `GET /api/v1/meta` | Metadata, categories, brands, sort options and labels. |
| `GET /api/v1/categories` | Category counts and icons. |
| `GET /api/v1/search` | Hybrid search or catalogue browse with filters and pagination. |
| `GET /api/v1/suggest` | Typeahead products, query ideas and categories. |
| `GET /api/v1/products/{sku}` | Active product detail. |

Search behaviour:

- Default result size: top 10 for `search(query)`.
- Storefront page size: 24.
- Pagination, facets and interpreted-query chips are returned to the UI.
- Typeahead suggestions use an in-process LRU-style cache (`OrderedDict`,
  max 512 entries).
- Every search response includes diagnostics: candidate counts, fusion weights,
  adaptive profiles, eligible products, constraint violations and latency.
- `GET /health` returns 200 after the health alias was added.

Search terms:

- `faceted search`
- `search-as-you-type typeahead`
- `LRU cache`
- `API pagination`
- `request id tracing`
- `health readiness endpoint`

---

## 9. Evaluation

The evaluation is synthetic and machine-labelled.

- 100 queries: 60 dev, 40 test.
- Test includes 8 deliberately unanswerable queries.
- Judgments are generated from catalogue metadata, not human labels.
- Metrics are calculated at top 10.

### 9.1 Metric definitions

| Metric | Meaning |
|---|---|
| `P@10` | Share of the top 10 results that are relevant (`grade >= 2`). |
| `R@10` | Share of all relevant products retrieved in the top 10. |
| `NDCG@10` | Graded ranking quality with discounted gains. |
| `MRR` | Reciprocal rank of the first relevant result. |
| `zero-result rate` | Share of all queries returning nothing. |
| `no-match success` | Share of deliberately unanswerable queries correctly returning zero. |
| `constraint violations` | Returned items breaking price/discontinued rules. |
| `p50 / p95 latency` | Median and 95th-percentile search latency. |

### 9.2 Test-split results

| Variant | P@10 | R@10 | NDCG@10 | MRR | Zero-result | No-match success | Violations | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BM25 | 0.6500 | 0.5747 | 0.9154 | 0.9688 | 20.00% | 100.00% | 0 | 8.1 | 17.9 |
| BM25 + character | 0.6625 | 0.6001 | 0.9399 | 1.0000 | 20.00% | 100.00% | 0 | 12.8 | 21.2 |
| BM25 + E5 | 0.6656 | 0.5973 | 0.9427 | 1.0000 | 20.00% | 100.00% | 0 | 41.6 | 67.2 |
| Hybrid retrieval | 0.6500 | 0.5890 | 0.9309 | 1.0000 | 20.00% | 100.00% | 0 | 53.5 | 85.9 |
| Full system, static RRF | 0.6719 | 0.6020 | 0.9472 | 1.0000 | 20.00% | 100.00% | 0 | 55.1 | 90.0 |
| **Full system, adaptive RRF** | **0.6750** | **0.6044** | **0.9496** | **1.0000** | 20.00% | 100.00% | **0** | **56.0** | **83.1** |
| Full system, adaptive + BM25F | 0.6719 | 0.6020 | 0.9473 | 1.0000 | 20.00% | 100.00% | 0 | 54.4 | 80.5 |

The 20% zero-result rate is expected because 8 of the 40 test queries are
intentionally unanswerable. All 8 returned zero.

### 9.3 Dev-split results

| Variant | P@10 | R@10 | NDCG@10 | MRR | Zero-result | Violations | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BM25 | 0.8217 | 0.5651 | 0.9339 | 0.9833 | 0.00% | 0 | 10.6 | 19.6 |
| BM25 + character | 0.8100 | 0.5576 | 0.9231 | 0.9833 | 0.00% | 0 | 15.0 | 20.4 |
| BM25 + E5 | 0.8117 | 0.5559 | 0.9124 | 0.9567 | 0.00% | 0 | 44.4 | 50.6 |
| Hybrid retrieval | 0.8000 | 0.5487 | 0.9040 | 0.9567 | 0.00% | 0 | 56.3 | 75.2 |
| Full system, static RRF | 0.8050 | 0.5498 | 0.9068 | 0.9556 | 0.00% | 0 | 56.3 | 75.6 |
| **Full system, adaptive RRF** | **0.8083** | **0.5528** | **0.9091** | **0.9556** | 0.00% | **0** | **57.8** | **81.7** |
| Full system, adaptive + BM25F | 0.8067 | 0.5511 | 0.9084 | 0.9556 | 0.00% | 0 | 53.8 | 81.5 |

### 9.4 Caveats

- The data and judgments are synthetic.
- The benchmark is small.
- The test set was used iteratively during development.
- These numbers do not prove production quality or revenue impact.
- E5 adds roughly 35–50 ms to p50 latency in this environment.
- Warm p95 stays below the 300 ms target; cold start is dominated by model and
  cache loading.

Search terms:

- `NDCG@10`
- `precision at k`
- `recall at k`
- `mean reciprocal rank`
- `zero-result rate search`
- `offline evaluation information retrieval`
- `TREC evaluation`
- `graded relevance judgments`

---

## 10. Scaling to 20,000 products

The current service is a single-process, in-memory reference implementation.
At roughly 20,000 SKUs (about 18x the current catalogue), BM25 and character
indexes still fit on one development machine, but cold build time, per-worker
memory and E5 startup become the practical constraints.

The scaling path is:

- Move BM25/dense retrieval to a shared search service or vector index
  (OpenSearch/Elasticsearch, a vector database, or a managed search product).
- Precompute or share the catalogue index instead of rebuilding it in every
  API worker.
- Move embedding generation out of the request process; cache query embeddings.
- Use cursor/search-after pagination and a bounded candidate depth.
- Cache typeahead and popular browse pages at the edge.
- Add authentication, rate limiting, restricted CORS, tracing, dashboards and
  sized load tests.
- Treat price, stock and discontinued status as feeds with freshness SLAs.

Search terms:

- `Elasticsearch BM25 dense vector hybrid search`
- `OpenSearch hybrid search`
- `vector database HNSW ANN`
- `approximate nearest neighbor search`
- `search-after cursor pagination`
- `embedding cache`
- `search API load testing`
- `p95 latency SLO`

---

## 11. Google search map

Use these exact phrases to research each part.

### Retrieval and ranking

| Topic | Search phrases |
|---|---|
| BM25 basics | `Okapi BM25 formula`, `BM25 k1 b`, `rank_bm25 BM25Okapi` |
| Field-weighted BM25 | `BM25F field-weighted retrieval`, `BM25F vs BM25` |
| Character n-grams | `scikit-learn TfidfVectorizer char_wb`, `character n-gram TF-IDF`, `sublinear tf-idf` |
| Dense retrieval | `multilingual E5 embeddings`, `intfloat multilingual-e5-small`, `E5 query passage prefix` |
| Embedding similarity | `normalized embeddings cosine similarity`, `sentence-transformers normalize_embeddings` |
| Fuzzy matching | `RapidFuzz WRatio`, `fuzzy string matching`, `Levenshtein distance` |
| Hybrid fusion | `Reciprocal Rank Fusion`, `RRF k=60`, `hybrid search rank fusion` |
| Reranking | `cross-encoder reranking`, `bge-reranker-base`, `bi-encoder vs cross-encoder` |
| Business ranking | `business rules reranking e-commerce`, `hard filters vs soft boosts`, `learning to rank` |

### Query understanding

| Topic | Search phrases |
|---|---|
| Query parsing | `query understanding e-commerce search`, `query rewriting search` |
| Price extraction | `price constraint parsing`, `regular expression price extraction` |
| Pack sizes | `pack size normalization`, `unit conversion e-commerce` |
| Multilingual | `multilingual search`, `Devanagari search`, `Telugu search tokenization` |
| Transliteration | `transliteration search`, `Hinglish query understanding` |
| Typo handling | `typo correction search`, `RapidFuzz WRatio` |
| Synonyms | `synonym expansion information retrieval`, `brand alias resolution` |
| No-match | `query confidence threshold`, `zero-result rate` |

### Evaluation

| Topic | Search phrases |
|---|---|
| Precision/recall | `precision at k`, `recall at k` |
| Ranking quality | `NDCG@10`, `graded relevance`, `MRR` |
| Search evaluation | `offline evaluation information retrieval`, `TREC evaluation` |
| Latency | `p50 p95 latency`, `search load testing` |
| Honest empty results | `zero-result rate`, `no-match query handling` |

### Production/scaling

| Topic | Search phrases |
|---|---|
| Search engines | `Elasticsearch BM25`, `OpenSearch hybrid search` |
| Vector search | `vector database`, `HNSW approximate nearest neighbor` |
| Pagination | `cursor pagination`, `search-after pagination` |
| Caching | `LRU cache`, `query embedding cache`, `edge caching` |
| Operations | `health readiness endpoint`, `request id tracing`, `rate limiting API` |
| Data quality | `inventory data freshness`, `stale inventory e-commerce` |

### Concepts worth learning next

- `learning to rank LTR`
- `BM25 vs dense retrieval`
- `hybrid search`
- `query expansion`
- `spell correction noisy channel model`
- `faceted search`
- `search relevance evaluation`
- `A/B testing search ranking`
- `click models position bias`
- `inverted index`
- `vector index IVF-PQ`
- `approximate nearest neighbor recall`

---

## 12. Files to read

| File | What it contains |
|---|---|
| `configs/search_config.yaml` | All retrieval, fusion, business and search defaults. |
| `src/thelawala_search/engine.py` | Orchestration, overfetch, adaptive fusion, diagnostics. |
| `src/thelawala_search/query_parser.py` | Price, size, brand, category, typo and confidence parsing. |
| `src/thelawala_search/normalization.py` | Unicode, tokenization, unit conversion and pack-size matching. |
| `src/thelawala_search/synonym_manager.py` | Aliases, transliteration aliases and synonym expansion. |
| `src/thelawala_search/bm25_retriever.py` | Per-field BM25 and optional BM25F. |
| `src/thelawala_search/semantic_retriever.py` | E5 model loading, embedding cache and dense retrieval. |
| `src/thelawala_search/character_retriever.py` | Character n-gram TF-IDF. |
| `src/thelawala_search/fuzzy_retriever.py` | RapidFuzz retrieval. |
| `src/thelawala_search/metadata_retriever.py` | Structured size/brand/category retrieval. |
| `src/thelawala_search/fusion.py` | Reciprocal Rank Fusion. |
| `src/thelawala_search/query_adaptive.py` | Adaptive fusion profiles and diagnostics. |
| `src/thelawala_search/ranker.py` | Hard filters, business boosts, availability tiers and facets. |
| `src/thelawala_search/service.py` | Storefront search, pagination, facets and typeahead. |
| `src/thelawala_search/api.py` | FastAPI endpoints. |
| `evaluation/evaluate.py` | Offline benchmark and metric definitions. |
| `evaluation/reports/EVALUATION_REPORT.md` | Final synthetic evaluation narrative. |

---

## 13. Reproduce the evaluation

```powershell
python evaluation\build_judgments.py
python evaluation\evaluate.py --split test --top-k 10
python evaluation\evaluate.py --split dev --top-k 10
python scripts\audit_data.py
```

Machine-readable reports:

- `evaluation/reports/evaluation_test.json`
- `evaluation/reports/evaluation_dev.json`
- `evaluation/reports/evaluation_test.md`
- `evaluation/reports/evaluation_dev.md`

---

## 14. One-sentence summary

This is a synthetic hybrid grocery search system that combines query parsing,
field-aware BM25, multilingual E5 embeddings, character TF-IDF, RapidFuzz and
structured metadata with query-adaptive reciprocal rank fusion and
business/availability ranking, while enforcing hard price and discontinued
constraints and reporting honest offline metrics.
