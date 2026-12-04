# Source inventory and permission register

Living record for PRD §3: every candidate, its access reality at the time it was probed, its
permission status, and the next action. Update the *last reviewed* column when a source is
re-probed; never delete a row (PRD §7 takedown is recorded, not erased).

Gate standard: PRD §7 — terms and robots reviewed, permission requested or recorded. An explicit
prohibition is a hard stop; an access control that only a browser can pass is treated as one too,
because passing it means impersonating a human client.

Legend: `GO` / `GO WITH CONDITIONS` / `DEFER` / `NO-GO` / `NOT ASSESSED`.

## Core sources (PRD §3)

| # | Source | Host | robots.txt | Page probe | Verdict | Permission | Last reviewed | Assessment |
| - | ------ | ---- | ---------- | ---------- | ------- | ---------- | ------------- | ---------- |
| 1 | KBank | `www.kasikornbank.com` | `403` (Akamai) | `403` Akamai "Access Denied", curl and real Chrome | `NO-GO` | Not requested — blocked at the edge | 2026-12-04 | [kbank](assessments/2026-12-04_kbank.md) |
| 2 | BAM | `www.bam.co.th` | `200` — `Allow: /`, `/api/` disallowed | `200`; `/th/npa` 1.1 MB with province counts, `/th/search` is a client-rendered shell | `DEFER` — L4 target | Request pending | 2026-12-04 | [bam](assessments/2026-12-04_bam.md) |
| 3 | Bangkok Bank | `www.bangkokbank.com` | connection error | connection error | `NOT ASSESSED` | — | 2026-12-04 | — |
| 4 | GHB Home Center | `www.ghbhomecenter.com` | Incapsula bot page | Incapsula bot page (959 B), both paths | `NO-GO` (blocked) | — | 2026-12-04 | — |
| 5 | Krungthai | `www.krungthai.com` | `403` | `302` → same URL, "Loading" SPA shell | `NOT ASSESSED` | — | 2026-12-04 | — |
| 6 | GSB NPA | `npa-assets.gsb.or.th` | `404` (no policy); parent host allows all but `/gsb-backoffice/` | `200` — JSON payload in SSR, 4,343 assets, 42 fields, `page_size=50` honoured | **`GO`** | Request pending | 2026-12-04 | [gsb](assessments/2026-12-04_gsb.md) |
| 7 | KKP Propify | `kkppropify.kkpfg.com` | `200` — Cloudflare managed block plus `Allow: /` for `*`, with `/_next/`, `/api/` disallowed | `200`, 196 KB shell with 59 API references | `NOT ASSESSED` | — | 2026-12-04 | — |
| 8 | Krungsri Property | `www.krungsriproperty.com` | `200` — allows all except attachments, media, `/*.pdf` | `200`, 758 KB | `NOT ASSESSED` | — | 2026-12-04 | — |
| 9 | SCB Home | `asset.home.scb` | `200` — empty rule set, sitemap only | `200`, 136 KB, tabbed asset UI plus request forms | `NOT ASSESSED` | — | 2026-12-04 | — |

## Tier-1 candidates (PRD §3.1)

| # | Source | Host | robots.txt | Page probe | Verdict | Permission | Last reviewed | Assessment |
| - | ------ | ---- | ---------- | ---------- | ------- | ---------- | ------------- | ---------- |
| 10 | ttb / PAMCO | `property.pamco.co.th` | `404` | `404` for a research UA, `200` for a Chrome UA — User-Agent allowlist | `NO-GO` | Not requested | 2026-12-04 | [pamco](assessments/2026-12-04_pamco.md) |
| 11 | UOB | `ereport.uob.co.th` | `404` on the app host; corporate host `Disallow: /uobproperties/` | `200`, 82 KB, 97 assets, stateless detail pages | `NO-GO` | Not requested — prohibited | 2026-12-04 | [uob](assessments/2026-12-04_uob.md) |
| 12 | SAM | `www.sam.or.th` | `404` | `200` — server-rendered, `ผลการค้นหา 5,161 รายการ`, POST form to `page_list.php`, status per asset (`ซื้อตรง` / `ประมูล` / `รอประกาศราคา`) | `DEFER` — strongest L4 candidate | Request pending | 2026-12-04 | — |

## What the probes actually measured

One `GET` per URL with `User-Agent: thai-npa-aggregator-research/0.1`, at most one request per
second per host, on 2026-12-04 between 23:03 and 23:19 (+07:00):

| Host | robots | landing page | bytes |
| ---- | ------ | ------------ | ----- |
| `www.kasikornbank.com` | 403 | 403 | 394 |
| `www.bam.co.th` | 200 | 200 | 1,124,063 |
| `www.bangkokbank.com` | error | error | 44 |
| `www.ghbhomecenter.com` | 200 (Incapsula) | 200 (Incapsula) | 959 |
| `www.krungthai.com` | 403 | 302 | 120 |
| `npa-assets.gsb.or.th` | 404 | 200 | 247,029 |
| `kkppropify.kkpfg.com` | 200 | 200 | 196,400 |
| `www.krungsriproperty.com` | 200 | 200 | 758,392 |
| `asset.home.scb` | 200 | 200 | 136,701 |
| `property.pamco.co.th` | 404 | 404 | 2,628 |
| `ereport.uob.co.th` | 404 | 200 | 82,144 |
| `www.sam.or.th` | 404 | 200 | 92,579 |

## Outreach queue

No source has written permission yet. Draft one request per source, send from the owner's address,
and record the reply date here:

| Source | Recipient guess | Sent | Reply | Outcome |
| ------ | --------------- | ---- | ----- | ------- |
| GSB | `contact center` / NPA sales unit | — | — | — |
| BAM | `marketing` / NPA sales unit | — | — | — |
| SAM | NPA sales unit | — | — | — |

## Retest notes

Two probes are inconclusive rather than negative and should be retried before being written off:

- **Bangkok Bank** — connection error at the TLS level, not an HTTP refusal; likely a broken
  handshake from `urllib`, not a block.
- **Krungthai** — 302 to the same URL with a "Loading" shell; the listings may be behind a
  client-side route that a plain GET cannot see.
