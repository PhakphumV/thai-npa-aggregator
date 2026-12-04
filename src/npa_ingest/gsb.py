"""GSB adapter: discovery, fetch, parse for npa-assets.gsb.or.th.

Selected as the first source by ADR-0001 because the result set arrives as JSON
inside the server-rendered payload. No HTML scraping, no browser.

PRD §7: title-deed details are never stored, so `deed_info` and `registered_no`
are dropped during parsing, before anything is written to disk.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterator, Mapping

from .fetch import HttpClient, Throttle, Transport, TransportError
from .raw_export import RAW_COLUMNS

SOURCE_ID = "GSB"
SOURCE_NAME = "Government Savings Bank (ธนาคารออมสิน)"
BASE_URL = "https://npa-assets.gsb.or.th"
LISTING_PATH = "/asset/npa/all"
DETAIL_PATH = "/asset/npa"

# Fields that must never reach a capture or a CSV (PRD §7).
DROPPED_FIELDS = frozenset({"deed_info", "registered_no"})

_PAYLOAD_RE = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S
)
_AREA_RE = re.compile(r"([\d.]+)\s*(ไร่|งาน|ตร\.ว)")


def listing_url(page: int, page_size: int = 50) -> str:
    return (
        f"{BASE_URL}{LISTING_PATH}?page={page}&page_size={page_size}"
        f"&filter=asc&asset_type_type=npa"
    )


def detail_url(group_code: str | None, asset_type_id: object) -> str:
    if not group_code:
        return f"{BASE_URL}{DETAIL_PATH}"
    return (
        f"{BASE_URL}{DETAIL_PATH}?id={group_code}"
        f"&asset_type_id={asset_type_id}&type_id=asset_group_id_npa"
    )


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class PayloadError(ValueError):
    """The page did not contain the expected payload."""


@dataclass(frozen=True)
class Rejected:
    asset_code: str | None
    reason: str
    page: int


@dataclass
class ParseResult:
    rows: list[dict[str, Any]] = field(default_factory=list)
    rejected: list[Rejected] = field(default_factory=list)
    asset_count: int = 0
    page_size: int | None = None


@dataclass(frozen=True)
class PageError:
    page: int
    reason: str


@dataclass
class RunReport:
    source_id: str = SOURCE_ID
    status: str = "complete"
    pages_fetched: int = 0
    last_page: int = 0
    observed_total: int = 0
    collected: int = 0
    duplicate_count: int = 0
    rejected_count: int = 0
    truncated: bool = False
    errors: list[PageError] = field(default_factory=list)
    rejections: list[Rejected] = field(default_factory=list)

    @property
    def reconciliation_ratio(self) -> float | None:
        if not self.observed_total:
            return None
        return round(self.collected / self.observed_total, 4)


@dataclass
class CollectResult:
    rows: list[dict[str, Any]]
    report: RunReport


def extract_payload(html: str) -> dict:
    """Pull the Next.js payload out of a saved page. Located by script id."""
    match = _PAYLOAD_RE.search(html)
    if not match:
        raise PayloadError("no __NEXT_DATA__ payload found in the page")
    try:
        payload = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        raise PayloadError(f"payload is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict) or "props" not in payload:
        raise PayloadError("payload has no props")
    return payload


def _listing_block(payload: Mapping[str, Any]) -> Mapping[str, Any]:
    try:
        block = payload["props"]["pageProps"]["list"]
    except (KeyError, TypeError) as exc:
        raise PayloadError("payload has no pageProps.list") from exc
    if not isinstance(block, Mapping):
        raise PayloadError("pageProps.list is not an object")
    return block


def _raw_rows(block: Mapping[str, Any]) -> list[dict[str, Any]]:
    data = block.get("data")
    if not isinstance(data, Mapping):
        return []
    rows = data.get("rows") or []
    return [row for row in rows if isinstance(row, Mapping)]


def parse_land_area(row: Mapping[str, Any]) -> float | None:
    """Square wah, from the numeric triple when present, else from the Thai string."""
    rai, ngan, sqw = row.get("sum_rai"), row.get("sum_ngan"), row.get("sum_square_wa")
    if rai is not None or ngan is not None or sqw is not None:
        try:
            return round(
                _as_float(rai) * 400 + _as_float(ngan) * 100 + _as_float(sqw), 4
            )
        except (TypeError, ValueError):
            return None
    text = row.get("rai_ngan_wa")
    if not isinstance(text, str) or not text.strip():
        return None
    units = {"ไร่": 400.0, "งาน": 100.0, "ตร.ว": 1.0}
    found = [(value, units[unit]) for value, unit in _AREA_RE.findall(text) if value]
    if len(found) != 3:
        return None
    try:
        return round(sum(float(value) * factor for value, factor in found), 4)
    except ValueError:
        return None


def _as_float(value: object) -> float:
    if value is None or value == "":
        return 0.0
    return float(value)  # type: ignore[arg-type]


def _first_price(row: Mapping[str, Any]) -> float | None:
    for key in ("xprice", "current_offer_price", "order_price", "group_sell_price"):
        value = row.get(key)
        if value is None or value == "":
            continue
        try:
            price = float(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            continue
        if price > 0:
            return int(price) if price.is_integer() else price
    return None


def _to_raw(row: Mapping[str, Any], page: int, fetched_at: str) -> dict[str, Any]:
    group_code = row.get("asset_group_id_npa")
    values: dict[str, Any] = {
        "source_id": SOURCE_ID,
        "source_code": str(row.get("asset_id")) if row.get("asset_id") is not None else None,
        "source_group_code": group_code,
        "source_page": page,
        "fetched_at": fetched_at,
        "source_url": detail_url(group_code, row.get("asset_type_id")),
        "asset_type_id": row.get("asset_type_id"),
        "asset_type_desc": row.get("asset_type_desc"),
        "asset_subtype_desc": row.get("asset_subtype_desc"),
        "asset_name": row.get("asset_name"),
        "village": row.get("village_head"),
        "building": row.get("building_name"),
        "province": row.get("province_name"),
        "district": row.get("district_name"),
        "subdistrict": row.get("sub_district_name"),
        "price_thb": _first_price(row),
        "price_normal_thb": row.get("xprice_normal"),
        "order_price_thb": row.get("order_price"),
        "rai_ngan_wa": row.get("rai_ngan_wa"),
        "land_area_sqw": parse_land_area(row),
        "usable_area_sqm": row.get("square_meter"),
        "public_flag": row.get("xpublic"),
        "promo_type": row.get("promo_type"),
        "image_id": row.get("image_id"),
    }
    return {column: values.get(column) for column in RAW_COLUMNS}


def _reasons(row: Mapping[str, Any], raw: Mapping[str, Any]) -> list[str]:
    reasons: list[str] = []
    if not raw.get("source_code"):
        reasons.append("missing asset_id")
    if raw.get("land_area_sqw") is None and row.get("rai_ngan_wa"):
        reasons.append("unparseable land area")
    if raw.get("price_thb") is None:
        reasons.append("no usable price")
    return reasons


def parse_payload(payload: Mapping[str, Any], *, page: int, fetched_at: str) -> ParseResult:
    """Turn one page payload into raw rows, quarantining rows that cannot be trusted."""
    block = _listing_block(payload)
    data = block.get("data")
    data = data if isinstance(data, Mapping) else {}
    reported_size = str(data.get("page_size") or "")
    result = ParseResult(
        asset_count=int(block.get("asset_count") or 0),
        page_size=int(reported_size) if reported_size.isdigit() else None,
    )
    for row in _raw_rows(block):
        raw = _to_raw(row, page, fetched_at)
        reasons = _reasons(row, raw)
        if reasons:
            result.rejected.append(
                Rejected(asset_code=raw.get("source_code"), reason="; ".join(reasons), page=page)
            )
            continue
        result.rows.append(raw)
    return result


class GsbAdapter:
    """Collect every page of the GSB NPA listing.

    A page failure is reported, never hidden, and never discards the pages that
    succeeded (PRD risk: one broken source must not corrupt good data).
    """

    def __init__(
        self,
        transport: Transport | None = None,
        page_size: int = 50,
        fetched_at: str | None = None,
        throttle: Throttle | None = None,
        max_pages: int = 400,
    ) -> None:
        if page_size < 1:
            raise ValueError("page_size must be positive")
        self.throttle = throttle or Throttle()
        self.transport: Transport = transport or HttpClient(throttle=self.throttle)
        self.page_size = page_size
        self.fetched_at = fetched_at or utc_now()
        self.max_pages = max_pages

    def collect(self) -> CollectResult:
        seen: dict[str, dict[str, Any]] = {}
        report = RunReport()
        duplicates = 0

        for page, result in self._pages_safe(report):
            report.pages_fetched += 1
            report.last_page = page
            if report.observed_total == 0:
                report.observed_total = result.asset_count
            report.rejected_count += len(result.rejected)
            report.rejections.extend(result.rejected)
            for row in result.rows:
                code = row["source_code"]
                if code in seen:
                    duplicates += 1
                    continue
                seen[code] = row
            if result.asset_count == 0:
                break
            # A quarantined row still counts as a returned row: otherwise one bad
            # record on a full page would look like the last page and end the walk.
            expected = result.page_size or self.page_size
            if len(result.rows) + len(result.rejected) < expected:
                break
            if len(seen) >= report.observed_total:
                break

        report.collected = len(seen)
        report.duplicate_count = duplicates
        capped = report.last_page >= self.max_pages and report.collected < report.observed_total
        report.truncated = capped and not report.errors
        if report.errors:
            report.status = "partial"
        elif not seen and report.observed_total == 0:
            report.status = "empty"
        elif report.truncated:
            report.status = "truncated"
        else:
            report.status = "complete"
        return CollectResult(rows=list(seen.values()), report=report)

    def _pages_safe(self, report: RunReport) -> Iterator[tuple[int, ParseResult]]:
        """Walk pages in order; a failing page ends the walk with an error recorded."""
        page = 1
        while page <= self.max_pages:
            try:
                url = listing_url(page, self.page_size)
                html = self.transport.get(url).text
                result = parse_payload(extract_payload(html), page=page, fetched_at=self.fetched_at)
            except (TransportError, PayloadError, OSError) as exc:
                report.errors.append(PageError(page=page, reason=str(exc)))
                return
            if result.asset_count == 0 and not result.rows:
                report.last_page = page
                yield page, result
                return
            yield page, result
            page += 1
