"""Whole-file behaviour: accounting, ordering, determinism (issue #26)."""
from __future__ import annotations

import csv

from conftest import require

EXPECTED_COLUMNS = (
    "id", "source_id", "source_code", "source_url", "asset_type", "title",
    "province_code", "province", "district_code", "district", "subdistrict_code",
    "subdistrict", "lat", "lng", "geo_precision", "geo_origin", "land_area_sqw",
    "usable_area_sqm", "bedrooms", "bathrooms", "floors", "price_thb",
    "list_price_thb", "discount_pct", "price_per_sqw", "price_per_sqm", "status",
    "nearest_transit", "distance_m", "first_seen", "last_seen", "last_changed",
    "removed_at", "dup_group_id", "quality_score",
)


def normalize():
    return require("npa_ingest.normalize")


def test_columns_match_the_contract():
    assert tuple(normalize().ASSETS_COLUMNS) == EXPECTED_COLUMNS
    assert len(EXPECTED_COLUMNS) == 35


def test_row_accounting(raw_rows, admin):
    result = normalize().normalize_rows(raw_rows, admin=admin)

    # Every L0 row produces exactly one canonical row: nothing is dropped.
    assert len(result.rows) == len(raw_rows) == 6
    assert {row["source_code"] for row in result.rows} == {"1001", "1002", "1003", "1004", "1005", "1006"}
    # ...and the rows that carry problems say so.
    problematic = {issue.source_code for issue in result.issues}
    assert {"1004", "1005", "1006"} <= problematic


def test_row_shape_is_the_contract(raw_rows, admin):
    result = normalize().normalize_rows(raw_rows, admin=admin)
    for row in result.rows:
        assert tuple(row.keys()) == EXPECTED_COLUMNS


def test_ids_are_stable_and_positive(raw_rows, admin):
    first = normalize().normalize_rows(raw_rows, admin=admin)
    second = normalize().normalize_rows(list(reversed(raw_rows)), admin=admin)

    by_code = {row["source_code"]: row["id"] for row in first.rows}
    assert all(isinstance(value, int) and value > 0 for value in by_code.values())
    assert len(set(by_code.values())) == len(by_code)
    # Same source record, same id, regardless of input order.
    assert {row["source_code"]: row["id"] for row in second.rows} == by_code
    assert normalize().line_id("GSB", "1001") == by_code["1001"]


def test_deterministic_csv(raw_rows, admin, tmp_path):
    result = normalize().normalize_rows(raw_rows, admin=admin)
    first, second = tmp_path / "a.csv", tmp_path / "b.csv"
    normalize().write_assets_csv(first, result.rows)
    normalize().write_assets_csv(second, result.rows)

    assert first.read_bytes() == second.read_bytes()
    header = first.read_text(encoding="utf-8").splitlines()[0]
    assert header == ",".join(EXPECTED_COLUMNS)


def test_title_is_cleaned(raw_rows, admin):
    rows = {r["source_code"]: r for r in normalize().normalize_rows(raw_rows, admin=admin).rows}
    # village used when there is no asset_name
    assert rows["1002"]["title"] == "หมู่บ้านทดสอบ (เฟส 8)"
    assert rows["1001"]["title"] is None

    long_title = "ก" * 200
    assert len(normalize().clean_title(long_title)) == 120
    assert normalize().clean_title("  บ้าน   หลาย   เว้นวรรค  ") == "บ้าน หลาย เว้นวรรค"


def test_status_defaults_to_available(raw_rows, admin):
    rows = normalize().normalize_rows(raw_rows, admin=admin).rows
    assert {row["status"] for row in rows} == {"available"}


def test_geo_fields_are_empty_at_l1(raw_rows, admin):
    rows = normalize().normalize_rows(raw_rows, admin=admin).rows
    for row in rows:
        assert row["lat"] is None and row["lng"] is None
        assert row["geo_precision"] is None and row["geo_origin"] is None


def test_csv_round_trip_nulls(raw_rows, admin, tmp_path):
    result = normalize().normalize_rows(raw_rows, admin=admin)
    target = tmp_path / "assets.csv"
    normalize().write_assets_csv(target, result.rows)

    with target.open(encoding="utf-8", newline="") as handle:
        parsed = list(csv.DictReader(handle))
    assert len(parsed) == 6
    assert parsed[0]["lat"] == ""
    assert "None" not in target.read_text(encoding="utf-8")
