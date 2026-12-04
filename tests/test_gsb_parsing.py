"""Parsing behaviour for the first source (issue #24).

Implements features/ingestion/first_source_parsing.feature. Fixtures only: no
network access, no raw source captures.
"""
from __future__ import annotations

import pytest

from conftest import FIXTURES, require

COLUMNS = (
    "source_id",
    "source_code",
    "source_group_code",
    "source_page",
    "fetched_at",
    "source_url",
    "asset_type_id",
    "asset_type_desc",
    "asset_subtype_desc",
    "asset_name",
    "village",
    "building",
    "province",
    "district",
    "subdistrict",
    "price_thb",
    "price_normal_thb",
    "order_price_thb",
    "rai_ngan_wa",
    "land_area_sqw",
    "usable_area_sqm",
    "public_flag",
    "promo_type",
    "image_id",
)

FETCHED_AT = "2026-12-04T02:00:00Z"


def parse(payload: dict, page: int = 1):
    gsb = require("npa_ingest.gsb")
    return gsb.parse_payload(payload, page=page, fetched_at=FETCHED_AT)


def test_columns_are_exact_and_ordered(page_one):
    raw = require("npa_ingest.raw_export")
    assert tuple(raw.RAW_COLUMNS) == COLUMNS

    result = parse(page_one)
    assert len(result.rows) == 2
    assert list(result.rows[0].keys()) == list(COLUMNS)


def test_land_area_conversion(page_one):
    as_row = parse(page_one).rows[0]
    # "0 ไร่ 1 งาน 54.30 ตร.ว" -> 1 ngan (100) + 54.3 sq wah
    assert as_row["land_area_sqw"] == pytest.approx(154.3, abs=0.05)
    assert as_row["rai_ngan_wa"] == "0 ไร่ 1 งาน 54.30 ตร.ว"

    land_only = parse(page_one).rows[1]
    assert land_only["land_area_sqw"] == pytest.approx(21.5, abs=0.05)


def test_deed_fields_are_dropped(page_one):
    result = parse(page_one)
    dumped = str([dict(r) for r in result.rows])
    assert "โฉนดที่ดิน 11111" not in dumped
    assert "2/2539" not in dumped
    for row in result.rows:
        assert "deed_info" not in row
        assert "registered_no" not in row


def test_malformed_row_is_quarantined(malformed_payload):
    result = parse(malformed_payload)
    assert len(result.rows) == 2
    assert len(result.rejected) == 1

    bad = result.rejected[0]
    assert bad.asset_code == "9102"
    assert bad.reason
    assert "price" in bad.reason or "area" in bad.reason
    kept = {r["source_code"] for r in result.rows}
    assert kept == {"9101", "9103"}


def test_duplicates_across_pages(page_one, page_two, page_three_short):
    from conftest import FakeTransport

    gsb = require("npa_ingest.gsb")
    adapter = gsb.GsbAdapter(transport=FakeTransport({1: page_one, 2: page_two, 3: page_three_short}))
    result = adapter.collect()

    codes = [r["source_code"] for r in result.rows]
    assert len(codes) == len(set(codes)) == 4
    assert result.report.duplicate_count == 1
    assert result.report.observed_total == 5


def test_extracts_payload_from_html():
    gsb = require("npa_ingest.gsb")
    html = (FIXTURES / "page_saved.html").read_text(encoding="utf-8")
    payload = gsb.extract_payload(html)
    assert payload["props"]["pageProps"]["list"]["data"]["rows"][0]["asset_id"] == "9201"

    # Extraction is by script id, not by document position.
    reordered = "<html><body><p>noise</p>" + html[html.index('<script id="__NEXT_DATA__"'):]
    assert gsb.extract_payload(reordered)["props"]["pageProps"]["list"]["asset_count"] == 1


def test_source_url_points_at_the_detail_route(page_one):
    gsb = require("npa_ingest.gsb")
    row = parse(page_one).rows[0]
    assert row["source_url"].startswith("https://npa-assets.gsb.or.th/asset/npa?")
    assert "TST-LB-A-000001" in row["source_url"]


def test_missing_keys_become_nulls(page_three_short):
    result = parse(page_three_short, page=3)
    row = result.rows[0]
    assert row["asset_subtype_desc"] is None
    assert row["promo_type"] is None
    assert row["order_price_thb"] is None
    assert row["source_page"] == 3
