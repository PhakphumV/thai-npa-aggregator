"""Command line: collect one source into a raw L0 CSV plus a run report.

    python3 -m npa_ingest gsb --out data/raw/raw_gsb.csv --allow-live

Live access is opt-in and refused unless the ADR gated the source in. Without
`--allow-live` the command prints what it would do and exits 0, so CI and
reviewers can exercise the CLI without touching a source.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from . import gsb
from .fetch import MIN_INTERVAL_SECONDS, USER_AGENT
from .raw_export import write_raw_csv

TOLERANCE = 0.02  # L0 exit criterion: within 2% of the source's own count


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="npa_ingest", description=__doc__)
    parser.add_argument("source", choices=["gsb"], help="source adapter to run")
    parser.add_argument("--out", required=True, type=Path, help="destination for the raw CSV")
    parser.add_argument("--page-size", type=int, default=50, help="records per source page (default 50)")
    parser.add_argument("--max-pages", type=int, default=400, help="hard stop for a runaway walk")
    parser.add_argument(
        "--allow-live",
        action="store_true",
        help="actually contact the source; without it the run is a dry plan",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.allow_live:
        print(f"dry run: {args.source} -> {args.out} (pass --allow-live to collect)")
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
    report_path = args.out.with_suffix(args.out.suffix + ".report.json")
    report_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    if report.status == "partial" and not result.rows:
        return 2
    if report.errors or report.truncated:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
