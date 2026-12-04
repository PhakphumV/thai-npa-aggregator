"""Shared fixtures for the first-source ingestion spec.

The implementation does not exist yet (issue #24 precedes #25), so every test
resolves its module lazily and fails with a clear message instead of dying on a
collection error.
"""
from __future__ import annotations

import importlib
import json
import re
from pathlib import Path
from typing import Any

import pytest

FIXTURES = Path(__file__).parent / "fixtures" / "gsb"


def require(module_name: str) -> Any:
    """Import a pipeline module, failing the test if it is not implemented yet."""
    try:
        return importlib.import_module(module_name)
    except ImportError as exc:
        pytest.fail(f"missing implementation: {module_name} ({exc})", pytrace=False)


def load_payload(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def payload_to_html(payload: dict) -> str:
    """Wrap a payload the way the source serves it: JSON inside a script tag."""
    body = json.dumps(payload, ensure_ascii=False)
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8"></head><body>'
        '<div id="__next"></div>'
        f'<script id="__NEXT_DATA__" type="application/json">{body}</script>'
        "</body></html>"
    )


class FakeResponse:
    def __init__(self, status: int, text: str):
        self.status = status
        self.text = text


class FakeTransport:
    """Serves saved payloads per page and records the request order."""

    user_agent = "thai-npa-aggregator-research/0.1 (+https://github.com/PhakphumV/thai-npa-aggregator)"

    def __init__(self, pages: dict[int, dict] | None = None, fail_pages: set[int] | None = None):
        self.pages = pages or {}
        self.fail_pages = fail_pages or set()
        self.requested: list[str] = []

    def get(self, url: str) -> FakeResponse:
        self.requested.append(url)
        match = re.search(r"[?&]page=(\d+)", url)
        assert match, f"request without a page parameter: {url}"
        page = int(match.group(1))
        if page in self.fail_pages:
            raise ConnectionError(f"simulated transport failure on page {page}")
        payload = self.pages.get(page)
        if payload is None:
            payload = {"props": {"pageProps": {"list": {
                "status": 200, "message": "ok", "asset_count": 0,
                "data": {"count": 0, "page": str(page), "page_size": "2", "rows": []}}}}}
        return FakeResponse(200, payload_to_html(payload))


class FakeClock:
    """Monotonic clock that only advances when the throttle sleeps."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture
def page_one():
    return load_payload("payload_page_1.json")


@pytest.fixture
def page_two():
    return load_payload("payload_page_2.json")


@pytest.fixture
def page_three_short():
    return load_payload("payload_page_3_short.json")


@pytest.fixture
def empty_payload():
    return load_payload("payload_empty.json")


@pytest.fixture
def malformed_payload():
    return load_payload("payload_malformed.json")


@pytest.fixture
def fake_clock():
    return FakeClock()


NORMALIZATION = Path(__file__).parent / "fixtures" / "normalization"


@pytest.fixture
def raw_rows():
    return json.loads((NORMALIZATION / "raw_rows.json").read_text(encoding="utf-8"))


@pytest.fixture
def admin():
    """A deliberately tiny administrative reference, so unmatched names are testable."""
    normalize = require("npa_ingest.normalize")
    return normalize.AdminIndex(
        provinces={"พระนครศรีอยุธยา": "14", "กรุงเทพมหานคร": "10", "ขอนแก่น": "40", "นครราชสีมา": "30"},
        districts={("14", "บางปะอิน"): "1401", ("40", "เมืองขอนแก่น"): "4001"},
        subdistricts={("1401", "สามเรือน"): "140101"},
    )
