# Thelawala Search — Live Demo Runbook

> **Synthetic demo only.** Catalogue, inventory, prices, search log, queries and
> relevance judgments are generated fixtures. Do not present them as real
> Thelawala customer data, inventory or revenue.

Use this runbook on the day of the demo. It covers setup, the exact click
sequence, expected results, fallback options and recovery steps.

Client-facing narrative:
[`CLIENT_DEMO_GUIDE.md`](CLIENT_DEMO_GUIDE.md). Deep technical notes:
[`SEARCH_IMPLEMENTATION.md`](SEARCH_IMPLEMENTATION.md).

---

## 1. Pre-demo checklist — 15 minutes before

### 1.1 Open the project

```powershell
cd D:\Two_theta\thelawala-search
.venv\Scripts\Activate.ps1
```

If the virtual environment does not exist:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 1.2 Check ports

The default ports are `8000` for FastAPI and `3000` for Next.js.

```powershell
Get-NetTCPConnection -LocalPort 8000,3000 -State Listen -ErrorAction SilentlyContinue
```

If something is already listening, either stop it or use alternate ports:

```powershell
python run_platform.py --backend-port 8001 --frontend-port 3001
```

Remember to change the URLs in the demo script if you use alternate ports.

### 1.3 Start the full stack with E5 enabled

```powershell
python run_platform.py
```

Expected behaviour:

- FastAPI starts on `http://127.0.0.1:8000`.
- Next.js starts on `http://127.0.0.1:3000`.
- E5 loads from the local model/cache.
- First E5-enabled startup can take roughly 40 seconds because the model and
  cached catalogue embeddings are loaded.
- `/api/v1/health/ready` returns `200` only after the engine is built.

Do **not** use `--no-semantic` for the main demo unless you are deliberately
showing the lexical-only fallback.

### 1.4 Verify health

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health | ConvertTo-Json -Depth 6
```

Confirm:

- `status` is `ok`
- `engine_loaded` is `true`
- `synthetic` is `true`
- `semantic` is `cached` or `built`
- `semantic_error` is `null`

Then verify readiness:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/ready | ConvertTo-Json -Depth 6
```

Expected: `status` is `ready`.

### 1.5 Open the demo tabs

Open these in the browser, in this order:

1. `http://127.0.0.1:3000/` — storefront
2. `http://127.0.0.1:8000/docs` — API documentation
3. `http://127.0.0.1:8000/health` — health JSON
4. `http://127.0.0.1:8000/` — legacy portal fallback

### 1.6 Warm the search path

Run these queries once in the storefront so the first client-facing search is
not a cold request:

```text
mil
doodh under 60
paalu
panner
atta 5kg
MILK CHOCOLAATE
deccan gold oil
oil under 200
cheap rice
```

### 1.7 Browser and screen hygiene

- Set browser zoom to 100% or 110%.
- Close personal tabs and notifications.
- Clear the local demo basket if it is not part of the story.
- Keep the synthetic-data disclaimer visible; do not hide it.
- Use a clean browser window for the storefront.

---

## 2. Start, stop and fallback commands

| Purpose | Command |
|---|---|
| Full stack, E5 enabled | `python run_platform.py` |
| Full stack, lexical-only | `python run_platform.py --no-semantic` |
| Production Next.js build | `python run_platform.py --prod --no-semantic` |
| Reuse last production build | `python run_platform.py --prod --no-build --no-semantic` |
| Alternate ports | `python run_platform.py --backend-port 8001 --frontend-port 3001` |
| API only | `python -m thelawala_search.api` |
| Legacy API + static portal | `python portal.py --port 8000` |
| Streamlit | `python -m streamlit run app.py` |
| Tests | `python -m pytest -q` |
| Evaluation | `python evaluation\evaluate.py --split test --top-k 10` |

### Batch command

```powershell
python -m thelawala_search.batch `
  --input examples\batch_queries.txt `
  --output examples\batch_results.jsonl `
  --top-k 10 `
  --no-semantic
```

Use `--no-semantic` for the checked-in deterministic sample. Omit it if you
want to show the full E5-enabled batch path.

### Python API

