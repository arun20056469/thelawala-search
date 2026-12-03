# Deployment and Public Demo Links

> **Synthetic demo only.** Do not present the public demo as a real store,
> real inventory or production traffic. The lightweight public deployment runs
> without E5 so it fits on a small free instance.

This document covers three ways to publish the demo:

1. **Render Blueprint** — backend + frontend, permanent public URL.
2. **Vercel frontend + Render backend** — common split deployment.
3. **Cloudflare quick tunnel** — temporary public link from your local machine.

For the client narrative, see
[`CLIENT_DEMO_GUIDE.md`](CLIENT_DEMO_GUIDE.md). For the live demo script, see
[`DEMO_RUNBOOK.md`](DEMO_RUNBOOK.md).

---

## 1. What gets deployed

| Component | Platform | Notes |
|---|---|---|
| FastAPI search API | Render web service | Uses `requirements-deploy.txt`, E5 disabled |
| Next.js storefront | Render web service or Vercel | Proxies `/api/*` to the API |
| Full E5 demo | Local or a larger paid instance | Requires torch/sentence-transformers and ~1 GB+ RAM |

The free public demo keeps the **lexical hybrid path**: BM25, character TF-IDF,
RapidFuzz, metadata retrieval, adaptive RRF and business ranking. It does not
load E5. This is intentional: torch and sentence-transformers are too heavy for
a small free instance.

The full local demo still supports E5 via `python run_platform.py` (without
`--no-semantic`).

---

## 2. Render Blueprint — API only

The repository includes [`render.yaml`](../render.yaml). It deploys **only** the
FastAPI service. Render's free plan includes 750 instance-hours per workspace
per month, and two always-on free web services would use about 1,488 hours and
be suspended. The Next.js storefront therefore goes on Vercel.

For the full zero-cost 24/7 setup (Vercel storefront + Render API + a free
keep-alive monitor), follow
[`FREE_24_7_DEPLOYMENT.md`](FREE_24_7_DEPLOYMENT.md).

### Steps

1. Push the repository to GitHub.
2. Open the Render Dashboard: <https://dashboard.render.com/>
3. Choose **New → Blueprint**.
4. Connect the GitHub repository:
   `https://github.com/arun20056469/thelawala-search`
5. Render reads `render.yaml` and creates `thelawala-search-api` (FastAPI).
6. Wait for the build and deploy to finish.
7. Verify the API:

   ```text
   https://thelawala-search-api.onrender.com/api/v1/health/ready
   ```

8. Deploy the storefront on Vercel (section 3) and set its `BACKEND_URL` to the
   Render API URL.

### Expected environment

The blueprint sets:

- `THELAWALA_SEMANTIC=0` on the API
- `PYTHONPATH=src`
- `PYTHON_VERSION=3.12.8`

The Vercel frontend gets `BACKEND_URL` pointing at the Render API, so
`frontend/next.config.mjs` can proxy `/api/*`. Set it **before** building: the
rewrite is baked into the production bundle.

### Free-tier caveat

Render free web services sleep after 15 minutes without traffic and the first
request after sleep can take about a minute. A free 5-minute uptime monitor
(UptimeRobot or cron-job.org) keeps the API awake. For a client demo:

- open both services at least 5 minutes before the call;
- load the storefront and run one search to warm them;
- keep the tab open;
- have the local fallback ready.

If you need a consistently warm public demo, use a paid instance or a
keep-alive monitor.

---

## 3. Vercel frontend + Render backend

Use this if you want the storefront on Vercel and the API on Render.

### 3.1 Deploy the API on Render

Create a Render **Web Service** with:

| Setting | Value |
|---|---|
| Repository | `https://github.com/arun20056469/thelawala-search` |
| Runtime | Python |
| Build command | `pip install -r requirements-deploy.txt && pip install -e . --no-deps` |
| Start command | `uvicorn thelawala_search.api:app --host 0.0.0.0 --port $PORT` |
| Health check path | `/api/v1/health/ready` |
| Environment | `THELAWALA_SEMANTIC=0`, `PYTHONPATH=src`, `PYTHON_VERSION=3.12.8` |

Copy the API URL, for example:

```text
https://thelawala-search-api.onrender.com
```

### 3.2 Deploy the frontend on Vercel

1. Open <https://vercel.com/new>.
2. Import `https://github.com/arun20056469/thelawala-search`.
3. Set **Root Directory** to `frontend`.
4. Framework preset: **Next.js**.
5. Add environment variable:

   ```text
   BACKEND_URL=https://thelawala-search-api.onrender.com
   ```

6. Deploy.
7. Open the Vercel URL, for example:

   ```text
   https://thelawala-search.vercel.app
   ```

The frontend uses relative `/api/v1` requests and Next.js rewrites them to
`BACKEND_URL`.

### Vercel caveat

Vercel hosts the Next.js frontend. It does not run the Python FastAPI process.
The Render API service must be deployed separately.

---

## 4. Cloudflare quick tunnel — temporary link

Use this for an immediate live link from your local machine. It does not require
a Cloudflare account, but the link is temporary and only works while your
machine and the tunnel are running.

