#!/usr/bin/env python3
"""
Audit PDF Engine — Builds the client-ready audit report PDF.
Combines the website audit with live ad-library research (Meta + Google)
into a branded Smart Pursuit report, ready to send to leads.

Usage:
  python audit_pdf.py "Ksquare Energy"
  python audit_pdf.py --latest
  python audit_pdf.py path/to/audit.json
  python audit_pdf.py --all
"""

import argparse
import glob
import json
import os
import re
import sys
from datetime import datetime
from xml.sax.saxutils import escape

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    CondPageBreak,
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

BASE_DIR = os.path.dirname(__file__)
AUDIT_DIR = os.path.join(BASE_DIR, "audit_results")
OUT_DIR = os.path.join(os.path.dirname(BASE_DIR), "02-OUTREACH", "audit_pdfs")
LOGO_PATH = os.path.join(os.path.dirname(BASE_DIR), "smart pursuit logo.png")

YOUR_NAME = os.environ.get("SP_NAME", "Vamsi")
YOUR_AGENCY = os.environ.get("SP_AGENCY", "Smart Pursuit")
YOUR_PHONE = os.environ.get("SP_PHONE", "+91 70950 24220")
TAGLINE = "SOLAR GROWTH PARTNER"

# Vertical wording. The cover tagline, the closing card and the search-example
# line must not call a dental practice a solar company.
VERTICALS = {
    "solar": {"tagline": "SOLAR GROWTH PARTNER", "audience": "solar companies",
              "signature": "Solar marketing specialist", "example": "solar panel price in"},
    "dental": {"tagline": "DENTAL GROWTH PARTNER", "audience": "dental practices",
               "signature": "Dental practice marketing specialist", "example": "dental implant cost in"},
    "interiors": {"tagline": "INTERIORS GROWTH PARTNER", "audience": "interior design studios",
                  "signature": "Interior design marketing specialist",
                  "example": "interior designers in"},
}
_V = {"solar": VERTICALS["solar"]}


def vertical_of(audit):
    return (audit or {}).get("vertical") if isinstance((audit or {}).get("vertical"), dict) else \
        VERTICALS.get(((audit or {}).get("vertical") or "solar"), VERTICALS["solar"])


def set_vertical(key):
    """Pick the wording for the page furniture (the canvas header is drawn late)."""
    _V["solar"] = VERTICALS.get((key or "solar"), VERTICALS["solar"])

PAGE_W, PAGE_H = A4
MARGIN = 16 * mm
CONTENT_W = PAGE_W - 2 * MARGIN

NAVY = colors.HexColor("#0E2A47")
DEEP = colors.HexColor("#16406E")
AMBER = colors.HexColor("#F5A524")
GREEN = colors.HexColor("#137333")
RED = colors.HexColor("#C5221F")
GREY = colors.HexColor("#5F6380")
LIGHT = colors.HexColor("#F4F7FB")
CARD = colors.HexColor("#FAFBFD")
BORDER = colors.HexColor("#D9E2EE")
BLUE = colors.HexColor("#1B6EC2")

FONT = "Helvetica"
FONT_BOLD = "Helvetica-Bold"
BASE14 = True

_SAFE_MAP = {
    "\u20b9": "Rs. ",          # Indian rupee - real money in live ad copy
    "\u2013": "-", "\u2014": "-", "\u2018": "'", "\u2019": "'",
    "\u201c": '"', "\u201d": '"', "\u2022": "-", "\u2192": "->", "\u2197": "↗",
    "\u2713": "OK", "\u2717": "X", "\u00a0": " ", "\u25cf": "-", "\u2026": "...",
    "\u2082": "2", "\u2083": "3",   # subscripts (CO2 in ad copy)
    "\u20ac": "EUR ", "\u00a3": "GBP ", "\u00a5": "JPY ",
    "\u2265": ">=", "\u2264": "<=", "\u00b0": " deg ", "\u00d7": "x",
    "\u200b": "", "\u200c": "", "\u200d": "", "\ufeff": "",
}


def _register_fonts():
    global FONT, FONT_BOLD, BASE14
    windir = os.environ.get("WINDIR", r"C:\Windows")
    try:
        pdfmetrics.registerFont(TTFont("SP-Regular", os.path.join(windir, "Fonts", "arial.ttf")))
        pdfmetrics.registerFont(TTFont("SP-Bold", os.path.join(windir, "Fonts", "arialbd.ttf")))
        pdfmetrics.registerFontFamily("SP-Regular", normal="SP-Regular", bold="SP-Bold")
        FONT, FONT_BOLD, BASE14 = "SP-Regular", "SP-Bold", False
    except Exception:
        BASE14 = True


def T(text):
    if text is None:
        return ""
    text = str(text)
    if BASE14:
        text = "".join(_SAFE_MAP.get(ch, ch) for ch in text)
        text = text.encode("cp1252", errors="replace").decode("cp1252")
    return escape(text)


# Characters that _SAFE_MAP can transliterate. latin_safe() has to let these
# through, otherwise the strip below turns a rupee sign into a blank and the
# PDF silently shows "1,001" where the ad really says "Rs. 1,001".
_TRANSLITERABLE = frozenset(_SAFE_MAP)


