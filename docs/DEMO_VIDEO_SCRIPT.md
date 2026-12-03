# Thelawala Search — Demo Video Script

> **Synthetic demo only.** The catalogue, inventory, prices and relevance data
> are generated fixtures. Do not present the recording as real customer data or
> production performance.

This document gives you two ways to produce the demo video:

1. **Automated Playwright recording** — captioned walkthrough, repeatable.
2. **Manual screen recording** — Windows Game Bar, OBS or FFmpeg.

The Playwright script is in
[`../frontend/scripts/record-demo.mjs`](../frontend/scripts/record-demo.mjs).
It writes a `.webm` video and a set of screenshots under `artifacts/demo/`.

---

## 1. Automated Playwright recording

### 1.1 Start the app

Use alternate ports so the recording does not collide with an existing demo:

```powershell
cd D:\Two_theta\thelawala-search
.venv\Scripts\Activate.ps1

# Full local path with E5 (slower first load, better semantic demo)
python run_platform.py --backend-port 8010 --frontend-port 3010 --no-browser
```

For a production-mode recording, or if you are serving the app through a
public tunnel, use:

```powershell
python run_platform.py --backend-port 8010 --frontend-port 3010 --prod --no-browser
```

For a fast lexical-only recording:

```powershell
python run_platform.py --backend-port 8010 --frontend-port 3010 --no-semantic --no-browser
```

Wait until the storefront is available:

```text
http://127.0.0.1:3010/
```

### 1.2 Install the recorder

In a second terminal:

```powershell
cd D:\Two_theta\thelawala-search\frontend
npm install --no-save playwright
npx playwright install chromium
```

`--no-save` keeps Playwright out of the app's production dependencies. It may
update `package-lock.json` locally; revert that file before committing unrelated
changes.

### 1.3 Record

From the repository root:

```powershell
cd D:\Two_theta\thelawala-search
node frontend\scripts\record-demo.mjs
```

Custom ports or hostnames:

```powershell
$env:DEMO_BASE_URL = "http://127.0.0.1:3010"
$env:DEMO_API_URL = "http://127.0.0.1:8010"
$env:DEMO_OUT_DIR = "D:\Two_theta\thelawala-search\artifacts\demo"
node frontend\scripts\record-demo.mjs
```

### 1.4 Output

```text
artifacts\demo\thelawala-search-demo.webm
artifacts\demo\screenshots\01-storefront.png
artifacts\demo\screenshots\02-typeahead.png
...
```

The recording includes:

- a title card;
- captioned storefront scenes;
- live typeahead;
- multilingual and transliteration queries;
- price, pack-size, typo and brand-conflict behaviour;
- honest empty results;
- sorting and product detail;
- API docs and health;
- a metrics/end card.

### 1.5 Convert to MP4

If `ffmpeg` is installed:

```powershell
ffmpeg -y -i artifacts\demo\thelawala-search-demo.webm `
  -c:v libx264 -pix_fmt yuv420p `
  artifacts\demo\thelawala-search-demo.mp4
```

Playwright's bundled FFmpeg is intentionally minimal and may not include an MP4
muxer. If the command above is unavailable, install the standalone wheel:

```powershell
python -m pip install imageio-ffmpeg
$ff = python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"
& $ff -y -i artifacts\demo\thelawala-search-demo.webm `
  -c:v libx264 -preset fast -crf 23 -pix_fmt yuv420p -movflags +faststart `
  artifacts\demo\thelawala-search-demo.mp4
```

MP4 is easier to upload to Google Drive and play on any machine.

---

## 2. Manual screen recording

### Option A: Windows Game Bar

1. Open the storefront at `http://127.0.0.1:3010/`.
2. Press `Win + Alt + R` to start/stop recording.
3. Run the scenes in the storyboard below.
4. Stop the recording and find the MP4 in `Videos\Captures`.

Game Bar records the active window. Keep the browser full-screen and hide
personal notifications.

### Option B: OBS Studio

1. Add a **Window Capture** source for the browser.
2. Set output to 1440×900 or 1920×1080, 30 fps.
3. Record to MP4.
4. Use the same storyboard.

### Option C: FFmpeg desktop capture

```powershell
cd D:\Two_theta\thelawala-search
mkdir artifacts\demo -Force
ffmpeg -y -f gdigrab -framerate 30 -i desktop `
  -c:v libx264 -pix_fmt yuv420p `
  artifacts\demo\thelawala-search-screen.mp4
```

Press `q` in the FFmpeg terminal to stop.

---

## 3. Storyboard and narration

Use the captions in the Playwright script or the narration below. Keep each
scene short enough to read.

