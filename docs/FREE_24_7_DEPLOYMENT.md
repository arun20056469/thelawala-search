# Free 24/7 deployment: Vercel + Render + keep-alive

This is the cheapest way to keep Thelawala online around the clock with **no
credit card and no monthly bill**:

| Piece | Platform | Free tier | Sleeps? |
|---|---|---|---|
| Next.js storefront | Vercel Hobby | 100 GB bandwidth/month | No |
| FastAPI search API | Render Free | 512 MB RAM, 0.1 CPU, 750 instance-hours/month | Yes, after 15 min idle |
| Keep-alive | UptimeRobot Free | 50 monitors, 5-minute checks | No |

The uptime monitor requests the API every 5 minutes, so Render never sees the
15 idle minutes that trigger a spin-down. One service kept awake all month uses
**744 hours** (31 days × 24), which fits inside Render's **750 free
instance-hours**.

The public demo runs the lightweight lexical hybrid path (BM25, character
TF-IDF, RapidFuzz, metadata, adaptive RRF). E5 semantic search stays off on the
512 MB free instance.

> **Important:** deploy the API to Render and the storefront to Vercel. Do not
> create a second free Render web service for the frontend: two services awake
> all month use ~1,488 hours, exceed the 750-hour grant, and Render suspends
> every free service in the workspace.

---

## 0. Prerequisites

- The GitHub repository is public:
  <https://github.com/arun20056469/thelawala-search>