```python
from thelawala_search import search

print(search("doodh under 60"))
```

Expected: a list of at most ten SKU ids.

### CLI

```powershell
python -m thelawala_search.cli "doodh under 60" --top-k 5 --no-semantic
python -m thelawala_search.cli "paalu" --top-k 5 --no-semantic --explain
```

---

## 3. Live demo sequence — operator view

Use the client guide for the narrative. This table is the click-by-click
operator script.

| # | Action | Expected | If it does not work |
|---:|---|---|---|
| 1 | Open `http://127.0.0.1:3000/` | Storefront loads with categories and search bar | Use `http://127.0.0.1:8000/` legacy portal |
| 2 | Type `mil` | Typeahead shows milk products before Enter | Type `milk` and press Enter |
| 3 | Type `sunfl` | Typeahead shows sunflower oil suggestions | Use `sunflower oil` |
| 4 | Search `milk` | Milk products; no flavoured milk or milk powder at the top | Search `godavari milk` |
| 5 | Search `doodh under 60` | All results ≤ ₹60; budget chip visible | Search `milk under 60` |
| 6 | Search `paalu` | Godavari/Amul milk products | Search `milk`; explain transliteration if asked |
| 7 | Search `panner` | Paneer products | Search `paneer` |
| 8 | Search `atta 5kg` | 5 kg atta products | Search `atta` |
| 9 | Search `MILK CHOCOLAATE` | Flavoured/chocolate milk variants | Search `chocolate milk` |
| 10 | Search `deccan gold oil` | Oils plus a visible brand/category warning | Explain the warning; search `oil` |
| 11 | Search `oil under 200` | All results ≤ ₹200 | Search `sunflower oil under 200` |
| 12 | Search `cheap rice` | Rice results ordered by price ascending | Search `rice` then use price sort |
| 13 | Search `fish` | Honest empty state | Use `xyz123random` for the same point |
| 14 | Search `xyz123random` | Honest empty state with no-results reason | Explain the confidence gate |
| 15 | Use a category facet | Result count and cards update | Use brand or availability facet |
| 16 | Change sort to price ascending | Results reorder by price | Use the API `sort=price_asc` |
| 17 | Go to page 2 | Pagination works; total/pages update | Use API `page=2` |
| 18 | Open `http://127.0.0.1:8000/docs` | OpenAPI page | Use `/api/v1/search?q=milk` directly |
| 19 | Open `http://127.0.0.1:8000/health` | Health JSON with semantic status | Use `/api/v1/health` |
| 20 | Run the Python API or batch command | At most 10 SKUs / exact JSONL | Show `examples/batch_results.jsonl` |

