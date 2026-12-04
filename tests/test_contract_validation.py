"""Contract validation: the schema, the fixtures, and the exit codes (issue #28)."""
from __future__ import annotations

import csv
import re
from pathlib import Path

import pytest

from conftest import require

FIXTURES = Path(__file__).parent / "fixtures" / "contract"
SCHEMA_DOC = Path(__file__).parent.parent / "docs" / "schema" / "canonical-asset.md"


def contract():
    return require("npa_ingest.contract")


def codes(report):
    return {(item.code, item.field) for item in report.violations}


def test_schema_is_versioned_and_complete():
    schema = contract().load_schema()
    assert schema["version"] == contract().SCHEMA_VERSION == "1.0.0"
    assert len(schema["columns"]) == 35
    assert contract().column_names(schema)[0] == "id"
    assert contract().column_names(schema)[-1] == "quality_score"


def test_machine_schema_agrees_with_the_document():
    """The JSON and the Markdown table must not drift apart."""
    schema = contract().load_schema()
    rows = [
        line for line in SCHEMA_DOC.read_text(encoding="utf-8").splitlines()
        if re.match(r"^\| \d+ \| `", line)
    ]
    documented = []
    for line in rows:
        match = re.match(r"^\| \d+ \| `([^`]+)`", line)
        assert match is not None
        documented.append(match.group(1))
    assert documented == contract().column_names(schema)


def test_valid_fixture_passes():
    report = contract().validate_csv(FIXTURES / "valid.csv")
    assert report.violations == []
    assert report.rows == 2
    assert report.ok


@pytest.mark.parametrize(
    ("fixture", "code", "field"),
    [
        ("bad_header_order.csv", "COLUMN_ORDER", "title"),
        ("missing_column.csv", "MISSING_COLUMN", "quality_score"),
        ("extra_column.csv", "EXTRA_COLUMN", "notes"),
        ("bad_type_price.csv", "TYPE", "price_thb"),
        ("null_required.csv", "NULL", "source_code"),
        ("bad_enum.csv", "ENUM", "asset_type"),
        ("out_of_range_lat.csv", "RANGE", "lat"),
        ("bad_scale.csv", "TYPE", "land_area_sqw"),
        ("bad_ts.csv", "TYPE", "first_seen"),
        ("wrong_width.csv", "WIDTH", "*"),
    ],
)
def test_invalid_fixtures_fail_for_the_expected_reason(fixture, code, field):
    report = contract().validate_csv(FIXTURES / fixture)
    assert not report.ok
    assert (code, field) in codes(report), report.summary()


def test_duplicate_ids_name_the_first_line():
    report = contract().validate_csv(FIXTURES / "duplicate_id.csv")
    assert not report.ok
    duplicates = [
        item for item in report.violations if item.code == "DUPLICATE" and item.field == "id"
    ]
    assert len(duplicates) == 1
    assert duplicates[0].line == 3
    assert "line 2" in duplicates[0].reason
    # The same row also repeats (source_id, source_code), which the contract forbids too.
    assert ("DUPLICATE", "source_id+source_code") in codes(report)


def test_violations_name_row_field_and_reason():
    report = contract().validate_csv(FIXTURES / "bad_enum.csv")
    item = report.violations[0]
    assert item.line == 2
    assert item.field == "asset_type"
    assert "villa" in item.reason
    assert str(item).startswith("line 2: asset_type: ENUM:")


def test_nulls_are_only_allowed_where_the_contract_says():
    schema = contract().load_schema()
    nullable = {c["name"]: c.get("nullable", True) for c in schema["columns"]}
    assert nullable["id"] is False
    assert nullable["source_url"] is False
    assert nullable["status"] is False
    assert nullable["title"] is True
    assert nullable["quality_score"] is True


def test_cli_exit_codes(tmp_path, capsys):
    cli = require("npa_ingest.__main__")

    assert cli.main(["validate", "--csv", str(FIXTURES / "valid.csv")]) == 0
    assert "2 rows valid" in capsys.readouterr().out

    assert cli.main(["validate", "--csv", str(FIXTURES / "bad_enum.csv")]) == 1
    assert "ENUM" in capsys.readouterr().out


def test_empty_file_is_a_violation(tmp_path):
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")
    report = contract().validate_csv(empty)
    assert (("EMPTY", "*")) in codes(report)


def test_normalizer_output_satisfies_the_contract(tmp_path, raw_rows, admin):
    normalize = require("npa_ingest.normalize")
    result = normalize.normalize_rows(raw_rows, admin=admin)
    target = tmp_path / "assets.csv"
    normalize.write_assets_csv(target, result.rows)

    report = contract().validate_csv(target)
    assert report.ok, report.summary()
    assert report.rows == 6


def test_untrimmed_value_is_rejected(tmp_path):
    with (FIXTURES / "valid.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    rows[1][3] = " " + rows[1][3]
    broken = tmp_path / "untrimmed.csv"
    with broken.open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)

    report = contract().validate_csv(broken)
    assert (("WHITESPACE", "source_url")) in codes(report)
