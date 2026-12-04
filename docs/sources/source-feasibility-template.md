# Source feasibility assessment template

Reusable entry gate for deciding whether a documented Thailand NPA source may feed
compliant L0 ingestion. Fill in **every** section; leave nothing blank — write `TBD` and
add the item to the open-question register instead.

Copy this file to `docs/sources/assessments/YYYY-MM-DD_<source>.md` and keep the section
numbers so assessments stay comparable across sources.

> Rules that override any score in this document
>
> 1. Compliance is assessed before technical feasibility, and a compliance failure is a
>    hard stop. No amount of clean data or easy parsing offsets it.
> 2. A source is enabled once its terms and `robots.txt` are reviewed and a permission
>    request is recorded (PRD §7), not only when permission is granted. Unclear permission
>    is not a finding, so the request itself is the finding: log who was asked, when, and
>    where in [source-inventory.md](source-inventory.md).
> 3. Explicit prohibition — in `robots.txt`, terms, or a legal notice — is a hard stop.
>    "No explicit ban" is not permission.
> 4. Content reachable only by defeating an access control is out of scope: logins,
>    CAPTCHAs, paywalls, and User-Agent allowlists that answer browser clients and refuse
>    everything else. Record the filter and stop. Impersonating a browser is the same act
>    as defeating a challenge.
> 5. Every factual claim carries an evidence URL and a retrieval timestamp.
> 6. Nothing in this document is a raw capture. Quote at most a few words of source text,
>    and never any personal data.

---

## 0. Assessment metadata

| Field | Value |
| ----- | ----- |
| Source ID | `UOB` / `PAMCO` / `KBANK` / … |
| Source name (as published) | |
| PRD reference | |
| Listing entry point(s) | |
| Assessor | |
| Assessment date | YYYY-MM-DD |
| Template version | 1.1.0 |
| Status | `DRAFT` / `FINAL` / `SUPERSEDED` |
| Supersedes | |

---

## A. Compliance and access-control gate (hard stop)

Answer every row with `YES` / `NO` / `UNCLEAR` / `RECORDED` plus an evidence reference (`E1`,
`E2`, … from section E). Any `NO` on rows A2–A8 blocks the gate. `UNCLEAR` blocks it too, with one
exception: A4 passes as `RECORDED` when the outreach is logged in `source-inventory.md`. A6 has no
exception — if only a browser-looking client can read the page, the gate fails. Record the verdict in
A9 and do not score section F as `GO` after a failure.

| # | Check | Answer | Evidence | Notes |
| - | ----- | ------ | -------- | ----- |
| A1 | Official identity confirmed (legal entity, official domain, page owned by the source) | | | |
| A2 | Terms of use retrieved and read in full | | | Quote the clauses that govern automated access and reuse |
| A3 | `robots.txt` retrieved and read in full | | | Quote relevant `User-agent` / `Disallow` lines verbatim |
| A4 | No prohibition on automated access, and a permission request recorded | | | `YES` (permission granted) / `RECORDED` (request sent, no reply) / `NO` (prohibited). `RECORDED` passes the gate; `NO` never does |
| A5 | Reuse of listing content permitted (redistribution, derived dataset, attribution terms) | | | Storage for internal analysis and public re-publication are different rights |
| A6 | No login, CAPTCHA, OTP, or anti-bot protection on the required pages | | | If present: `NO`, stop, do not attempt workarounds |
| A7 | Documented or observable rate limits respected by ≤1 request/second | | | Note any stricter published limit |
| A8 | No personal data required to reach listings (owner names, ID numbers, phone, exact addresses of individuals) | | | PDPA exposure is a blocker, not a warning |
| A9 | **Gate verdict** | `PASS` / `FAIL` | | If `FAIL`, complete sections B–D for the record, then jump to G |

---

## B. Technical feasibility (only meaningful after A9 = `PASS`)

### B1 Entry points and navigation

| Field | Value |
| ----- | ----- |
| Listing entry URL | |
| Search / filter entry URL | |
| Detail page URL pattern | |
| Additional required pages | |

### B2 Access method

| Field | Value |
| ----- | ----- |
| Response type | `STATIC_HTML` / `JSON_API` / `PDF_LIST` / `MIXED` |
| JavaScript required to see listings | `YES` / `NO` / `PARTIAL` |
| Authentication required | `YES` / `NO` |
| Data available without JS (if `PARTIAL`) | |
| Observed stability | `STABLE` / `FRAGILE` / `UNKNOWN` |

### B3 Pagination

| Field | Value |
| ----- | ----- |
| Pagination style | `PAGE_NUMBER` / `NEXT_LINK` / `INFINITE_SCROLL` / `CURSOR` / `NONE` |
| Page size (records per page) | |
| Page parameter form | e.g. `?page=2`, `?startRow=20` |
| Hard page limit or truncation observed | |
| Deep-pagination behaviour noted | |

### B4 Observable volume

Record what the source itself claims, not an estimate. Reconcile later against what an
adapter actually collects, per the run report.

| Field | Value |
| ----- | ----- |
| Displayed total count (verbatim) | |
| Where displayed (page, element) | |
| Count timestamp | |
| Pages observed | |
| Sample records reviewed (n) | |
| Count confidence | `EXACT` / `APPROXIMATE` / `UNKNOWN` |

### B5 Field inventory

One row per field visible on listing or detail pages. `Available` describes the source,
never the adapter. `Stability` = how likely the field is to survive a redesign.