def latin_safe(text, placeholder="[Ad copy in regional language - open the ad via the link below]"):
    """Keep only Latin-script ad copy; Indic scripts cannot render in the PDF fonts."""
    if not text:
        return ""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return ""
    latin = [c for c in letters if ord(c) < 0x250]
    if len(latin) / max(len(letters), 1) < 0.4:
        return placeholder
    # Map the transliterables first, then strip what is genuinely unrenderable.
    text = "".join(_SAFE_MAP.get(ch, ch) for ch in text)
    text = re.sub(r"[^\x20-\x7E\u00A0-\u024F]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


_register_fonts()

# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------

ST = {
    "kicker": ParagraphStyle("kicker", fontName=FONT_BOLD, fontSize=8, leading=10,
                             textColor=AMBER),
    "h1": ParagraphStyle("h1", fontName=FONT_BOLD, fontSize=24, leading=28, textColor=NAVY),
    "h2": ParagraphStyle("h2", fontName=FONT_BOLD, fontSize=11, leading=14, textColor=colors.white),
    "h3": ParagraphStyle("h3", fontName=FONT_BOLD, fontSize=10.5, leading=13, textColor=NAVY),
    "body": ParagraphStyle("body", fontName=FONT, fontSize=9, leading=13.2,
                           textColor=colors.HexColor("#25303B")),
    "body_b": ParagraphStyle("body_b", fontName=FONT_BOLD, fontSize=9, leading=13.2,
                             textColor=colors.HexColor("#25303B")),
    "small": ParagraphStyle("small", fontName=FONT, fontSize=7.6, leading=10.2, textColor=GREY),
    "small_b": ParagraphStyle("small_b", fontName=FONT_BOLD, fontSize=7.6, leading=10.2, textColor=NAVY),
    "cell": ParagraphStyle("cell", fontName=FONT, fontSize=8.3, leading=11.2,
                           textColor=colors.HexColor("#25303B")),
    "cell_b": ParagraphStyle("cell_b", fontName=FONT_BOLD, fontSize=8.3, leading=11.2,
                             textColor=colors.HexColor("#25303B")),
    "cell_grey": ParagraphStyle("cell_grey", fontName=FONT, fontSize=7.8, leading=10.4, textColor=GREY),
    "link": ParagraphStyle("link", fontName=FONT_BOLD, fontSize=8, leading=11, textColor=BLUE),
    "tile_num": ParagraphStyle("tile_num", fontName=FONT_BOLD, fontSize=19, leading=21,
                               textColor=NAVY, alignment=TA_CENTER),
    "tile_lbl": ParagraphStyle("tile_lbl", fontName=FONT_BOLD, fontSize=6.6, leading=8.5,
                               textColor=GREY, alignment=TA_CENTER),
    "score_num": ParagraphStyle("score_num", fontName=FONT_BOLD, fontSize=34, leading=36,
                                textColor=NAVY, alignment=TA_CENTER),
    "white": ParagraphStyle("white", fontName=FONT, fontSize=8.6, leading=12, textColor=colors.white),
    "white_b": ParagraphStyle("white_b", fontName=FONT_BOLD, fontSize=11, leading=14,
                              textColor=colors.white),
}


# ---------------------------------------------------------------------------
# Audit data helpers
# ---------------------------------------------------------------------------

PIXEL_LABELS = {
    "meta_pixel": "Meta Pixel (Facebook / Instagram ads)",
    "google_ads": "Google Ads conversion tag",
    "google_analytics_ga4": "Google Analytics (GA4)",
    "google_analytics_ua": "Google Analytics (old version)",
    "linkedin_insight": "LinkedIn Insight Tag",
    "microsoft_clarity": "Microsoft Clarity (heatmaps)",
    "hotjar": "Hotjar (heatmaps)",
    "google_tag_manager": "Google Tag Manager",
}

CONVERSION_LABELS = {
    "has_contact_form": "Contact form on homepage",
    "has_phone_click": "Click-to-call phone number",
    "has_whatsapp_link": "WhatsApp chat link",
    "has_live_chat": "Live chat / chatbot",
    "has_popup_optin": "Popup or offer capture",
    "has_testimonials": "Testimonials / social proof",
    "has_pricing_page_link": "Pricing information visible",
}

FIXES = [
    ("No Meta Pixel", "Install the free Meta Pixel - without it you cannot retarget site visitors or measure which ads produce enquiries."),
    ("No Google Ads", "Add the Google Ads conversion tag (via Tag Manager) so every enquiry traces back to a campaign."),
    ("No Google Analytics", "Set up GA4 - right now nothing records how many people visit, where they come from, or which pages convert."),
    ("No contact form", "Put a short enquiry form (name, phone, rooftop size) above the fold on the homepage."),
    ("No WhatsApp", "Add a WhatsApp chat button - WhatsApp converts about 3x better than forms for Indian homeowners."),
    ("CTA button", "Add 2-3 more prominent call-to-action buttons (Get Free Quote) across the homepage."),
    ("No live chat", "Add a free chat widget (Tawk.to) so after-hours visitors still become leads."),
    ("testimonial", "Show recent customer reviews with names and photos next to the enquiry form."),
    ("meta description", "Write a 150-character meta description with your city + service keyword to lift Google click-through."),
    ("H1 tag", "Add exactly one H1 headline containing your main keyword."),
    ("structured data", "Add LocalBusiness schema so Google can show rich results with price and rating."),
    ("Open Graph", "Add Open Graph tags so shared links show a proper preview on WhatsApp and social."),
    ("alt text", "Add descriptive alt text to every image - free SEO that brings image-search traffic."),
    ("favicon", "Add a favicon so your site looks professional in browser tabs."),
    ("Mobile speed", "Compress images and enable caching - slow mobile pages lose more than half of visitors before they enquire."),
    ("live chat", "Add a free chat widget (Tawk.to) so after-hours visitors still become leads."),
]


def suggest_fix(issue):
    text = issue.lower()
    for keyword, fix in FIXES:
        if keyword.lower() in text:
            return fix
    return ""


def score_verdict(score):
    if score >= 50:
        return ("Significant gaps found", RED,
                "Several issues on this page are actively costing you enquiries. Every one of them is fixable within days.")
    if score >= 25:
        return ("Clear quick wins available", AMBER,
                "A handful of gaps are holding back your conversion rate. Fixing them is fast and low-cost.")
    return ("Solid foundation", GREEN,
            "The page is not the bottleneck. The gaps left are few but they are the ones that decide "
            "whether ad spend turns into enquiries - close them before scaling.")


def next_steps(audit):
    if audit.get("recommended_steps"):
        return audit["recommended_steps"]
    steps = []
    pixels = audit.get("pixels", {})
    conv = audit.get("conversion", {})
    seo = audit.get("seo", {})
    adlib = audit.get("ad_library") or {}

    # Only claim a channel is absent when it was actually looked for. A missing
    # google_own block means the Transparency Centre was never checked - saying
    # "no Google Ads presence was found" in that case would be a claim we cannot
    # support, which is exactly what this report must never do.
    _google = (adlib.get("google_own") or {}) if adlib else {}
    if _google.get("found") is False:
        steps.append(("Open a Google Ads channel",
                      "The Google Ads Transparency Centre was checked and shows no record for you, "
                      "while competitors bid on the same 'solar + city' searches all day."))
    _meta = (adlib.get("meta_own") or {}) if adlib else {}
    if _meta.get("found") is False:
        steps.append(("Start Meta (Facebook / Instagram) ads",
                      "No active Meta ads were found. Local solar demand is being caught by competitors' feeds."))
    # A None value means "not measured" - it must never drive a recommendation.
    if pixels.get("google_analytics_ga4") is False and pixels.get("google_analytics_ua") is False:
        steps.append(("Turn on measurement (GA4)",
                      "Install Google Analytics 4 through Tag Manager - until this exists you cannot tell which marketing works."))
    if pixels.get("google_ads") is False:
        steps.append(("Add the Google Ads conversion tag",
                      "Required before spending on Google Ads - otherwise every rupee is untracked."))
    if pixels.get("meta_pixel") is False:
        steps.append(("Install the Meta Pixel",
                      "Unlocks retargeting ads to people who already visited your site - the cheapest leads you can buy."))
    if conv.get("has_live_chat") is False:
        steps.append(("Capture after-hours enquiries",
                      "Add a chat widget or callback prompt - a share of solar research happens late at night."))
    if (seo.get("images_without_alt") or 0) > 0:
        steps.append((f"Fix {seo['images_without_alt']} images missing alt text",
                      "A one-hour fix that improves Google rankings and image-search traffic."))
    if conv.get("has_contact_form") is False:
        steps.append(("Add an enquiry form above the fold",
                      "Make it effortless for mobile visitors to request a quote."))
    perf = audit.get("pagespeed", {}).get("mobile_performance_score")
    if perf is not None and perf < 50:
        steps.append((f"Speed up mobile (currently {perf}/100)",
                      "Every extra second of load time cuts conversions by roughly 7%."))

    if not steps:
        steps.append(("Scale with Google + Meta ads",
                      "Tracking and conversion basics are in place - paid ads can be launched and measured confidently."))

    # Top up to the 4-step plan the reference layout uses. Each extra step has
    # to cite something actually measured - never generic advice.
    _dest = str((audit.get("funnel") or {}).get("destination") or "")
    _own_site = (audit.get("final_url") or audit.get("website") or "").replace("www.", "")
    _lands_offsite = bool(_dest) and (
        "fb.me" in _dest or "whatsapp" in _dest.lower()
        or "not confirmed" in _dest.lower()
        or (_own_site and _own_site.split("/")[-1] not in _dest and "http" in _dest))
    if len(steps) < 4 and _lands_offsite:
        steps.append(("Point the live ads at a page you own",
                      f"Right now the click lands on {_dest or 'an unverified destination'} - "
                      "a landing page on your own domain can be measured, retargeted and tested."))
    if len(steps) < 4 and any(v is None for v in pixels.values()):
        _n = sum(1 for v in pixels.values() if v is None)
        steps.append((f"Finish the {_n} tracking checks this pass could not run",
                      "This report refused to guess at them. Re-reading the page head with those "
                      "checks run turns 'not checked' into a decision you can act on."))
    if len(steps) < 4 and audit.get("audit_date"):
        steps.append((f"Re-run this audit after 30 days (this one is dated {audit['audit_date']})",
                      "Ad creative, destination and site tags all move. A second read shows whether "
                      "the first fixes actually landed."))
    while len(steps) < 4:
        steps.append(("Book a 10-minute call to walk through this report",
                      "Bring the report - every line in it can be re-checked live while we talk."))
    return steps[:4]


def days_running(started):
    # Meta's Ad Library prints both "13 Oct 2026" (card DOM) and
    # "Oct 13, 2026" (page text) - accept either.
    for fmt in ("%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y"):
        try:
            start = datetime.strptime(started.strip(), fmt)
            return (datetime.now() - start).days
        except Exception:
            continue
    return None


def ad_start_key(ad):
    """Sort key for 'most recent' ad cards; undated cards go last."""
    started = ad.get("started") or ""
    for fmt in ("%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(started.strip(), fmt)
        except Exception:
            continue
    return datetime.min


# ---------------------------------------------------------------------------
# Layout components
# ---------------------------------------------------------------------------

def section_bar(title, note=""):
    tick = Table([[""]], colWidths=[2.2 * mm], rowHeights=[8.5 * mm])
    tick.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), AMBER)]))
    right = Paragraph(T(note), ParagraphStyle(
        "secnote", fontName=FONT, fontSize=7.4, leading=9, textColor=colors.HexColor("#AFC3DA")))
    bar = Table([[tick, Paragraph(f"<b>{T(title)}</b>", ST["h2"]), right]],
                colWidths=[3.2 * mm, CONTENT_W * 0.55, CONTENT_W - 3.2 * mm - CONTENT_W * 0.55])
    bar.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (0, 0), 0),
        ("LEFTPADDING", (1, 0), (1, 0), 5),
        ("RIGHTPADDING", (-1, 0), (-1, 0), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return [Spacer(1, 5.5 * mm), bar, Spacer(1, 2.6 * mm)]


UNCHECKED = "Not checked in this pass"
NOT_AVAILABLE = "Not available at audit time"


def _tri(flag, yes="Present", no="MISSING", unknown=UNCHECKED):
    """Render a three-state check. None means the check was never run, which
    must never be reported as a finding either way."""
    if flag is None:
        return unknown
    return yes if flag else no


def status_text(ok, yes="OK", no="MISSING"):
    if ok is None:
        # Unmeasured: it is neither a finding nor a win, so it must never be
        # rendered as MISSING (which would claim a problem we did not observe).
        return Paragraph(f'<font color="#5F6368"><b>{T(UNCHECKED)}</b></font>',
                         ST["cell"])
    color = "#137333" if ok else "#C5221F"
    return Paragraph(f'<font color="{color}"><b>{T(yes if ok else no)}</b></font>', ST["cell"])


def two_col_status(items):
    rows = []
    for i in range(0, len(items), 2):
        chunk = items[i:i + 2]
        row = []
        for label, ok in chunk:
            row.extend([Paragraph(T(label), ST["cell"]), status_text(ok)])
        while len(row) < 4:
            row.extend([Paragraph("", ST["cell"]), Paragraph("", ST["cell"])])
        rows.append(row)
    table = Table(rows, colWidths=[CONTENT_W * 0.38, CONTENT_W * 0.12, CONTENT_W * 0.38, CONTENT_W * 0.12])
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 3.6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.6),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, LIGHT]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
    ]))
    return table


def score_bar(score):
    filled = max(2, min(CONTENT_W - 4, CONTENT_W * score / 100))
    color = GREEN if score < 25 else (AMBER if score < 50 else RED)
    bar = Table([[""]], colWidths=[filled, CONTENT_W - filled], rowHeights=[3.2 * mm])
    bar.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), color),
        ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#E8EDF4")),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return bar


def stat_tiles(audit):
    no_site = audit.get("no_website")
    score = audit.get("score", {}).get("score", 0)
    issues = len(audit.get("score", {}).get("issues", []))
    pixels = audit.get("pixels", {})
    gaps = sum(1 for v in pixels.values() if v is False)
    if no_site:
        gaps = len(PIXEL_LABELS)
    adlib = audit.get("ad_library") or {}
    meta_block = adlib.get("meta_own") or {}
    meta_n = meta_block.get("results_count")
    if meta_n is None:
        meta_n = len(meta_block.get("ads") or [])
    g_detail = (adlib.get("google_own") or {}).get("detail") or {}
    g_n = g_detail.get("ad_count")
    g_n = 0 if g_n is None else g_n
    ads_txt = f"{meta_n + g_n}" if (meta_n + g_n) else "0"
    ads_color = GREEN if (meta_n + g_n) else RED

    def tile(num, label, num_color=NAVY):
        return [
            # Trailing no-break space keeps number and label from being glued
            # into one token ("12/100AUDIT SCORE") in the extracted text layer,
            # which delivery_gate.py reads to confirm the /100 score panel.
            Paragraph(f'<font color="{num_color.hexval()}">{T(num)}\u00a0</font>', ST["tile_num"]),
            Spacer(1, 0.8 * mm),
            Paragraph(T(label), ST["tile_lbl"]),
        ]

    if no_site:
        score_cell = tile("N/A", "WEBSITE AUDIT", RED)
        issue_cell = tile("0", "ISSUES FOUND", RED)
    else:
        score_cell = tile(str(score) + "/100", "AUDIT SCORE (LOWER IS BETTER)",
                          GREEN if score < 25 else (AMBER if score < 50 else RED))
        issue_cell = tile(str(issues), "ISSUES FOUND")

    unchecked_tags = sum(1 for v in pixels.values() if v is None)
    tracking_label = (f"NOT FOUND / {unchecked_tags} UNVERIFIED" if audit.get("conservative_scope") else "TRACKING GAPS")
    tiles = Table([[score_cell, issue_cell,
                    tile(str(gaps), tracking_label),
                    tile(ads_txt, "ADS CAPTURED" if audit.get("conservative_scope") else "LIVE ADS RUNNING", ads_color)]],
                  colWidths=[CONTENT_W / 4] * 4)
    tiles.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("BACKGROUND", (0, 0), (-1, -1), CARD),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.6, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return tiles


