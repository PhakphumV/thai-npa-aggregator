# ADR-0001 — Select the first source for L0 ingestion

- **Status:** Accepted
- **Date:** 2026-12-04
- **Issue:** #23
- **Supersedes:** —

---

## Context

Deliverable 2 builds the first vertical slice of the pipeline: one source, raw CSV out (L0), then
canonical `assets.csv` (L1). Everything downstream — the adapter interface, the normalization
contract, the bundle — is easier to get right against a source whose structure is boring.

PRD §10 sets the selection rule: *"pick by structure, not size. Prefer one that exposes a JSON
endpoint or a downloadable file."* PRD §3 lists nine core sources and §3.1 adds three candidates;
PRD §7 makes enabling a source conditional on reviewing terms and `robots.txt` and on recording a
permission request.

The three sources originally scoped for this decision (`spike` issues #20–#22) all failed:

- **UOB** publishes `Disallow: /uobproperties/` for all agents and reserves reuse in its Legal
  Notices. Hard no-go.
- **ttb/PAMCO** is live but filters on User-Agent — a research UA gets 404, a Chrome UA gets 200 on
  the identical request. Passing that means impersonating a browser.
- **KBank** answers every path, including `/robots.txt`, with an Akamai 403 from a Thai residential
  connection, in curl and in a real Chrome session.

So the decision was widened to the PRD's own source list, and every candidate was probed once with
an identifiable User-Agent at ≤ 1 request/second.

## Decision

**GSB (`npa-assets.gsb.or.th`) is the first L0 source.**

It is the only candidate that returns the complete record set as structured data, with a
server-stated total, without a browser, login, or challenge.

| Criterion | GSB result |
| --------- | ---------- |
| Structure | JSON inside the Next.js SSR payload (`__NEXT_DATA__`) — no DOM scraping |
| JavaScript needed | No |
| Volume | `asset_count = 4343` for the NPA bucket, stated by the source |
| Pagination | `page` and `page_size` query parameters, 1-based, `page_size=50` honoured, disjoint pages verified |
| Fields per row | 42, including id, type, three price fields, land area in both string and numeric form, usable area, province/district/subdistrict names |
| Robots | No policy on the source host (404); parent host allows everything but `/gsb-backoffice/` |
| Personal data | None required; deed fields present and dropped at capture |
| Coordinates | Absent — geocoding is mandatory (L3) |
| Rubric score | **81.7 / 100** |

Reconciliation is available on day one: L0's ±2% exit criterion can be computed against
`asset_count` instead of estimated.

### Supporting decisions

1. **BAM is the L4 target, not L0.** Best crawl permission of any candidate (`Allow: /`) and the
   largest inventory (≥ 11,310 across twelve provinces), but search results are rendered client-side
   and the JSON endpoint sits under `/api/`, which robots disallows. It needs a browser-based field
   inventory first, which is L4 work.
2. **SAM is the second L4 target.** Server-rendered, `ผลการค้นหา 5,161 รายการ`, and it exposes a
   per-asset sale status (`ซื้อตรง` / `ประมูล` / `รอประกาศราคา`), which GSB does not. Its auction
   fields are the reason PRD §3.1 proposes feed 1.1.0 columns; deferring that bump until SAM
   onboarding keeps v1.0.0 clean.
3. **UOB, ttb/PAMCO and KBank are excluded** until they publish permission or a feed. Their
   assessments stay in the repo as the evidence trail.
4. **Permission outreach is recorded for GSB, BAM and SAM** in
   [`../sources/source-inventory.md`](../sources/source-inventory.md). PRD §7 allows enablement on a
   recorded request, so L0 may proceed while the reply is pending; the feed stays private either way.
5. **Deed identifiers are dropped at capture**, before the raw capture is written. PRD §7 excludes
   title-deed details, and `deed_info` / `registered_no` are the only fields in the payload that sit
   in that category.

## Gate standard (resolves a prior contradiction)

The feasibility template originally said *unclear permission is a no-go*. The PRD says a source is
enabled once *"its terms of use and robots.txt are reviewed and permission is requested or
recorded."* The template has been updated to the PRD standard, with the two hard stops preserved:

| Situation | Outcome |
| --------- | ------- |
| Source explicitly prohibits (robots, terms, legal notice) | `NO-GO` — no offset |
| Content reachable only by impersonating a browser or defeating a challenge | `NO-GO` — same reason |
| No prohibition, no challenge, permission unclear | Proceed **only** with a recorded request, a private feed, and facts-only storage |

GSB falls in the third row. UOB, PAMCO, KBank and GHB fall in the first two.

## Consequences

**Positive**

- The adapter is a JSON consumer: `fetch` is one GET, `parse` is `json.loads` plus key mapping, so
  the L0/L1 boundary can be exercised before any HTML or browser work exists.
- A stated `asset_count` gives L0 a real reconciliation test rather than a guess, and gives the
  canary something to compare against.
- No Playwright in the L0 path keeps the runtime dependency list empty, which matters for the
  homelab Compose stack.

**Negative**

- **No coordinates.** GSB does not publish lat/lng, so the PRD's "≥ 90% at subdistrict precision"
  target now depends entirely on the L3 geocoder working — there is no source-coordinate fallback.
- **Count may overstate.** `asset_count` appears to include rows not returned by the unfiltered
  query; the L0 run report must reconcile collected-vs-stated and record any tolerance.
- **No lifecycle signal.** No obvious sold/unavailable flag (`xpublic`, `xtype`, `ind_flag` need
  decoding), so removal detection will have to run on "absent from a full snapshot" — which
  requires a genuinely complete crawler before it can be trusted.
- **Coverage is one bucket.** The site publishes three populations (`npa`, `npl`, `gsb`); the
  decision covers `npa` only. Whether the others belong in the canonical dataset is open.
- **Permission is requested, not granted.** If GSB declines, the pipeline loses its only source and
  the next candidate is BAM, which is materially more expensive.

## Alternatives considered

| Option | Why rejected |
| ------ | ------------ |
| KBank (PRD #1) | Akamai 403 on every path from a Thai residential IP, including `robots.txt`; passing it needs browser impersonation |
| BAM (PRD #2) | Correct that permission is explicit, wrong that structure is favourable: results are client-side and `/api/` is disallowed — deferred to L4 |
| Bangkok Bank, Krungthai | Probes inconclusive (`NOT ASSESSED`), retest queued |
| GHB | Incapsula bot wall on both `robots.txt` and the landing page |
| KKP Propify, Krungsri, SCB | Accessible and worth assessing, but not probed for structure yet; GSB already satisfies the L0 preference |
| ttb/PAMCO (PRD #10) | User-Agent allowlist; richest field set but only reachable by impersonation |
| UOB (PRD #11) | `Disallow: /uobproperties/` plus a reuse prohibition in the Legal Notices |
| SAM (PRD #12) | Strong second: server-rendered, 5,161 assets, auction status. Held for L4 because its value is the auction fields, which belong to a feed 1.1.0 bump |
| Write the ADR as a blanket no-go | Would stall L0–L8 indefinitely on a permission reply that the PRD's gate does not require before starting |

## Evidence

- [`../sources/source-inventory.md`](../sources/source-inventory.md) — every candidate, one row each, with probe results
- [`../sources/assessments/2026-12-04_gsb.md`](../sources/assessments/2026-12-04_gsb.md) — full assessment, rubric 81.7
- [`../sources/assessments/2026-12-04_bam.md`](../sources/assessments/2026-12-04_bam.md) — deferred candidate
- [`../sources/assessments/2026-12-04_kbank.md`](../sources/assessments/2026-12-04_kbank.md)
- [`../sources/assessments/2026-12-04_pamco.md`](../sources/assessments/2026-12-04_pamco.md)
- [`../sources/assessments/2026-12-04_uob.md`](../sources/assessments/2026-12-04_uob.md)

## Follow-ups

| # | Action | Owner | Where |
| - | ------ | ----- | ----- |
| 1 | Send the GSB permission request; record the reply in the inventory | Owner | inventory → outreach queue |
| 2 | Retest Bangkok Bank and Krungthai before writing them off | Agent | inventory → retest notes |
| 3 | Decode `xpublic`, `xtype`, `ind_flag` into a status mapping | #24 | source behaviour spec |
| 4 | Decide whether `npl` and `gsb` buckets join the canonical dataset | Owner | #24 / #26 |
| 5 | Keep the SAM auction columns (`sale_method`, `auction_date`) out of v1.0.0 until SAM onboarding | #26 | schema contract |
