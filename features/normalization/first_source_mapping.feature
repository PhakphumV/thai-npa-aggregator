# language: en
# Implements: issue #26. Contract: docs/schema/canonical-asset.md (v1.0.0).
# Source: GSB (ADR-0001). Each scenario names the pytest test executing it.

Feature: Map a first-source raw row into the canonical asset contract
  Normalization is a pure function of the L0 row. Nothing is guessed and nothing
  disappears: a value that cannot be trusted becomes null plus a reviewable
  exception, and the row is still accounted for.

  Background:
    Given canonical columns from docs/schema/canonical-asset.md, in order
    And sanitized L0 rows from the first source

  Scenario: A Thai type label maps to the canonical enum
    Given the label "ที่ดิน"
    Then asset_type is "land"
    And no exception is raised
    # pytest: tests/test_normalization_types.py::test_land_label

  Scenario: The subtype wins over the parent label
    Given the label "ที่ดินพร้อมสิ่งปลูกสร้าง" with subtype "ทาวน์เฮ้าส์"
    Then asset_type is "townhouse"
    # pytest: tests/test_normalization_types.py::test_subtype_wins

  Scenario: An unknown label becomes "other" and asks for review
    Given the label "อาคารสำนักงานพิเศษ"
    Then asset_type is "other"
    And an exception with code TYPE_UNMAPPED is recorded
    # pytest: tests/test_normalization_types.py::test_unknown_label

  Scenario: Prices are Thai-formatted integers in baht
    Given the raw price "1,985,000"
    Then price_thb is 1985000
    # pytest: tests/test_normalization_prices_areas.py::test_price_with_separators

  Scenario: A missing or non-positive price is an error, not a zero
    Given the raw price "ติดต่อ"
    Then price_thb is null
    And an exception with code PRICE_INVALID is recorded
    # pytest: tests/test_normalization_prices_areas.py::test_price_invalid

  Scenario: A price with a fraction is rounded and flagged
    Given the raw price "1250000.40"
    Then price_thb is 1250000
    And an exception with code PRICE_ROUNDED is recorded
    # pytest: tests/test_normalization_prices_areas.py::test_price_rounded

  Scenario: Land area stays in square wah at one decimal
    Given the raw land area 154.74
    Then land_area_sqw is 154.7
    # pytest: tests/test_normalization_prices_areas.py::test_land_area_precision

  Scenario: A negative or unparseable area is nulled with an exception
    Given the raw usable area -5
    Then usable_area_sqm is null
    And an exception with code AREA_INVALID is recorded
    # pytest: tests/test_normalization_prices_areas.py::test_area_invalid

  Scenario: Administrative names map to official codes when known
    Given the province name "พระนครศรีอยุธยา" is in the reference table
    Then province_code is the reference code
    # pytest: tests/test_normalization_location.py::test_province_code_known

  Scenario: An unknown administrative name keeps the text and drops the code
    Given the province name "จังหวัดสมมติ" is not in the reference table
    Then province_code is null
    And province is "จังหวัดสมมติ"
    And an exception with code LOCATION_UNMATCHED is recorded
    # pytest: tests/test_normalization_location.py::test_province_code_unknown

  Scenario: Discount is derived only when both prices exist
    Given price 2420000 and list price 2600000
    Then discount_pct is 6.92
    # pytest: tests/test_normalization_derived.py::test_discount

  Scenario: A negative discount is kept, not clipped
    Given price 2600000 and list price 2420000
    Then discount_pct is -7.44
    # pytest: tests/test_normalization_derived.py::test_negative_discount_kept

  Scenario: Unit prices respect the asset type
    Given a land asset with price 350000 and 50.0 sq.wah
    Then price_per_sqw is 7000.00 and price_per_sqm is null
    Given a condo with price 1985000 and 30.63 sqm
    Then price_per_sqm is 64805.75 and price_per_sqw is null
    # pytest: tests/test_normalization_derived.py::test_unit_prices_by_type

  Scenario: Zero or absent inputs never produce a number
    Given usable area 0
    Then price_per_sqm is null
    # pytest: tests/test_normalization_derived.py::test_zero_area_gives_null

  Scenario: Every input row is accounted for
    Given 6 L0 rows, 2 of which carry exceptions
    When the rows are normalized
    Then 6 canonical rows are produced
    # pytest: tests/test_normalization_output.py::test_row_accounting

  Scenario: Output is deterministic and column-ordered
    When the same rows are normalized and written twice
    Then both files are byte-identical
    And the header equals the canonical column list
    # pytest: tests/test_normalization_output.py::test_deterministic_csv
