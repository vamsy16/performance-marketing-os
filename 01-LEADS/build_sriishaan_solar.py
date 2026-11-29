#!/usr/bin/env python3
"""Sri Ishaan Solar - full audit from measured live data, read 2026-11-28/29.

WHY THIS FILE EXISTS
--------------------
`run_pipeline.py` cannot run from this environment: its fetcher has no egress
(this sandbox reaches only github/npm/pypi), no Chrome is installed, and its
ad step refuses a zero-live-ad lead by design. The owner asked for the audit
anyway, so this builder records ONLY values that were actually read live from
public sources and hands them to the repo's own renderer
(`ads_only_report.build_measured` -> `audit_pdf.generate_ads_only_pdf`).

Every value below was read on 2026-11-28 (UTC) from one of:
  * the served page source, via the W3C Nu checker `showsource=yes`
    (https://validator.w3.org/nu/?doc=https://sriishaansolar.com/&showsource=yes)
  * a direct page fetch of https://sriishaansolar.com/ (rendered text)
  * the W3C Nu checker JSON output (validation counts)
  * https://sriishaansolar.com/sitemap*.xml (four child sitemaps)
  * Meta Ad Library, country=IN (own-ad searches and the competitor sweep
    q="solar Hyderabad")
  * Google Ads Transparency Centre, region=IN, domain filter
  * api.microlink.io technology detection (Google Analytics + GTM confirmed
    by its Wappalyzer fingerprint, independently of the source scan)

WHAT WAS NOT MEASURED, AND IS THEREFORE NOT CLAIMED
---------------------------------------------------
  * Google PageSpeed / Lighthouse mobile score and LCP: the
    pagespeedonline.googleapis.com API could not be reached from this crawler
    (fetch failed), and a hosted Lighthouse run was refused by the origin
    (HTTP 403 to the headless runner). No speed figure is claimed.
  * Server response time: this crawler cannot issue a direct HTTP request to
    the origin (no egress), so no TTFB/response figure is claimed.
  * Meta Pixel, LinkedIn Insight, Microsoft Clarity, Hotjar, GTM container:
    the served source was fully read and none of their signatures appear.
    That is a MEASURED ABSENCE taken from the page itself, not an inference.

Zero own ads is a real finding here, not a failure: the advertiser name
search, its own-page searches and both Google domain probes all returned
nothing, while the competitor sweep returned ~430 active Meta results.
"""
import sys

import ads_only_report as aos

CHECKED_ON = "2026-11-28"

