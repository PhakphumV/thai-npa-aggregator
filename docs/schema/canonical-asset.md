# Canonical asset schema — v1.0.0

The contract between normalization (L1) and every consumer of `assets.csv` (PRD §4 and §6).
This document is the readable form. The machine-readable twin is
`src/npa_ingest/data/assets.schema.json` (contract `assets`, version `1.0.0`); a test compares
the two column by column, so they cannot drift apart.

Validate any `assets.csv` with:

```bash
PYTHONPATH=src python3 -m npa_ingest validate --csv data/assets.csv
```

Exit code 0 means valid, 1 means at least one violation. Each violation names the line, the
field, a code and a reason, e.g. `line 2: asset_type: ENUM: 'villa' is not one of house, …`.

Column order is part of the contract. Clients accept the same major version and ignore
unknown trailing columns; removing, renaming, reordering, or redefining a column is a major
change and needs a new `/feed/v2/` path.

## Types and notation

| Notation | Meaning |
| -------- | ------- |
| `int` | Integer, no thousands separators |
| `dec(p)` | Decimal written with `.`, `p` places, trailing zeros allowed |
| `str` | UTF-8 text, Thai allowed in names and titles only |
| `enum` | Lowercase English identifier from a closed list |
| `ts` | ISO 8601 UTC, e.g. `2026-12-04T02:00:00Z` |
| `?` | Nullable. An empty CSV field means null |

## Columns

| # | Column | Type | Null | Rule |
| - | ------ | ---- | ---- | ---- |
| 1 | `id` | int | no | Stable across runs; derived from (`source_id`, `source_code`); never reused |
| 2 | `source_id` | enum | no | `GSB`, `BAM`, `SAM`, … (uppercase source code, PRD §3 numbering is not the id) |
| 3 | `source_code` | str | no | The source's own asset identifier |
| 4 | `source_url` | str | no | Deep link to the source listing |
| 5 | `asset_type` | enum | no | `house`, `townhouse`, `shophouse`, `condo`, `land`, `commercial`, `factory_warehouse`, `other` |
| 6 | `title` | str | yes | Short cleaned name; never copied marketing prose |
| 7 | `province_code` | str | yes | Official administrative code |
| 8 | `province` | str | yes | Thai province name as published |
| 9 | `district_code` | str | yes | Official administrative code |
| 10 | `district` | str | yes | Thai district name |
| 11 | `subdistrict_code` | str | yes | Official administrative code |
| 12 | `subdistrict` | str | yes | Thai subdistrict name |
| 13 | `lat` | dec(7) | yes | WGS84 latitude |
| 14 | `lng` | dec(7) | yes | WGS84 longitude |
| 15 | `geo_precision` | enum | yes | `parcel`, `subdistrict`, `district`, `province`, `none` |
| 16 | `geo_origin` | enum | yes | `source`, `geocoded`, `manual` |
| 17 | `land_area_sqw` | dec(1) | yes | Square wah; 1 rai = 400 sq.wah, 1 ngan = 100 sq.wah |
| 18 | `usable_area_sqm` | dec(2) | yes | Floor area for houses and condos |
| 19 | `bedrooms` | int | yes | 0–50; null when the source does not say |
| 20 | `bathrooms` | int | yes | 0–50; null when the source does not say |
| 21 | `floors` | int | yes | 1–100 |
| 22 | `price_thb` | int | yes | Current asking price, THB, > 0 |
| 23 | `list_price_thb` | int | yes | Original or appraised price, THB, > 0 |
| 24 | `discount_pct` | dec(2) | yes | `(list − price) / list × 100`; null without a list price |
| 25 | `price_per_sqw` | dec(2) | yes | Only when `asset_type` is land-like and `land_area_sqw` > 0 |
| 26 | `price_per_sqm` | dec(2) | yes | Only when `asset_type` is area-like and `usable_area_sqm` > 0 |
| 27 | `status` | enum | no | `available`, `reserved`, `sold`, `unavailable`; default `available` at L1 |
| 28 | `nearest_transit` | str | yes | Enrichment, later |
| 29 | `distance_m` | int | yes | Enrichment, later |
| 30 | `first_seen` | ts | yes | First run that observed the asset |
| 31 | `last_seen` | ts | yes | Most recent run that observed it |
| 32 | `last_changed` | ts | yes | Most recent run whose raw hash differed |
| 33 | `removed_at` | ts | yes | Set when the asset leaves the source |
| 34 | `dup_group_id` | int | yes | Cross-source duplicate group, later |
| 35 | `quality_score` | int | yes | 0–100 completeness and geo precision, later |

`raw_hash` and `raw_payload` are service-only and never exported.

## Validation rules

The validator enforces, in this order: header names and order (a missing, extra, or reordered
column is a file-level violation), row width, then per column: nullability, no leading or
trailing whitespace, type (integers without separators; decimals with exactly the declared
number of places; RFC 3339 UTC timestamps), enum membership, string patterns, lengths, and
numeric ranges. Finally two uniqueness constraints: `id`, and the pair
(`source_id`, `source_code`). A duplicate reports the line that claimed the value first.

What it deliberately does not check: cross-field arithmetic (`discount_pct` against its
formula) and business rules that belong to the feed stage, so a curated override cannot make a
valid row fail.

## Mapping rules for the first source (GSB)

