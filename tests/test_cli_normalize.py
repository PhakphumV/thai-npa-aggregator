"""The normalize command end to end, on fixture rows (issue #27)."""
from __future__ import annotations

import csv
import json

from conftest import require


def test_normalize_command_writes_assets_and_review(tmp_path, raw_rows, capsys):
    raw_export = require("npa_ingest.raw_export")
    cli = require("npa_ingest.__main__")

    raw_path = tmp_path / "raw_gsb.csv"
    out_path = tmp_path / "assets.csv"
    raw_export.write_raw_csv(raw_path, raw_rows)

    exit_code = cli.main(["normalize", "--raw", str(raw_path), "--out", str(out_path)])
    assert exit_code == 0

    summary = json.loads((tmp_path / "assets.csv.summary.json").read_text(encoding="utf-8"))
    assert summary["rows_in"] == summary["rows_out"] == 6
    assert summary["columns"] == 35
    assert summary["issues"]["TYPE_UNMAPPED"] == 1
    assert summary["issues"]["PRICE_INVALID"] == 1
    assert summary["issues"]["AREA_INVALID"] == 1

    with out_path.open(encoding="utf-8", newline="") as handle:
        assets = list(csv.DictReader(handle))
    assert len(assets) == 6

    review_path = tmp_path / "assets.csv.review.csv"
    with review_path.open(encoding="utf-8", newline="") as handle:
        review = list(csv.DictReader(handle))
    assert {row["code"] for row in review} >= {"TYPE_UNMAPPED", "PRICE_INVALID", "AREA_INVALID"}
    assert all(row["source_code"] for row in review)


def test_bundled_province_table():
    normalize = require("npa_ingest.normalize")
    provinces = normalize.load_provinces()

    assert len(provinces) == 77
    assert provinces["กรุงเทพมหานคร"] == "10"
    assert provinces["พระนครศรีอยุธยา"] == "14"
    assert all(value.isdigit() for value in provinces.values())
