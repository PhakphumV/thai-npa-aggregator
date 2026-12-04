"""Administrative names to official codes (issue #26)."""
from __future__ import annotations

from conftest import require


def normalize():
    return require("npa_ingest.normalize")


def test_province_code_known(admin):
    row = {"source_id": "GSB", "source_code": "1", "province": "  พระนครศรีอยุธยา ",
           "district": "บางปะอิน", "subdistrict": "สามเรือน", "price_thb": "1000000"}
    result = normalize().normalize_row(row, admin=admin)

    assert result.asset["province"] == "พระนครศรีอยุธยา"
    assert result.asset["province_code"] == "14"
    assert result.asset["district_code"] == "1401"
    assert result.asset["subdistrict_code"] == "140101"
    assert [i for i in result.issues if i.code.startswith("LOCATION")] == []


def test_province_code_unknown(admin):
    row = {"source_id": "GSB", "source_code": "2", "province": "จังหวัดสมมติ",
           "district": "อำเภอสมมติ", "subdistrict": "ตำบลสมมติ"}
    result = normalize().normalize_row(row, admin=admin)

    assert result.asset["province_code"] is None
    assert result.asset["province"] == "จังหวัดสมมติ"
    codes = [i.code for i in result.issues]
    assert codes.count("LOCATION_UNMATCHED") >= 1
    assert all(i.severity == "REVIEW" for i in result.issues if i.code == "LOCATION_UNMATCHED")


def test_district_must_belong_to_province(admin):
    row = {"source_id": "GSB", "source_code": "3", "province": "กรุงเทพมหานคร",
           "district": "บางปะอิน", "subdistrict": "สามเรือน"}
    result = normalize().normalize_row(row, admin=admin)

    assert result.asset["province_code"] == "10"
    # บางปะอิน belongs to province 14, so it must not resolve under 10.
    assert result.asset["district_code"] is None
    assert "LOCATION_UNMATCHED" in [i.code for i in result.issues]


def test_absent_location_is_not_an_exception(admin):
    row = {"source_id": "GSB", "source_code": "4", "province": None, "district": None,
           "subdistrict": None, "price_thb": "1000000"}
    result = normalize().normalize_row(row, admin=admin)

    assert result.asset["province_code"] is None
    assert [i for i in result.issues if i.code.startswith("LOCATION")] == []