def score_panel(audit):
    if audit.get("no_website"):
        left = [
            Paragraph("N/A", ParagraphStyle("scn", parent=ST["score_num"], textColor=RED)),
            Paragraph("NO WEBSITE", ST["tile_lbl"]),
        ]
        right = [
            Paragraph('<font color="#C5221F"><b>NO WEBSITE FOUND</b></font>', ST["h3"]),
            Spacer(1, 1.2 * mm),
            Paragraph(
                "This business converts customers directly inside the ad platform "
                "(WhatsApp / Facebook) - there is no website to audit. Every lead lives in a chat "
                "inbox: nothing can be tracked, retargeted, or scaled, and enquiries are lost the "
                "moment the conversation goes cold. This is the strongest possible pitch for a "
                "landing page with real tracking.", ST["body"]),
        ]
        card = Table([[left, right]], colWidths=[CONTENT_W * 0.22, CONTENT_W * 0.78])
        card.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FDF4F3")),
            ("BOX", (0, 0), (-1, -1), 0.7, BORDER),
            ("LINEAFTER", (0, 0), (0, 0), 0.7, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (1, 0), (1, 0), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        return card

    score = audit.get("score", {}).get("score", 0)
    headline, color, verdict = score_verdict(score)
    if audit.get("conservative_scope"):
        headline = "Measured findings only"
        verdict = ("Lower is better. Unknown checks do not add points; a low score is not proof that unmeasured controls are healthy. "
                   + str(audit.get("score_basis") or "The score covers formula checks only, not every priority below."))
    left = [
        Paragraph(f'{score}', ParagraphStyle("scn", parent=ST["score_num"], textColor=color)),
        Paragraph("ISSUES / 100", ST["tile_lbl"]),
    ]
    right = [
        Paragraph(f'<font color="{color.hexval()}"><b>{T(headline)}</b></font>', ST["h3"]),
        Spacer(1, 1.2 * mm),
        Paragraph(T(verdict), ST["body"]),
        Spacer(1, 2 * mm),
        score_bar(score),
    ]
    card = Table([[left, right]], colWidths=[CONTENT_W * 0.22, CONTENT_W * 0.78])
    card.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.7, BORDER),
        ("LINEAFTER", (0, 0), (0, 0), 0.7, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (1, 0), (1, 0), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return card


def priorities_table(issues):
    rows = []
    for i, issue in enumerate(issues[:4], 1):
        fix = suggest_fix(issue)
        detail = f"<br/><b><font color='#137333'>Fix:</font></b> {T(fix)}" if fix else ""
        rows.append([
            Paragraph(f'<font color="#C5221F"><b>{i}</b></font>', ST["cell"]),
            Paragraph(f"<b>{T(issue)}</b>{detail}", ST["cell"]),
        ])
    table = Table(rows, colWidths=[8 * mm, CONTENT_W - 8 * mm])
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, colors.HexColor("#FDF4F3")]),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER),
    ]))
    return table


def bullets_table(items, color, marker):
    rows = [[Paragraph(f'<font color="{color.hexval()}"><b>{T(marker)}</b></font>', ST["cell"]),
             Paragraph(T(item), ST["cell"])] for item in items]
    table = Table(rows, colWidths=[9 * mm, CONTENT_W - 9 * mm])
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 2.6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6),
    ]))
    return table


# Live ad copy is shown in full whenever it fits. Only genuinely long copy is
# trimmed, and then only at a sentence boundary, with the cut stated in the
# card - never silently mid-word or mid-sentence the way a fixed [:400] slice
# was, which used to drop the payment terms off the end of real ad copy.
_COPY_LIMIT = 900


def _trim_copy(copy):
    if not copy or len(copy) <= _COPY_LIMIT:
        return copy
    window = copy[:_COPY_LIMIT]
    cut = max(window.rfind(". "), window.rfind("! "), window.rfind("? "))
    if cut < _COPY_LIMIT * 0.5:
        cut = window.rfind(" ")
    if cut <= 0:
        cut = _COPY_LIMIT
    return window[:cut + 1].rstrip() + " [...full terms continue on the live ad]"


def ad_card(ad, platform="Meta"):
    """One live-ad sample: creative image + copy + metadata."""
    img_cell = []
    imgs = ad.get("images") or ad.get("image_files") or []
    for path in imgs[:1]:
        if path and os.path.exists(path):
            try:
                w, h = PILImage.open(path).size
                max_w, max_h = 40 * mm, 40 * mm
                scale = min(max_w / w, max_h / h, 1.0)
                img_cell = [Image(path, width=w * scale, height=h * scale)]
            except Exception:
                img_cell = []

    name = ad.get("page_name") or ad.get("name") or platform
    started = ad.get("started", "")
    days = days_running(started) if started else None
    meta_bits = []
    if started:
        meta_bits.append(f"Running since <b>{T(started)}</b>" + (f" ({days} days)" if days and days > 0 else ""))
    if ad.get("library_id"):
        meta_bits.append(f"Library ID {T(ad['library_id'])}")
    if ad.get("ad_count"):
        meta_bits.append(f"~{ad['ad_count']} live ads on Google")

    copy = latin_safe(ad.get("text", ""))
    copy = _trim_copy(copy)
    copy_html = f'"{T(copy)}"' if copy and not copy.startswith("[") else T(copy)

    link = ad.get("library_url") or ad.get("url") or ""
    link_html = (f'<link href="{escape(link)}" color="#1B6EC2"><b>Open the live ad</b></link>'
                 if link else "")

    text_cell = [
        Paragraph(f'<b>{T(name)}</b>', ST["cell_b"]),
        Paragraph("  |  ".join(meta_bits) if meta_bits else platform, ST["small"]),
        Spacer(1, 1 * mm),
        Paragraph(copy_html, ST["cell_grey"]),
    ]
    if link_html:
        text_cell += [Spacer(1, 1 * mm), Paragraph(link_html, ST["link"])]

    if img_cell:
        content = Table([[img_cell, text_cell]], colWidths=[43 * mm, CONTENT_W - 43 * mm - 8 * mm])
    else:
        content = Table([[text_cell]], colWidths=[CONTENT_W - 8 * mm])
    content.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0 if img_cell else 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))

    wrap = Table([[content]], colWidths=[CONTENT_W])
    wrap.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return KeepTogether([wrap, Spacer(1, 2.2 * mm)])


def empty_box(text):
    box = Table([[Paragraph(T(text), ST["cell"])]], colWidths=[CONTENT_W])
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return box


def facts_table(rows_data):
    rows = [[Paragraph(T(l), ST["cell_b"]), Paragraph(T(v), ST["cell"])] for l, v in rows_data]
    table = Table(rows, colWidths=[CONTENT_W * 0.36, CONTENT_W * 0.64])
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 3.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, LIGHT]),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER),
    ]))
    return table


def ad_evidence_table(audit):
    """Every live ad, in full, with the copy verbatim.

    This is the proof page: the complete text of every live ad is reproduced
    here exactly as the Ad Library shows it, next to the library ID that opens
    it. Nothing in this table is summarised or paraphrased.
    """
    meta_own = ((audit.get("ad_library") or {}).get("meta_own") or {})
    ads = meta_own.get("ads") or []
    if not ads:
        return empty_box("No live Meta ads were found for this company.")

    header = [Paragraph(f"<b>{T(h)}</b>", ST["cell_b"])
              for h in ("Library ID", "Running since", "Destination",
                        "Ad copy (symbols omitted)" if audit.get("conservative_scope") else "Ad copy, verbatim from the Ad Library")]
    rows = [header]
    for ad in ads:
        ad_id = ad.get("library_id", "")
        url = ad.get("library_url") or (
            f"https://www.facebook.com/ads/library/?id={ad_id}")
        rows.append([
            Paragraph(f'<font color="#1A73E8"><b>{T(ad_id)}</b></font><br/>'
                      f'<font color="#5F6368" size="7">{T(ad.get("page_name") or "")}</font>',
                      ST["cell"]),
            Paragraph(T(ad.get("started") or ""), ST["cell"]),
            Paragraph(T(ad.get("destination") or ""), ST["cell"]),
            Paragraph(T(latin_safe(ad.get("text") or "") if audit.get("conservative_scope") else (ad.get("text") or "")), ST["cell_grey"]),
        ])
    table = Table(
        rows,
        colWidths=[CONTENT_W * 0.21, CONTENT_W * 0.12, CONTENT_W * 0.16,
                   CONTENT_W * 0.51],
        repeatRows=1,
    )
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 3.4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.4),
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER),
    ]))
    # The header row inherits the dark navy, so its text must be white.
    for cell in header:
        cell.style = ParagraphStyle("hdr", parent=ST["cell_b"],
                                    textColor=colors.white)
    return table