### 4.1 Start the full stack

Use the **production** Next.js server, not `next dev`. Next.js development
blocks cross-origin HMR requests from the tunnel host, which can leave the page
rendered but not hydrated, so the search box appears to do nothing.

```powershell
cd D:\Two_theta\thelawala-search
.venv\Scripts\Activate.ps1
python run_platform.py --backend-port 8010 --frontend-port 3010 --prod --no-browser
```

Wait until the storefront is ready:

```text
http://127.0.0.1:3010/
```

### 4.2 Start the tunnel

In a second terminal:

```powershell
cloudflared tunnel --url http://127.0.0.1:3010
```

Cloudflare prints a URL like:

```text
https://random-words-1234.trycloudflare.com
```

Open that URL. The Next.js frontend proxies `/api/*` to the local FastAPI
service on port `8010`.

### 4.3 Stop the tunnel

Press `Ctrl+C` in the tunnel terminal. The public URL stops working.

### Important

- Do not use this link as a permanent submission link.
- Do not close the terminal or put the machine to sleep.
- The link changes every time you start a new quick tunnel.
- It is suitable for a live client call, not a long-lived public demo.
- Use `--prod` for the storefront. A `next dev` server is not suitable behind a
  quick tunnel because its cross-origin HMR connection is blocked, which can
  prevent the page from hydrating and make search appear broken.
- If you need to use dev mode behind a tunnel, add the exact tunnel hostname to
  `allowedDevOrigins` in `frontend/next.config.mjs` and restart the dev server.

---

## 5. Post-deploy verification

Replace the hostnames with your deployed URLs.

### Health

```powershell
Invoke-RestMethod https://thelawala-search-api.onrender.com/health | ConvertTo-Json -Depth 6
```

Expected:

- `status` is `ok`
- `engine_loaded` is `true`
- `synthetic` is `true`
- `semantic` is `disabled` on the lightweight deploy

### Readiness

```powershell
Invoke-RestMethod https://thelawala-search-api.onrender.com/api/v1/health/ready | ConvertTo-Json -Depth 6
```

### Search

```powershell
Invoke-RestMethod "https://thelawala-search-api.onrender.com/api/v1/search?q=doodh%20under%2060&page_size=5" | ConvertTo-Json -Depth 8
```

### Frontend proxy

```powershell
Invoke-RestMethod "https://thelawala-search-web.onrender.com/api/v1/search?q=milk&page_size=5" | ConvertTo-Json -Depth 8
```

If the frontend proxy fails but the API works directly, check `BACKEND_URL` and
the Next.js rewrite.

---

## 6. Deployment troubleshooting

### Build fails on the API

- Confirm `requirements-deploy.txt` is present.
- Confirm `pip install -e . --no-deps` succeeds.
- Check `PYTHON_VERSION=3.12.8`.
- Do not use `requirements.txt` on a small free instance; it installs torch.

### Build fails on the frontend

- Confirm **Root Directory** is `frontend`.
- Confirm `npm ci` finds `package-lock.json`.
- Confirm Node version is 20.x.
- Check that `next.config.mjs` is present.

### Frontend loads but search returns 502/503

- Open the API `/health` URL directly.
- Check `BACKEND_URL` on the frontend.
- Confirm the API service is awake.
- Check Render logs for the API process.
- Confirm the API start command uses `--host 0.0.0.0 --port $PORT`.

### Search is slow on first request

Free Render services sleep. Open the demo before the client call and run one
query to warm the service. The first request after sleep is cold.

### E5 is unavailable on the public demo

Expected. The lightweight deploy sets `THELAWALA_SEMANTIC=0`. The public demo
uses the lexical hybrid path. The full E5 path is available locally or on a
larger instance with `requirements.txt` and semantic enabled.

### Public demo shows synthetic data

Expected and required. Keep the synthetic-data disclaimer visible. Do not
present the public link as a real Thelawala store.

---

## 7. Suggested submission links

Use the permanent deployment links if available:

```text
Published app:  https://thelawala-search-web.onrender.com
API docs:       https://thelawala-search-api.onrender.com/docs
GitHub repo:    https://github.com/arun20056469/thelawala-search
Demo video:     https://github.com/arun20056469/thelawala-search/releases/tag/demo-v1
Direct MP4:     https://github.com/arun20056469/thelawala-search/releases/download/demo-v1/thelawala-search-demo.mp4
```

If you use Vercel for the frontend:

```text
Published app:  https://thelawala-search.vercel.app
API docs:       https://thelawala-search-api.onrender.com/docs
GitHub repo:    https://github.com/arun20056469/thelawala-search
Demo video:     https://github.com/arun20056469/thelawala-search/releases/tag/demo-v1
```

Replace these placeholders with the actual URLs from your Render/Vercel
dashboard. Do not submit a temporary `trycloudflare.com` link as the permanent
published link.

The one-click Render Blueprint handoff is:

```text
https://render.com/deploy?repo=https://github.com/arun20056469/thelawala-search
```

Render will ask you to sign in and confirm the two services from
[`render.yaml`](../render.yaml).
