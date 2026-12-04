"""Thai label to canonical asset type (issue #26)."""
from __future__ import annotations

import pytest

from conftest import require


def normalize():
    return require("npa_ingest.normalize")


@pytest.mark.parametrize(
    ("desc", "subtype", "expected"),
    [
        ("ที่ดิน", None, "land"),
        ("ที่ดินพร้อมสิ่งปลูกสร้าง", "บ้านเดี่ยว", "house"),
        ("ที่ดินพร้อมสิ่งปลูกสร้าง", "บ้านแฝด", "house"),
        ("ที่ดินพร้อมสิ่งปลูกสร้าง", "ทาวน์เฮ้าส์", "townhouse"),
        ("ที่ดินพร้อมสิ่งปลูกสร้าง", "ทาวน์โฮม", "townhouse"),
        ("ที่ดินพร้อมสิ่งปลูกสร้าง", "อาคารพาณิชย์", "shophouse"),
        ("ที่ดินพร้อมสิ่งปลูกสร้าง", "โรงงาน", "factory_warehouse"),
        ("ที่ดินพร้อมสิ่งปลูกสร้าง", "โกดัง", "factory_warehouse"),
        ("ที่ดินพร้อมสิ่งปลูกสร้าง", "อื่นๆ", "other"),
        ("คอนโด/อาคารชุด/ห้องชุด", None, "condo"),
        ("คอนโดมิเนียม", None, "condo"),
        ("อื่นๆ", None, "other"),
    ],
)
def test_known_labels(desc, subtype, expected):
    value, issues = normalize().map_asset_type(desc, subtype)
    assert value == expected
    assert issues == []


def test_land_label():
    value, issues = normalize().map_asset_type("ที่ดิน")
    assert (value, issues) == ("land", [])


def test_subtype_wins():
    value, issues = normalize().map_asset_type("ที่ดินพร้อมสิ่งปลูกสร้าง", "ทาวน์เฮ้าส์")
    assert value == "townhouse"
    assert issues == []


def test_unknown_label():
    value, issues = normalize().map_asset_type("อาคารสำนักงานพิเศษ")
    assert value == "other"
    assert len(issues) == 1
    assert issues[0].code == "TYPE_UNMAPPED"
    assert issues[0].severity == "REVIEW"
    assert "อาคารสำนักงานพิเศษ" in issues[0].raw_value
    assert issues[0].reason


def test_missing_label():
    value, issues = normalize().map_asset_type(None)
    assert value == "other"
    assert [i.code for i in issues] == ["TYPE_UNMAPPED"]
