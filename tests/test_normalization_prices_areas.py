"""Price and area parsing, including the awkward inputs (issue #26)."""
from __future__ import annotations

import pytest

from conftest import require


def normalize():
    return require("npa_ingest.normalize")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1,985,000", 1985000),
        ("1985000", 1985000),
        (" 1 985 000 ", 1985000),
        ("1,985,000.00 บาท", 1985000),
        (1985000, 1985000),
        (1985000.0, 1985000),
    ],
)
def test_price_with_separators(raw, expected):
    value, issues = normalize().parse_price(raw)
    assert value == expected
    assert issues == []


def test_price_rounded():
    value, issues = normalize().parse_price("1250000.40")
    assert value == 1250000
    assert [i.code for i in issues] == ["PRICE_ROUNDED"]
    assert issues[0].severity == "WARNING"


@pytest.mark.parametrize("raw", ["ติดต่อ", "", None, "0", "-100", "N/A"])
def test_price_invalid(raw):
    value, issues = normalize().parse_price(raw)
    assert value is None
    assert [i.code for i in issues] == ["PRICE_INVALID"]
    assert issues[0].severity == "ERROR"


def test_land_area_precision():
    value, issues = normalize().parse_quantity("154.74", field="land_area_sqw", places=1)
    assert value == pytest.approx(154.7)
    assert issues == []


def test_area_invalid():
    value, issues = normalize().parse_quantity("-5", field="usable_area_sqm", places=2)
    assert value is None
    assert [i.code for i in issues] == ["AREA_INVALID"]
    assert issues[0].field == "usable_area_sqm"


def test_area_absent_is_not_an_error():
    value, issues = normalize().parse_quantity("", field="usable_area_sqm", places=2)
    assert value is None
    assert issues == []


def test_area_two_decimals():
    value, _ = normalize().parse_quantity("79.6449", field="usable_area_sqm", places=2)
    assert value == pytest.approx(79.64)
