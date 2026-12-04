"""Throttling and User-Agent expectations (issue #24).

The PRD requires <=1 request/second per source and an identifiable User-Agent
with a contact URL. These tests pin the behaviour without any network access.
"""
from __future__ import annotations

from conftest import require


def test_minimum_interval(fake_clock):
    fetch = require("npa_ingest.fetch")
    throttle = fetch.Throttle(min_interval=1.0, clock=fake_clock, sleep=fake_clock.sleep)

    for _ in range(3):
        throttle.wait("npa-assets.gsb.or.th")

    # First call is free; each subsequent call waits a full interval.
    assert fake_clock.sleeps == [1.0, 1.0]
    assert fake_clock.now == 2.0


def test_throttle_is_per_host(fake_clock):
    fetch = require("npa_ingest.fetch")
    throttle = fetch.Throttle(min_interval=1.0, clock=fake_clock, sleep=fake_clock.sleep)

    throttle.wait("a.example")
    throttle.wait("b.example")
    assert fake_clock.sleeps == [], "different hosts must not wait on each other"

    throttle.wait("a.example")
    assert fake_clock.sleeps == [1.0]


def test_user_agent_is_identifiable():
    fetch = require("npa_ingest.fetch")
    ua = fetch.USER_AGENT
    assert "thai-npa-aggregator" in ua
    assert "https://github.com" in ua


def test_http_client_requires_a_throttle():
    fetch = require("npa_ingest.fetch")

    try:
        fetch.HttpClient(throttle=None)
    except ValueError as exc:
        assert "throttle" in str(exc).lower()
    else:
        raise AssertionError("an unthrottled HTTP client must not be constructible")


def test_adapter_builds_a_throttled_client_by_default():
    gsb = require("npa_ingest.gsb")
    adapter = gsb.GsbAdapter(page_size=2)
    assert adapter.throttle is not None
    assert adapter.transport.throttle is adapter.throttle
