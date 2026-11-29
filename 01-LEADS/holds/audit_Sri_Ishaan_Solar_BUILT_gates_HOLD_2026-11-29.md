# Sri Ishaan Solar — full audit built, gates report HOLD (zero own live ads)

**Lead:** Sri Ishaan Solar (Sri Ishaan Solar Solutions LLP) · https://sriishaansolar.com/ · Hyderabad, Telangana
**Built:** 2026-11-28/29 · **Reviewer:** Vamsi (owner) — this PDF is for your review, not a client send.

| Item | Value |
|---|---|
| PDF | `02-OUTREACH/ads_only_pdfs/audit_Sri_Ishaan_Solar.pdf` (5 pages, 24 KB) |
| JSON (source of truth) | `01-LEADS/ads_only_results/audit_Sri_Ishaan_Solar.json` |
| Builder | `01-LEADS/build_sriishaan_solar.py` (measured-data → repo renderer) |
| Website score | **8/100** (lower is better) — 2 issues, 6 wins |
| Own live ads captured | **0** (Meta 0, Google 0) |
| Competitor ads shown | Meta ~430 matched "solar Hyderabad"; Google ~5K on solarsquare.in |

---

## Why this could not go through `run_pipeline.py`

`run_pipeline.py` was attempted first and exited 1 at step 1: this environment has no egress to
the lead's site (Python TLS is closed; only github/npm/pypi reachable), no Chrome, and no
playwright. Per `AGENT_HANDOFF.md` §0 that is a stop-and-report-HELD condition, which is what the
first response did.

You then asked for the audit anyway. The live reads were therefore done through the channels that
*do* reach the public web from here (the page-fetch tools, the W3C Nu checker's `showsource=yes`
view, the sitemaps, the Meta Ad Library and the Google Ads Transparency Centre), and the result is
rendered by the repo's own engine — `ads_only_report.build_measured()` →
`audit_pdf.generate_ads_only_pdf()`. No PDF was hand-rolled, no number was estimated.

## Gate results — verbatim

| Gate | Command | Result |
|---|---|---|
| Completeness | `audit_completeness.unresolved()` | `[]` — **PASS**, every mandatory website check resolved |
| Unit tests | `tests_batch14.py` | `Ran 14 tests ... OK` — **PASS** |
| Structural | `verify_report.py --ads-only` | `FAIL — JSON: no live own ads captured` |
| Delivery | `delivery_gate.py "Sri Ishaan Solar"` | **HOLD** (3 reasons below) |
| Live re-check | `verify_live.py --company "Sri Ishaan Solar"` | `UNREACHABLE 1` — site facts not re-verified (no egress) |
| Agents | report-reviewer / live-data-auditor | not invoked — the gates above already fail |

Delivery-gate reasons:

1. `structure: JSON: no live own ads captured — nothing to audit, no PDF allowed`
2. `hold: zero live own ads — this lead must not get a PDF`
3. `hold: PDF contains 'Not Checked In This Pass' in a full audit`

On (3): the phrase is not an unfilled check. It comes from the renderer's own `_unmeasured_line()`
scope sentence on page 1, which names the two rows that genuinely could not be measured. Both rows
are now correctly reported:

- **Server response time** → `Not available at audit time (measurement request refused by the server with HTTP 403)`
- **Mobile page speed / LCP** → `Not available at audit time (PageSpeed API unreachable from this crawler; hosted Lighthouse run refused with HTTP 403)`

The literal is in the repo's generic scope wording, not in a data row. Changing it would mean editing
the shared renderer, which would alter every existing report, so it was left alone. The gate is doing
its job: it does not know you asked for a zero-ad audit.

## What the PDF actually contains (all read live on 2026-11-28)

**Website — measured:**
- HTTPS yes; final URL `https://sriishaansolar.com/`
- Title `Sri Ishaan Solar | Rooftop Panel Installer in Hyderabad` (55 chars); meta description 155 chars; **1** H1; OG tags present; favicon present
- Schema present: WebSite, LocalBusiness, Organization (LLPIN ACW-7397, GSTIN 36AFXFS2132K1ZG, Udyam UDYAM-TS-09-0245830, TGREDCO TSRE260936), ItemList of 8 services, 5 Products with prices, FAQPage
- **10 images, 0 without alt text** (counted across the full served source)
- Sitemap: 4 child sitemaps, **278 URLs**
- Tracking: GA4 **yes** (`G-G48NC6RJ9J`, deferred 8 s / first interaction), Google Ads tag **yes** (gtag.js loader) — and Wappalyzer independently detects *Google Analytics* + *Google Tag Manager*
- Tracking missing: **Meta Pixel no**, GTM container no (`gtm.js`/`GTM-` absent from source), UA no, LinkedIn no, Clarity no, Hotjar no
- Conversion: form yes (posts to `portal.sriishaansolar.com/lead-capture.php`), tel: yes, WhatsApp yes (**11** wa.me links), CTAs **22**, live chat **no**, popup/overlay yes, testimonials yes (8 cards), pricing yes (1–15 kW table)
- Local: Google Maps embed **no**, address schema yes, city mentioned yes, company in title yes
- W3C validator: **5 errors, 3 warnings, 1 info** (duplicate `aria-valuemin`/`aria-valuemax` on the bill slider, empty lightbox `img src`, unbalanced `section`/`div` at the footer)

**Ads — measured:**
- Meta own: `Sri Ishaan Solar`, `sriishaansolar`, `Sri Ishaan Solar Energy`, exact phrase → **no ad cards**. The `Ishaan Solar` keyword returns ~7 unrelated ads (top card: *Pabitra Adhikary*, ID 1353712106549568, inactive) — no misattribution made.
- Google own: `sriishaansolar.com` → 0 ads; `sriishaan.in` → 0 ads.
- Competitors: Meta "solar Hyderabad" ~430 active; sample cards for *Sri Balaji Solar Energies* (ID 942037648839408, running since 29 May 2026) and *SolarSquare Energy* (ID 1472241928117694, since 13 Oct 2026), each with a working Library link. Google: `solarsquare.in` ~5K ads, verified advertiser.

**Not measured, stated as such:** PageSpeed mobile score, LCP, server response time. No speed number is invented anywhere in the PDF.

## What is still needed for a sendable report

1. **A decision on the owner rule.** This advertiser runs zero live ads on both networks, so
   `run_pipeline.py` and `delivery_gate.py` will keep refusing it. Either drop it as a website-only
   lead, or explicitly authorise a zero-ad audit (then the two zero-ad checks need a documented
   exception, which is a repo-policy change, not a data fix).
2. **Re-run on your Windows machine** if you want the gate-green version — Chrome plus live internet
   there will also supply PageSpeed/LCP and server response time, which removes the last two
   unavailable rows:
   ```powershell
   cd 01-LEADS
   python run_pipeline.py "https://sriishaansolar.com/" "Sri Ishaan Solar" --city Hyderabad
   ```
   It will still stop at the ad step for the reason in (1).

## Files

- `02-OUTREACH/ads_only_pdfs/audit_Sri_Ishaan_Solar.pdf` — the review copy
- `01-LEADS/ads_only_results/audit_Sri_Ishaan_Solar.json` — every value with its provenance
- `01-LEADS/build_sriishaan_solar.py` — the builder, annotated with the source of each figure
- `01-LEADS/audit_pdf.py` — one-line renderer fix: a non-numeric server-response value is no longer
  suffixed with " seconds" (it previously printed `... HTTP 403) seconds`)

*Nothing was sent, scheduled, or drafted. No commit was made.*