def promise_gap_table(audit):
    """What the ad promises, against what the landing page actually delivers.

    Both columns are read live - the promise from the ad copy in the Ad
    Library, the delivery from the measured site facts. Where a claim could not
    be confirmed on the page it says so plainly rather than being assumed.
    """
    rows_data = audit.get("promise_gap") or []
    if not rows_data:
        return None

    header = [Paragraph(f"<b>{T(h)}</b>", ST["cell_b"])
              for h in ("What the live ad promises",
                        "What the reviewed website shows" if audit.get("conservative_scope") else "What the landing page actually shows (read live)")]
    body = [header]
    for promise, delivery in rows_data:
        body.append([
            Paragraph(T(promise), ST["cell_b"]),
            Paragraph(T(delivery), ST["cell_grey"]),
        ])
    table = Table(
        body,
        colWidths=[CONTENT_W * 0.40, CONTENT_W * 0.60],
        repeatRows=1,
    )
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 2.6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6),
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER),
    ]))
    for cell in header:
        cell.style = ParagraphStyle("hdr3", parent=ST["cell_b"],
                                    textColor=colors.white)
    return table


def _html_error_source(site):
    """Describe the W3C Nu result honestly - including 'not run'."""
    he = site.get("html_errors") or {}
    if not he:
        return "NOT CHECKED - no validator counts were stored for this report."
    parts = []
    for key, word in (("errors", "errors"), ("warnings", "warnings"), ("info", "info messages")):
        if he.get(key) is not None:
            parts.append(f"{he[key]} {word}")
    base = "W3C Nu HTML Checker (validator.w3.org/nu, show source) - " + ", ".join(parts)
    note = he.get("note") or ""
    return (base + ("; " + note if note else "")).strip()


def verification_log(audit):
    """Where every number in this report came from - compact, one line each.

    The point of this table is that you can re-check any line in the report
    yourself. Checks that were not run are listed as not run; they are never
    presented as a finding in either direction.
    """
    read_on = audit.get("audit_date") or audit.get("checked_on") or ""
    site = audit.get("site_audit") or audit
    pixels = site.get("pixels") or {}
    unchecked = sum(1 for v in pixels.values() if v is None)
    adlib = audit.get("ad_library") or {}
    ad_read_on = adlib.get("checked_at") or read_on
    google_own = adlib.get("google_own") or {}
    meta_comp = adlib.get("meta_competitors") or {}
    google_comp = adlib.get("google_competitors") or {}
    pagespeed = site.get("pagespeed") or {}
    page_count = site.get("page_count") or {}
    load_time = site.get("load_time_seconds")
    validator = site.get("html_errors") or (audit.get("html_errors") if not audit.get("site_audit") else None)

    if pagespeed.get("error"):
        speed_where = (f"Not available at audit time ({T(pagespeed['error'])}); "
                       "no speed figure is claimed.")
        speed_when = read_on
    elif pagespeed.get("mobile_performance_score") is not None:
        speed_where = ("Google PageSpeed Insights - mobile performance score "
                       "and Largest Contentful Paint.")
        speed_when = read_on
    else:
        speed_where = "NOT CHECKED for this site. No speed figure is claimed."
        speed_when = "not run"

    if google_own:
        g_detail = google_own.get("detail") or {}
        google_where = ("Google Ads Transparency Center (India, anywhere) - "
                        "advertiser and ad-count lookup")
        if google_own.get("found"):
            google_where += f"; {T(g_detail.get('ad_count'))} live ad(s) for this advertiser"
        else:
            google_where += "; no advertiser record found"
        google_when = ad_read_on
    else:
        google_where = ("NOT CHECKED - the centre was not queried for this lead, "
                        "so no Google Ads activity is claimed.")
        google_when = "not run"

    if meta_comp or google_comp:
        comp_where = ("Ad Library sweeps: "
                      f"{len(meta_comp.get('ads') or [])} Meta ads and "
                      f"{len(google_comp.get('advertisers') or [])} Google "
                      "advertisers captured")
        comp_when = ad_read_on
    else:
        comp_where = "NOT CHECKED - no Ad Library sweeps were run for this lead."
        comp_when = "not run"

    if page_count:
        if page_count.get("note"):
            sitemap_where = T(page_count["note"])
        elif page_count.get("has_sitemap") is True:
            sitemap_where = "Direct page fetch and link scan - sitemap found."
        elif page_count.get("has_sitemap") is False:
            sitemap_where = "Direct page fetch and link scan - no sitemap found."
        else:
            sitemap_where = "Direct page fetch and link scan."
        sitemap_when = read_on
    else:
        sitemap_where = "NOT CHECKED - the sitemap was not fetched."
        sitemap_when = "not run"

    # A measured response time is a number of seconds. An honest
    # unavailability string ("Not available at audit time (...)") is carried
    # through verbatim - suffixing it with "seconds" produced
    # "... HTTP 403) seconds measured" in the verification table.
    if isinstance(load_time, (int, float)):
        server_where = f"Direct page fetch - {T(load_time)} seconds measured."
        server_when = read_on
    elif load_time:
        server_where = T(load_time)
        server_when = read_on
    else:
        server_where = "NOT CHECKED - not measured."
        server_when = "not run"

    if isinstance(validator, dict) and any(
            k in validator for k in ("errors", "warnings", "info")):
        # Stored W3C counts (this branch) - render them, never "unavailable".
        validator_where = T(_html_error_source(site))
        validator_when = read_on
    elif isinstance(validator, dict):
        validator_where = "Not available at audit time (%s)" % T(
            validator.get("error") or "W3C validator unavailable")
        validator_when = "not run"
    elif validator:
        validator_where = T(validator)
        validator_when = read_on
    else:
        validator_where = "NOT CHECKED - no validator counts were stored for this report."
        validator_when = "not run"

    rows = [
        ("Live ads, library IDs, start dates, ad copy",
         "Meta Ad Library (India, active ads) - every ID opened directly",
         ad_read_on),
        ("Selected page source and metadata" if audit.get("conservative_scope") else "Page source, script tags, pixels and JSON-LD",
         "W3C Nu HTML Checker (showsource=yes) + direct page fetch",
         read_on),
        ("Headings, CTAs, forms, testimonials, pricing",
         "Public page fetch and W3C checker source where available",
         read_on),
        ("HTML / CSS error and warning counts",
         validator_where,
         validator_when),
        ("Mobile page speed and Largest Contentful Paint",
         speed_where,
         speed_when),
        ("Google Ads Transparency advertiser record",
         google_where,
         google_when),
        ("Competitor ad activity and ad counts",
         comp_where,
         comp_when),
        ("Sitemap and indexed pages",
         sitemap_where,
         sitemap_when),
        ("Server response time",
         server_where,
         server_when),
    ]
    if unchecked:
        rows.insert(1, (
            f"Tracking tags ({unchecked} of {len(pixels)} could not be read)",
            "Source review was partial or cannot establish deployment and runtime behavior. "
            "These tools are not checked, not confirmed missing.",
            "not run"))

    header = [Paragraph(f"<b>{T(h)}</b>", ST["cell_b"])
              for h in ("What was checked", "Where the number came from",
                        "Read on")]
    body = [header]
    for what, where, when in rows:
        body.append([
            Paragraph(T(what), ST["cell_b"]),
            Paragraph(T(where), ST["cell_grey"]),
            Paragraph(T(when), ST["cell"]),
        ])
    table = Table(
        body,
        colWidths=[CONTENT_W * 0.34, CONTENT_W * 0.53, CONTENT_W * 0.13],
        repeatRows=1,
    )
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 2.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER),
    ]))
    for cell in header:
        cell.style = ParagraphStyle("hdr2", parent=ST["cell_b"],
                                    textColor=colors.white)
    return table


def steps_table(steps):
    rows = []
    for i, (title, detail) in enumerate(steps, 1):
        rows.append([
            Paragraph(f'<font color="#0E2A47"><b>{i}</b></font>', ST["cell"]),
            Paragraph(f"<b>{T(title)}</b><br/>{T(detail)}", ST["cell"]),
        ])
    table = Table(rows, colWidths=[8 * mm, CONTENT_W - 8 * mm])
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER),
    ]))
    return table


def logo_flowable(width=15 * mm):
    path = white_logo_path()
    if not path:
        return None
    try:
        w, h = PILImage.open(path).size
        return Image(path, width=width, height=width * h / w)
    except Exception:
        return None


def white_logo_path():
    """Recolour the dark logo to white so it can sit directly on the navy band."""
    if not os.path.exists(LOGO_PATH):
        return None
    out_dir = os.path.join(AUDIT_DIR, "_branding")
    out = os.path.join(out_dir, "logo_white.png")
    try:
        if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(LOGO_PATH):
            return out
        os.makedirs(out_dir, exist_ok=True)
        im = PILImage.open(LOGO_PATH).convert("RGBA")
        alpha = im.split()[3]
        white = PILImage.merge(
            "RGBA",
            (PILImage.new("L", im.size, 255),
             PILImage.new("L", im.size, 255),
             PILImage.new("L", im.size, 255),
             alpha))
        white.save(out)
        return out
    except Exception:
        return LOGO_PATH


def cta_card(audit):
    company = audit.get("company") or audit.get("website", "your company")
    logo = logo_flowable(17 * mm)
    logo_cell = [logo] if logo else []
    body = [
        Paragraph("Ready to fix this - and start capturing those leads?", ST["white_b"]),
        Spacer(1, 1.8 * mm),
        Paragraph(
            f"{T(YOUR_AGENCY)} builds lead engines for {T(vertical_of(audit)['audience'])} using Google Ads, "
            "Meta Ads and local SEO. "
            f"Reply to this report or call {T(YOUR_PHONE)} for a free 10-minute walkthrough - we will show you "
            f"what to fix first, what it costs, and what it should return in extra enquiries. No pitch, no obligation.",
            ST["white"]),
        Spacer(1, 2.6 * mm),
        Paragraph(f"<b>{T(YOUR_NAME)}</b>  |  {T(YOUR_AGENCY)}  |  {T(YOUR_PHONE)}  |  "
                  f"{T(vertical_of(audit)['signature'])}",
                  ParagraphStyle("ctac", fontName=FONT_BOLD, fontSize=8.6, leading=11, textColor=AMBER)),
    ]
    cols = ([logo_cell, body] if logo else [body])
    widths = ([22 * mm, CONTENT_W - 22 * mm] if logo else [CONTENT_W])
    card = Table([cols], colWidths=widths)
    card.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("VALIGN", (0, 0), (0, 0), "MIDDLE") if logo else ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (0, 0), 10),
        ("LEFTPADDING", (1, 0), (1, 0), 4) if logo else ("LEFTPADDING", (0, 0), (0, 0), 12),
        ("RIGHTPADDING", (-1, 0), (-1, 0), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 11),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 11),
        ("LINEBEFORE", (0, 0), (0, 0), 3, AMBER),
    ]))
    return card


