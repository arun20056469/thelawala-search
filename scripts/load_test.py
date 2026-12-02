"""Small HTTP load smoke test for a running portal.

This is deliberately a local latency/error smoke test, not a capacity-planning
tool. It exercises mixed search, browse and typeahead traffic against the
synthetic service and reports p50/p95/p99 latency plus the error rate.

Example::

    python scripts/load_test.py --requests 60 --concurrency 4
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote

import httpx


def build_paths(base_url: str, query: str, page_size: int) -> list[str]:
    base = base_url.rstrip("/")
    encoded_query = quote(query)
    return [
        f"{base}/api/v1/search?q={encoded_query}&page_size={page_size}",
        f"{base}/api/v1/search?q={quote('oil under 200')}&page_size={page_size}",
        f"{base}/api/v1/search?category=Dairy%20%26%20Eggs&sort=price_asc&page_size={page_size}",
        f"{base}/api/v1/suggest?q={encoded_query}&limit=6",
        f"{base}/api/v1/meta",
    ]


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(len(ordered) * fraction) - 1))
    return ordered[index]


def request_once(client: httpx.Client, url: str) -> tuple[float, int, str]:
    started = time.perf_counter()
    try:
        response = client.get(url)
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        detail = ""
        if response.status_code >= 400:
            detail = response.text[:200]
        return elapsed_ms, response.status_code, detail
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return elapsed_ms, 0, f"{type(exc).__name__}: {exc}"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run a local portal load smoke test")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--requests", type=int, default=60)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--query", default="paalu")
    parser.add_argument("--page-size", type=int, default=10)
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument(
        "--max-p95-ms",
        type=float,
        default=None,
        help="Exit non-zero when p95 exceeds this value (off by default).",
    )
    args = parser.parse_args(argv)

    if args.requests < 1 or args.concurrency < 1:
        parser.error("--requests and --concurrency must be positive")

    paths = build_paths(args.base_url, args.query, args.page_size)
    readiness = f"{args.base_url.rstrip('/')}/api/v1/health/ready"

    with httpx.Client(timeout=args.timeout) as client:
        try:
            status = client.get(readiness).status_code
        except Exception as exc:
            raise SystemExit(f"Portal is not reachable at {args.base_url}: {exc}") from exc
        if status != 200:
            raise SystemExit(f"Portal is not ready ({status}) at {readiness}")

        # Warm caches and the ranking path before recording measurements.
        for path in paths:
            request_once(client, path)

        results: list[tuple[float, int, str]] = []
        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            futures = [
                pool.submit(request_once, client, paths[index % len(paths)])
                for index in range(args.requests)
            ]
            for future in as_completed(futures):
                results.append(future.result())

    latencies = [item[0] for item in results]
    failures = [item for item in results if item[1] != 200]
    p50 = statistics.median(latencies)
    p95 = percentile(latencies, 0.95)
    p99 = percentile(latencies, 0.99)
    error_rate = (len(failures) / len(results)) * 100.0 if results else 0.0

    print(f"target       {args.base_url}")
    print(f"requests     {len(results)} ({args.concurrency} concurrent)")
    print(f"errors       {len(failures)} ({error_rate:.2f}%)")
    print(f"latency p50  {p50:.1f} ms")
    print(f"latency p95  {p95:.1f} ms")
    print(f"latency p99  {p99:.1f} ms")
    print(f"latency max  {max(latencies):.1f} ms")
    print("note         synthetic local smoke test; not a production capacity claim")

    if failures:
        for latency, status, detail in failures[:5]:
            print(f"  failure: status={status} time={latency:.1f}ms {detail}", file=sys.stderr)
        raise SystemExit(1)
    if args.max_p95_ms is not None and p95 > args.max_p95_ms:
        raise SystemExit(f"p95 {p95:.1f} ms exceeded --max-p95-ms {args.max_p95_ms:.1f}")


if __name__ == "__main__":
    main()
