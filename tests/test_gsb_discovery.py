"""Discovery and pagination for the first source (issue #24).

Implements features/ingestion/first_source_discovery.feature. Transport is faked;
nothing here touches the network.
"""
from __future__ import annotations

from conftest import FakeTransport, require


def adapter_for(pages: dict, fail_pages: set[int] | None = None, page_size: int = 2):
    gsb = require("npa_ingest.gsb")
    return gsb.GsbAdapter(
        transport=FakeTransport(pages, fail_pages),
        page_size=page_size,
        fetched_at="2026-12-04T02:00:00Z",
    )


def test_walks_all_pages(page_one, page_two, page_three_short):
    adapter = adapter_for({1: page_one, 2: page_two, 3: page_three_short})
    result = adapter.collect()

    assert len(adapter.transport.requested) == 3
    assert [r["source_code"] for r in result.rows] == ["9001", "9002", "9004", "9005"]
    assert result.report.status == "complete"
    assert result.report.pages_fetched == 3


def test_stops_on_short_page(page_one, page_two, page_three_short):
    adapter = adapter_for({1: page_one, 2: page_two, 3: page_three_short})
    result = adapter.collect()

    # Page 3 returns 1 row when 2 were expected: nothing after it may be requested.
    assert len(adapter.transport.requested) == 3
    assert result.report.last_page == 3
    assert not any("page=4" in url for url in adapter.transport.requested)


def test_empty_result_is_success(empty_payload):
    adapter = adapter_for({1: empty_payload})
    result = adapter.collect()

    assert result.rows == []
    assert result.report.status == "empty"
    assert result.report.observed_total == 0
    assert result.report.errors == []


def test_partial_failure_preserves_rows(page_one, page_two):
    adapter = adapter_for({1: page_one, 2: page_two}, fail_pages={3})
    result = adapter.collect()

    assert [r["source_code"] for r in result.rows] == ["9001", "9002", "9004"]
    assert result.report.status == "partial"
    assert [e.page for e in result.report.errors] == [3]
    assert result.report.errors[0].reason


def test_page_size_is_carried_in_the_request(page_one):
    adapter = adapter_for({1: page_one}, page_size=7)
    adapter.collect()
    assert "page_size=7" in adapter.transport.requested[0]


def test_rejections_are_reported(malformed_payload):
    adapter = adapter_for({1: malformed_payload}, page_size=3)
    result = adapter.collect()

    assert result.report.rejected_count == 1
    assert [r.asset_code for r in result.report.rejections] == ["9102"]
    assert "price" in result.report.rejections[0].reason or "area" in result.report.rejections[0].reason


def test_cap_marks_the_run_truncated(page_one, page_two, page_three_short):
    gsb = require("npa_ingest.gsb")
    adapter = gsb.GsbAdapter(
        transport=FakeTransport({1: page_one, 2: page_two, 3: page_three_short}),
        page_size=2,
        fetched_at="2026-12-04T02:00:00Z",
        max_pages=1,
    )
    result = adapter.collect()

    # One page of a five-record set is not a complete run, even though the page was full.
    assert result.report.status == "truncated"
    assert result.report.truncated is True
    assert result.report.collected < result.report.observed_total


def test_collect_is_idempotent_for_the_same_input(page_one, page_two, page_three_short):
    first = adapter_for({1: page_one, 2: page_two, 3: page_three_short}).collect()
    second = adapter_for({1: page_one, 2: page_two, 3: page_three_short}).collect()
    assert first.rows == second.rows
