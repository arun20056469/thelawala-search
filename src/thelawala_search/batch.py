"""Batch JSONL search runner."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Iterable, Literal

from .engine import SearchEngine

BatchFormat = Literal["ids", "full"]


def load_query_records(path: str | Path) -> list[dict]:
    """Load plain text lines or JSONL objects with a ``query`` field."""
    records: list[dict] = []
    for raw_line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            records.append({"query": line})
            continue
        if isinstance(value, str):
            records.append({"query": value})
        elif isinstance(value, dict) and value.get("query"):
            records.append(value)
        else:
            records.append({"query": line})
    return records


def process_queries(engine: SearchEngine, queries: Iterable[str], top_k: int = 10) -> list[dict]:
    """Run queries and return rich diagnostic records.

    The richer records are useful for tuning.  :func:`run_batch` formats the
    submitted JSONL as the exact ``{"query": ..., "results": [SKU, ...]}``
    contract unless the caller asks for the full format.
    """

    records: list[dict] = []
    for query in queries:
        original_query = str(query)
        query_text = original_query.strip()
        if not query_text:
            continue
        try:
            response = engine.search(query_text, top_k=top_k)
            record = response.to_dict()
            record["query"] = original_query
            record["error"] = None
        except Exception as exc:  # keep the batch alive on a single bad query
            record = {
                "query": original_query,
                "parsed": None,
                "results": [],
                "latency_ms": 0.0,
                "diagnostics": {},
                "error": f"{type(exc).__name__}: {exc}",
            }
        records.append(record)
    return records


def format_batch_record(record: dict, output_format: BatchFormat = "ids") -> dict:
    """Convert a rich internal record into the requested output shape."""

    if output_format == "full":
        return record
    if output_format != "ids":
        raise ValueError(f"unsupported batch format: {output_format!r}")
    return {
        "query": record.get("query", ""),
        "results": [
            item["sku"]
            for item in record.get("results", [])
            if isinstance(item, dict) and item.get("sku")
        ],
    }


def run_batch(
    input_path: str | Path,
    output_path: str | Path,
    config_path: str | Path | None = None,
    project_root: str | Path | None = None,
    top_k: int = 10,
    semantic: bool | None = None,
    output_format: BatchFormat = "ids",
) -> dict:
    input_path = Path(input_path)
    output_path = Path(output_path)
    if not input_path.exists():
        raise FileNotFoundError(input_path)
    if output_format not in {"ids", "full"}:
        raise ValueError(f"unsupported batch format: {output_format!r}")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    engine = SearchEngine.from_config(
        config_path=config_path,
        project_root=project_root,
        semantic=semantic,
    )
    query_records = load_query_records(input_path)
    rich_records = process_queries(
        engine,
        [item["query"] for item in query_records],
        top_k=top_k,
    )
    for query_record, record in zip(query_records, rich_records):
        if "id" in query_record:
            record["id"] = query_record["id"]

    records = [format_batch_record(record, output_format) for record in rich_records]
    with output_path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    errors = sum(1 for record in rich_records if record.get("error"))
    zero_results = sum(1 for record in rich_records if not record.get("results"))
    latencies = [float(record["latency_ms"]) for record in rich_records if not record.get("error")]
    summary = {
        "queries": len(records),
        "errors": errors,
        "zero_results": zero_results,
        "avg_latency_ms": round(sum(latencies) / len(latencies), 3) if latencies else 0.0,
        "output_format": output_format,
        "retriever_status": engine.retriever_status,
    }
    return summary


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run a JSONL batch of grocery queries")
    parser.add_argument(
        "--input",
        required=True,
        help="Input JSONL objects with a `query` field, or plain text lines",
    )
    parser.add_argument("--output", required=True, help="Output JSONL")
    parser.add_argument("--config", default=None, help="Optional search_config.yaml")
    parser.add_argument("--root", default=None, help="Project root")
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument(
        "--format",
        choices=("ids", "full"),
        default="ids",
        dest="output_format",
        help="ids: exact assignment contract; full: diagnostics and ranking details",
    )
    parser.add_argument("--no-semantic", action="store_true")
    args = parser.parse_args(argv)

    summary = run_batch(
        input_path=args.input,
        output_path=args.output,
        config_path=args.config,
        project_root=args.root,
        top_k=args.top_k,
        semantic=False if args.no_semantic else None,
        output_format=args.output_format,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False), file=sys.stderr)


if __name__ == "__main__":
    main()
