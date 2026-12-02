from __future__ import annotations

import pytest


@pytest.mark.parametrize(
    "query, expected_min, expected_max",
    [
        ("oil under 200", None, 200),
        ("ghee below ₹500", None, 500),
        ("rice between 100 and 300", 100, 300),
        ("atta above 200", 200, None),
        ("doodh 60 se kam", None, 60),
        ("₹200", None, 200),
        ("₹100 se kam", None, 100),
    ],
)
def test_price_parsing(parser, query, expected_min, expected_max):
    parsed = parser.parse(query)
    assert parsed.price_min == expected_min
    assert parsed.price_max == expected_max


def test_price_is_not_mistaken_for_pack_size(parser):
    parsed = parser.parse("oil under 200")
    assert parsed.price_max == 200
    assert parsed.size is None


@pytest.mark.parametrize(
    "query, quantity, unit",
    [
        ("atta 5kg", 5000, "g"),
        ("milk 500ml", 500, "ml"),
        ("tea 500g", 500, "g"),
        ("4 x 100 g", 400, "g"),
        ("12 pcs", 12, "pcs"),
        ("sachet", 1, "pcs"),
    ],
)
def test_pack_size_parsing(parser, query, quantity, unit):
    parsed = parser.parse(query)
    assert parsed.size is not None
    assert parsed.size.known
    assert parsed.size.quantity == pytest.approx(quantity)
    assert parsed.size.unit == unit


def test_brand_detection(parser):
    assert parser.parse("godavari milk").brands == ["Godavari Dairy"]
    assert parser.parse("amul milk").brands == ["Amul"]
    assert parser.parse("thela select atta").brands == ["Thela Select"]
    assert parser.parse("fortune sunflower oil").brands == ["Fortune"]


def test_category_inference(parser):
    assert "Dairy & Eggs" in parser.parse("doodh").categories
    assert "Oils & Ghee" in parser.parse("oil").categories
    assert "Spices & Masala" in parser.parse("turmeric").categories
    assert "Atta & Flour" in parser.parse("godhuma pindi").categories


def test_multilingual_expansion(parser):
    paalu = parser.parse("paalu")
    assert "milk" in paalu.expanded_terms
    panner = parser.parse("panner")
    assert "paneer" in panner.expanded_terms


@pytest.mark.parametrize(
    "query, expected_term, expected_category",
    [
        ("दूध", "milk", "Dairy & Eggs"),
        ("పెరుగు", "curd", "Dairy & Eggs"),
        ("నూనె", "oil", "Oils & Ghee"),
    ],
)
def test_script_aliases_expand_to_english_concepts(
    parser, query, expected_term, expected_category
):
    parsed = parser.parse(query)
    assert expected_term in parsed.expanded_terms
    assert expected_category in parsed.categories


def test_impossible_brand_category_combination_keeps_product_intent(parser):
    parsed = parser.parse("deccan gold oil")
    assert parsed.brands == []
    assert "Oils & Ghee" in parsed.categories
    assert any("brand preference ignored" in warning for warning in parsed.warnings)


def test_cheapest_intent_is_detected_and_removed_from_retrieval_tokens(parser):
    parsed = parser.parse("cheap rice")
    assert parsed.price_sort == "asc"
    assert parsed.tokens == ["rice"]


def test_typo_correction_is_conservative(parser):
    detrgent = parser.parse("detrgent")
    assert "detergent" in detrgent.corrected_terms

    dragonfruit = parser.parse("dragonfruit")
    assert dragonfruit.corrected_terms == []
    assert "no known grocery term detected" in dragonfruit.warnings


def test_combined_query(parser):
    parsed = parser.parse("Amul milk 500ml under 100")
    assert parsed.brands == ["Amul"]
    assert parsed.price_max == 100
    assert parsed.size is not None
    assert parsed.size.quantity == 500
    assert parsed.size.unit == "ml"


def test_empty_query(parser):
    parsed = parser.parse("")
    assert parsed.warnings == ["empty query"]
    assert parsed.tokens == []
