"""Raw L0 export: a deterministic CSV in source-native fields."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable, Mapping

RAW_COLUMNS: tuple[str, ...] = (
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


def _cell(value: object) -> str:
    """Empty field means null (feed format rule): Booleans and Nones collapse to ''."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def read_raw_csv(path: Path | str) -> list[dict[str, str]]:
    """Read back an L0 file. Values stay strings: parsing is the normalizer's job."""
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def write_raw_csv(path: Path | str, rows: Iterable[Mapping[str, object]]) -> None:
    """Write rows in RAW_COLUMNS order: UTF-8, no BOM, bare \\n, RFC 4180 quoting."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(RAW_COLUMNS)
        for row in rows:
            writer.writerow([_cell(row.get(column)) for column in RAW_COLUMNS])