# ---------------------------------------------------------------------------
# Ads-only story (live ad activity, website audit NOT run)
# ---------------------------------------------------------------------------

ADS_ONLY_LABEL = "LIVE AD ACTIVITY"


def honesty_banner(audit):
    """The panel that keeps an ads-only report from looking like a full audit.

    An ads-only report is built ONLY from public Meta Ad Library data. The
    website half of the audit (pixels, tracking, PageSpeed, conversion
    elements, score) is not run, so it must be stated - never implied.
    """
    checked = audit.get("checked_on") or audit.get("generated_at") or ""
    website = audit.get("website") or ""
    company = audit.get("company") or "this company"
    body = [
        Paragraph('<font color="#B26A00"><b>WEBSITE AUDIT NOT RUN</b></font>', ST["h3"]),
        Spacer(1, 1.2 * mm),
        Paragraph(
            f"This report covers <b>live ad activity only</b>, read from the public Meta Ad "
            f"Library on {T(checked)}. No website was fetched, so it contains "
            f"<b>no audit score, no tracking/pixel findings, no page-speed data and no "
            f"conversion checklist</b> - those numbers are only real once the full pipeline "
            f"runs. The complete report for {T(company)} is produced with:<br/>"
            f"<font color='#1B6EC2'>python run_pipeline.py {T(website)} \"{T(company)}\" "
            f"--city {T(audit.get('city') or 'Hyderabad')}</font>", ST["body"]),
    ]
    banner = Table([[body]], colWidths=[CONTENT_W])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFF7E6")),
        ("BOX", (0, 0), (-1, -1), 0.8, AMBER),
        ("LINEBEFORE", (0, 0), (0, 0), 3, AMBER),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return banner


def ads_only_tiles(audit):
    adlib = audit.get("ad_library") or {}
    meta_own = adlib.get("meta_own") or {}
    ads = meta_own.get("ads") or []
    n_ads = len(ads)
    started = [a.get("started", "") for a in ads if a.get("started")]
    oldest = None
    days = []
    for s in started:
        d = days_running(s)
        if d is not None:
            days.append(d)
    if days:
        oldest = max(days)
    funnel = audit.get("funnel") or {}
    funnel_txt = funnel.get("type") or "Not determined"

    def tile(num, label, num_color=NAVY):
        return [
            # Trailing no-break space keeps number and label from being glued
            # into one token ("12/100AUDIT SCORE") in the extracted text layer,
            # which delivery_gate.py reads to confirm the /100 score panel.
            Paragraph(f'<font color="{num_color.hexval()}">{T(num)}\u00a0</font>', ST["tile_num"]),
            Spacer(1, 0.8 * mm),
            Paragraph(T(label), ST["tile_lbl"]),
        ]

    ads_color = GREEN if n_ads else RED
    tiles = Table([[
        tile(n_ads, "LIVE ADS RUNNING", ads_color),
        tile(f"{oldest} days" if oldest is not None else "-", "LONGEST-RUNNING AD"),
        tile(funnel_txt, "WHERE CLICKS LAND", AMBER if "form" in funnel_txt.lower() else NAVY),
        tile("Meta", "SOURCE"),
    ]], colWidths=[CONTENT_W / 4] * 4)
    tiles.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("BACKGROUND", (0, 0), (-1, -1), CARD),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.6, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return tiles


def ads_control_section(audit):
    """Ads-audit control review - claude-ads methodology (standing owner
    instruction 2026-10-24). Grades only what public evidence supports; every
    account-only control is rendered as unknown, never guessed."""
    try:
        from ads_audit_controls import evaluate
    except Exception:
        return []

    site_evidence = audit.get("site_evidence")
    if not site_evidence and (audit.get("pixels") or audit.get("site_audit")):
        site = audit.get("site_audit") or audit
        site_evidence = {
            "pixel": (site.get("pixels") or {}).get("meta_pixel"),
            "checked_on": site.get("audit_date") or audit.get("audit_date"),
            "note": "Read from the audited page source.",
        }
    if not audit.get("funnel"):
        own_ads = ((audit.get("ad_library") or {}).get("meta_own") or {}).get("ads") or []
        destinations = [ad.get("destination") for ad in own_ads if ad.get("destination")]
        if destinations:
            dest = destinations[0]
            audit = dict(audit)
            audit["funnel"] = {
                "type": "Lead form / off-site" if ("fb.me" in dest.lower()
                                                   or "lead form" in dest.lower()) else "Website",
                "destination": dest,
            }

    result = audit.get("ads_audit") or evaluate(audit, site_evidence)
    controls = result.get("controls") or []
    if not controls:
        return []
    counts = result.get("counts") or {}
    story = []
    story.extend(section_bar("Ads audit - control review",
                             "methodology: claude-ads Meta control catalog"))
    story.append(Paragraph(
        "Every control below is graded against what is publicly verifiable - "
        "the live ad cards in the Meta Ad Library plus this company's reviewed "
        "website. Controls that need Ads Manager access are marked "
        "<b>unknown</b> on purpose rather than guessed.", ST["body"]))
    story.append(Spacer(1, 2.5 * mm))

    label = {
        "pass": ('<font color="#137333"><b>OK</b></font>', GREEN),
        "fail": ('<font color="#C5221F"><b>GAP</b></font>', RED),
        "unknown": ('<font color="#5F6380"><b>UNKNOWN</b></font>', GREY),
        "not_applicable": ('<font color="#5F6380"><b>N/A</b></font>', GREY),
    }
    rows = [[
        Paragraph("<b>ID</b>", ST["cell_b"]),
        Paragraph("<b>Control</b>", ST["cell_b"]),
        Paragraph("<b>Status</b>", ST["cell_b"]),
        Paragraph("<b>Evidence read live</b>", ST["cell_b"]),
    ]]
    for c in controls:
        dispo = c.get("disposition", "unknown")
        html, _ = label.get(dispo, label["unknown"])
        rows.append([
            Paragraph(T(c.get("id", "")), ST["cell_b"]),
            Paragraph(T(c.get("name", "")), ST["cell"]),
            Paragraph(html, ST["cell"]),
            Paragraph(T(c.get("evidence", "")), ST["cell_grey"]),
        ])
    table = Table(rows, colWidths=[12 * mm, 38 * mm, 22 * mm,
                                   CONTENT_W - 72 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, LIGHT]),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER),
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
    ]))
    story.append(table)
    story.append(Spacer(1, 2.5 * mm))
    story.append(Paragraph(
        f"<b>Control review result:</b> {counts.get('pass', 0)} OK · "
        f"{counts.get('fail', 0)} gaps · {counts.get('unknown', 0)} unknown "
        f"(need further verification) · {counts.get('not_applicable', 0)} not "
        f"applicable.", ST["body_b"]))
    story.append(Spacer(1, 1.5 * mm))
    story.append(Paragraph(
        "Still ungraded because they are account-only: " +
        T(result.get("account_only", "")) + ".", ST["small"]))
    story.append(Spacer(1, 1.5 * mm))
    story.append(Paragraph(
        "Method: " + T(result.get("methodology", "")), ST["small"]))
    story.append(Spacer(1, 4 * mm))
    return story


def _unmeasured_line(audit):
    """Name only the checks this particular report actually left empty."""
    site = audit.get("site_audit") or audit
    pagespeed = site.get("pagespeed") or {}
    pixels = site.get("pixels") or {}
    page_count = site.get("page_count") or {}
    adlib = audit.get("ad_library") or {}
    missing = []
    if pagespeed.get("mobile_performance_score") is None:
        missing.append("Google PageSpeed mobile score and Largest Contentful Paint")
    if site.get("load_time_seconds") is None:
        missing.append("server response time")
    unchecked = sum(1 for v in pixels.values() if v is None)
    if unchecked:
        missing.append(f"{unchecked} of {len(pixels)} tracking tags (the served HTML could not "
                       "establish them)")
    if page_count.get("has_sitemap") is None:
        missing.append("indexed page count")
    if not adlib.get("google_own"):
        missing.append("Google Ads Transparency advertiser records")
    if not missing:
        return ("Nothing in this report was estimated. Every row below carries a value that was read "
                "from the live page or the Ad Library on the date shown.")
    return (", ".join(missing)[:1].upper() + ", ".join(missing)[1:] +
            ". Those rows read <b>\"Not available at audit time\"</b> or "
            "<b>\"Not checked in this pass\"</b> - they are left empty on purpose rather than filled "
            "with a guess.")


def ads_only_honesty_panel(audit):
    """Panel stating exactly what was read live and what was not measured.

    Owner instruction 2026-10-24: these reports must match the full
    audit_Ksquare_Energy.pdf layout and carry real live data only, so
    anything that could not be measured is named here instead of being
    estimated.
    """
    checked = audit.get("checked_on") or audit.get("audit_date") or ""
    website = audit.get("website") or ""
    body = [
        Paragraph('<font color="#137333"><b>WHAT WAS READ LIVE FOR THIS REPORT</b></font>',
                  ST["h3"]),
        Spacer(1, 1.2 * mm),
        Paragraph(
            f"<b>Ads:</b> live public data from the Meta Ad Library, read on {T(checked)}. "
            f"<b>Website:</b> {T(website)} was read live on the same date - page source, tags, "
            "headings, forms and links - using the W3C Nu HTML checker and a direct page fetch. "
            "Every number, tag ID and status in this report was read from the live page; none of it "
            "is estimated, illustrative or fabricated.", ST["body"]),
        Spacer(1, 1.6 * mm),
        Paragraph('<font color="#B26A00"><b>NOT MEASURED - AND THEREFORE NOT CLAIMED</b></font>',
                  ST["small_b"]),
        Spacer(1, 1 * mm),
        Paragraph(_unmeasured_line(audit), ST["small"]),
    ]
    if audit.get("review_pending"):
        body.insert(0, Paragraph('<font color="#B26A00"><b>INTERNAL DRAFT - NOT FOR OUTREACH: REVIEW AND LIVE RECHECK PENDING</b></font>', ST["small_b"]))
        body.insert(1, Spacer(1, 1.2 * mm))
    scope_note = (audit.get("site_audit") or {}).get("scope_note")
    if scope_note:
        body += [
            Spacer(1, 1.6 * mm),
            Paragraph('<font color="#B26A00"><b>WHY SOME ROWS READ \'NOT CHECKED\'</b></font>',
                      ST["small_b"]),
            Spacer(1, 1 * mm),
            Paragraph(T(scope_note), ST["small"]),
        ]
    panel = Table([[body]], colWidths=[CONTENT_W])
    panel.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F2F8F3")),
        ("BOX", (0, 0), (-1, -1), 0.8, GREEN),
        ("LINEBEFORE", (0, 0), (0, 0), 3, GREEN),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return panel


