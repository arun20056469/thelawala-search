from __future__ import annotations

import pytest

from thelawala_search.normalization import (
    detect_language,
    format_quantity,
    normalize_text,
    parse_pack_size,
    safe_float,
    safe_int,
    tokenize,
)


def test_normalize_text_basic():
    assert normalize_text("  AMUL   Milk\u00a0 ") == "amul milk"
    assert normalize_text("“Ghee” – 500 g") == '"ghee" - 500 g'


@pytest.mark.parametrize(
    "raw, quantity, unit, pack_count, multi",
    [
        ("500 g", 500, "g", 1, False),
        ("1 kg", 1000, "g", 1, False),
        ("500ml", 500, "ml", 1, False),
        ("1 L", 1000, "ml", 1, False),
        ("12 pcs", 12, "pcs", 1, False),
        ("sachet", 1, "pcs", 1, False),
        ("4 x 100 g", 400, "g", 4, True),
        ("pack of 6", 6, "pcs", 6, True),
        ("2 dozen", 24, "pcs", 1, False),
    ],
)
def test_parse_pack_size_known(raw, quantity, unit, pack_count, multi):
    pack = parse_pack_size(raw)
    assert pack is not None
    assert pack.known
    assert pack.quantity == pytest.approx(quantity)
    assert pack.unit == unit
    assert pack.pack_count == pack_count
    assert pack.is_multi_pack is multi


def test_parse_pack_size_unknown():
    pack = parse_pack_size("family pack")
    assert pack is not None
    assert not pack.known
    assert pack.unit == "unknown"


def test_tokenize_preserves_scripts():
    assert tokenize("Paalu 500ml పాలు दूध") == ["paalu", "500ml", "పాలు", "दूध"]


def test_language_detection():
    assert detect_language("milk") == "en"
    assert detect_language("పాలు") == "te"
    assert detect_language("दूध") == "hi"
    assert detect_language("milk పాలు") == "mixed"


def test_numeric_helpers():
    assert safe_float("₹1,250.50") == 1250.5
    assert safe_float("bad", 3.0) == 3.0
    assert safe_int("12.9") == 12
    assert safe_int("bad", 7) == 7


def test_format_quantity():
    assert format_quantity(1000, "g") == "1 kg"
    assert format_quantity(500, "g") == "500 g"
    assert format_quantity(1000, "ml") == "1 L"
    assert format_quantity(12, "pcs") == "12 pcs"
    assert format_quantity(None, "g") == "unknown"