| Canonical target | Source label (verbatim, short) | Where | Example (sanitized) | Status | Stability |
| ---------------- | ------------------------------ | ----- | ------------------- | ------ | --------- |
| Source record ID | | | | `PRESENT` / `MISSING` | `HIGH` / `MEDIUM` / `LOW` |
| Property type | | | | | |
| Province | | | | | |
| District / subdistrict | | | | | |
| Address text | | | | | |
| Price (THB) | | | | | |
| Land area | | | | | |
| Usable area | | | | | |
| Bedrooms / bathrooms | | | | | |
| Detail page URL | | | | | |
| Document / brochure URL | | | | | |
| Listing status | | | | | |
| Auction / sale date | | | | | |

Add rows for source-specific fields. Mark any field whose label is a guess as
`ASSUMPTION` in section D rather than asserting it.

### B6 Detail pages

| Field | Value |
| ----- | ----- |
| Detail page exists | `YES` / `NO` |
| Detail fields beyond listing page | |
| Extra request cost per record | |

### B7 Documents and brochures

| Field | Value |
| ----- | ----- |
| Documents offered | `NONE` / `PDF` / `IMAGE` / `OTHER` |
| Directly downloadable without session | `YES` / `NO` |
| Contains personal data | `NO` / `POSSIBLY` / `YES` |

### B8 Update cadence

| Field | Value |
| ----- | ----- |
| Evidence of refresh | `DATE_STAMP` / `NEW_LISTING_IDS` / `NONE` |
| Observed cadence | |
| Basis | `OBSERVED` / `STATED` / `ASSUMED` |

### B9 Extraction complexity

| Field | Value |
| ----- | ----- |
| Parser difficulty | `LOW` / `MEDIUM` / `HIGH` |
| Main obstacles | |
| Fields needing transformation | |
| Estimated adapter effort (days) | |

---

## C. Evidence register

Every claim above resolves to a row here. Fetches are `GET` with an identifiable
User-Agent, at most one per second. No raw bodies are committed — the URL, timestamp, and
HTTP status are the evidence.

| ID | URL | What it proves | Retrieved at (ISO 8601, +07:00) | HTTP status | Note |
| -- | --- | -------------- | ------------------------------- | ----------- | ---- |
| E1 | | | | | |

---

## D. Facts, assumptions, and open questions

Separate what was seen from what was inferred. Uppercase the type so it sorts and greps.

| # | Type | Statement | Impact if wrong | Owner | Resolved |
| - | ---- | --------- | --------------- | ----- | -------- |
| D1 | `FACT` | | | | YYYY-MM-DD |
| D2 | `ASSUMPTION` | | | | |
| D3 | `QUESTION` | | | | |

---

## E. Scoring rubric

Score only after A9 = `PASS`. Weights sum to 100. Each criterion takes 0–3:

| Score | Meaning |
| ----- | ------- |
| 3 | Fully met, verified by evidence |
| 2 | Met with a minor caveat |
| 1 | Partially met, needs adaptation or extra work |
| 0 | Not met |

| # | Criterion | Weight | Score (0–3) | Weighted | Justification |
| - | --------- | ------ | ----------- | -------- | ------------- |
| R1 | Field coverage for the L0 contract | 25 | | | |
| R2 | Record volume and freshness | 15 | | | |
| R3 | Access simplicity (no JS, plain pagination, stable URLs) | 15 | | | |
| R4 | Parsing stability and structural clarity | 15 | | | |
| R5 | Document availability for verification | 10 | | | |
| R6 | Identifier reliability (stable, source-provided record ID) | 10 | | | |
| R7 | Change risk (redesign, blocking, rate-limit tightening) | 10 | | | |
| | **Total** | **100** | | | |

Weighted score = weight × score ÷ 3, summed. Report the total to one decimal place.

**Thresholds**

- `GO` — total ≥ 70.0, no hard stop, permission granted.
- `GO WITH CONDITIONS` — total ≥ 55.0, no hard stop, permission `RECORDED`; conditions must
  be named and closable before the adapter is written.
- `DEFER` — total below the floor because the assessment could not see enough structure
  (a browser-only source). Not a rejection; a later-slot candidate.
- `NO-GO` — any hard stop (explicit prohibition, or content only a browser can reach), or
  total < 55.0 on a source that was fully visible.
- Scores never override a blocked gate. A `FAIL` in A9 is `NO-GO` regardless of total.

---

## F. Recommendation

| Field | Value |
| ----- | ----- |
| Recommendation | `GO` / `GO WITH CONDITIONS` / `NO-GO` |
| Weighted total | /100 |
| One-sentence rationale | |
| Conditions to satisfy first | |
| Suggested role | `PRIMARY` / `FALLBACK` / `REJECTED` |
| Blockers to revisit | |

---

## G. Review record

| Date | Reviewer | Outcome | Comment |
| ---- | -------- | ------- | ------- |
| | | `APPROVED` / `CHANGES_REQUESTED` | |

---

## Appendix: prohibited content checklist

Confirm before committing this assessment:

- [ ] No raw HTML, JSON, or CSV from the source.
- [ ] No personal data — no owner names, national ID numbers, phone numbers, or
      individual addresses beyond the province/district level.
- [ ] No credentials, session tokens, or cookies.
- [ ] No screenshots of protected content.
- [ ] Quoted source text limited to short excerpts needed to justify a legal finding.