def build_ksquare_ads_story(audit):
    """Full 5-page audit layout (identical to audit_Ksquare_Energy.pdf) for a
    lead whose live website was actually read. The website findings live under
    the 'site_audit' key so an ads-only JSON never looks like it carries a
    website audit it does not have."""
    site = audit.get("site_audit") or {}
    merged = dict(audit)
    for key in ("pixels", "seo", "conversion", "pagespeed", "page_count",
                "local_signals", "score"):
        if key in site:
            merged[key] = site[key]
    for key in ("ssl", "load_time_seconds", "final_url", "audit_date"):
        if key in site:
            merged[key] = site[key]
    merged["no_website"] = False
    merged["ads_only"] = True

    story = build_story(merged)
    # Drop the honesty panel in straight after the rule under the title block,
    # which is where the reference audit states its scope.
    panel = [ads_only_honesty_panel(audit), Spacer(1, 3.5 * mm)]
    insert_at = 8 if len(story) > 8 else len(story)
    return story[:insert_at] + panel + story[insert_at:]


def build_ads_only_story(audit):
    if audit.get("site_audit"):
        return build_ksquare_ads_story(audit)

    story = []
    company = audit.get("company") or audit.get("website", "")
    city = audit.get("city", "")
    adlib = audit.get("ad_library") or {}
    meta_own = adlib.get("meta_own") or {}
    ads = meta_own.get("ads") or []
    funnel = audit.get("funnel") or {}

    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(ADS_ONLY_LABEL, ST["kicker"]))
    story.append(Spacer(1, 1.5 * mm))
    story.append(Paragraph(T(company), ST["h1"]))
    story.append(Spacer(1, 1.5 * mm))
    meta_line = " &nbsp;·&nbsp; ".join(
        T(x) for x in [city, audit.get("website", ""),
                       f"Ad data pulled {audit.get('checked_on', '')}"] if x)
    story.append(Paragraph(meta_line, ParagraphStyle(
        "metaline", parent=ST["small"], fontSize=8.4, leading=11)))
    story.append(Spacer(1, 2 * mm))
    story.append(HRFlowable(width="100%", thickness=1.4, color=AMBER, spaceBefore=1, spaceAfter=3))

    story.append(honesty_banner(audit))
    story.append(Spacer(1, 3.5 * mm))

    if adlib.get("summary"):
        story.append(Paragraph(f"<b>Executive summary.</b> {T(adlib['summary'])}", ST["body"]))
    story.append(Spacer(1, 3.5 * mm))
    story.append(ads_only_tiles(audit))
    story.append(Spacer(1, 3.5 * mm))

    story.extend(section_bar("Your live ads - Meta (Facebook / Instagram)",
                             "source: Meta Ad Library"))
    if ads:
        shown = len(ads[:4])
        story.append(Paragraph(
            f"<b>{len(ads)} live ad{'s' if len(ads) != 1 else ''} verified.</b> "
            f"These are publicly visible in the Ad Library right now - click any ad to open it.",
            ST["body"]))
        if len(ads) > shown:
            story.append(Paragraph(
                f"All {len(ads)} are live; the {shown} most recent are reproduced below. "
                f"The rest can be opened from the Ad Library.", ST["small"]))
        story.append(Spacer(1, 2.5 * mm))
        for ad in ads[:4]:
            story.append(ad_card(ad, "Meta"))
    else:
        story.append(empty_box(
            "No active Meta ads were found for this company. Competitors in your city are buying "
            "this attention instead - which is itself the finding worth acting on."))

    story.extend(section_bar("Where your ad clicks land", "the funnel behind the spend"))
    if funnel:
        story.append(facts_table([
            ("Destination type", funnel.get("type", "Not determined")),
            ("Destination", funnel.get("destination", "Not determined")),
            ("What that means", funnel.get("meaning", "")),
        ]))
    else:
        story.append(empty_box("No ad destination was captured for this lead."))

    story.extend(ads_control_section(audit))

    findings = audit.get("findings") or []
    if findings:
        story.extend(section_bar("What I found", "read live, not guessed"))
        story.append(bullets_table(findings, RED, "!"))

    steps = audit.get("next_steps") or []
    if steps:
        story.extend(section_bar("Recommended next steps", "what I would do first"))
        story.append(steps_table(steps))

    facts = audit.get("contact_facts") or []
    if facts:
        story.extend(section_bar("Verified contact details", "read from the live site / ad"))
        story.append(facts_table(facts))

    # A compact proof list: every live ad by library ID, with the link that
    # opens it. This is real Ad Library data and it is what the reader needs to
    # re-check any line in this report themselves.
    _ads = (((audit.get("ad_library") or {}).get("meta_own") or {}).get("ads") or [])
    if _ads:
        story.extend(section_bar("Check every claim yourself",
                                 "each live ad, and the link that opens it"))
        story.append(facts_table([
            (f"Ad {i + 1} - {a.get('library_id', '')}",
             f"{a.get('page_name') or ''} - running since {a.get('started') or 'date not captured'}"
             + (f" - {a['library_url']}" if a.get("library_url") else ""))
            for i, a in enumerate(_ads)
        ]))

    # The CTA and the scope disclaimer travel together. Left ungrouped the
    # disclaimer used to strand itself on a fresh page, leaving a page whose only
    # content was two lines of footer text.
    closing = [
        Spacer(1, 5 * mm),
        cta_card(audit),
        Spacer(1, 2.5 * mm),
        Paragraph(
            f"Ad-library data is live public data from the Meta Ad Library, read on "
            f"{audit.get('checked_on', '')}. No website audit, tracking check or page-speed test was "
            f"performed for this report - run the full pipeline for the complete audit. Generated by "
            f"the {YOUR_AGENCY} audit engine.", ST["small"]),
    ]
    story.append(KeepTogether(closing))
    return story


def generate_ads_only_pdf(audit, out_path=None):
    """Render an ads-only (live ad activity) report. Returns the output path."""
    set_vertical(audit.get("vertical"))
    company = audit.get("company") or audit.get("website", "audit")
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", company)[:50]
    ads_only_dir = os.path.join(os.path.dirname(BASE_DIR), "02-OUTREACH", "ads_only_pdfs")
    if out_path is None:
        os.makedirs(ads_only_dir, exist_ok=True)
        out_path = os.path.join(ads_only_dir, f"audit_{slug}.pdf")

    doc = SimpleDocTemplate(
        out_path, pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN, topMargin=32 * mm, bottomMargin=15 * mm,
        title=f"Ads Audit (live ad activity) - {company}",
        author=f"{YOUR_NAME} - {YOUR_AGENCY}",
        subject="Live Meta ad activity report - website audit not included",
    )
    doc.build(build_ads_only_story(audit), onFirstPage=header_footer, onLaterPages=header_footer)
    return out_path


# ---------------------------------------------------------------------------
# Story
# ---------------------------------------------------------------------------

# Minimum room, in points, before a section is allowed to start on the current
# page. Section bar (16.6 mm) + the intro paragraph + one ad card or the first
# status table. Below this the section moves to the next page; above it, the
# page fills instead of ending early.
_AD_SECTION_MIN = 100
_WEBSITE_SECTION_MIN = 108


