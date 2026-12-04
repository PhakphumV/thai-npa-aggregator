# thai-npa-aggregator

Compliant, evidence-first aggregation of Thai bank non-performing-asset (NPA) property
listings, from public listing pages to a versioned canonical dataset.

Nothing here scrapes without a documented permission and access-control review. A source
that cannot clear that review is a hard no-go, however good its data.

## Pipeline

| Stage | Question it answers | Output |
| ----- | ------------------- | ------ |
| L0 — ingestion | What does the source actually publish? | `raw_<source>.csv` + run report |
| L1 — normalization | What does that mean in canonical terms? | `assets.csv` + review exceptions |
| L1 — contract | Does the canonical file still match the schema? | validator exit code + errors |

No database, no scheduler, no publishing in this repository. Each stage is a command,
and each command is reproducible from the previous stage's output.

## Repository layout

```
docs/
  sources/        # feasibility template and per-source assessments
  adr/            # architecture decision records
  schema/         # canonical asset schema contract
specs/            # Gherkin features (executable behaviour specs)
src/              # ingestion, normalization, validation code
tests/            # offline tests, sanitized fixtures only
```

## Working rules

- No raw source captures, credentials, or personal data in the repository. Fixtures are
  sanitized and minimal.
- At most one request per second per source, with an identifiable User-Agent, unless the
  source requires slower.
- Logins, CAPTCHAs, and anti-bot protections are never bypassed. An ambiguous permission
  is a no-go until clarified.

## Running the tests

Python 3.11+ with pytest, no other dependencies:

```bash
python3 -m pytest
```

Tests use saved fixtures only and never touch the network. Behaviour is specified in
`features/` as Gherkin; each scenario names the pytest test that executes it.

## Collecting the first source

GSB publishes its listing as JSON inside the server-rendered payload, so collection is a
plain HTTP walk — no browser, no HTML scraping (see `docs/adr/0001-first-source-selection.md`).

```bash
# What the run would do, without contacting the source
PYTHONPATH=src python3 -m npa_ingest gsb --out data/raw/raw_gsb.csv

# Collect: 1 request/second, identifiable User-Agent, ~87 pages for 4.3k assets
PYTHONPATH=src python3 -m npa_ingest gsb --out data/raw/raw_gsb.csv --allow-live
```

Outputs `raw_gsb.csv` plus `raw_gsb.csv.report.json` with the run status, rejected-row
count, and the collected-vs-source-count reconciliation (tolerance ±2%).

Live access is opt-in because permission is recorded, not granted (PRD §7). `data/` is
gitignored — raw captures and the derived dataset stay local.

## Normalizing to the canonical contract

Turns the raw L0 file into `assets.csv` (35 columns, `docs/schema/canonical-asset.md`) plus a
review report for anything that could not be trusted:

```bash
PYTHONPATH=src python3 -m npa_ingest normalize --raw data/raw/raw_gsb.csv --out data/assets.csv
```

Writes `data/assets.csv`, `data/assets.csv.review.csv` (source record, code, severity, field,
raw value, reason) and `data/assets.csv.summary.json`. Deterministic: the same input produces
byte-identical output.

## Validating against the contract

```bash
PYTHONPATH=src python3 -m npa_ingest validate --csv data/assets.csv
```

Checks header order, types, nullability, enums, ranges and the uniqueness of `id` and
(`source_id`, `source_code`) against `src/npa_ingest/data/assets.schema.json` (v1.0.0), the
machine-readable twin of `docs/schema/canonical-asset.md`. Prints one line per violation and
exits non-zero when anything is wrong, so it can gate a pipeline.


## Status

Delivery 2 (L0 ingestion to canonical `assets.csv`) is in progress; work is tracked in
the issue tracker, one issue per branch.