| Scene | Action | Caption / narration |
|---:|---|---|
| 1 | Open the storefront | “This is a search-first grocery storefront, backed by a hybrid search engine and a synthetic catalogue.” |
| 2 | Type `mil` | “Typeahead returns up to ten products after two characters, without pressing Enter.” |
| 3 | Type `sunfl` | “When a complete grocery term is missing, a conservative prefix fallback keeps the suggestion useful and labels it clearly.” |
| 4 | Search `milk` | “A generic query uses names, aliases and category context. Milk powder and flavoured milk are not promoted unless requested.” |
| 5 | Search `doodh under 60` | “Doodh is understood as milk and ₹60 is a hard price bound. Every returned product is price-eligible.” |
| 6 | Search `paalu` | “Paalu is Telugu transliteration. E5 and curated aliases pull it toward milk.” |
| 7 | Search `panner` | “Panner resolves to paneer through multilingual and fuzzy signals, not exact spelling.” |
| 8 | Search `atta 5kg` | “Pack size is parsed into grams and matched exactly or within tolerance. It is a preference unless a filter is applied.” |
| 9 | Search `MILK CHOCOLAATE` | “The typo is corrected conservatively to chocolate, and the query is boosted toward flavoured milk.” |
| 10 | Search `deccan gold oil` | “Deccan Gold has no oil here. The system warns that the brand preference was ignored and lets the category intent win.” |
| 11 | Search `oil under 200` | “Price is a hard filter, not a ranking hint. The result set stays under ₹200 with zero constraint violations.” |
| 12 | Search `cheap rice` | “Cheap sets price ascending while keeping the requested product type ahead of unrelated cheap items.” |
| 13 | Search `fish` | “The catalogue has no fish. The system returns an honest empty state instead of inventing a related product.” |
| 14 | Show facets/sort | “Category, brand, availability and price facets, sorting and pagination are part of the storefront contract.” |
| 15 | Open a product | “Product detail shows pack size, availability, restock information and synthetic product data.” |
| 16 | Open `/docs` | “The same search is available through versioned FastAPI endpoints.” |
| 17 | Open `/health` | “Health exposes engine, catalogue and retriever status. Readiness stays 503 until the engine is built.” |
| 18 | Show metrics/end card | “Test split: P@10 0.6750, R@10 0.6044, NDCG@10 0.9496, zero constraint violations, p95 83 ms. All synthetic.” |

### Optional scenes

- **Python API:** run `search("doodh under 60")` in a terminal.
- **Batch JSONL:** run the batch command and show the output line.
- **Evaluation:** open `evaluation/reports/EVALUATION_REPORT.md`.
- **Data quality:** open `evaluation/reports/data_quality.md`.

---

## 4. What to say at the end

> “This is a synthetic reference implementation, not a production store. The
> search layer combines query understanding, BM25, multilingual E5, character
> n-grams, fuzzy matching and structured metadata with query-adaptive fusion and
> business ranking. Hard price and discontinued constraints are enforced, missing
> inventory stays unknown, and the system returns honest empty results. The next
> step is to connect real catalogue, inventory and price feeds, then run human
> relevance review and a sized load test.”

---

## 5. Recording checklist

Before recording:

- [ ] App is running at `http://127.0.0.1:3010/`.
- [ ] `/health` shows `status: ok`.
- [ ] `/api/v1/health/ready` is ready.
- [ ] Browser zoom is 100–110%.
- [ ] Personal tabs and notifications are closed.
- [ ] Synthetic-data disclaimer is visible.
- [ ] E5 status is known; do not claim semantic is active if it is disabled.
- [ ] Warm the first query before recording.

After recording:

- [ ] Video file exists under `artifacts/demo/`.
- [ ] No secrets, tokens or personal information are visible.
- [ ] The synthetic-data disclaimer appears.
- [ ] Upload the MP4/WebM to Google Drive.
- [ ] Set Drive sharing to “Anyone with the link can view”.
- [ ] Paste the Drive link into the submission form.

---

## 6. What not to show

- Do not show `eggs`, `brinjal`, `drumstick`, `masoor dal` or `fish` as a
  failure. They are deliberate catalogue gaps. Use `fish` only as the honest
  no-result example.
- Do not use `Fortune sunflower oil 1L under 200` as a success case. It is a
  known soft-preference limitation.
- Do not claim real inventory, real prices or real customer behaviour.
- Do not claim a 20k production benchmark.
- Do not claim runtime generative AI. E5 is an embedding model; the optional
  cross-encoder is disabled.

---

## 7. Uploading to Google Drive

1. Open <https://drive.google.com/>.
2. Upload `artifacts/demo/thelawala-search-demo.mp4` (or `.webm`).
3. Right-click the file → **Share** → **Anyone with the link** → **Viewer**.
4. Copy the link.
5. Put that link in the “screen recording drive link” field.

The repository cannot upload to your Google Drive automatically. The file is
local until you upload it.

A published copy is available as a GitHub release asset:

```text
https://github.com/arun20056469/thelawala-search/releases/tag/demo-v1
https://github.com/arun20056469/thelawala-search/releases/download/demo-v1/thelawala-search-demo.mp4
```

Use the GitHub release link if the submission form accepts any public video
link. Use Google Drive only if the form specifically requires Drive.
