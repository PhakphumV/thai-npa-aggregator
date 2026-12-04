# language: en
# Implements: issue #24. Selected source: GSB (ADR-0001).
# Each scenario names the pytest test that executes it under "pytest:".
# Fixtures are sanitized: ids and prices are synthetic, no deed data.

Feature: Discover and page through the first source
  The selected source publishes its result set as JSON inside the server-rendered
  payload. Discovery must walk every page, respect the source's own total, and
  survive a page that fails without corrupting the pages that succeeded.

  Background:
    Given the source is GSB and its listing route is /asset/npa/all
    And requests carry an identifiable User-Agent

  Scenario: Walk every page until the source's total is covered
    Given page 1 reports a total of 5 records with a page size of 2
    When the adapter collects
    Then it requests 3 pages
    And it returns 5 rows
    # pytest: tests/test_gsb_discovery.py::test_walks_all_pages

  Scenario: Stop when a page returns fewer rows than the page size
    Given page 3 returns 1 row although the page size is 2
    When the adapter collects
    Then no page after 3 is requested
    And the run report records the last page fetched
    # pytest: tests/test_gsb_discovery.py::test_stops_on_short_page

  Scenario: An empty result set is a success, not an error
    Given the source reports a total of 0 records
    When the adapter collects
    Then it returns no rows
    And the run report status is "empty"
    # pytest: tests/test_gsb_discovery.py::test_empty_result_is_success

  Scenario: One failed page does not discard the others
    Given pages 1 and 2 succeed
    And page 3 raises a transport error
    When the adapter collects
    Then the rows from pages 1 and 2 are returned
    And the run report lists page 3 as failed
    And the run report status is "partial"
    # pytest: tests/test_gsb_discovery.py::test_partial_failure_preserves_rows

  Scenario: Requests to one host are throttled to one per second
    Given a throttle of 1.0 seconds per host
    When the adapter collects across 3 pages
    Then consecutive requests to the same host are at least 1.0 seconds apart
    # pytest: tests/test_throttle.py::test_minimum_interval

  Scenario: The User-Agent identifies the project and a contact
    Given the default transport settings
    Then the User-Agent contains the project name
    And the User-Agent contains a contact URL
    # pytest: tests/test_throttle.py::test_user_agent_is_identifiable
