from __future__ import annotations

from copy import deepcopy

from thelawala_search.bm25_retriever import BM25Retriever
from thelawala_search.fusion import reciprocal_rank_fusion
from thelawala_search.models import Candidate


def test_bm25_retrieves_milk_for_paalu(engine, parser, catalog):
    parsed = parser.parse("paalu")
    candidates = engine.bm25.retrieve(parsed, depth=10)
    assert candidates
    names = [catalog.by_sku[candidate.sku].name.lower() for candidate in candidates]
    assert any("milk" in name for name in names)


def test_bm25f_retrieves_milk_for_paalu(parser, catalog, config):
    bm25_config = deepcopy(config)
    bm25_config["retrieval"]["bm25"]["method"] = "bm25f"
    retriever = BM25Retriever(catalog.products, bm25_config)
    candidates = retriever.retrieve(parser.parse("paalu"), depth=10)
    assert candidates
    names = [catalog.by_sku[candidate.sku].name.lower() for candidate in candidates]
    assert any("milk" in name for name in names)


def test_character_retriever_handles_partial_word(engine, parser):
    parsed = parser.parse("shampo")
    candidates = engine.character.retrieve(parsed, depth=10)
    assert candidates


def test_fuzzy_retriever_handles_typo(engine, parser, catalog):
    parsed = parser.parse("panner")
    candidates = engine.fuzzy.retrieve(parsed, depth=20)
    assert candidates
    names = [catalog.by_sku[candidate.sku].name.lower() for candidate in candidates[:10]]
    assert any("paneer" in name for name in names)


def test_semantic_disabled_returns_nothing(engine, parser):
    parsed = parser.parse("milk")
    assert engine.semantic.retrieve(parsed, depth=10) == []


def test_rrf_merges_and_rewards_agreement():
    bm25 = [Candidate("A", 1.0, "bm25", 1), Candidate("B", 0.8, "bm25", 2)]
    dense = [Candidate("B", 1.0, "semantic", 1), Candidate("C", 0.7, "semantic", 2)]
    fused = reciprocal_rank_fusion({"bm25": bm25, "semantic": dense}, k=60, weights={"bm25": 1, "semantic": 1})
    assert [item.sku for item in fused][0] == "B"
    by_sku = {item.sku: item for item in fused}
    assert set(by_sku["B"].contributions) == {"bm25", "semantic"}
    assert by_sku["B"].source_ranks == {"bm25": 2, "semantic": 1}


def test_rrf_ignores_zero_weight_sources():
    bm25 = [Candidate("A", 1.0, "bm25", 1)]
    fused = reciprocal_rank_fusion({"bm25": bm25, "semantic": []}, k=60, weights={"bm25": 1, "semantic": 0})
    assert [item.sku for item in fused] == ["A"]


def test_disabled_cross_encoder_is_passthrough(engine, parser):
    parsed = parser.parse("milk")
    candidates = engine.bm25.retrieve(parsed, depth=5)
    reranked = engine.reranker.rerank(parsed.raw, candidates, engine.products_by_sku)
    assert engine.reranker.status == "disabled"
    assert reranked == candidates