def build_story(audit):
    story = []
    company = audit.get("company") or audit.get("website", "")
    city = audit.get("city", "")
    seo = audit.get("seo", {})
    conv = audit.get("conversion", {})
    perf = audit.get("pagespeed", {})
    page_count = audit.get("page_count", {})
    local = audit.get("local_signals", {})
    issues = audit.get("score", {}).get("issues", [])
    wins = audit.get("score", {}).get("wins", [])
    adlib = audit.get("ad_library")

    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("DIGITAL MARKETING & PAID ADS AUDIT", ST["kicker"]))
    story.append(Spacer(1, 1.5 * mm))
    story.append(Paragraph(T(company), ST["h1"]))
    story.append(Spacer(1, 1.5 * mm))
    meta_line = " &nbsp;·&nbsp; ".join(
        T(x) for x in [city, audit.get("final_url") or audit.get("website", ""),
                       f"Audited {audit.get('audit_date', '')}"] if x)
    story.append(Paragraph(meta_line, ParagraphStyle(
        "metaline", parent=ST["small"], fontSize=8.4, leading=11)))
    story.append(Spacer(1, 2 * mm))
    story.append(HRFlowable(width="100%", thickness=1.4, color=AMBER, spaceBefore=1, spaceAfter=3))

    if adlib and adlib.get("summary"):
        story.append(Paragraph(f"<b>Executive summary.</b> {T(adlib['summary'])}", ST["body"]))
    else:
        story.append(Paragraph(
            "This report checks the things that decide whether website visitors become enquiries: "
            "tracking, ad readiness, conversion elements and page health - measured live on your website.",
            ST["body"]))
    story.append(Spacer(1, 3.5 * mm))
    story.append(stat_tiles(audit))
    story.append(Spacer(1, 3.5 * mm))
    story.append(score_panel(audit))

    story.extend(section_bar("Top priorities", "what to fix first"))
    if audit.get("no_website"):
        story.append(priorities_table([
            "No website exists - all leads stay inside WhatsApp / Facebook chat and cannot be tracked or retargeted",
            "No tracking of any kind can be installed without a web property (pixels, GA4, conversions)",
            "Build a landing page with enquiry form + Meta Pixel + GA4 to start converting this ad traffic you already pay for",
        ]))
    else:
        _unchecked = sum(1 for v in (audit.get("pixels") or {}).values() if v is None)
        if issues:
            _fallback = issues
        elif _unchecked:
            # Zero formula issues here does not mean the page is clean: the
            # checks that would have scored it were unreadable. Say that
            # instead of congratulating the client on "clean tracking".
            _fallback = [f"{_unchecked} of {len(audit.get('pixels') or {})} tracking checks could not be "
                         "read through the page cache - every formula issue that remains is measured, and "
                         "the unmeasured ones are listed as unchecked, not cleared"]
        else:
            _fallback = ["No critical issues detected - focus on scaling ads with clean tracking in place."]
        _shown = priorities_table(_fallback)
        story.append(_shown)
        # The stat tile counts every issue, but the table above shows the four
        # that matter most. Say so plainly, and say where the rest live, rather
        # than leaving the reader to reconcile a count of 8 against a list of 4.
        _rest = len(issues) - 4
        if _rest > 0:
            story.append(Paragraph(
                f"These are the {min(4, len(issues))} that matter most. The other "
                f"{_rest} are itemised, one per row, in the "
                f"\"Website tracking & pixels\" and \"Conversion readiness\" tables "
                f"further down - nothing found is left out of this report.", ST["small"]))

    # Conditional, not hard: if page 1 has room for the ad section it continues
    # there instead of leaving a third of the page blank. The reference layout
    # starts ads on page 2, and that is still what happens whenever the room is
    # not there.
    story.append(CondPageBreak(_AD_SECTION_MIN))

    # ---- Ad intelligence ----
    meta_own = (adlib or {}).get("meta_own") or {}
    google_own = (adlib or {}).get("google_own") or {}
    meta_comp = (adlib or {}).get("meta_competitors") or {}
    google_comp = (adlib or {}).get("google_competitors") or {}

    story.extend(section_bar("Your live ads - Meta (Facebook / Instagram)",
                             "source: Meta Ad Library"))
    if adlib is None:
        story.append(empty_box("Ad-library research not run yet. Execute:  python ad_library.py --latest"))
    else:
        if meta_own.get("ads"):
            ads_sorted = sorted(meta_own["ads"], key=ad_start_key, reverse=True)
            n = meta_own.get("results_count", len(ads_sorted))
            shown = len(ads_sorted[:3])
            if meta_own.get("results_count") is None:
                story.append(Paragraph(
                    f"<b>{shown} Meta ad card(s) captured.</b> This is a sample, not a verified total; "
                    "ad status can change after the audit date.", ST["body"]))
            else:
                story.append(Paragraph(
                    f"<b>{n} active ad result{'' if n == 1 else 's'} found.</b> Your Meta presence is live - the creatives below are "
                    f"publicly visible in the Ad Library right now.", ST["body"]))
            if n > shown:
                if all(ad_start_key(ad) != datetime.min for ad in ads_sorted):
                    note = (f"All {n} are live; the {shown} most recent are reproduced below. "
                            f"Every one of them can be opened from the Ad Library.")
                else:
                    note = (f"All {n} are live; {shown} captured cards are reproduced below. "
                            f"Every one of them can be opened from the Ad Library.")
                story.append(Paragraph(note, ST["small"]))
            story.append(Spacer(1, 2.5 * mm))
            for ad in ads_sorted[:3]:
                story.append(ad_card(ad, "Meta"))
        else:
            story.append(empty_box(
                "No active Meta ads were found for this company. Competitors in your city are buying this "
                "attention instead - see the competitor section below."))

    story.extend(section_bar("Your live ads - Google (Search / YouTube / Display)",
                             "source: Google Ads Transparency Center"))
    if adlib is None:
        story.append(empty_box("Ad-library research not run yet. Execute:  python ad_library.py --latest"))
    elif not google_own:
        # The transparency-centre lookup was never run for this lead, so the
        # report must say so rather than imply nothing was found.
        story.append(empty_box(
            "Not checked in this pass. Google's Ads Transparency Centre was not queried for this "
            "company, so no Google Ads advertiser record is claimed either way."))
    else:
        g_detail = google_own.get("detail") or {}
        if google_own.get("found") and g_detail.get("ad_count"):
            story.append(Paragraph(
                f"<b>Roughly {g_detail['ad_count']} live ads</b> are listed under this advertiser in Google's "
                f"transparency centre.", ST["body"]))
            story.append(Spacer(1, 2 * mm))
            story.append(ad_card({"name": g_detail.get("name", company),
                                  "ad_count": g_detail.get("ad_count"),
                                  "url": g_detail.get("url", ""),
                                  "images": g_detail.get("image_files", []),
                                  "text": ""}, "Google"))
        else:
            story.append(empty_box(
                "No Google Ads advertiser record was found for this company or domain. That means nobody is "
                "bidding on searches like '" + vertical_of(audit)["example"] + " " + (city or "your city") +
                "' in your name - a high-intent demand your competitors can take for free."))

    story.extend(ads_control_section(audit))

    story.extend(section_bar("Competitor ad activity", "who is buying attention in your market"))

    if meta_comp.get("ads"):
        story.append(Paragraph(
            f"<b>Meta:</b> about {meta_comp.get('results_count', 0)} live competitor ads matched "
            f"'{T(meta_comp.get('query', ''))}'. Sample creatives below.", ST["body"]))
        story.append(Spacer(1, 2.5 * mm))
        for ad in meta_comp["ads"][:3]:
            story.append(ad_card(ad, "Meta"))
    elif adlib is not None and meta_comp:
        story.append(empty_box("No clearly relevant competitor Meta ads were captured for this market."))
    else:
        story.append(empty_box(
            "Not checked in this pass. Competitor Ad Library sweeps were not run for this lead, "
            "so no competitor ad counts are claimed here."))

    g_comps = google_comp.get("advertisers") or []
    if g_comps:
        story.append(Paragraph(
            "<b>Google Ads:</b> Indian solar advertisers currently active in the transparency centre:",
            ST["body"]))
        story.append(Spacer(1, 2 * mm))
        rows = []
        for adv in g_comps:
            det = adv.get("detail") or {}
            url = det.get("url") or adv.get("url") or ""
            link = (f'<link href="{escape(url)}" color="#1B6EC2"><b>View ads</b></link>' if url else "")
            rows.append([
                Paragraph(T(adv.get("name", "")), ST["cell_b"]),
                Paragraph(f"~{adv.get('ad_count', 0)} live ads", ST["cell"]),
                Paragraph(T(adv.get("country", "IN")), ST["cell"]),
                Paragraph(link, ST["cell"]),
            ])
        table = Table(rows, colWidths=[CONTENT_W * 0.42, CONTENT_W * 0.2, CONTENT_W * 0.14, CONTENT_W * 0.24])
        table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 3.4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.4),
            ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, LIGHT]),
            ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
            ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER),
        ]))
        story.append(table)
        story.append(Spacer(1, 2 * mm))
        story.append(Paragraph(
            "These advertisers prove the channel works in your category. The gap is yours to take.",
            ST["small"]))

    story.extend(section_bar("Captured live ad, in full" if audit.get("conservative_scope") else "Every live ad, in full",
                             "the evidence, unedited"))
    story.append(Paragraph(
        ("Captured ad wording is shown below; unsupported symbols are omitted. Full original text is stored in the audit JSON. Other ads were not fully captured."
         if audit.get("conservative_scope") else
         "Below is the complete text of every live ad exactly as the Meta Ad Library shows it, next to the library ID that opens it. Nothing here is summarised."),
        ST["body"]))
    story.append(Spacer(1, 2.5 * mm))
    story.append(ad_evidence_table(audit))

    # The promise comparison is long enough that on a multi-ad report it pushes
    # the document to a sixth page, so it is shown on the single-ad reports where
    # it also fills the page. The rows are always written to the JSON
    # (audit["promise_gap"]) and used by the outreach copy either way.
    _ads_here = (((audit.get("ad_library") or {}).get("meta_own") or {})
                 .get("ads") or [])
    _gap = promise_gap_table(audit)
    if _gap is not None and len(_ads_here) <= 1:
        story.append(Spacer(1, 3 * mm))
        story.extend(section_bar("Ad promise vs website (not necessarily the destination)" if audit.get("conservative_scope") else "Ad promise vs the page they land on",
                                 "the fastest thing you can check yourself"))
        story.append(_gap)

    story.append(CondPageBreak(_WEBSITE_SECTION_MIN))

    # ---- Website health ----
    story.extend(section_bar("Website tracking & pixels", "can you measure anything at all?"))
    pixel_items = [(label, audit.get("pixels", {}).get(key))
                   for key, label in PIXEL_LABELS.items()]
    story.append(two_col_status(pixel_items))
    story.append(Spacer(1, 2.2 * mm))
    missing = [label for label, ok in pixel_items if ok is False]
    unchecked = [label for label, ok in pixel_items if ok is None]
    if missing or unchecked:
        parts = []
        if missing:
            parts.append(f"{len(missing)} of {len(pixel_items)} tracking tools "
                         "were not found in the page source")
        if unchecked:
            parts.append(f"{len(unchecked)} could not be checked in this pass")
        _consequence = (
            "A missing source tag does not rule out server-side or platform measurement; verify in the relevant accounts."
            if missing else
            "The unverified tools may or may not be deployed. Confirm source and runtime behavior with account access."
        )
        story.append(Paragraph(
            f"<b>{' and '.join(parts)}.</b> {_consequence}", ST["body"]))
    else:
        story.append(Paragraph("The observed tracking tools are listed above. Runtime event delivery was not tested.", ST["body"]))

    story.extend(section_bar("Conversion readiness", "how easily a visitor becomes an enquiry"))
    conversion_evidence = (audit.get("site_audit") or {}).get("conversion_evidence")
    if conversion_evidence:
        story.append(Paragraph("Public page / source observations; actions and form delivery were not tested.", ST["small"]))
        story.append(facts_table(conversion_evidence["rows"]))
    else:
        conv_items = [(label, conv.get(key)) for key, label in CONVERSION_LABELS.items()]
        _cta = conv.get("has_cta_buttons")
        if _cta is None:
            _cta_label = "Call-to-action buttons: not checked in this pass"
        else:
            _cta_label = f"Call-to-action buttons: {_cta} on homepage"
        conv_items.insert(3, (_cta_label, None if _cta is None else _cta >= 3))
        story.append(two_col_status(conv_items))

    story.extend(section_bar("Observed positives" if conversion_evidence else "What is already working"))
    story.append(bullets_table(wins if wins else ["Strengths were not assessed in this limited pass." if audit.get("conservative_scope") else "No major strengths detected on the homepage."], GREEN, "OK"))

    story.extend(section_bar("Technical snapshot"))
    ssl = audit.get("ssl")
    load_t = audit.get("load_time_seconds")
    img_total = seo.get("image_count")
    img_alt = seo.get("images_without_alt")
    has_sitemap = page_count.get("has_sitemap")
    sitemap_pages = page_count.get("sitemap_pages")
    maps_embed = local.get("has_google_maps_embed")

    if img_total is None:
        images_row = UNCHECKED
    else:
        images_row = (f"{img_total} total on the page read, "
                      f"{img_alt if img_alt is not None else '?'} missing alt text")

    if page_count.get("note"):
        sitemap_row = page_count["note"]
    elif has_sitemap is None:
        sitemap_row = UNCHECKED
    elif has_sitemap:
        sitemap_row = f"{sitemap_pages} pages listed in the sitemap" if sitemap_pages else UNCHECKED
    else:
        sitemap_row = "No sitemap found"

    seo_rows = [
        ("SSL / HTTPS", "Yes" if ssl else "NO - security and ranking issue"),
        ("Server response time",
         # A measured value is seconds; an honest unavailability string is
         # carried through verbatim - appending "seconds" to it produced
         # "... HTTP 403) seconds" in a client-facing row.
         (f"{load_t} seconds" if isinstance(load_t, (int, float))
          else (load_t if load_t else UNCHECKED))),
        ("Mobile page speed",
         f"{perf['mobile_performance_score']}/100" if perf.get("mobile_performance_score") is not None
         else f"{NOT_AVAILABLE} ({perf.get('error', 'no data')})"),
        ("Largest contentful paint", perf.get("largest_contentful_paint") or NOT_AVAILABLE),
        ("Page title", seo.get("title_text") or (UNCHECKED if seo.get("has_title") is None else "Not found on the page read")),
        ("Meta description", _tri(seo.get("has_meta_description"),
                                  yes=(f"Present ({seo.get('meta_desc_length')} characters)"
                                       if seo.get("meta_desc_length") else "Present"),
                                  no="Not found on the page read - lower Google click-through")),
        ("H1 headline", (UNCHECKED if seo.get("h1_count") is None else
                         seo.get("h1_text") or f"{seo.get('h1_count')} H1 tags observed")),
        ("Structured data (Schema)", _tri(seo.get("has_schema"))),
        ("Open Graph tags", _tri(seo.get("has_og_tags"))),
        ("Images on homepage", images_row),
        ("Indexed pages (sitemap)", sitemap_row),
        ("Google Maps / local SEO", _tri(maps_embed,
                                         yes="Google Maps link / embed on the page read",
                                         no="No Google Maps embed found on the page read")),
    ]
    story.append(facts_table(seo_rows))

    story.extend(section_bar("Recommended next steps", "your 30-day action plan"))
    story.append(steps_table(next_steps(audit)))

    story.extend(section_bar("How every number in this report was verified",
                             "so you can re-check any line yourself"))
    story.append(Paragraph(
        "Source observations were read from public pages on the date shown; scores are calculated from observed checks. "
        "Company and ad claims are not independently substantiated. Unavailable checks are not guessed.", ST["body"]))
    story.append(Spacer(1, 2.5 * mm))
    story.append(verification_log(audit))
    story.append(Spacer(1, 6 * mm))
    story.append(cta_card(audit))
    story.append(Spacer(1, 2.5 * mm))
    google_note = ("Google Ads Transparency data is public."
                   if (audit.get("ad_library") or {}).get("google_own")
                   else "Google Ads activity was not checked.")
    story.append(Paragraph(
        f"Report generated automatically on {datetime.now().strftime('%d %b %Y, %H:%M')} by the {YOUR_AGENCY} "
        f"audit engine. Website findings reflect pages read at audit time; Meta ad data is public. "
        f"{google_note} Provided free for evaluation.",
        ST["small"]))
    return story