### Optional API calls

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/search?q=doodh%20under%2060&page_size=5" | ConvertTo-Json -Depth 8
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/suggest?q=mil&limit=5" | ConvertTo-Json -Depth 8
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/health" | ConvertTo-Json -Depth 6
```

---

## 4. Expected outcome cheat sheet

These are representative results from the current synthetic build. The exact
order can vary slightly after a rebuild; the behaviour is the demo point.

| Query | Expected top results |
|---|---|
| `milk` | Amul Toned Milk (1 L, ₹40), Godavari Dairy Cow Milk (500 ml, ₹55), Aavin Cow Milk Family Pack (200 ml, ₹35) |
| `doodh under 60` | Godavari Dairy Cow Milk (₹55), Amul Cow Milk Daily Pack (₹55), Thela Fresh Cow Milk Select (₹50), Amul Toned Milk (₹40), Heritage Cow Milk Premium (₹35) |
| `paalu` | Godavari Dairy Cow Milk 500 ml and 1 L, Amul Cow Milk Daily Pack, Godavari Dairy Cow Milk 200 ml |
| `panner` | Amul Paneer (200 g, ₹155), Aavin Paneer Premium (200 g, ₹145), Godavari Dairy Paneer Select (200 g, ₹85) |
| `atta 5kg` | Thela Select Whole Wheat Atta (5 kg, ₹345), Aashirvaad Whole Wheat Atta (5 kg, ₹430), Thela Select Whole Wheat Atta (5 kg, ₹615) |
| `MILK CHOCOLAATE` | Godavari Dairy Flavoured Milk Select (200 ml, ₹10), Thela Fresh Flavoured Milk Family Pack (180 ml, ₹20), Heritage Flavoured Milk Daily Pack (180 ml, ₹15) |
| `deccan gold oil` | Fortune Sunflower Oil 1 L (₹680), Fortune Sunflower Oil 500 ml (₹685), Fortune Sunflower Oil 5 L (₹610); warning that Deccan Gold has no oil |
| `oil under 200` | Gold Winner Sunflower Oil 1 L (₹195), Thela Select Coconut Oil 200 ml (₹125), Saffola Coconut Oil 1 L (₹95) |
| `cheap rice` | Deccan Gold Sona Masoori Rice Select 1 kg (₹60), Deccan Gold Sona Masoori 1 kg (₹90), Deccan Gold Basmati 1 kg (₹95) |
| `godavari milk` | Godavari Dairy Cow Milk 500 ml, 1 L and 200 ml |
| `fish` | Zero results; no recognizable grocery intent |
| `xyz123random` | Zero results; no recognizable grocery intent |

### What to point out

- `doodh under 60` demonstrates a hard price bound and transliteration at the
  same time.
- `paalu` and `panner` demonstrate multilingual/transliterated grocery terms.
- `atta 5kg` demonstrates pack-size parsing and matching.
- `MILK CHOCOLAATE` demonstrates conservative typo correction and variant
  intent.
- `deccan gold oil` demonstrates graceful handling of an impossible
  brand/category combination.
- `fish` and `xyz123random` demonstrate honest no-results.
- `cheap rice` demonstrates cheapest-first ranking.

---

## 5. Queries to avoid or explain

| Query | Why | What to say |
|---|---|---|
| `eggs` | Synthetic catalogue has no egg products | “The catalogue has a deliberate data gap; the search returns honest alternatives or zero rather than inventing eggs.” |
| `brinjal`, `eggplant` | Not in the synthetic catalogue | “This is a catalogue gap, not a search failure.” |
| `drumstick`, `munagakaya` | Not in the synthetic catalogue | Same as above. |
| `masoor dal`, `red lentils` | Not in the synthetic catalogue | Same as above. |
| `fish` | Not in the synthetic catalogue; intentionally used as a no-result demo | “Honest empty result.” |
| `Fortune sunflower oil 1L under 200` | No exact Fortune sunflower oil at that price; soft brand/size preferences surface alternatives | “Price is hard; brand and size are soft, so the system shows price-eligible near alternatives. The strict benchmark treats those as irrelevant.” |
| `sachet` | Size-only retrieval is category-agnostic in this synthetic catalogue | “Metadata retrieval is doing its job; the catalogue maps sachet-sized products to shampoo.” |
| `1 pc` | Count-only retrieval can surface toothbrushes | Explain the metadata retriever; do not present it as a grocery category success. |
| `ghee` | Ghee is filed under `Dairy & Eggs` in the synthetic data | “Category placement is a source-data quirk.” |
| `peanut butter` | Filed under `Packaged Foods` | Same. |

Do not “fix” a query live by changing code or configuration. Use an alternate
query and explain the data limitation.

---

## 6. Troubleshooting

### 6.1 The storefront does not load

1. Confirm Next.js is running on port 3000.
2. Check the terminal running `run_platform.py` for errors.
3. Open the legacy portal at `http://127.0.0.1:8000/`.
4. If the frontend is broken, continue the demo through the API docs and legacy
   portal.

### 6.2 API is not responding

1. Confirm FastAPI is running on port 8000.
2. Open `http://127.0.0.1:8000/health`.
3. Check readiness at `http://127.0.0.1:8000/api/v1/health/ready`.
4. If port 8000 is in use, restart with `--backend-port 8001` and update the
   frontend/API URLs.

### 6.3 E5 is disabled

If the sidebar or `/health` says semantic is disabled:

1. Stop the server.
2. Restart without `--no-semantic`:

   ```powershell
   python run_platform.py
   ```

3. Wait for the model/cache to load.
4. Confirm `/health` reports `semantic: cached` or `semantic: built`.

