"""Contract validation for the canonical L1 `assets.csv`.

The schema lives in `data/assets.schema.json` and is the machine-readable twin of
`docs/schema/canonical-asset.md`; a test asserts the two agree, so drift fails loudly.
"""
from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from importlib import resources
from pathlib import Path
from typing import Any, Iterable, Sequence

SCHEMA_VERSION = "1.0.0"
_INT = re.compile(r"^-?\d+$")
_TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


@dataclass(frozen=True)
class Violation:
    line: int
    field: str
    code: str
    reason: str

    def __str__(self) -> str:
        where = f"line {self.line}" if self.line > 0 else "file"
        return f"{where}: {self.field}: {self.code}: {self.reason}"


@dataclass
class ContractReport:
    contract: str
    version: str
    rows: int = 0
    violations: list[Violation] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.violations

    def summary(self) -> str:
        if self.ok:
            return f"contract {self.contract} v{self.version}: {self.rows} rows valid"
        return (
            f"contract {self.contract} v{self.version}: {len(self.violations)} violation(s) "
            f"across {self.rows} rows"
        )


def load_schema(path: Path | str | None = None) -> dict[str, Any]:
    if path is not None:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    raw = resources.files("npa_ingest.data").joinpath("assets.schema.json").read_text(encoding="utf-8")
    return json.loads(raw)


def column_names(schema: dict[str, Any]) -> list[str]:
    return [column["name"] for column in schema["columns"]]


def _dec_pattern(places: int) -> re.Pattern[str]:
    return re.compile(rf"^-?\d+\.\d{{{places}}}$")


def _check_cell(column: dict[str, Any], value: str) -> tuple[str, str] | None:
    """Return (code, reason) for the first failed rule, or None."""
    name = column["name"]
    kind = column["type"]

    if kind == "int":
        if not _INT.match(value):
            return "TYPE", f"expected an integer, got {value!r}"
        number: float = int(value)
        if "min" in column and number < column["min"]:
            return "RANGE", f"{number} is below the minimum {column['min']}"
        if "max" in column and number > column["max"]:
            return "RANGE", f"{number} is above the maximum {column['max']}"
        return None

    if kind == "dec":
        pattern = _dec_pattern(column.get("places", 2))
        if not pattern.match(value):
            places = column.get("places", 2)
            return "TYPE", f"expected a decimal with exactly {places} places, got {value!r}"
        number = float(value)
        if "min" in column and number < column["min"]:
            return "RANGE", f"{number} is below the minimum {column['min']}"
        if "max" in column and number > column["max"]:
            return "RANGE", f"{number} is above the maximum {column['max']}"
        return None

    if kind == "enum":
        if value not in column["values"]:
            return "ENUM", f"{value!r} is not one of {', '.join(column['values'])}"
        return None

    if kind == "ts":
        if not _TS.match(value):
            return "TYPE", f"expected ISO 8601 UTC like 2026-12-04T02:00:00Z, got {value!r}"
        try:
            datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            return "TYPE", f"{value!r} is not a real timestamp"
        return None

    # str
    if "min_length" in column and len(value) < column["min_length"]:
        return "LENGTH", f"{name} must be at least {column['min_length']} character(s)"
    if "max_length" in column and len(value) > column["max_length"]:
        return "LENGTH", f"{len(value)} characters exceeds the maximum {column['max_length']}"
    if "pattern" in column and not re.match(column["pattern"], value):
        return "PATTERN", f"{value!r} does not match {column['pattern']}"
    return None


def _validate_header(actual: Sequence[str], expected: Sequence[str]) -> list[Violation]:
    violations: list[Violation] = []
    for index, name in enumerate(expected):
        if index >= len(actual):
            violations.append(Violation(1, name, "MISSING_COLUMN", "required column is absent"))
        elif actual[index] != name:
            violations.append(
                Violation(
                    1,
                    name,
                    "COLUMN_ORDER",
                    f"expected {name!r} at position {index + 1}, found {actual[index]!r}",
                )
            )
    for extra in actual[len(expected):]:
        violations.append(Violation(1, extra, "EXTRA_COLUMN", "column is not in the contract"))
    return violations


def validate_rows(
    header: Sequence[str], rows: Iterable[Sequence[str]], schema: dict[str, Any]
) -> ContractReport:
    report = ContractReport(contract=schema.get("contract", "assets"), version=schema.get("version", "?"))
    expected = column_names(schema)
    header_violations = _validate_header(header, expected)
    report.violations.extend(header_violations)

    seen: dict[tuple[str, ...], dict[tuple[str, ...], int]] = {
        tuple(key): {} for key in schema.get("unique_keys", [])
    }
    index_of = {name: position for position, name in enumerate(header)}

    for offset, row in enumerate(rows):
        line = offset + 2  # header is line 1
        report.rows += 1
        if header_violations:
            continue

        if len(row) != len(expected):
            report.violations.append(
                Violation(line, "*", "WIDTH", f"{len(row)} fields, the contract has {len(expected)}")
            )
            continue

        for column in schema["columns"]:
            name = column["name"]
            value = row[index_of[name]]
            is_null = value == ""
            if is_null:
                if not column.get("nullable", True):
                    report.violations.append(
                        Violation(line, name, "NULL", "null is not allowed for this column")
                    )
                continue
            if value != value.strip():
                report.violations.append(
                    Violation(line, name, "WHITESPACE", f"untrimmed value {value!r}")
                )
                continue
            failure = _check_cell(column, value)
            if failure is not None:
                report.violations.append(Violation(line, name, failure[0], failure[1]))

        for key, claimed in seen.items():
            identity = tuple(row[index_of[part]] for part in key)
            if identity in claimed:
                report.violations.append(
                    Violation(
                        line,
                        "+".join(key),
                        "DUPLICATE",
                        f"{identity} already used on line {claimed[identity]}",
                    )
                )
            else:
                claimed[identity] = line

    return report


def validate_csv(path: Path | str, schema: dict[str, Any] | None = None) -> ContractReport:
    schema = schema or load_schema()
    with Path(path).open(encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        try:
            header = next(reader)
        except StopIteration:
            report = ContractReport(contract=schema.get("contract", "assets"), version=schema.get("version", "?"))
            report.violations.append(Violation(1, "*", "EMPTY", "the file has no header row"))
            return report
        return validate_rows(header, reader, schema)


def format_violations(report: ContractReport, limit: int = 50) -> str:
    lines = [str(item) for item in report.violations[:limit]]
    hidden = len(report.violations) - len(lines)
    if hidden > 0:
        lines.append(f"... and {hidden} more")
    lines.append(report.summary())
    return "\n".join(lines)
