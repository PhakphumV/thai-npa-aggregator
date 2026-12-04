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


## Status

Delivery 2 (L0 ingestion to canonical `assets.csv`) is in progress; work is tracked in
the issue tracker, one issue per branch.
