from __future__ import annotations

import json

from thelawala_search.batch import load_query_records, process_queries, run_batch


def test_process_queries(engine):
    records = process_queries(engine, ["paalu", "xyz123random"], top_k=5)
    assert len(records) == 2
    assert records[0]["results"]
    assert records[1]["results"] == []
    assert records[0]["error"] is None


def test_load_query_records_accepts_json_and_plain_text(tmp_path):
    path = tmp_path / "queries.jsonl"
    path.write_text('{"id": "a1", "query": "paalu"}\nplain text query\n', encoding="utf-8")
    records = load_query_records(path)
    assert records == [{"id": "a1", "query": "paalu"}, {"query": "plain text query"}]


def test_load_query_records_tolerates_utf8_bom(tmp_path):
    path = tmp_path / "queries.jsonl"
    path.write_bytes('\ufeff{"id": "a1", "query": "paalu"}\n'.encode("utf-8"))
    assert load_query_records(path) == [{"id": "a1", "query": "paalu"}]


def test_run_batch_writes_jsonl(tmp_path, project_root):
    input_path = tmp_path / "queries.jsonl"
    output_path = tmp_path / "results.jsonl"
    input_path.write_text('{"id": "a1", "query": "paalu"}\npanner\nxyz123random\n', encoding="utf-8")
    summary = run_batch(
        input_path=input_path,
        output_path=output_path,
        project_root=project_root,
        top_k=5,
        semantic=False,
    )
    assert summary["queries"] == 3
    assert summary["errors"] == 0
    assert summary["zero_results"] == 1
    lines = [json.loads(line) for line in output_path.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 3
    assert set(lines[0]) == {"query", "results"}
    assert lines[0]["query"] == "paalu"
    assert lines[0]["results"]
    assert all(isinstance(sku, str) and sku.startswith("SKU") for sku in lines[0]["results"])
    assert lines[2]["results"] == []


def test_run_batch_full_format_keeps_diagnostics(tmp_path, project_root):
    input_path = tmp_path / "queries.jsonl"
    output_path = tmp_path / "results.jsonl"
    input_path.write_text('{"id": "a1", "query": "paalu"}\n', encoding="utf-8")
    summary = run_batch(
        input_path=input_path,
        output_path=output_path,
        project_root=project_root,
        top_k=5,
        semantic=False,
        output_format="full",
    )
    assert summary["output_format"] == "full"
    line = json.loads(output_path.read_text(encoding="utf-8").strip())
    assert line["id"] == "a1"
    assert line["query"] == "paalu"
    assert line["error"] is None
    assert line["parsed"]["normalized"] == "paalu"
    assert line["results"][0]["sku"].startswith("SKU")