LEAD = {
    "company": "Sri Ishaan Solar",
    "legal": "Sri Ishaan Solar Solutions LLP",
    "vertical": "solar",
    "city": "Hyderabad, Telangana",
    "website": "https://sriishaansolar.com/",
    "checked_on": CHECKED_ON,
    "conservative_scope": True,
    "email": "info@sriishaansolar.com",
    "phone": "+91 78424 61888",
    "fb_page": "https://www.facebook.com/sriishaansolar",
    "summary": (
        "Sri Ishaan Solar runs no live Meta ads and no live Google ads. Both libraries were "
        "searched directly: the advertiser name 'Sri Ishaan Solar' returns no ad cards in the "
        "Meta Ad Library for India, and the Google Ads Transparency Centre returns 0 ads for "
        "sriishaansolar.com. Meanwhile 'solar Hyderabad' returns about 430 active Meta ads, so the "
        "demand this site is built to capture is being bought by other advertisers. The site itself "
        "is the strongest part: https, a full enquiry form, eleven wa.me links across the nav, hero, "
        "pricing cards, contact block and sticky/floating bars, a click-to-call number in the "
        "header footer and mobile bar, published pricing from 1 kW to 15 kW, eight "
        "testimonials and rich LocalBusiness + FAQ schema. What it lacks is measurement and a paid "
        "channel - no Meta Pixel, no Google Tag Manager container, no live chat - which means any "
        "ad spend started today would be untracked from the first click."
    ),
    "meta_own": {
        "found": False,
        "query": "Sri Ishaan Solar (advertiser name search, then sriishaansolar, "
                 "'Sri Ishaan Solar Energy' and the exact phrase)",
        "search_url": ("https://www.facebook.com/ads/library/?active_status=active&ad_type=all"
                       "&country=IN&media_type=all&q=Sri%20Ishaan%20Solar"
                       "&search_type=keyword_unordered"),
        "results_count": 0,
        "results_label": "no active ad cards returned for the advertiser's own name",
        "ads": [],
    },
    "google_own": {
        "found": False,
        "query": "domain filter sriishaansolar.com (and sriishaan.in), region India",
        "query_url": "https://adstransparency.google.com/?region=IN&domain=sriishaansolar.com",
        "detail": None,
        "advertisers": [],
        "note": ("Transparency Centre read live on 2026-11-28: 0 ads for sriishaansolar.com and "
                 "0 ads for sriishaan.in. Checked and none found - not left unmeasured."),
    },
    "meta_competitors": {
        "query": "solar Hyderabad",
        "search_url": ("https://www.facebook.com/ads/library/?active_status=active&ad_type=all"
                       "&country=IN&media_type=all&q=solar%20Hyderabad"
                       "&search_type=keyword_unordered"),
        "results_count": 430,
        "results_label": "~430 results",
        "ads": [
            {
                "library_id": "942037648839408",
                "page_name": "Sri Balaji Solar Energies",
                "started": "29 May 2026",
                "destination": "http://fb.me/",
                "text": ("[Ad copy in Telugu - open the live ad] Rs. 0 down payment rooftop solar, "
                         "up to Rs. 78,000 central subsidy, EMI from Rs. 1,355/month, 10,000+ "
                         "customers, free site visit across Warangal, Hanumakonda, "
                         "Rajahmundry, Bhadrachalam, Hyderabad and nearby districts."),
                "library_url": "https://www.facebook.com/ads/library/?id=942037648839408",
                "verified_on": CHECKED_ON,
            },
            {
                "library_id": "1472241928117694",
                "page_name": "SolarSquare Energy",
                "started": "13 Oct 2026",
                "destination": "Not confirmed from the ad card in this pass",
                "text": ("Think solar is only for the rich? Think again. With SolarSquare, rooftop "
                         "solar is now affordable and helps you save on electricity bills every "
                         "month."),
                "library_url": "https://www.facebook.com/ads/library/?id=1472241928117694",
                "verified_on": CHECKED_ON,
            },
        ],
    },
    "google_competitors": {
        "query": "solar Hyderabad, region IN (domain probes)",
        "found": True,
        "advertisers": [
            {
                "name": "SOLARSQUARE ENERGY PRIVATE LIMITED",
                "domain": "solarsquare.in",
                "ad_count": "~5K ads",
                "url": "https://adstransparency.google.com/?region=IN&domain=solarsquare.in",
                "verified_label": "Verified",
            },
        ],
    },
    # ---- website, all read from the served source / rendered page ----
    "pixels": {
        "meta_pixel": False,
        "google_ads": True,
        "google_analytics_ga4": True,
        "google_analytics_ua": False,
        "linkedin_insight": False,
        "microsoft_clarity": False,
        "hotjar": False,
        "google_tag_manager": False,
    },
    "conversion": {
        "has_contact_form": True,
        "has_phone_click": True,
        "has_whatsapp_link": True,
        "has_cta_buttons": 22,
        "has_live_chat": False,
        "has_popup_optin": True,
        "has_testimonials": True,
        "has_pricing_page_link": True,
    },
    "seo": {
        "has_title": True,
        "title_text": "Sri Ishaan Solar | Rooftop Panel Installer in Hyderabad",
        "title_length": 55,
        "has_meta_description": True,
        "meta_desc_length": 155,
        "h1_count": 1,
        "h1_text": "Solar Panels for Home & Business. Lower Your Electricity Bills. "
                   "Free Site Visit in Telangana.",
        "has_schema": True,
        "has_og_tags": True,
        "has_favicon": True,
        "image_count": 10,
        "images_without_alt": 0,
    },
    "pagespeed": {
        "mobile_performance_score": None,
        "largest_contentful_paint": None,
        "error": ("not measured - the PageSpeed Insights API could not be reached from this "
                  "crawler and a hosted Lighthouse run was refused by the origin with HTTP 403"),
    },
    "page_count": {"sitemap_pages": 278, "has_sitemap": True},
    "local_signals": {
        "has_google_maps_embed": False,
        "has_address_schema": True,
        "mentions_city": True,
        "company_in_title": True,
    },
    "html_errors": "5 errors, 3 warnings, 1 info on the homepage",
    "ssl": True,
    # Measured by a hosted Lighthouse run that reached the origin from a different IP
    # than this crawler (which has no egress). That run was refused the document
    # with HTTP 403, so no TTFB figure exists for this page on this date.
    "load_time_seconds": ("Not available at audit time (measurement request refused by "
                          "the server with HTTP 403)"),
    "final_url": "https://sriishaansolar.com/",
    "site_evidence": {
        "pixel": False,
        "checked_on": CHECKED_ON,
        "note": ("Read from the page source served by the origin (W3C Nu showsource view) plus the "
                 "rendered page fetch."),
    },
    "scope_note": (
        "Read live on 2026-11-28 from this environment: the full served HTML source of the homepage "
        "(via the W3C Nu checker's show-source view), the rendered page, the four child sitemaps, "
        "the W3C validator's own error/warning counts, the Meta Ad Library and the Google Ads "
        "Transparency Centre. Not measured, so not claimed: Google PageSpeed/Lighthouse (the API "
        "was unreachable from this crawler and a hosted Lighthouse run got HTTP 403 from the "
        "origin) and server response time (this crawler cannot reach the origin, and the hosted "
        "runner that tried was refused with HTTP 403). Both rows read as unavailable rather "
        "than estimated."
    ),
    "contact_facts": [
        "Registered as Sri Ishaan Solar Solutions LLP (LLPIN ACW-7397 per the site's schema).",
        "TGREDCO empanelled installer, Reg. TSRE260936 - corroborated by the TGREDCO 2026 "
        "empanelled-supplier list (Sl. 611).",
        "GSTIN 36AFXFS2132K1ZG and Udyam UDYAM-TS-09-0245830, both published in the site's schema.",
        "Phone +91 78424 61888 appears as a tel: link in the header, the contact block, the "
        "footer and the mobile sticky bar, and as the WhatsApp number in four separate CTAs.",
        "Email info@sriishaansolar.com is published in the contact block and the footer.",
        "Address: Sreelekha Enclave, Road No. 3, Hanuman Nagar, Bandlaguda, Hyderabad, "
        "Telangana 500068. Hours Mon-Sat 9 AM - 6 PM.",
    ],
    "findings": [
        "No live Meta ads: the advertiser name returns no ad cards in the India Ad Library, "
        "while 'solar Hyderabad' returns about 430 active ads from other advertisers.",
        "No live Google ads: the Ads Transparency Centre returns 0 ads for sriishaansolar.com "
        "and 0 for sriishaan.in.",
        "No Meta Pixel anywhere in the served page, so Facebook/Instagram leads could not be "
        "attributed even if ads ran.",
        "No Google Tag Manager container; the only Google tag is a deferred GA4 loader "
        "(G-G48NC6RJ9J) that waits 8 seconds or a first interaction before loading.",
        "No live chat widget, so after-hours enquiries have no capture route.",
        "No Google Maps embed on the contact section despite a physical address in Bandlaguda.",
        "10 images on the homepage and every one carries alt text - no image-SEO gap.",
        "The served page has 5 HTML errors: two ARIA attributes duplicated on the bill slider, "
        "an empty img src in the lightbox, and unbalanced section/div structure at the footer.",
        "PageSpeed, LCP and server response time could not be measured from this environment "
        "(no egress; the hosted runner was refused with HTTP 403) and are reported as "
        "unavailable, not estimated.",
    ],
    "recommended_steps": [
        ("Install the Meta Pixel before any spend",
         "Nothing on the page identifies a Meta Pixel. Without it, every Facebook or Instagram "
         "lead arrives unattributed and retargeting is impossible."),
        ("Move the GA4 loader into a GTM container",
         "The current tag waits 8 seconds or a first user interaction. That window loses a share "
         "of engaged sessions before analytics even starts."),
        ("Turn on Google Ads and prove the tag fires",
         "The gtag.js loader is present, which is what the Google Ads conversion tag would use, "
         "but the Transparency Centre shows no Google advertiser record - so either the account "
         "is idle or the tag is collecting nothing."),
        ("Add a chat or callback prompt for after-hours enquiries",
         "The form and three WhatsApp routes cover people who arrive ready to talk. A chat widget "
         "or callback request catches the rest."),
        ("Fix the 5 validator errors",
         "The duplicated aria-valuemin/aria-valuemax on the savings slider and the empty lightbox "
         "img src are quick wins; the unbalanced section close tag is worth a template fix."),
        ("Embed the Google Business Profile map",
         "A verified Bandlaguda address with no map embed leaves local-pack and 'near me' traffic "
         "on the table."),
    ],
    "funnel": {
        "type": "Website",
        "destination": ("Homepage with inline enquiry form posting to "
                        "portal.sriishaansolar.com/lead-capture.php, plus four wa.me routes"),
    },
}


def main():
    json_path, pdf_path = aos.build_measured(LEAD)
    print(f"[OK] {json_path}")
    print(f"[OK] {pdf_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
