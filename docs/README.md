# Thelawala Search — Documentation

> **Synthetic demo only.** All catalogue, inventory, price, query and relevance
> data in this project is synthetic. No runtime generative LLM or paid LLM API
> is used.

| Document | Audience | Use it for |
|---|---|---|
| [`CLIENT_DEMO_GUIDE.md`](CLIENT_DEMO_GUIDE.md) | Client / presenter | What to show, requirement coverage, query script, metrics, Q&A and safe claims |
| [`DEMO_RUNBOOK.md`](DEMO_RUNBOOK.md) | Demo operator | Pre-demo checklist, click sequence, expected results, fallback and troubleshooting |
| [`DEMO_VIDEO_SCRIPT.md`](DEMO_VIDEO_SCRIPT.md) | Presenter / recorder | Playwright and manual recording commands, storyboard, narration and upload checklist |
| [`DEPLOYMENT.md`](DEPLOYMENT.md) | Engineer / submitter | Render Blueprint, Vercel split deployment, temporary Cloudflare link and verification |
| [`SEARCH_IMPLEMENTATION.md`](SEARCH_IMPLEMENTATION.md) | Engineer / technical reviewer | Architecture, algorithms, configuration, evaluation details and Google research map |
| [`../README.md`](../README.md) | Everyone | Setup, business decisions B1–B7, metrics, limitations and project layout |
| [`../evaluation/reports/EVALUATION_REPORT.md`](../evaluation/reports/EVALUATION_REPORT.md) | Reviewer | Synthetic evaluation narrative and interpretation caveats |
| [`../evaluation/reports/data_quality.md`](../evaluation/reports/data_quality.md) | Reviewer | Data audit, missing inventory and synthetic catalogue quirks |
| [`../AI_USAGE.md`](../AI_USAGE.md) | Reviewer | AI tools and independent checks used during development |

## Recommended order

1. Read `CLIENT_DEMO_GUIDE.md` for the story and requirement mapping.
2. Rehearse `DEMO_RUNBOOK.md` before the call.
3. Use `DEMO_VIDEO_SCRIPT.md` to record the submission video.
4. Use `DEPLOYMENT.md` for the permanent Render/Vercel links.
5. Keep `SEARCH_IMPLEMENTATION.md` open for technical questions.
6. Use the evaluation and data-quality reports if the client asks for evidence.

## Demo entry points

- Storefront: `http://127.0.0.1:3000/`
- API docs: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/health`
- Readiness: `http://127.0.0.1:8000/api/v1/health/ready`

Start the full stack with E5 enabled:

```powershell
python run_platform.py
```

Fast lexical-only fallback:

```powershell
python run_platform.py --no-semantic
```
