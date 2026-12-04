"""L1 normalization: first-source raw rows into the canonical asset contract.

Contract: docs/schema/canonical-asset.md (v1.0.0). Pure functions of the input row:
no clock, no network, no dictionary iteration order in the output.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from importlib import resources
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable, Mapping

ASSETS_COLUMNS: tuple[str, ...] = (
    "id",
    "source_id",
    "source_code",
    "source_url",
    "asset_type",
    "title",
    "province_code",
    "province",
    "district_code",
    "district",
    "subdistrict_code",
    "subdistrict",
    "lat",
    "lng",
    "geo_precision",
    "geo_origin",
    "land_area_sqw",
    "usable_area_sqm",
    "bedrooms",
    "bathrooms",
    "floors",
    "price_thb",
    "list_price_thb",
    "discount_pct",
    "price_per_sqw",
    "price_per_sqm",
    "status",
    "nearest_transit",
    "distance_m",
    "first_seen",
    "last_seen",
    "last_changed",
    "removed_at",
    "dup_group_id",
    "quality_score",
)

# One decimal place per column; everything else is written as-is.
_DECIMALS = {
    "land_area_sqw": 1,
    "usable_area_sqm": 2,
    "discount_pct": 2,
    "price_per_sqw": 2,
    "price_per_sqm": 2,
}

LAND_LIKE = frozenset({"land", "factory_warehouse"})
AREA_LIKE = frozenset({"house", "townhouse", "condo", "shophouse", "commercial"})

TYPE_LABELS: dict[str, str] = {
    "ที่ดิน": "land",
    "ที่ดินพร้อมสิ่งปลูกสร้าง": "other",
    "คอนโด/อาคารชุด/ห้องชุด": "condo",
    "คอนโดมิเนียม": "condo",
    "บ้านเดี่ยว": "house",
    "บ้านแฝด": "house",
    "ทาวน์เฮ้าส์": "townhouse",
    "ทาวน์โฮม": "townhouse",
    "อาคารพาณิชย์": "shophouse",
    "โรงงาน": "factory_warehouse",
    "โกดัง": "factory_warehouse",
    "อื่นๆ": "other",
    "other": "other",
    # Labelled explicitly by the source and seen in the live set:
    "ห้องแถว": "shophouse",
    "อาคารสำนักงาน": "commercial",
    "โรงแรม": "commercial",
    "หอพัก": "other",
    "โรงเรียน": "other",
}

_PRICE_NOISE = re.compile(r"[^\d.]")
_WS = re.compile(r"\s+")
_MONEY_TEXT = re.compile(r"(?:บาท|thb|฿)", re.I)


@dataclass(frozen=True)
class Issue:
    code: str
    severity: str
    field: str
    raw_value: str
    reason: str
    source_code: str = ""
    source_id: str = "GSB"


@dataclass
class NormalizedRow:
    asset: dict[str, Any]
    issues: list[Issue] = field(default_factory=list)


@dataclass
class NormalizeResult:
    rows: list[dict[str, Any]] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)


def load_provinces() -> dict[str, str]:
    """Bundled province name -> official code (77 entries, DOPA codes).

    Reference data only: it holds no listing content. Provenance is recorded in
    docs/schema/canonical-asset.md.
    """
    raw = resources.files("npa_ingest.data").joinpath("thailand_provinces.json").read_text(encoding="utf-8")
    return json.loads(raw)


class AdminIndex:
    """Reference lookup for administrative names to official codes.

    Keys are (province_code, district_name) and (district_code, subdistrict_name),
    so a name can never resolve outside its parent.
    """

    def __init__(
        self,
        provinces: Mapping[str, str],
        districts: Mapping[tuple[str, str], str] | None = None,
        subdistricts: Mapping[tuple[str, str], str] | None = None,
    ) -> None:
        self.provinces = dict(provinces)
        self.districts = dict(districts or {})
        self.subdistricts = dict(subdistricts or {})

    def province_code(self, name: str | None) -> str | None:
        return self.provinces.get(_clean(name)) if name else None

    def district_code(self, province_code: str | None, name: str | None) -> str | None:
        if not province_code or not name:
            return None
        return self.districts.get((province_code, _clean(name)))

    def subdistrict_code(self, district_code: str | None, name: str | None) -> str | None:
        if not district_code or not name:
            return None
        return self.subdistricts.get((district_code, _clean(name)))


def _clean(value: object) -> str:
    return _WS.sub(" ", str(value)).strip()


def _quantize(value: float, places: int) -> float:
    return float(Decimal(str(value)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def line_id(source_id: str, source_code: str) -> int:
    """Positive 63-bit id derived from the source key; stable forever."""
    digest = hashlib.blake2b(f"{source_id}:{source_code}".encode("utf-8"), digest_size=8).digest()
    return (int.from_bytes(digest, "big") & ((1 << 63) - 1)) or 1


def map_asset_type(desc: str | None, subtype: str | None = None) -> tuple[str, list[Issue]]:
    """Canonical type from Thai labels; the subtype decides when both are known."""
    issues: list[Issue] = []
    for candidate in (subtype, desc):
        if not candidate:
            continue
        key = _clean(candidate)
        if key in TYPE_LABELS:
            mapped = TYPE_LABELS[key]
            # A parent label that only says "land with buildings" is not a type on its own.
            if mapped == "other" and candidate is desc and subtype:
                continue
            return mapped, issues
    raw = _clean(subtype or desc or "")
    issues.append(
        Issue(
            code="TYPE_UNMAPPED",
            severity="REVIEW",
            field="asset_type",
            raw_value=raw,
            reason=f"no canonical type for label {raw!r}",
        )
    )
    return "other", issues


def parse_price(
    value: object, field: str = "price_thb", required: bool = True
) -> tuple[int | None, list[Issue]]:
    """Integer baht, or None with PRICE_INVALID. Zero and negatives are invalid.

    An optional price (the original/appraised one) may be absent without complaint;
    a required price may not.
    """
    if value is None or str(value).strip() == "":
        if not required:
            return None, []
        reason = "price is missing" if value is None else "price is empty"
        return None, [Issue("PRICE_INVALID", "ERROR", field, "", reason)]
    text = str(value).strip()

    if "-" in text or "−" in text:
        return None, [Issue("PRICE_INVALID", "ERROR", field, text, "price is negative")]
    cleaned = _MONEY_TEXT.sub("", text).replace(",", "").replace(" ", "")
    cleaned = _PRICE_NOISE.sub("", cleaned)
    try:
        number = Decimal(cleaned)
    except InvalidOperation:
        return None, [
            Issue("PRICE_INVALID", "ERROR", field, text, f"not a number: {text!r}")
        ]
    if number <= 0:
        if not required:
            # The source publishes 0 where it has no original/appraised price. That is
            # an absence, not a bad value, and flagging 214 of them would bury the review.
            return None, []
        return None, [
            Issue("PRICE_INVALID", "ERROR", field, text, "price must be greater than zero")
        ]

    rounded = number.quantize(Decimal(1), rounding=ROUND_HALF_UP)
    issues: list[Issue] = []
    if rounded != number:
        issues.append(
            Issue(
                "PRICE_ROUNDED",
                "WARNING",
                field,
                text,
                f"rounded {number} to {rounded}",
            )
        )
    return int(rounded), issues


def parse_quantity(value: object, field: str, places: int) -> tuple[float | None, list[Issue]]:
    """Decimal quantity; absent is null without an issue, negative is an error."""
    if value is None or str(value).strip() == "":
        return None, []
    text = str(value).strip()
    try:
        number = Decimal(text.replace(",", ""))
    except InvalidOperation:
        return None, [
            Issue("AREA_INVALID", "ERROR", field, text, f"not a number: {text!r}")
        ]
    if number < 0:
        return None, [
            Issue("AREA_INVALID", "ERROR", field, text, "quantity is negative")
        ]
    return _quantize(float(number), places), []


def clean_title(*candidates: object) -> str | None:
    for candidate in candidates:
        if candidate is None:
            continue
        text = _clean(candidate)
        if text:
            return text[:120]
    return None


def _money(value: object) -> int | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        number = int(str(value))
    except ValueError:
        return None
    return number if number > 0 else None


def derive_metrics(asset: Mapping[str, Any]) -> dict[str, float | None]:
    """Discount and unit prices, computed only when the inputs support them."""
    price = asset.get("price_thb")
    list_price = asset.get("list_price_thb")
    asset_type = asset.get("asset_type")
    land = asset.get("land_area_sqw")
    usable = asset.get("usable_area_sqm")

    discount = None
    if isinstance(price, int) and isinstance(list_price, int) and price > 0 and list_price > 0:
        discount = _quantize((list_price - price) / list_price * 100, 2)

    per_sqw = None
    if isinstance(price, int) and price > 0 and asset_type in LAND_LIKE and land and land > 0:
        per_sqw = _quantize(price / float(land), 2)

    per_sqm = None
    if isinstance(price, int) and price > 0 and asset_type in AREA_LIKE and usable and usable > 0:
        per_sqm = _quantize(price / float(usable), 2)

    return {
        "discount_pct": discount,
        "price_per_sqw": per_sqw,
        "price_per_sqm": per_sqm,
    }


def normalize_row(raw: Mapping[str, Any], admin: AdminIndex) -> NormalizedRow:
    source_id = _clean(raw.get("source_id") or "GSB")
    source_code = _clean(raw.get("source_code") or "")
    issues: list[Issue] = []

    def record(items: list[Issue]) -> None:
        for item in items:
            issues.append(
                Issue(
                    item.code,
                    item.severity,
                    item.field,
                    item.raw_value,
                    item.reason,
                    source_code,
                    source_id,
                )
            )

    asset_type, type_issues = map_asset_type(raw.get("asset_type_desc"), raw.get("asset_subtype_desc"))
    record(type_issues)

    price, price_issues = parse_price(raw.get("price_thb"))
    record(price_issues)
    list_price, list_issues = parse_price(
        raw.get("price_normal_thb"), field="list_price_thb", required=False
    )
    record(list_issues)

    land, land_issues = parse_quantity(raw.get("land_area_sqw"), "land_area_sqw", 1)
    record(land_issues)
    usable, usable_issues = parse_quantity(raw.get("usable_area_sqm"), "usable_area_sqm", 2)
    record(usable_issues)

    province_name = _clean(raw.get("province") or "") or None
    district_name = _clean(raw.get("district") or "") or None
    subdistrict_name = _clean(raw.get("subdistrict") or "") or None

    province_code = admin.province_code(province_name)
    district_code = admin.district_code(province_code, district_name)
    subdistrict_code = admin.subdistrict_code(district_code, subdistrict_name)

    for name, code, field_name, parent_ok, table_loaded in (
        (province_name, province_code, "province_code", True, bool(admin.provinces)),
        (district_name, district_code, "district_code", province_code is not None, bool(admin.districts)),
        (subdistrict_name, subdistrict_code, "subdistrict_code", district_code is not None, bool(admin.subdistricts)),
    ):
        if not table_loaded:
            # No reference table shipped for this level yet: a null code is a
            # recorded gap, not a mismatched name. Silence beats false positives.
            continue
        if name and code is None and parent_ok:
            record([
                Issue(
                    "LOCATION_UNMATCHED",
                    "REVIEW",
                    field_name,
                    name,
                    f"no administrative code for {name!r}",
                )
            ])

    asset: dict[str, Any] = {
        "id": line_id(source_id, source_code) if source_code else None,
        "source_id": source_id,
        "source_code": source_code,
        "source_url": raw.get("source_url"),
        "asset_type": asset_type,
        "title": clean_title(raw.get("asset_name"), raw.get("village"), raw.get("building")),
        "province_code": province_code,
        "province": province_name,
        "district_code": district_code,
        "district": district_name,
        "subdistrict_code": subdistrict_code,
        "subdistrict": subdistrict_name,
        "lat": None,
        "lng": None,
        "geo_precision": None,
        "geo_origin": None,
        "land_area_sqw": land,
        "usable_area_sqm": usable,
        "bedrooms": None,
        "bathrooms": None,
        "floors": None,
        "price_thb": price,
        "list_price_thb": list_price,
        "discount_pct": None,
        "price_per_sqw": None,
        "price_per_sqm": None,
        "status": "available",
        "nearest_transit": None,
        "distance_m": None,
        "first_seen": None,
        "last_seen": None,
        "last_changed": None,
        "removed_at": None,
        "dup_group_id": None,
        "quality_score": None,
    }
    asset.update(derive_metrics(asset))
    return NormalizedRow(asset={column: asset.get(column) for column in ASSETS_COLUMNS}, issues=issues)


def normalize_rows(raw_rows: Iterable[Mapping[str, Any]], admin: AdminIndex) -> NormalizeResult:
    result = NormalizeResult()
    for raw in raw_rows:
        row = normalize_row(raw, admin)
        result.rows.append(row.asset)
        result.issues.extend(row.issues)
    result.rows.sort(key=lambda row: row["id"] or 0)
    return result


def _cell(column: str, value: object) -> str:
    if value is None:
        return ""
    places = _DECIMALS.get(column)
    if places is not None and isinstance(value, (int, float)):
        return f"{float(value):.{places}f}"
    return str(value)


def write_assets_csv(path: Path | str, rows: Iterable[Mapping[str, Any]]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(ASSETS_COLUMNS)
        for row in rows:
            writer.writerow([_cell(column, row.get(column)) for column in ASSETS_COLUMNS])
