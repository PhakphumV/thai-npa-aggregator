"""Command line entry points.

    python3 -m npa_ingest gsb --out data/raw/raw_gsb.csv [--allow-live]
    python3 -m npa_ingest normalize --raw data/raw/raw_gsb.csv --out data/assets.csv
    python3 -m npa_ingest validate --csv data/assets.csv

Live access is opt-in and refused unless the ADR gated the source in.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from . import contract, gsb, normalize
from .fetch import MIN_INTERVAL_SECONDS, USER_AGENT
from .raw_export import read_raw_csv, write_raw_csv

TOLERANCE = 0.02  # L0 exit criterion: within 2% of the source's own count

REVIEW_COLUMNS = ("source_id", "source_code", "code", "severity", "field", "raw_value", "reason")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="npa_ingest", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    collect = sub.add_parser("gsb", help="collect the first source into a raw L0 CSV")
    collect.add_argument("--out", required=True, type=Path, help="destination for the raw CSV")
    collect.add_argument("--page-size", type=int, default=50, help="records per source page (default 50)")
    collect.add_argument("--max-pages", type=int, default=400, help="hard stop for a runaway walk")
    collect.add_argument(
        "--allow-live",
        action="store_true",
        help="actually contact the source; without it the run is a dry plan",
    )

    norm = sub.add_parser("normalize", help="map a raw L0 CSV into canonical assets.csv")
    norm.add_argument("--raw", required=True, type=Path, help="input raw CSV from the collector")
    norm.add_argument("--out", required=True, type=Path, help="destination for assets.csv")
    norm.add_argument("--review", type=Path, help="review report path (default <out>.review.csv)")

    check = sub.add_parser("validate", help="check a canonical assets.csv against the contract")
    check.add_argument("--csv", required=True, type=Path, help="file to validate")
    check.add_argument("--schema", type=Path, help="override the bundled schema")
    check.add_argument("--max-errors", type=int, default=50, help="violations to print (default 50)")
    return parser


def _collect(args: argparse.Namespace) -> int:
    if not args.allow_live:
        print(f"dry run: gsb -> {args.out} (pass --allow-live to collect)")
        print(f"user-agent: {USER_AGENT}")
        print(f"throttle: {MIN_INTERVAL_SECONDS:.1f}s per host")
        return 0

    adapter = gsb.GsbAdapter(page_size=args.page_size, max_pages=args.max_pages)
    result = adapter.collect()

    write_raw_csv(args.out, result.rows)
    report = result.report
    rejected_path = args.out.with_suffix(args.out.suffix + ".rejected.csv")
    with rejected_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["page", "asset_code", "reason"])
        for item in report.rejections:
            writer.writerow([item.page, item.asset_code or "", item.reason])

    ratio = report.reconciliation_ratio
    summary = {
        "source_id": report.source_id,
        "status": report.status,
        "pages_fetched": report.pages_fetched,
        "last_page": report.last_page,
        "observed_total": report.observed_total,
        "collected": report.collected,
        "duplicates": report.duplicate_count,
        "rejected": report.rejected_count,
        "truncated": report.truncated,
        "rejections": [
            {"page": r.page, "asset_code": r.asset_code, "reason": r.reason}
            for r in report.rejections
        ],
        "reconciliation": {
            "ratio": ratio,
            "tolerance": TOLERANCE,
            "within_tolerance": ratio is not None and abs(1 - ratio) <= TOLERANCE,
        },
        "errors": [{"page": e.page, "reason": e.reason} for e in report.errors],
        "output": str(args.out),
        "rejected_output": str(rejected_path),
        "user_agent": USER_AGENT,
    }
    _write_json(args.out.with_suffix(args.out.suffix + ".report.json"), summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    if report.status == "partial" and not result.rows:
        return 2
    if report.errors or report.truncated:
        return 1
    return 0


def _normalize(args: argparse.Namespace) -> int:
    raw_rows = read_raw_csv(args.raw)
    admin = normalize.AdminIndex(provinces=normalize.load_provinces())
    result = normalize.normalize_rows(raw_rows, admin=admin)

    normalize.write_assets_csv(args.out, result.rows)
    review_path = args.review or args.out.with_suffix(args.out.suffix + ".review.csv")
    with review_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(REVIEW_COLUMNS)
        for issue in sorted(result.issues, key=lambda i: (i.source_code, i.field, i.code)):
            writer.writerow(
                [
                    issue.source_id,
                    issue.source_code,
                    issue.code,
                    issue.severity,
                    issue.field,
                    issue.raw_value,
                    issue.reason,
                ]
            )

    by_code: dict[str, int] = {}
    for issue in result.issues:
        by_code[issue.code] = by_code.get(issue.code, 0) + 1

    summary = {
        "rows_in": len(raw_rows),
        "rows_out": len(result.rows),
        "columns": len(normalize.ASSETS_COLUMNS),
        "issues": by_code,
        "without_province_code": sum(1 for row in result.rows if row["province_code"] is None),
        "without_price": sum(1 for row in result.rows if row["price_thb"] is None),
        "output": str(args.out),
        "review_output": str(review_path),
    }
    _write_json(args.out.with_suffix(args.out.suffix + ".summary.json"), summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def _validate(args: argparse.Namespace) -> int:
    report = contract.validate_csv(args.csv, contract.load_schema(args.schema))
    print(contract.format_violations(report, limit=args.max_errors))
    return 0 if report.ok else 1


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "gsb":
        return _collect(args)
    if args.command == "normalize":
        return _normalize(args)
    if args.command == "validate":
        return _validate(args)
    raise SystemExit(f"unknown command: {args.command}")


if __name__ == "__main__":
    sys.exit(main())
