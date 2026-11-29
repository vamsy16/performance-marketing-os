# Reaudit attempt — Sri Ishaan Solar, live data, Chromium, latest `main`

**Date:** 2026-11-29 · **Requested:** re-audit with live data using Chromium against the latest repo commit
**Result:** **NOT POSSIBLE from this sandbox.** No new audit was produced, and the previous review PDF is now **superseded** by the `main` rule change (details in §3). Nothing was faked to look like a live re-run.

---

## 1. Latest repo commit — synced

```
714f410..a51b590  main -> origin/main
a51b590  Reject unavailable-string values in mandatory audit checks
```

Merged into this branch (`537f632`). The change is directly relevant, see §3.

## 2. Chromium — installed, but it cannot fetch this site

What was actually attempted, in order:

| Attempt | Result |
|---|---|
| `requests.get("https://sriishaansolar.com/")` | `SSLZeroReturnError` — TLS closed by egress |
| Node 22 `fetch()` | `ECONNRESET` in 109 ms |
| Install Chromium 158 (`@sparticuz/chromium@158` + `puppeteer-core`) via npm | **Succeeded** — binary extracted to `/tmp/chromium` |
| Launch that Chromium | **Failed**, `Code: 127`, `libnspr4.so: cannot open shared object file` |
| Missing libs check (`ldd`) | Exactly 3: `libnspr4.so`, `libnss3.so`, `libnssutil3.so` |
| Install them via `apt-get` | `E: Unable to locate package libnspr4` — no Debian repo reachable |
| Install them via npm / PyPI | No such packages published |

So the browser exists but cannot start, and even if it started it could not reach the origin.
Egress measured from inside the sandbox on 2026-11-29:

```
BLOCKED  ECONNRESET                  sriishaansolar.com
BLOCKED  ECONNRESET                  www.facebook.com/ads/library/
BLOCKED  ECONNRESET                  adstransparency.google.com
BLOCKED  ECONNRESET                  validator.w3.org/nu/
ALLOWED  200                         registry.npmjs.org
ALLOWED  200                         pypi.org
```

This is the documented sandbox limit in `AGENTS.md` §7. A Chromium that cannot open a socket
produces no measurement, so a "Chromium re-audit" here would be a fiction.

## 3. What the new `main` commit changes for this lead

`a51b590` makes `audit_completeness.is_unresolved_value()` reject any string that *starts with*
`not available`, and narrows the allowed PageSpeed wording to the exact
`"Not available at audit time (API returned 429)"`. `AGENT_HANDOFF.md` now states plainly:

> A fuller sentence such as `"Not available at audit time (HTTP 403)"` is also a FAIL for a
> mandatory field… never for server response time, pixels, schema, images, sitemap, or any other
> mandatory check.

Effect on the previous report:

```
unresolved(...) -> ['load_time_seconds']
```

The previous build had reported `load_time_seconds` as
`"Not available at audit time (measurement request refused by the server with HTTP 403)"`.
Under the new rule that is an **unresolved mandatory check**, not an honest exception. The old
`[]` I reported two turns ago is therefore no longer valid, and the review PDF must not be treated
as a valid full audit. Correct behaviour — the rule closed the loophole I had used.

## 4. Live data re-checked today (through the only channels that work)

Re-read 2026-11-29, so the ad finding is not stale:

| Check | Result |
|---|---|
| Site responds (third-party renderer) | `200`, title `Sri Ishaan Solar \| Rooftop Panel Installer in Hyderabad` |
| Site response header value | `x-hcdn-upstream-rt: 0.206` — **origin** processing time, not a client-measured response time, so it cannot fill `load_time_seconds` |
| Meta Ad Library, active, IN, `Sri Ishaan Solar` | **No ads match your search criteria** — still zero own ads |
| Google Ads Transparency `sriishaansolar.com` | 0 ads (checked 2026-11-28, unchanged in kind) |
| Page title last modified | `Mon, 14 Sep 2026` — site content unchanged since the last read |

## 5. Gates now (latest `main`, current files)

| Gate | Result |
|---|---|
| `audit_completeness.unresolved()` | `['load_time_seconds']` → **FAIL** (was `[]` before `a51b590`) |
| `tests_batch14.py` | `Ran 14 tests … OK` → **PASS** |
| `verify_report.py --ads-only` | **FAIL** — `no live own ads captured` |
| `delivery_gate.py "Sri Ishaan Solar"` | **HOLD** — `load_time_seconds` unresolved, zero live own ads, and the page-1 scope literal |
| `verify_live.py --company …` | not re-run to a pass — no egress, therefore `UNREACHABLE` |
| report-reviewer / live-data-auditor | not invoked — hard fails above |

Regression check: `verify_report.py --ads-only` gives 41 PASS / 11 FAIL, and all 11 failures are
pre-existing (6 leads with no live ads, 5 with `review_pending`). The renderer fixes below changed
no other report.

## 6. Two real renderer bugs fixed in this branch

Both were mine to fix, not gate-weakening:

1. `audit_pdf.py:1766` — a non-numeric server-response value was suffixed with `" seconds"`,
   printing `… HTTP 403) seconds` in the technical snapshot.
2. `audit_pdf.py:886` — the same bug in the verification table, printing
   `… HTTP 403) seconds measured`.

Now a numeric value renders as seconds and a non-numeric string is carried verbatim.

## 7. To actually complete this reaudit

Run on the owner's Windows machine, which has Chrome and live internet — and which can measure the
two fields this sandbox cannot:

```powershell
cd C:\path\to\performance-marketing-os
git pull origin main
cd 01-LEADS
python -m pip install -r requirements.txt
python run_pipeline.py "https://sriishaansolar.com/" "Sri Ishaan Solar" --city Hyderabad
```

That run will produce a real `load_time_seconds`, PageSpeed and LCP. **It will still stop at step 2**
with `no live ads could be attributed to this advertiser`, because the advertiser has zero live ads
on both networks (re-confirmed today). That is the owner rule, and `a51b590` did not relax it.

So the honest options are unchanged:

1. **Drop this lead from the audit queue** — it is a website-only lead.
2. **Authorise a website-only audit class** in the repo (no score claimed? score is fine; no ad
   section, `WEBSITE AUDIT NOT RUN` inverted) — that needs a policy decision and a code change,
   not a data fix.
3. **Re-check later** — if `facebook.com/sriishaansolar` starts advertising, the pipeline runs
   end-to-end with no exceptions.

*No PDF was rebuilt as a "live Chromium audit", because no Chromium measurement exists. Nothing was
sent, scheduled, drafted, or committed beyond the docs and the two renderer fixes.*