- Three free accounts, none of which require a card:
  - [Render](https://dashboard.render.com/register)
  - [Vercel](https://vercel.com/signup)
  - [UptimeRobot](https://uptimerobot.com/register)

---

## 1. Deploy the API on Render

1. Open <https://dashboard.render.com/> → **New** → **Blueprint**.
2. Connect the GitHub repository `arun20056469/thelawala-search`.
3. Render reads [`render.yaml`](../render.yaml). It creates exactly one
   service: `thelawala-search-api`.
4. Click **Apply** and wait for the first build. A free Python build usually
   takes 3–10 minutes.

   If you previously deployed the older two-service blueprint, Render will now
   ask to delete `thelawala-search-web`. Accept the deletion, or remove that
   service manually in the dashboard. Keeping it would consume another ~744
   instance-hours and exceed the 750-hour grant.
5. When the service is live, copy its URL. It normally looks like:

   ```text
   https://thelawala-search-api.onrender.com
   ```

6. Verify readiness (may return `503` for the first few seconds while the
   engine warms up):

   ```text
   https://thelawala-search-api.onrender.com/api/v1/health/ready
   ```

   Expected:

   ```json
   {"status":"ready","request_id":"..."}
   ```

If the build fails, check the Render logs. The build runs:

```bash
pip install -r requirements-deploy.txt
pip install -e . --no-deps
```

and starts:

```bash
uvicorn thelawala_search.api:app --host 0.0.0.0 --port $PORT
```

with `THELAWALA_SEMANTIC=0`, `PYTHONPATH=src`, `PYTHON_VERSION=3.12.8`.

---

## 2. Deploy the storefront on Vercel

1. Open <https://vercel.com/new> and import the same repository.
2. Set **Root Directory** to `frontend`.
3. Framework preset: **Next.js** (auto-detected).
4. Add an environment variable for **Production** (and Preview if you like):

   | Name | Value |
   |---|---|
   | `BACKEND_URL` | `https://thelawala-search-api.onrender.com` |

   Use the exact Render URL from step 1. Do not add a trailing slash.

5. Click **Deploy**.

`BACKEND_URL` must be present **before the build**, because Next.js bakes the
`/api/*` rewrite into the production bundle. If you add or change it later,
trigger a new deployment (Deployments → ⋯ → Redeploy).

Verify the proxy works through Vercel:

```text
https://<your-app>.vercel.app/api/v1/health/ready
```

Expected `200` with `{"status":"ready"}`. The API docs are also proxied:

```text
https://<your-app>.vercel.app/docs
```

---

## 3. Keep the Render API awake

1. Open <https://uptimerobot.com/dashboard> → **Add New Monitor**.
2. Fill in:

   | Field | Value |
   |---|---|
   | Monitor Type | **HTTPS** |
   | Friendly Name | `Thelawala API` |
   | URL | `https://thelawala-search-api.onrender.com/api/v1/health/ready` |
   | Monitoring Interval | **5 minutes** (free plan) |
   | Alert Contacts | your email |

3. Click **Create Monitor**.

The free plan allows 5-minute checks, well inside Render's 15-minute idle
window. The monitor also emails you if the API goes down.

### Alternative keep-alive

- **cron-job.org** (free): create a job for the same URL every 5–10 minutes.
- **GitHub Actions**: [`.github/workflows/keepalive.yml`](../.github/workflows/keepalive.yml)
  is included. Add a repository variable `API_URL` under
  **Settings → Secrets and variables → Actions → Variables**. GitHub can delay
  scheduled runs and disables schedules in public repositories after 60 days
  without commits, so use this only as a backup.

### If the API still sleeps

A cold start after a spin-down can take about a minute on Render, and the
Vercel proxy may time out before the API answers. The first page load then
shows "request failed". Reload after a minute. If this happens often, check
that the monitor is active and that Render did not restart the service.

---

## 4. Final checks

| Check | URL | Expected |
|---|---|---|
| API ready | `https://thelawala-search-api.onrender.com/api/v1/health/ready` | `200 {"status":"ready"}` |
| Storefront | `https://<your-app>.vercel.app/` | home page loads |
| Search | `https://<your-app>.vercel.app/api/v1/search?q=milk&page_size=5` | JSON results |
| Docs | `https://<your-app>.vercel.app/docs` | Swagger UI |

Run one search in the browser and confirm results, facets and the basket work.

---

## 5. Updating the site

Both platforms watch the `main` branch:

```powershell
git add .
git commit -m "your change"
git push
```

- Render rebuilds and redeploys the API.
- Vercel rebuilds and redeploys the storefront.

If you change the API URL or the Render service name, update `BACKEND_URL` in
Vercel and redeploy.

---

## 6. Free-tier limits to know

- **Render:** 512 MB RAM, 0.1 CPU. Search is slower than local (sub-second to a
  few seconds). The service may be restarted by Render at any time. Filesystem
  is ephemeral; this app is stateless, so that is fine.
- **750 instance-hours/month:** a single always-awake service fits (744 h in a
  31-day month), but there is almost no room for a second service.
- **Vercel Hobby:** free for personal/non-commercial projects; 100 GB
  bandwidth/month. This is a synthetic demo, not a commercial store.
- **No E5 semantic search:** `requirements-deploy.txt` excludes torch and
  sentence-transformers. If you need E5 24/7, use a free VM with more RAM
  (see [`DEPLOYMENT.md`](DEPLOYMENT.md) and the Oracle Cloud notes there).
- **Temporary tunnel is not 24/7:** the `trycloudflare.com` link only works
  while your PC, the Python processes and `cloudflared` are running.

---

## 7. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Vercel page loads, search says "request failed" | `BACKEND_URL` missing/wrong, or API asleep | Check `BACKEND_URL`, test `/api/v1/health/ready` directly, check the uptime monitor |
| `500` from `https://<app>.vercel.app/api/...` | Next.js build baked the wrong backend URL | Set `BACKEND_URL` in Vercel and **redeploy** |
| Render deploy fails on health check | Engine still warming on 0.1 CPU | Wait; Render retries for 15 minutes. Check logs for a real startup error |
| API returns `503 not_ready` | Engine failed to start | Open Render logs; usually a missing file or dependency |
| Render suspended mid-month | 750 instance-hours used (second free service?) | Delete other free web services in the workspace |
| First request after a long gap is slow | API was asleep | Confirm the monitor is running; reload once |
| Search is slow | 0.1 CPU free instance | Expected; upgrade Render or use a VM for more CPU |

---

## 8. Want the full E5 demo?

The free managed stack cannot hold torch + E5 in 512 MB. Options:

- Run the full stack locally with `python run_platform.py` (E5 enabled).
- Put the same Docker/systemd stack on an always-free VM with ≥2 GB RAM
  (Oracle Cloud Always Free is the usual choice). See
  [`DEPLOYMENT.md`](DEPLOYMENT.md).
