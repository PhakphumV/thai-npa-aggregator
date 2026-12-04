# language: en
# Implements: issue #24. Selected source: GSB (ADR-0001).
# Each scenario names the pytest test that executes it under "pytest:".

Feature: Parse a first-source record into a raw L0 row
  Raw rows keep the source's own field names and units. The adapter drops
  anything PRD §7 excludes, records where each row came from, and never lets a
  single malformed record take down a page.

  Background:
    Given sanitized GSB payload fixtures
    And the raw L0 column contract:

      | column              | source field           |
      | source_id           | constant "GSB"         |
      | source_code         | asset_id               |
      | source_group_code   | asset_group_id_npa     |
      | source_page         | page number as fetched |
      | fetched_at          | run timestamp (UTC)    |
      | source_url          | detail URL for the row |
      | asset_type_id       | asset_type_id          |
      | asset_type_desc     | asset_type_desc        |
      | asset_subtype_desc  | asset_subtype_desc     |
      | asset_name          | asset_name             |
      | village             | village_head           |
      | building            | building_name          |
      | province            | province_name          |
      | district            | district_name          |
      | subdistrict         | sub_district_name      |
      | price_thb           | xprice                 |
      | price_normal_thb    | xprice_normal          |
      | order_price_thb     | order_price            |
      | rai_ngan_wa         | rai_ngan_wa            |
      | land_area_sqw       | sum_rai/ngan/square_wa |
      | usable_area_sqm     | square_meter           |
      | public_flag         | xpublic                |
      | promo_type          | promo_type             |
      | image_id            | image_id               |

  Scenario: A well-formed row yields the contracted columns
    When the page is parsed
    Then each valid row has exactly the contracted columns, in order
    # pytest: tests/test_gsb_parsing.py::test_columns_are_exact_and_ordered

  Scenario: Land area is reported in square wah
    Given a row whose area is "0 ไร่ 1 งาน 54.30 ตร.ว"
    Then land_area_sqw is 154.3
    # pytest: tests/test_gsb_parsing.py::test_land_area_conversion

  Scenario: Deed identifiers are dropped at parse time
    Given a row that carries deed_info and registered_no
    Then neither value appears in the raw row
    # pytest: tests/test_gsb_parsing.py::test_deed_fields_are_dropped

  Scenario: A malformed row is rejected without losing the page
    Given a page where one row has a non-numeric area and no price
    Then the other rows of that page are returned
    And the rejected row is listed with a reason
    # pytest: tests/test_gsb_parsing.py::test_malformed_row_is_quarantined

  Scenario: Duplicate records across pages are kept once
    Given page 2 repeats an asset_id from page 1
    When the pages are collected together
    Then the duplicated record appears once
    And the run report counts it as a duplicate
    # pytest: tests/test_gsb_parsing.py::test_duplicates_across_pages

  Scenario: Extraction from the page payload is not HTML scraping
    Given a saved HTML page containing the payload script
    Then the adapter extracts the JSON payload
    And it does not depend on element positions
    # pytest: tests/test_gsb_parsing.py::test_extracts_payload_from_html

  Scenario: The same input produces byte-identical CSV
    Given the same collected rows twice
    When each is exported
    Then both files have the same bytes
    # pytest: tests/test_raw_export.py::test_export_is_deterministic

  Scenario: The CSV header is the contracted column order
    When rows are exported
    Then the first line equals the contracted columns joined by commas
    # pytest: tests/test_raw_export.py::test_header_matches_contract