| Canonical | Source field | Transformation |
| --------- | ------------ | -------------- |
| `id` | — | `hash63("GSB:" + source_code)`, a positive 63-bit integer, stable forever |
| `source_id` | — | constant `GSB` |
| `source_code` | `asset_id` | as-is, string |
| `source_url` | — | built from `asset_group_id_npa` + `asset_type_id` (already in the L0 row) |
| `asset_type` | `asset_type_desc` + `asset_subtype_desc` | Thai synonym dictionary, subtype wins when both are present. `ที่ดินพร้อมสิ่งปลูกสร้าง` with no subtype maps to `other`: the source does not classify those assets (1,804 of 4,342 in the first live run) |
| `title` | `asset_name`, `village`, `building` | first non-empty, whitespace-collapsed, truncated to 120 chars |
| `province` | `province_name` | trimmed |
| `province_code` | `province_name` | bundled reference table; unmatched → null + `LOCATION_UNMATCHED` |
| `district`, `subdistrict` | names | trimmed |
| `*_code` (district, subdistrict) | names | bundled reference; unmatched → null + `LOCATION_UNMATCHED` |
| `lat`, `lng`, `geo_precision`, `geo_origin` | — | empty at L1; filled by L3 geocoding |
| `land_area_sqw` | `land_area_sqw` | already square wah; `dec(1)` |
| `usable_area_sqm` | `usable_area_sqm` | `dec(2)` |
| `bedrooms`, `bathrooms`, `floors` | not published | null |
| `price_thb` | `price_thb` | integer THB; ≤ 0 is `PRICE_INVALID` |
| `list_price_thb` | `price_normal_thb` | integer THB; ≤ 0 means *not published* and becomes null without an exception (the source writes `0` for 214 records) |
| `discount_pct` | — | derived, see below |
| `price_per_sqw` | — | derived, see below |
| `price_per_sqm` | — | derived, see below |
| `status` | — | `available` (no lifecycle signal in the payload yet) |
| `nearest_transit`, `distance_m`, `dup_group_id`, `quality_score` | — | null at L1 |
| `first_seen`, `last_seen`, `last_changed`, `removed_at` | — | null at L1; owned by the persistence layer (L2) |

## Unit and currency assumptions

- Currency is THB. No conversion is performed, ever; a source quoting another currency is a
  `PRICE_CURRENCY` review item rather than a converted value.
- Land: `1 rai = 400 sq.wah`, `1 ngan = 100 sq.wah`. GSB publishes both a numeric triple and a
  Thai string; the triple wins.
- Area is written to one decimal in square wah and two in square metres. Rounding is
  half-up, applied once, at the end of the transformation.
- Prices are integers. A raw price carrying decimals is rounded half-up at parse time and
  flagged `PRICE_ROUNDED` if the fraction is non-zero.

## Derived metrics

| Metric | Formula | Precondition | Else |
| ------ | ------- | ------------ | ---- |
| `discount_pct` | `(list − price) / list × 100`, 2 dp | both prices present, `list > 0`, `price > 0` | null, no exception |
| `price_per_sqw` | `price / land_area_sqw`, 2 dp | `price > 0`, `land_area_sqw > 0`, land-like type (`land`, `factory_warehouse`) | null |
| `price_per_sqm` | `price / usable_area_sqm`, 2 dp | `price > 0`, `usable_area_sqm > 0`, area-like type (`house`, `townhouse`, `condo`, `shophouse`, `commercial`) | null |

A negative discount (asking above the original price) is legitimate and is kept as a negative
number, not clipped to zero.

## Exceptions

Every value that cannot be trusted is routed to review with a stable code, the source record
reference, the field, the raw value, and a reason. Nothing is silently guessed or dropped.

| Code | Severity | Trigger | Outcome |
| ---- | -------- | ------- | ------- |
| `TYPE_UNMAPPED` | `REVIEW` | Thai label not in the dictionary | `asset_type = other`, row kept |
| `PRICE_INVALID` | `ERROR` | price ≤ 0 or unparseable | `price_thb = null`, row kept, flagged |
| `PRICE_OUTLIER` | `REVIEW` | price > 3 × IQR for asset type + province | row excluded from the feed until resolved |
| `PRICE_ROUNDED` | `WARNING` | raw price had a non-zero fraction | row kept, rounded |
| `AREA_INVALID` | `ERROR` | area negative or unparseable when present | field null, row kept |
| `LOCATION_UNMATCHED` | `REVIEW` | admin name has no code in the reference table | code null, name kept |
| `ID_COLLISION` | `ERROR` | derived `id` already claimed by another source record | row excluded |

## Reference data

`src/npa_ingest/data/thailand_provinces.json` holds the 77 province names mapped to their
official numeric codes. It is administrative reference data only — no listing content.

- Provenance: taken from the selected source's own province lookup on 2026-12-04, which
  renders the same 77 rows (name + DOPA code) that every Thai government site uses.
- District and subdistrict tables are **not** bundled yet. Their codes stay null, and no
  `LOCATION_UNMATCHED` is raised for a level whose table is absent: a missing reference table
  is a recorded gap, not a mismatched name. Flagging 4,342 × 2 absent districts as review
  items would drown the queue that actually matters.

## Determinism

For a fixed input set the output is byte-identical: same row order (source order, stable
sort by `id` when merged), same decimal formatting, same nulls. No clock, no locale, no
dictionary iteration order may leak into the file.