def header_footer(canvas, doc):
    canvas.saveState()
    page = doc.page

    if page == 1:
        band_h = 26 * mm
        canvas.setFillColor(NAVY)
        canvas.rect(0, PAGE_H - band_h, PAGE_W, band_h, stroke=0, fill=1)
        canvas.setFillColor(AMBER)
        canvas.rect(0, PAGE_H - band_h - 1.6 * mm, PAGE_W, 1.6 * mm, stroke=0, fill=1)

        logo = white_logo_path()
        if logo:
            panel = 18 * mm
            x, y = MARGIN, PAGE_H - band_h + (band_h - panel) / 2
            canvas.drawImage(logo, x, y, panel, panel,
                             mask="auto", preserveAspectRatio=True, anchor="c")
            tx = x + panel + 5 * mm
        else:
            tx = MARGIN

        canvas.setFillColor(colors.white)
        canvas.setFont(FONT_BOLD, 15)
        canvas.drawString(tx, PAGE_H - 12.5 * mm, "SMART PURSUIT")
        canvas.setFont(FONT, 7.6)
        canvas.setFillColor(colors.HexColor("#AFC3DA"))
        canvas.drawString(tx, PAGE_H - 17 * mm, _V["solar"]["tagline"])
        canvas.setFont(FONT_BOLD, 8.5)
        canvas.setFillColor(colors.white)
        canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 11.5 * mm, "ADS AUDIT REPORT")
        canvas.setFont(FONT, 7.6)
        canvas.setFillColor(colors.HexColor("#AFC3DA"))
        canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 16 * mm,
                               datetime.now().strftime("%d %B %Y"))
    else:
        canvas.setFillColor(NAVY)
        canvas.rect(0, PAGE_H - 13 * mm, PAGE_W, 13 * mm, stroke=0, fill=1)
        canvas.setFillColor(AMBER)
        canvas.rect(0, PAGE_H - 14 * mm, PAGE_W, 1 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont(FONT_BOLD, 9)
        canvas.drawString(MARGIN, PAGE_H - 8.6 * mm, "SMART PURSUIT")
        canvas.setFont(FONT, 7.3)
        canvas.setFillColor(colors.HexColor("#AFC3DA"))
        canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 8.6 * mm, "ADS AUDIT REPORT")

    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.6)
    canvas.line(MARGIN, 11.5 * mm, PAGE_W - MARGIN, 11.5 * mm)
    canvas.setFont(FONT, 7.3)
    canvas.setFillColor(GREY)
    canvas.drawString(MARGIN, 8 * mm, f"Prepared by {YOUR_NAME}  |  {YOUR_AGENCY}  |  {YOUR_PHONE}")
    canvas.drawRightString(PAGE_W - MARGIN, 8 * mm, f"Page {page}")
    canvas.restoreState()


def generate_pdf(audit, out_path=None):
    """Render one audit dict to a branded PDF. Returns the output path."""
    score = (audit.get("score") or {}).get("score")
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        raise ValueError(
            "Refusing to render a full audit without a numeric score. "
            "Run the full pipeline against a live site; do not hand-build a report."
        )
    company = audit.get("company") or audit.get("website", "audit")
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", company)[:50]
    if out_path is None:
        os.makedirs(OUT_DIR, exist_ok=True)
        out_path = os.path.join(OUT_DIR, f"audit_{slug}.pdf")

    doc = SimpleDocTemplate(
        out_path, pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN, topMargin=32 * mm, bottomMargin=15 * mm,
        title=f"Ads Audit - {company}",
        author=f"{YOUR_NAME} - {YOUR_AGENCY}",
        subject="Free ads, tracking and conversion readiness audit",
    )
    doc.build(build_story(audit), onFirstPage=header_footer, onLaterPages=header_footer)
    return out_path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def all_audits():
    files = sorted(glob.glob(os.path.join(AUDIT_DIR, "audit_*.json")), key=os.path.getmtime, reverse=True)
    out = []
    for path in files:
        try:
            with open(path, "r", encoding="utf-8") as f:
                out.append((path, json.load(f)))
        except Exception:
            continue
    return out


def find_audit(target):
    if os.path.isfile(target):
        with open(target, "r", encoding="utf-8") as f:
            return target, json.load(f)
    tl = target.lower()
    for path, audit in all_audits():
        if tl in (audit.get("company") or "").lower() or tl in (audit.get("website") or "").lower():
            return path, audit
    return None, None


def main():
    parser = argparse.ArgumentParser(description="Generate the branded audit PDF for a lead")
    parser.add_argument("target", nargs="?", help="Company name, website, or path to an audit JSON")
    parser.add_argument("--latest", action="store_true", help="Use the most recent audit")
    parser.add_argument("--all", action="store_true", dest="all_audits", help="Generate for every audit")
    parser.add_argument("--out", type=str, help="Explicit output PDF path")
    args = parser.parse_args()

    if not all_audits():
        print("No audits found. Run first:")
        print("  python ads_audit.py https://example.com")
        return

    jobs = []
    if args.all_audits:
        jobs = all_audits()
    elif args.latest:
        jobs = all_audits()[:1]
    elif args.target:
        path, audit = find_audit(args.target)
        if not audit:
            print(f"No audit found matching '{args.target}'")
            for p, a in all_audits():
                print(f"  - {a.get('company') or a.get('website')}")
            return
        jobs = [(path, audit)]
    else:
        parser.print_help()
        print("\nTip: python audit_pdf.py --latest")
        return

    print("=" * 60)
    print(f"GENERATING {len(jobs)} AUDIT PDF(S)")
    print("=" * 60)

    for path, audit in jobs:
        name = audit.get("company") or audit.get("website", "")
        if "error" in audit:
            print(f"  SKIP {name}: audit has errors")
            continue
        out = generate_pdf(audit, args.out if len(jobs) == 1 else None)
        score = audit.get("score", {}).get("score", "?")
        has_ads = bool(audit.get("ad_library"))
        print(f"\n  Lead:    {name}")
        print(f"  Score:   {score}/100 | ad-library data: {'YES' if has_ads else 'MISSING - run ad_library.py'}")
        print(f"  PDF:     {out}")

    print(f"\nNext: attach the PDF to your outreach email (02-OUTREACH/templates/)")


if __name__ == "__main__":
    main()
