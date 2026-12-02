"""Build/warm all retrieval indexes and the cached semantic embeddings.

The lexical indexes are cheap to build in memory at startup. This script mainly
validates them and (re)builds the E5 embedding cache so the Streamlit app and
batch runner start quickly.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from thelawala_search.config import load_config
from thelawala_search.engine import SearchEngine


def build_indexes(root: Path, semantic: bool = True, rebuild_semantic: bool = False) -> dict:
    artifacts = root / "artifacts"
    if rebuild_semantic:
        for path in artifacts.glob("semantic_e5_small.npz*"):
            path.unlink()
            print(f"Removed cached artifact: {path}")

    engine = SearchEngine.from_config(
        project_root=root,
        semantic=semantic,
        build_semantic=True,
    )
    status = engine.retriever_status
    summary = {
        "products": len(engine.catalog.products),
        "inventory_rows": engine.catalog.audit["inventory_rows"],
        "missing_inventory": engine.catalog.audit["missing_inventory"],
        "discontinued": engine.catalog.audit["discontinued"],
        "retriever_status": status,
        "semantic_cache": str(artifacts / "semantic_e5_small.npz"),
        "semantic_cache_exists": (artifacts / "semantic_e5_small.npz").exists(),
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Build search indexes and E5 cache")
    parser.add_argument("--root", default=None)
    parser.add_argument("--no-semantic", action="store_true")
    parser.add_argument("--rebuild-semantic", action="store_true")
    args = parser.parse_args()

    config = load_config(project_root=args.root)
    root = Path(config["_project_root"])
    summary = build_indexes(
        root=root,
        semantic=not args.no_semantic,
        rebuild_semantic=args.rebuild_semantic,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
