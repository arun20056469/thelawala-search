/**
 * Record a captioned walkthrough of the Thelawala storefront.
 *
 * Setup:
 *   cd frontend
 *   npm install --no-save playwright
 *   npx playwright install chromium
 *
 * Run from the repository root while the app is running:
 *   node frontend/scripts/record-demo.mjs
 *
 * Environment:
 *   DEMO_BASE_URL   default http://127.0.0.1:3010
 *   DEMO_API_URL    default http://127.0.0.1:8010
 *   DEMO_OUT_DIR    default <repo>/artifacts/demo
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, "..", "..");
const baseURL = process.env.DEMO_BASE_URL || "http://127.0.0.1:3010";
const apiURL = process.env.DEMO_API_URL || "http://127.0.0.1:8010";
const outDir = process.env.DEMO_OUT_DIR || path.join(repoRoot, "artifacts", "demo");
const shotsDir = path.join(outDir, "screenshots");

fs.mkdirSync(shotsDir, { recursive: true });

const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  recordVideo: {
    dir: outDir,
    size: { width: 1440, height: 900 },
  },
});
const page = await context.newPage();
page.setDefaultTimeout(20000);

const sleep = (ms) => page.waitForTimeout(ms);

async function caption(title, body) {
  await page.evaluate(
    ({ title, body }) => {
      let el = document.getElementById("__thelawala_demo_caption");
      if (!el) {
        el = document.createElement("div");
        el.id = "__thelawala_demo_caption";
        document.body.appendChild(el);
      }
      el.innerHTML = `
        <div class="__tw_kicker">THELAWALA SEARCH · SYNTHETIC DEMO</div>
        <div class="__tw_title"></div>
        <div class="__tw_body"></div>
      `;
      el.querySelector(".__tw_title").textContent = title;
      el.querySelector(".__tw_body").textContent = body;
      el.style.cssText = [
        "position:fixed",
        "z-index:2147483647",
        "left:24px",
        "bottom:24px",
        "max-width:980px",
        "padding:18px 22px 20px",
        "border-radius:18px",
        "background:rgba(14,26,18,0.92)",
        "color:#f7fbf3",
        "box-shadow:0 18px 50px rgba(0,0,0,0.35)",
        "border:1px solid rgba(190,242,100,0.45)",
        "font-family:ui-sans-serif,system-ui,-apple-system,'Segoe UI',sans-serif",
        "pointer-events:none",
        "backdrop-filter:blur(8px)",
      ].join(";");

      const kicker = el.querySelector(".__tw_kicker");
      kicker.style.cssText =
        "font-size:11px;letter-spacing:0.16em;font-weight:800;color:#bef264;margin-bottom:7px";

      const titleEl = el.querySelector(".__tw_title");
      titleEl.style.cssText =
        "font-size:28px;line-height:1.12;font-weight:800;letter-spacing:-0.02em;margin-bottom:7px";

      const bodyEl = el.querySelector(".__tw_body");
      bodyEl.style.cssText =
        "font-size:16px;line-height:1.45;color:#e6f0df;max-width:900px";
    },
    { title, body },
  );
}

async function screenshot(name) {
  await page.screenshot({
    path: path.join(shotsDir, `${name}.png`),
    fullPage: false,
  });
}

async function runQuery(query, title, body, options = {}) {
  const { wait = 2800, shot = title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") } = options;
  const input = page.locator('input[aria-label="Search groceries"]').first();
  await input.click();
  await input.fill(query);
  await sleep(650);
  await input.press("Enter");
  await page.waitForSelector(".search-page", { timeout: 15000 }).catch(() => {});
  await sleep(1200);
  await page.locator(".search-page__intro").scrollIntoViewIfNeeded().catch(() => {});
  await caption(title, body);
  await sleep(wait);
  await screenshot(shot);
}

async function showTitleCard() {
  await page.setContent(`<!doctype html>
  <html>
    <head>
      <meta charset="utf-8" />
      <style>
        * { box-sizing: border-box; }
        body {
          margin: 0; min-height: 100vh; display: grid; place-items: center;
          background: radial-gradient(circle at 20% 20%, #20331f, #0c150f 58%, #071009);
          color: #f7fbf3; font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
        }
        .card { width: min(960px, 88vw); padding: 56px; border-radius: 28px;
          background: rgba(255,255,255,0.045); border: 1px solid rgba(190,242,100,0.35);
          box-shadow: 0 30px 100px rgba(0,0,0,0.35); }
        .kicker { color: #bef264; font-size: 13px; letter-spacing: 0.18em; font-weight: 800; margin-bottom: 18px; }
        h1 { font-size: 64px; line-height: 0.98; letter-spacing: -0.04em; margin: 0 0 18px; }
        p { font-size: 21px; line-height: 1.5; color: #d7e5d1; margin: 0; max-width: 760px; }
        .note { margin-top: 28px; font-size: 14px; color: #9fb59a; }
      </style>
    </head>
    <body>
      <div class="card">
        <div class="kicker">THELAWALA · SEARCH DEMO</div>
        <h1>Search the way<br />you actually speak.</h1>
        <p>Hybrid grocery search with query understanding, multilingual retrieval,
        hard price constraints, honest inventory and business ranking.</p>
        <div class="note">Synthetic catalogue · no runtime generative LLM · no real customer data</div>
      </div>
    </body>
  </html>`);
  await sleep(3200);
}

async function showEndCard() {
  await page.setContent(`<!doctype html>
  <html>
    <head>
      <meta charset="utf-8" />
      <style>
        * { box-sizing: border-box; }
        body {
          margin: 0; min-height: 100vh; display: grid; place-items: center;
          background: radial-gradient(circle at 80% 20%, #26351f, #0c150f 58%, #071009);
          color: #f7fbf3; font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
        }
        .card { width: min(980px, 88vw); padding: 52px; border-radius: 28px;
          background: rgba(255,255,255,0.045); border: 1px solid rgba(190,242,100,0.35); }
        h2 { font-size: 48px; letter-spacing: -0.03em; margin: 0 0 16px; }
        p { font-size: 19px; line-height: 1.55; color: #d7e5d1; margin: 0 0 22px; }
        .row { display: flex; gap: 12px; flex-wrap: wrap; }
        .pill { padding: 9px 14px; border-radius: 999px; background: rgba(190,242,100,0.12);
          border: 1px solid rgba(190,242,100,0.35); color: #d9ff9f; font-size: 14px; font-weight: 700; }
        .note { margin-top: 28px; font-size: 13px; color: #9fb59a; }
      </style>
    </head>
    <body>
      <div class="card">
        <h2>Search that respects the rules.</h2>
        <p>Relevant results for messy grocery queries, hard price and discontinued
        constraints, honest empty states and a documented quality and scaling story.</p>
        <div class="row">
          <span class="pill">BM25 + E5 + character + fuzzy + metadata</span>
          <span class="pill">Adaptive RRF</span>
          <span class="pill">0 constraint violations</span>
          <span class="pill">Synthetic benchmark</span>
        </div>
        <div class="note">Thelawala Search · synthetic demo · not a production store</div>
      </div>
    </body>
  </html>`);
  await sleep(4200);
}

try {
  await showTitleCard();

  await page.goto(baseURL, { waitUntil: "domcontentloaded" });
  await page.waitForSelector('input[aria-label="Search groceries"]');
  await caption(
    "1 · Search-first storefront",
    "A grocery storefront built around the search layer: categories, live typeahead, facets, sorting and product detail.",
  );
  await sleep(3200);
  await screenshot("01-storefront");

  const input = page.locator('input[aria-label="Search groceries"]').first();
  await input.click();
  await input.fill("mil");
  await sleep(1500);
  await caption(
    "2 · Live typeahead",
    "After two characters, the storefront shows up to ten product suggestions without pressing Enter.",
  );
  await sleep(3000);
  await screenshot("02-typeahead");

  await input.fill("sunfl");
  await sleep(1500);
  await caption(
    "3 · Prefix fallback",
    "If a full grocery term is missing, a conservative catalogue-prefix fallback keeps typeahead useful and labels it clearly.",
  );
  await sleep(2600);
  await screenshot("03-prefix");

  await runQuery(
    "milk",
    "4 · Generic grocery intent",
    "A plain milk query uses name, aliases and category context. Milk powder and flavoured milk are not promoted unless requested.",
  );

  await runQuery(
    "doodh under 60",
    "5 · Transliteration + hard budget",
    "Doodh is understood as milk and ₹60 is a hard maximum. Every returned product is price-eligible; the fusion profile is query-aware.",
  );

  await runQuery(
    "paalu",
    "6 · Telugu transliteration",
    "Paalu maps to milk through curated aliases and multilingual E5 retrieval, without requiring the exact catalogue spelling.",
  );

  await runQuery(
    "panner",
    "7 · Spelling / transliteration variant",
    "Panner resolves to paneer through the multilingual and fuzzy signals rather than exact keyword matching.",
  );

  await runQuery(
    "atta 5kg",
    "8 · Pack-size intent",
    "The parser normalizes 5kg to grams and boosts exact or close pack sizes. Pack size is a preference unless a filter is applied.",
  );

  await runQuery(
    "MILK CHOCOLAATE",
    "9 · Typo + variant intent",
    "The typo is corrected conservatively to chocolate, and the query is boosted toward flavoured-milk variants.",
  );

  await runQuery(
    "deccan gold oil",
    "10 · Impossible brand / category",
    "Deccan Gold has no oil in this catalogue. The system warns that the brand preference was ignored and lets the category intent win.",
  );

  await runQuery(
    "oil under 200",
    "11 · Hard price constraint",
    "Price is a hard filter, not a ranking hint. The result set stays inside the ₹200 budget and the diagnostics report zero violations.",
  );

  await runQuery(
    "cheap rice",
    "12 · Cheapest-first intent",
    "Cheap sets price ascending while keeping the requested product type ahead of unrelated cheap items.",
  );

  await runQuery(
    "fish",
    "13 · Honest no-result",
    "The synthetic catalogue has no fish. The system returns an honest empty state instead of inventing a related product.",
    { wait: 2500, shot: "13-no-result" },
  );

  await runQuery(
    "milk",
    "14 · Facets and sorting",
    "Category, brand, availability and price facets, plus sorting and pagination, are part of the storefront contract.",
    { wait: 1800 },
  );

  await page.locator('select[aria-label="Sort products"]').selectOption("price_asc").catch(() => {});
  await sleep(1600);
  await caption(
    "15 · Price sorting",
    "The same result set can be reordered by price without changing the hard constraints or the underlying relevance model.",
  );
  await sleep(2500);
  await screenshot("15-sort");

  await page.locator(".product-card__title").first().click().catch(() => {});
  await sleep(1200);
  await caption(
    "16 · Product detail",
    "Product cards open a detail view with pack size, availability, restock information and synthetic product data.",
  );
  await sleep(2600);
  await screenshot("16-product");

  await page.keyboard.press("Escape").catch(() => {});
  await sleep(500);

  await page.goto(`${apiURL}/docs`, { waitUntil: "networkidle" }).catch(() => {});
  await caption(
    "17 · Versioned API",
    "The same search is available through FastAPI: /api/v1/search, /api/v1/suggest, metadata and health endpoints.",
  );
  await sleep(3200);
  await screenshot("17-api");

  await page.goto(`${apiURL}/health`, { waitUntil: "networkidle" }).catch(() => {});
  await caption(
    "18 · Health and readiness",
    "Health exposes engine, catalogue and retriever status. Readiness stays 503 until the search engine is built.",
  );
  await sleep(2600);
  await screenshot("18-health");

  await page.goto(baseURL, { waitUntil: "networkidle" });
  await caption(
    "19 · Quality and scale",
    "Test split: P@10 0.6750, R@10 0.6044, NDCG@10 0.9496, zero constraint violations, p95 83 ms. All synthetic.",
  );
  await sleep(3400);
  await screenshot("19-metrics");

  await showEndCard();
} catch (error) {
  console.error("Recording failed:", error);
  process.exitCode = 1;
} finally {
  const video = page.video();
  await context.close();
  await browser.close();

  if (video) {
    const originalPath = await video.path();
    const targetPath = path.join(outDir, "thelawala-search-demo.webm");
    try {
      fs.renameSync(originalPath, targetPath);
      console.log(`Video written to: ${targetPath}`);
    } catch (renameError) {
      console.log(`Video written to: ${originalPath}`);
      console.log(`Could not rename video: ${renameError.message}`);
    }
  }

  console.log(`Screenshots: ${shotsDir}`);
}
