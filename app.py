"""Streamlit demo for the Thelawala hybrid grocery search engine."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import streamlit as st

from thelawala_search.config import load_config
from thelawala_search.engine import SearchEngine


@st.cache_resource(show_spinner=False)
def get_engine(semantic_enabled: bool) -> SearchEngine:
    return SearchEngine.from_config(project_root=ROOT, semantic=semantic_enabled)


def availability_badge(value: str) -> str:
    return {
        "in_stock": "🟢 In stock",
        "out_of_stock": "🔴 Out of stock",
        "unknown": "🟡 Availability unknown",
    }.get(value, value)


def main() -> None:
    config = load_config(project_root=ROOT)
    st.set_page_config(page_title=config["app"]["title"], page_icon="🛒", layout="wide")

    st.title("🛒 Thelawala Grocery Search")
    st.caption(
        "Hybrid search demo: BM25 + multilingual E5 + character TF-IDF + RapidFuzz + RRF "
        "with price, pack-size and availability-aware ranking."
    )
    st.info(
        "**Synthetic data only.** This demo uses the generated catalogue and inventory in "
        "`data/raw/` and the metrics in `evaluation/reports/`. It is not a real Thelawala "
        "production system or a claim about real customer behaviour."
    )

    with st.sidebar:
        st.header("Search settings")
        top_k = st.slider("Number of results", min_value=5, max_value=20, value=10, step=1)
        semantic_enabled = st.toggle("Enable multilingual E5", value=True)
        st.caption(
            "If the E5 model is unavailable, the engine reports dense retrieval as disabled "
            "instead of silently substituting an English-only model."
        )

        try:
            engine = get_engine(semantic_enabled)
            status = engine.retriever_status
            st.subheader("Index status")
            st.write(f"BM25: **{status['bm25']}**")
            st.write(f"Character TF-IDF: **{status['character']}**")
            st.write(f"RapidFuzz: **{status['fuzzy']}**")
            st.write(f"Metadata/pack-size: **{status.get('metadata', '—')}**")
            st.write(f"Semantic: **{status['semantic']}**")
            if status.get("semantic_error"):
                st.warning(status["semantic_error"])
            st.write(f"Products: **{len(engine.catalog.products)}**")
            st.write(f"Missing inventory rows: **{engine.catalog.audit.get('missing_inventory')}**")
            st.write(f"Discontinued: **{engine.catalog.audit.get('discontinued')}**")
        except Exception as exc:  # keep the demo informative if startup fails
            st.error(f"Could not load the search engine: {type(exc).__name__}: {exc}")
            return

        st.divider()
        st.subheader("Example queries")
        for index, example in enumerate(config["app"].get("examples", [])):
            if st.button(example, key=f"example_{index}", use_container_width=True):
                st.session_state["query_input"] = example
                st.rerun()

    with st.form("search_form"):
        query = st.text_input(
            "Search groceries",
            key="query_input",
            placeholder="e.g. paalu, panner, oil under 200, atta 5kg",
        )
        submitted = st.form_submit_button("Search", type="primary")

    if submitted:
        if not query.strip():
            st.warning("Enter a query.")
        else:
            with st.spinner("Searching…"):
                try:
                    st.session_state["last_response"] = engine.search(query.strip(), top_k=top_k)
                except Exception as exc:
                    st.session_state["last_response"] = None
                    st.error(f"Search failed: {type(exc).__name__}: {exc}")

    response = st.session_state.get("last_response")
    if response is None:
        st.markdown(
            "Try a product, a transliteration, a typo, a brand, a price limit, or a pack size. "
            "Try `paalu`, `panner`, `oil under 200`, `atta 5kg`, or `doodh under 60`."
        )
        return

    parsed = response.parsed
    st.subheader(f"Results for “{response.query}”")
    st.caption(
        f"{len(response.results)} results · {response.latency_ms:.1f} ms · "
        f"language={parsed.language} · confidence={parsed.confidence:.2f}"
    )
    if parsed.brands or parsed.categories or parsed.price_min is not None or parsed.price_max is not None or parsed.size:
        st.write(
            "Interpreted as: "
            f"brands={parsed.brands or '—'}, categories={parsed.categories or '—'}, "
            f"price={parsed.price_min if parsed.price_min is not None else '—'}–"
            f"{parsed.price_max if parsed.price_max is not None else '—'}, "
            f"size={parsed.size.display if parsed.size else '—'}"
        )
    if parsed.warnings:
        st.warning("; ".join(parsed.warnings))

    if not response.results:
        st.warning("No matching products. The request may be outside the synthetic catalogue or over-constrained.")
    else:
        for result in response.results:
            with st.container(border=True):
                left, middle, right = st.columns([5, 3, 2])
                with left:
                    st.markdown(f"**{result.rank}. {result.name}**")
                    st.caption(f"{result.brand} · {result.category} · {result.pack_size}")
                    if result.is_private_label:
                        st.caption("Thelawala private label")
                    if result.reasons:
                        st.caption(" · ".join(result.reasons[:4]))
                with middle:
                    st.markdown(f"### ₹{result.price:.0f}")
                    st.caption(result.price_unit)
                    st.write(availability_badge(result.availability))
                    if result.availability == "out_of_stock" and result.restock_date:
                        st.caption(f"Restock: {result.restock_date}")
                    if result.stock_quantity is not None:
                        st.caption(f"Stock qty: {result.stock_quantity}")
                with right:
                    st.metric("Score", f"{result.score:.3f}")
                    st.caption(f"SKU {result.sku}")

    with st.expander("Parsed query"):
        st.json(parsed.to_dict())
    with st.expander("Diagnostics"):
        st.json(response.diagnostics)


if __name__ == "__main__":
    main()
