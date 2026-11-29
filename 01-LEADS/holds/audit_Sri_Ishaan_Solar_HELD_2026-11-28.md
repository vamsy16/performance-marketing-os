# HELD — Sri Ishaan Solar · Full Ads Audit

**Lead:** Sri Ishaan Solar (legal name on site: Sri Ishaan Solar Solutions LLP)
**Website:** https://sriishaansolar.com/ · **City:** Hyderabad, Telangana
**Run date:** 2026-11-28 · **Status:** **HELD — no PDF produced**

Per `AGENT_HANDOFF.md` §0: *"If Chrome, the website, Meta Ad Library, Google Transparency, or W3C cannot be reached, stop and say so. Never build an 'internal draft' PDF."* This audit is held on **two independent grounds** below. No JSON, no PDF, no draft, no email was created.

---

## 1. Dedup check — CLEAR (this part passed)

| Check | Result |
|---|---|
| `01-LEADS/leads.csv` for "Ishaan" | Not present |
| `audit_*.json` / `audit_*.pdf` in `ads_only_results/`, `audit_results/`, `ads_only_pdfs/`, `audit_pdfs/` | None |
| Gmail (all mail incl. spam + trash) for `sriishaansolar.com` / `info@sriishaansolar.com` | 0 messages, search scope complete |
| Branch / base sync | `arena/03e63e32-performance-marketing-os` = `origin/main` @ `714f410`, working tree clean apart from the 10-lead files |

Lead is eligible to audit. Nothing was already audited or emailed.

---

## 2. Ground 1 — Environment cannot reach the live sources (pipeline exit 1)

`python run_pipeline.py "https://sriishaansolar.com/" "Sri Ishaan Solar" --city Hyderabad` → **exit code 1**, verbatim:

```
[1/3] Auditing website: https://sriishaansolar.com/
[1/8] Fetching website...
  ERROR: HTTPSConnectionPool(host='sriishaansolar.com', port=443): Max retries exceeded with url: /
    (Caused by SSLError(SSLZeroReturnError(6, 'TLS/SSL connection has been closed (EOF) (_ssl.c:992)')))
  Website audit error: ...
  ERROR: no live website data was read. No PDF was generated.
```

Reachability probe from this host:

| Target | Result |
|---|---|
| `https://sriishaansolar.com/` | TLS handshake closed by egress (`SSL_ERROR_SYSCALL`) |
| `https://www.facebook.com/ads/library/` | same TLS close |
| `https://adstransparency.google.com/` | same TLS close |
| `https://validator.w3.org/nu/…showsource=yes` | same TLS close |
| `https://www.googleapis.com/pagespeedonline/…` | same TLS close |
| `pypi.org` | reachable |

This matches `AGENTS.md` §7: the sandbox allows **only** github/npm/pypi. Chrome is not installed and `playwright` is unavailable, so the ad-library JS paths cannot run either. A Python TLS-impersonation workaround was considered and **rejected** — it would hand-measure the site and hand-build the report, which the contract forbids.

## 3. Ground 2 — Zero live ads attributable (owner rule: no ads → no audit)

Live ad research was still completed through a page reader that does reach Meta/Google, to give you the real answer:

**Meta Ad Library, country IN:**