If E5 cannot load, continue with `--no-semantic` and explain that the lexical
hybrid path is still active. Do not claim semantic retrieval is running.

### 6.4 E5 is slow to start

The first E5-enabled startup can take around 40 seconds. The API is not ready
until `/api/v1/health/ready` returns `200`. Do not refresh repeatedly; wait for
readiness.

### 6.5 Search returns no results unexpectedly

1. Check the query spelling.
2. Try a simpler query (`milk`, `oil`, `rice`).
3. Check the interpreted-query chips and diagnostics.
4. Use the fallback query from the operator table.
5. If the query is intentionally unanswerable (`fish`, `xyz123random`), use it
   as the honest no-result demo.

### 6.6 Results differ from the cheat sheet

Small order changes are acceptable. If the top result category is wrong:

1. Confirm the server was started from this project root.
2. Confirm the correct config is loaded.
3. Check `/health` for retriever status.
4. Use the category or a simpler query to recover the demo.
5. Do not debug model code live.

### 6.7 Batch output looks wrong

- Use `--format ids` (the default) for the exact assignment contract.
- Use `--no-semantic` for the deterministic checked-in sample.
- Check `examples/batch_results.jsonl` for the expected shape.
- A single failed query should not stop the batch; check the stderr summary.

### 6.8 Port already in use

Use alternate ports:

```powershell
python run_platform.py --backend-port 8001 --frontend-port 3001
```

Then use:

- `http://127.0.0.1:3001/`
- `http://127.0.0.1:8001/docs`

### 6.9 Everything fails — 60-second recovery

1. Stop the current process with `Ctrl+C`.
2. Start the lexical-only fallback:

   ```powershell
   python run_platform.py --no-semantic
   ```

3. Open `http://127.0.0.1:3000/`.
4. Say: “The semantic model is optional for this demo. The lexical hybrid path
   still enforces price, discontinued and ranking rules. I can show the
   semantic path from the evaluation and health status.”
5. If the frontend is also unavailable, open the API docs and run an API query.
6. If the whole stack is unavailable, present the architecture and metrics
   from `CLIENT_DEMO_GUIDE.md` and `SEARCH_IMPLEMENTATION.md`, then offer to
   rerun the live demo.

---

## 7. Post-demo checklist

- Stop the servers with `Ctrl+C`.
- Check `git status` and revert generated files such as
  `frontend/next-env.d.ts` if they changed.
- Capture client questions and follow-ups.
- Send the client guide and technical notes.
- If the client asks for a specific query, add it to the next evaluation set
  rather than tuning live.
- Record any data gaps the client noticed; they are useful for the production
  feed requirements.

---

## 8. URLs and file map

### URLs

| URL | Purpose |
|---|---|
| `http://127.0.0.1:3000/` | Next.js storefront |
| `http://127.0.0.1:8000/docs` | FastAPI OpenAPI |
| `http://127.0.0.1:8000/health` | Root health JSON |
| `http://127.0.0.1:8000/api/v1/health/ready` | Readiness |
| `http://127.0.0.1:8000/` | Legacy static portal fallback |

### Files

| File | Purpose |
|---|---|
| `docs/CLIENT_DEMO_GUIDE.md` | Client-facing narrative and requirement mapping |
| `docs/SEARCH_IMPLEMENTATION.md` | Deep technical notes and Google research map |
| `docs/DEMO_RUNBOOK.md` | This operator runbook |
| `README.md` | Setup, decisions, metrics and limitations |
| `evaluation/reports/EVALUATION_REPORT.md` | Evaluation narrative |
| `evaluation/reports/data_quality.md` | Data audit |
| `examples/batch_queries.txt` | Sample batch input |
| `examples/batch_results.jsonl` | Exact batch output sample |
| `AI_USAGE.md` | AI usage disclosure |

### Final reminder

The demo succeeds if the client sees:

1. relevant grocery results,
2. hard constraints respected,
3. honest empty results,
4. a storefront and API that look production-shaped,
5. a credible quality and scaling story.

It does not need every synthetic-data quirk to be hidden or “fixed” live.
