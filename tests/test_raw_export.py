"""Raw L0 CSV export contract (issue #24).

Deterministic bytes, fixed column order, no re-serialization surprises. The feed
client reads this file with a plain CSV reader, so the shape is part of the
contract.
"""
from __future__ import annotations

import csv
import io

from conftest import require

FETCHED_AT = "2026-12-04T02:00:00Z"


def rows_from(payload):
    gsb = require("npa_ingest.gsb")
    return gsb.parse_payload(payload, page=1, fetched_at=FETCHED_AT).rows


def test_header_matches_contract(page_one, tmp_path):
    raw = require("npa_ingest.raw_export")
    target = tmp_path / "raw_gsb.csv"
    raw.write_raw_csv(target, rows_from(page_one))

    with target.open(encoding="utf-8", newline="") as fh:
        first_line = fh.readline().rstrip("\n")
    assert first_line == ",".join(raw.RAW_COLUMNS)


def test_export_is_deterministic(page_one, tmp_path):
    raw = require("npa_ingest.raw_export")
    rows = rows_from(page_one)

    first, second = tmp_path / "a.csv", tmp_path / "b.csv"
    raw.write_raw_csv(first, rows)
    raw.write_raw_csv(second, rows)
    assert first.read_bytes() == second.read_bytes()


def test_export_round_trips_through_csv(page_one, tmp_path):
    raw = require("npa_ingest.raw_export")
    rows = rows_from(page_one)
    target = tmp_path / "raw_gsb.csv"
    raw.write_raw_csv(target, rows)

    with target.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        parsed = list(reader)

    assert len(parsed) == len(rows)
    assert parsed[0]["source_code"] == "9001"
    assert parsed[0]["province"] == "พระนครศรีอยุธยา"
    # Empty field means null, per the feed's format rules.
    assert parsed[0]["order_price_thb"] == ""


def test_nulls_are_written_as_empty_fields(page_three_short, tmp_path):
    raw = require("npa_ingest.raw_export")
    target = tmp_path / "raw_gsb.csv"
    raw.write_raw_csv(target, rows_from(page_three_short))

    text = target.read_text(encoding="utf-8")
    assert "None" not in text
    assert "null" not in text


def test_utf8_without_bom(page_one, tmp_path):
    raw = require("npa_ingest.raw_export")
    target = tmp_path / "raw_gsb.csv"
    raw.write_raw_csv(target, rows_from(page_one))

    data = target.read_bytes()
    assert not data.startswith(b"\xef\xbb\xbf")
    assert data.decode("utf-8")
    assert b"\r\n" not in data, "feed format requires bare \\n line endings"