| Query | Result |
|---|---|
| keyword `Sri Ishaan Solar` (all ads) | **No ads match your search criteria** |
| keyword `sriishaansolar` | No ads |
| keyword `Sri Ishaan Solar Energy` (active) | No ads |
| exact phrase `"Sri Ishaan Solar"` | No ads |
| keyword `Ishaan Solar` | **~7 results — all unrelated.** Top card is *Pabitra Adhikary* (Library ID 1353712106549568, inactive, ran Oct 30 – Nov 2 2025). Zero own ads → classic misattribution trap avoided |
| Page `facebook.com/sriishaansolar/` (from the site's own JSON-LD `sameAs`) | Not readable without login — no ad data obtainable |

**Google Ads Transparency Center (region IN):**
- `domain=sriishaansolar.com` → **0 ads**, "No ads found"
- `domain=sriishaan.in` (alternate domain probe) → 0 ads

So: **0 own live Meta ads, 0 own live Google ads.** `run_pipeline.py` refuses this case by design — *"no live ads could be attributed to this advertiser. A zero-live-ad lead gets no audit PDF (owner rule)."*

---

## 4. Gate results (reported per your instructions)

| Step | Command | Result |
|---|---|---|
| Pipeline | `run_pipeline.py` | **exit 1 — FAIL (held)** |
| Completeness | `audit_completeness.unresolved(...)` | **not runnable** — no `audit_Sri_Ishaan_Solar.json` exists |
| Gate 1 | `tests_batch14.py` | **not run** — nothing to verify; would not validate a non-existent report |
| Gate 2 | `verify_report.py "Sri Ishaan Solar"` | **not run** — no report |
| Gate 3 | `delivery_gate.py "Sri Ishaan Solar"` | **not run** — no report |
| Gate 4 | `verify_live.py --company "Sri Ishaan Solar"` | **not run** — no report |
| Agent | report-reviewer | **not invoked** — no report to review |
| Agent | live-data-auditor | **not invoked** — no report to verify |

Every "not run" is because there is no report. None of them is a pass.

---

## 5. What WAS genuinely read live (usable reference, not a report)

Read on 2026-11-28 via page reader — homepage, all 3 chunks:

- Title: `Sri Ishaan Solar | Rooftop Panel Installer in Hyderabad`; OG image `images/og-preview.jpg`
- JSON-LD: `"legalName":"Sri Ishaan Solar Solutions LLP"`, `sameAs` → `wa.me/917842461888`, `facebook.com/sriishaansolar`, `instagram.com/sriishaansolar`, `youtube.com/@SriishaanSolar`, JustDial listing
- Hero claims: TGREDCO Reg. **TSRE260936**, GSTIN **36AFXFS2132K1ZG**, since 2017, "100+ projects, 500+ kW"
- Phone **+91 78424 61888** (`tel:` + WhatsApp CTA, repeated 6×); email **info@sriishaansolar.com**
- Address: Sreelekha Enclave, Road No. 3, Hanuman Nagar, Bandlaguda, Hyderabad, Telangana 500068; Mon–Sat 9 AM–6 PM
- Conversion elements observed: enquiry form ("Get Your Free Quote", 5 fields, "Installation Type" select), click-to-call, 3 WhatsApp CTAs, pricing tiers (3/5/10/15 kW with ₹ and EMI), 8 testimonials, Google review link, referral page
- Content scale: city pages for 11 Telangana cities + 12 AP cities, blog, 3 calculators, subsidy guide
- Third-party corroboration: TGREDCO 2026 empanelled-supplier PDF lists "M/s. Sri Ishaan Solar Solutions LLP", Reg 611 / TSRE260936, contact Abhilash Reddy Kandala 7842461888, `sriishaansolar@gmail.com`

Because this data was read by a page reader rather than the pipeline's own fetcher, it **cannot** be promoted into a PDF: the contract requires `run_pipeline.py` output only, with pixel/GA4/GTM/schema/image-alt counts read from raw source, `load_time_seconds`, and W3C `html_errors` counts — none of which this channel can produce.

---

## 6. To clear the hold — run on the owner's Windows machine

```powershell
cd C:\path\to\performance-marketing-os
git pull origin main
cd 01-LEADS
python run_pipeline.py "https://sriishaansolar.com/" "Sri Ishaan Solar" --city Hyderabad
```

Then the gates, in order:

```powershell
python tests_batch14.py
python verify_report.py "Sri Ishaan Solar"
python delivery_gate.py "Sri Ishaan Solar"
python verify_live.py --company "Sri Ishaan Solar" --timeout 25 --retries 2
```

**Expect the ad step to stop the pipeline anyway.** On the live data read today this advertiser runs **no Meta and no Google ads**, and the owner rule is explicit: a zero-live-ad lead gets no audit PDF and no outreach. Two honest options:

1. **Drop it from the audit queue** and keep it as a website-only lead for a manual pitch, or
2. **Re-check ad activity later** (their page `facebook.com/sriishaansolar` may start running ads) and audit then.

---

*No PDF, no draft, no email, no commit. Nothing was sent or scheduled.*
