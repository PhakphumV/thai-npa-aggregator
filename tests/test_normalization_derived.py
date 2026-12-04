"""Derived metrics: only when the inputs are valid, rounded once (issue #26)."""
from __future__ import annotations

import pytest

from conftest import require


def normalize():
    return require("npa_ingest.normalize")


def derive(asset):
    return normalize().derive_metrics(asset)


def test_discount():
    metrics = derive({"price_thb": 2420000, "list_price_thb": 2600000,
                      "asset_type": "townhouse"})
    assert metrics["discount_pct"] == pytest.approx(6.92)


def test_negative_discount_kept():
    metrics = derive({"price_thb": 2600000, "list_price_thb": 2420000,
                      "asset_type": "townhouse"})
    assert metrics["discount_pct"] == pytest.approx(-7.44)


def test_discount_needs_both_prices():
    assert derive({"price_thb": 2420000, "list_price_thb": None})["discount_pct"] is None
    assert derive({"price_thb": None, "list_price_thb": 2600000})["discount_pct"] is None
    assert derive({"price_thb": 100, "list_price_thb": 0})["discount_pct"] is None


def test_unit_prices_by_type():
    land = derive({"price_thb": 350000, "asset_type": "land",
                   "land_area_sqw": 50.0, "usable_area_sqm": None})
    assert land["price_per_sqw"] == pytest.approx(7000.00)
    assert land["price_per_sqm"] is None

    condo = derive({"price_thb": 1985000, "asset_type": "condo",
                    "land_area_sqw": 21.5, "usable_area_sqm": 30.63})
    assert condo["price_per_sqm"] == pytest.approx(64805.75)
    # A condo's land share is not a price-per-land-unit signal.
    assert condo["price_per_sqw"] is None


def test_land_price_per_sqm_is_null():
    land = derive({"price_thb": 350000, "asset_type": "land",
                   "land_area_sqw": 50.0, "usable_area_sqm": 120.0})
    assert land["price_per_sqm"] is None


def test_zero_area_gives_null():
    metrics = derive({"price_thb": 1985000, "asset_type": "condo",
                      "land_area_sqw": 0, "usable_area_sqm": 0})
    assert metrics["price_per_sqm"] is None
    assert metrics["price_per_sqw"] is None


def test_missing_price_gives_null():
    metrics = derive({"price_thb": None, "asset_type": "condo",
                      "land_area_sqw": 21.5, "usable_area_sqm": 30.63})
    assert metrics["price_per_sqm"] is None
    assert metrics["price_per_sqw"] is None


def test_rounding_is_half_up():
    metrics = derive({"price_thb": 100, "asset_type": "condo",
                      "land_area_sqw": None, "usable_area_sqm": 3.0})
    # 33.333... -> 33.33
    assert metrics["price_per_sqm"] == pytest.approx(33.33)

    metrics = derive({"price_thb": 100, "asset_type": "condo",
                      "land_area_sqw": None, "usable_area_sqm": 7.0})
    # 14.2857... -> 14.29 (half-up at the third decimal, not truncated)
    assert metrics["price_per_sqm"] == pytest.approx(14.29)
