#!/usr/bin/env python3
"""Retire the 2026 holiday launch-sale copy from the static KoraKit Lab site (2026-12-28).

What it does (idempotent):
  A. deletes the sale-window scripts (retire guard + urgency clock) and the sale bars
     (#launch-special-bar on root calculators + state pages; .sale-bar on index/kits)
  B. deletes the sale-only elements the guard used to remove in the browser
     (a.rc-sale, a.sale-flag, p.rc-price/cta-sale-price/rc-clock .sale-only)
  C. rewrites every remaining static sale phrase, sale price and /FIRST10 URL to the
     regular-price copy (EXACT / REGEX rules below)
  D. rewrites the hub pages (index.html, kits.html, feedgrid.html) and llms.txt
  E. leaves the running itch.io Winter Sale (70% off, ends Jan 5) copy and links untouched,
     and never touches non-sale "70%" (0.70% tax rates, 70% occupancy, 70% rule ...)

Usage: python3 tools/retire_launch_sale_2026_12_28.py [--root DIR] [--dry-run]
"""
import argparse
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SKIP_DIRS = {".git", "reports", "tools", "screenshots", "assets", "node_modules", "__pycache__", ".build"}

# regular price (USD) by kit number — from kits.html cards / rc-k lines
KIT_REG = {
    "20": "22.00", "27": "18.90", "36": "24.90", "42": "10.90", "43": "12.90", "44": "13.90",
    "45": "9.90", "47": "17.90", "48": "13.90", "51": "12.90", "55": "11.90", "56": "12.90",
    "57": "7.90", "58": "11.90", "59": "11.90", "60": "12.90", "61": "9.90", "62": "9.90",
    "63": "12.90", "64": "12.90", "65": "14.90",
}

# --------------------------------------------------------------------------- A. removals
RE_GUARD = re.compile(
    r"\n[ \t]*<script>\s*(?:/\*[^\n]*retire themselves[^\n]*\*/\s*)?"
    r"\(function\s*\(\)\s*\{\s*if \(Date\.now\(\) > Date\.parse\('2026-12-27T23:59:59\+09:00'\)\) \{[\s\S]*?\}\)\(\);\s*</script>",
    re.M,
)
RE_CLOCK = re.compile(
    r"\n[ \t]*<script>\s*/\* conv triggers 2026-12-25[^\n]*\*/\s*"
    r"\(function\(\)\{var els=document\.querySelectorAll\('\[data-sale-days\]'\);[\s\S]*?</script>",
    re.M,
)
RE_BAR = re.compile(r"\n?[ \t]*<div id=\"launch-special-bar\"[^\n]*?</div>")
RE_SALEBAR = re.compile(r"\n?[ \t]*<div class=\"sale-bar\"[\s\S]*?</div>")
RE_A_SALE = re.compile(r"\n?[ \t]*<a\b[^>]*class=\"[^\"]*\b(?:rc-sale|sale-flag)\b[^\"]*\"[^>]*>[^\n]*?</a>")
RE_P_SALE = re.compile(r"\n?[ \t]*<p\b[^>]*class=\"[^\"]*\bsale-only\b[^\"]*\"[^>]*>[^\n]*?</p>")
RE_KITS_CHIP_SALE = re.compile(
    r"\n?[ \t]*<button type=\"button\" class=\"chip chip-sale\" data-f=\"sale\" aria-pressed=\"false\">[^\n]*?</button>"
)

# --------------------------------------------------------------------------- C. text rules
# exact substrings, applied to every page (HTML + llms.txt)
EXACT = [
    # --- market labels in the "Also on" lists
    ("Payhip (code FIRST10)", "Payhip"),
    ("Payhip store (code FIRST10)", "Payhip store"),
    ("Payhip (auto 70% off)", "Payhip"),
    ("Gumroad /FIRST10", "Gumroad"),
    ("Gumroad code FIRST10", "Gumroad"),
    ("Etsy 70% sale", "Etsy"),
    ("Etsy 20% sale", "Etsy"),
    ("gumroad.com (FIRST10)", "gumroad.com"),
    (" /FIRST10</span>", "</span>"),
    # --- Payhip Launch Special ($2.90 / $3.90) -> regular price
    ("Payhip &mdash; $3.90 Launch Special", "Payhip &mdash; $12.90"),
    ("Payhip &mdash; $2.90 Launch Special", "Payhip &mdash; $11.90"),
    ("N&deg;55 &middot; $2.90 Launch Special &middot; Payhip", "N&deg;55 &middot; $11.90 &middot; Payhip"),
    ("N&deg;56 &middot; $3.90 Launch Special &middot; Payhip", "N&deg;56 &middot; $12.90 &middot; Payhip"),
    ("$2.90 Launch Special (was $11.90)", "$11.90"),
    ("$3.90 Launch Special (was $12.90)", "$12.90"),
    ("$2.90 Launch Special (regular $11.90, first 10 buyers; payhip.com/b/bHxUR)", "$11.90 (payhip.com/b/bHxUR)"),
    ("$3.90 Launch Special (regular $12.90, first 10 buyers; payhip.com/b/R4OFL)", "$12.90 (payhip.com/b/R4OFL)"),
    ("Launch Special &middot; also on Gumroad", "also on Gumroad"),
    # --- kit line (rc-k) and num spans
    ("$3.87 Etsy 70% launch sale (was $12.90)", "$12.90"),
    ("$3.57 Etsy 70% launch sale (was $11.90)", "$11.90"),
    ("$3.87 Gumroad FIRST10 (was $12.90)", "$12.90"),
    ("$3.27 Payhip FIRST10 (was $10.90)", "$10.90"),
    ("$3.57 Payhip FIRST10 (was $11.90)", "$11.90"),
    ("N&deg;56 &middot; $3.87 Etsy 70% sale &middot; Etsy", "N&deg;56 &middot; $12.90 &middot; Etsy"),
    ("N&deg;55 &middot; $3.57 Etsy 70% sale &middot; Etsy", "N&deg;55 &middot; $11.90 &middot; Etsy"),
    ("N&deg;42 &middot; $3.27 Payhip FIRST10 &middot; Payhip", "N&deg;42 &middot; $10.90 &middot; Payhip"),
    ("N&deg;58 &middot; $3.57 Payhip FIRST10 &middot; Payhip", "N&deg;58 &middot; $11.90 &middot; Payhip"),
    ("N&deg;56 &middot; $3.87 Gumroad FIRST10 &middot; Gumroad", "N&deg;56 &middot; $12.90 &middot; Gumroad"),
    (" Launch Price</div>", "</div>"),
    (" Launch Price &middot; Ko-fi", " &middot; Ko-fi"),
    ("N&deg;45 &middot; $9.90 Launch Price &middot; Ko-fi", "N&deg;45 &middot; $9.90 &middot; Ko-fi"),
    # --- FAQ / JSON-LD answer copy
    ("$3.87 on the launch sale (regular $12.90)", "$12.90"),
    ("$12.90 ($10.32 with the 20% Etsy sale through Dec 27)", "$12.90"),
    ("$22 ($17.60 with the 20% Etsy sale through Dec 27)", "$22"),
    ("$10.90 ($8.72 with the 20% Etsy launch sale through Dec 27)", "$10.90"),
    ("$11.90 ($9.52 with the 20% Etsy launch sale through Dec 27)", "$11.90"),
    # --- CSS comment
    ("/* conversion: kit preview shot + launch-sale flag */", "/* conversion: kit preview shot + kit flag */"),
    # --- education-freedom / w2-tips (N°63 / N°62) sale CTA + JS notes
    ("Get the Planner &mdash; <b>$3.87</b> (70% off, was $12.90) &middot; Excel + Google Sheets", "Get the Planner &mdash; <b>$12.90</b> &middot; Excel + Google Sheets"),
    ("Get the Planner &mdash; <b>$3.87</b> (70% off, was $12.90)</a>", "Get the Planner &mdash; <b>$12.90</b></a>"),
    ("Get the Tracker &mdash; <b>$2.97</b> (70% off, was $9.90) &middot; Excel + Google Sheets", "Get the Tracker &mdash; <b>$9.90</b> &middot; Excel + Google Sheets"),
    ("Get the Tracker &mdash; <b>$2.97</b> (70% off, was $9.90)</a>", "Get the Tracker &mdash; <b>$9.90</b></a>"),
    ("with the 70% launch sale (auto-applied on Payhip & Etsy; Gumroad /FIRST10; ends Dec 27).", "at the regular price."),
    ("it was tagged with. The Gumroad URL carries /FIRST10 so the 70% code applies automatically. */", "it was tagged with. */"),

    # ================= hub pages =================
    # --- index.html
    ("The KoraKit Lab shop (kits.html) has 55 Excel and Google Sheets kits plus 3 Chrome extensions, sold on Payhip, Etsy, Gumroad, Ko-fi, Whop and other marketplaces. The 70% Launch Sale runs through Dec 27, 2026.",
     "The KoraKit Lab shop (kits.html) has 55 Excel and Google Sheets kits plus 3 Chrome extensions, sold on Payhip, Etsy, Gumroad, Ko-fi, Whop and other marketplaces."),
    ("&mdash; on <b>70% Launch Sale through Dec 27 from $2.90</b> (kits 60&ndash;65 auto-applied on Payhip; code FIRST10 on Gumroad). Instant download, one-time payment, no subscription.",
     "&mdash; from <b>$7.90</b> on Payhip, Etsy, Gumroad, Ko-fi and Whop. Instant download, one-time payment, no subscription."),
    ("<b style=\"color:#FFD666\">$49 launch</b>", "<b style=\"color:#FFD666\">$49</b>"),
    ("<b style=\"color:#2DFFB0\">$149 launch</b>", "<b style=\"color:#2DFFB0\">$149</b>"),
    ("from $7.90&ndash;$29, one-time purchase. The 70% Launch Sale runs through Dec 27, 2026.</p>", "from $7.90&ndash;$29, one-time purchase.</p>"),
    (">Payhip &mdash; 70% off top kits (auto-applied)</a>", ">Payhip store &rarr;</a>"),
    (">Gumroad &mdash; code FIRST10</a>", ">Gumroad store &rarr;</a>"),
    ("<span>&#128293; <b>Launch Sale &mdash; 70% OFF, ends Dec 27:</b></span>", "<span>&#128293; <b>KoraKit Lab kits &mdash; instant download from $7.90:</b></span>"),
    (">Payhip N&deg;55 $2.90</a>", ">Payhip N&deg;55 $11.90</a>"),
    (">N&deg;56 $3.90</a>", ">N&deg;56 $12.90</a>"),
    (">N&deg;59 $3.90</a>", ">N&deg;59 $11.90</a>"),
    (">N&deg;62 $2.97</a>", ">N&deg;62 $9.90</a>"),

    # --- feedgrid.html footer .foot-kit-deal
    ("🔥 <b>Launch Sale — 70% OFF, first 10 buyers (ends Dec 27):</b>", "🔥 <b>KoraKit Lab kits — instant download at regular price:</b>"),
    (">Payhip N°55 $2.90</a>", ">Payhip N°55 $11.90</a>"),
    (">N°56 $3.90</a>", ">N°56 $12.90</a>"),
    (">N°59 $3.90</a>", ">N°59 $11.90</a>"),
    (">N°62 $2.97 (auto 70% off)</a>", ">N°62 $9.90</a>"),

    # --- kits.html meta
    ("62 digital kits and 3 live Chrome extensions (65 products) plus 25 free calculators. Launch Sale through Dec 27: 70% off top kits from $2.90. Excel &amp; Google Sheets, instant download.",
     "62 digital kits and 3 live Chrome extensions (65 products) plus 25 free calculators. Excel &amp; Google Sheets workbooks from $7.90, instant download."),
    ("KoraKit Lab — 62 practical digital kits and Chrome extensions, Launch Sale 70% off from $2.90 through Dec 27",
     "KoraKit Lab — 62 practical digital kits and Chrome extensions, Excel &amp; Google Sheets workbooks from $7.90"),
    ("Every KoraKit Lab product in one place: 62 digital kits, 3 live Chrome extensions (65 products) and 25 free interactive calculators. 70% launch sale from $2.90 through Dec 27.",
     "Every KoraKit Lab product in one place: 62 digital kits, 3 live Chrome extensions (65 products) and 25 free interactive calculators. Instant download from $7.90."),
    # --- kits.html hero + bundles
    (">Payhip &mdash; 70% off top kits &rarr;</a>", ">Payhip store &rarr;</a>"),
    ("launch · $129 standard", "· $129 standard"),
    ("launch · $349 standard", "· $349 standard"),
    # --- kits.html free starters intro
    ("Start with a free 2-tab Excel sheet, then upgrade at the Launch Sale price (ends Dec 27 &mdash; 70% off is applied automatically on Payhip, no code needed &middot; code FIRST10 on Gumroad &middot; Etsy sale FIRST10SALE70): ",
     "Start with a free 2-tab Excel sheet, then upgrade to the full kit at the regular price: "),
    (">N°55 Personal Finance &amp; FIRE OS $2.90</a> (regular $11.90)", ">N°55 Personal Finance &amp; FIRE OS $11.90</a>"),
    (">N°56 Small Business Bookkeeping &amp; Tax OS $3.90</a> (regular $12.90)", ">N°56 Small Business Bookkeeping &amp; Tax OS $12.90</a>"),
    (">N°59 Reseller Inventory &amp; Flip Profit OS $3.90</a> (regular $11.90)", ">N°59 Reseller Inventory &amp; Flip Profit OS $11.90</a>"),
    (">N°62 W-2 Tips &amp; Overtime Tracker $2.97</a>", ">N°62 W-2 Tips &amp; Overtime Tracker $9.90</a>"),
    (">N°63 Education Freedom Tax Credit $3.87</a>", ">N°63 Education Freedom Tax Credit $12.90</a>"),
    (">N°64 Sports Betting Tax Tracker $3.87</a>", ">N°64 Sports Betting Tax Tracker $12.90</a>"),
    (">N°65 Adoption Tax Credit $4.47</a>", ">N°65 Adoption Tax Credit $14.90</a>"),
    # --- kits.html cards (9 sale-priced kits)
    ("<span class=\"price\">$2.90 <s>$11.90</s></span>", "<span class=\"price\">$11.90</span>"),
    ("<span class=\"price\">$3.90 <s>$12.90</s></span>", "<span class=\"price\">$12.90</span>"),
    ("<span class=\"price\">$3.90 <s>$11.90</s></span>", "<span class=\"price\">$11.90</span>"),
    ("<span class=\"price\">$3.87 <s>$12.90</s></span>", "<span class=\"price\">$12.90</span>"),
    ("<span class=\"price\">$2.97 <s>$9.90</s></span>", "<span class=\"price\">$9.90</span>"),
    ("<span class=\"price\">$4.47 <s>$14.90</s></span>", "<span class=\"price\">$14.90</span>"),
    ("data-kit=\"kit-55-finance\">Buy Launch Special &mdash; $2.90</a>", "data-kit=\"kit-55-finance\">Buy &mdash; $11.90</a>"),
    ("data-kit=\"kit-56-bookkeeping\">Buy Launch Special &mdash; $3.90</a>", "data-kit=\"kit-56-bookkeeping\">Buy &mdash; $12.90</a>"),
    ("data-kit=\"kit-59-reseller\">Buy Launch Special &mdash; $3.90</a>", "data-kit=\"kit-59-reseller\">Buy &mdash; $11.90</a>"),
    ("data-kit=\"kit-60-cleaning\">Buy &mdash; $3.87 <s>$12.90</s></a>", "data-kit=\"kit-60-cleaning\">Buy &mdash; $12.90</a>"),
    ("data-kit=\"kit-61-kdp\">Buy &mdash; $2.97 <s>$9.90</s></a>", "data-kit=\"kit-61-kdp\">Buy &mdash; $9.90</a>"),
    ("data-kit=\"kit-62-w2\">Buy &mdash; $2.97 <s>$9.90</s></a>", "data-kit=\"kit-62-w2\">Buy &mdash; $9.90</a>"),
    ("data-kit=\"kit-63-education\">Buy &mdash; $3.87 <s>$12.90</s></a>", "data-kit=\"kit-63-education\">Buy &mdash; $12.90</a>"),
    ("data-kit=\"kit-64-sports\">Buy &mdash; $3.87 <s>$12.90</s></a>", "data-kit=\"kit-64-sports\">Buy &mdash; $12.90</a>"),
    ("data-kit=\"kit-65-adoption\">Buy &mdash; $4.47 <s>$14.90</s></a>", "data-kit=\"kit-65-adoption\">Buy &mdash; $14.90</a>"),
    ("<span class=\"also\">Launch Sale 70% off auto-applied &middot; also on Etsy, Gumroad, Ko-fi &amp; Whop</span>", "<span class=\"also\">also on Etsy, Gumroad, Ko-fi &amp; Whop</span>"),
    # --- kits.html store notes / FAQ
    ("<p class=\"section-note\">Buy from whichever account you already use. Each store has its own card, PayPal and tax handling. The 70% Launch Sale runs through Dec 27: Payhip auto-applies 70% off on kits 60&ndash;65 (no code) and <b>FIRST10</b> works on the rest; code <b>FIRST10</b> on Gumroad; Etsy sale FIRST10SALE70.</p>",
     "<p class=\"section-note\">Buy from whichever account you already use. Each store has its own card, PayPal and tax handling. Every kit is the same one-time price on Payhip, Etsy, Gumroad, Ko-fi and Whop.</p>"),
    ("<span class=\"store-meta\">63 active listings &middot; 70% sale FIRST10SALE70 on 9 top kits &middot; 20% shop-wide through Dec 27</span>",
     "<span class=\"store-meta\">63 active listings &middot; instant download &middot; local tax at checkout</span>"),
    ("<span class=\"store-meta\">45 active listings &middot; code FIRST10 = 70% off top kits &middot; Card, PayPal, Apple Pay</span>",
     "<span class=\"store-meta\">45 active listings &middot; Card, PayPal, Apple Pay</span>"),
    ("<span class=\"store-meta\">67 active listings &middot; 70% off top kits auto-applied (no code) &middot; code FIRST10 on the rest &middot; PayPal &middot; EU/UK VAT handled</span>",
     "<span class=\"store-meta\">67 active listings &middot; PayPal &middot; EU/UK VAT handled</span>"),
    ("3 Chrome extensions. The 70% Launch Sale (code FIRST10 on Payhip &amp; Gumroad, Etsy FIRST10SALE70) runs through Dec 27.</p>",
     "3 Chrome extensions.</p>"),
    (" During the Launch Sale (through Dec 27) use code <b>FIRST10</b> for 70% off on Payhip and Gumroad; the Etsy 70% sale (FIRST10SALE70) applies automatically to the top kits.</p>",
     " Every kit is the same one-time regular price across stores.</p>"),

    # --- llms.txt
    ("- Price range: free calculators $0; paid kits regular $7.90–$29, 70% Launch Sale through Dec 27, 2026 (Payhip auto-applies 70% off on kits 60–65, code FIRST10 on Gumroad/Payhip, Etsy sale FIRST10SALE70) → sale prices $2.90–$4.47 on the newest kits.",
     "- Price range: free calculators $0; paid kits $7.90–$29, one-time purchase (no subscription)."),
    ("Each kit is a 9-tab Excel/Google Sheets workbook (0 formula errors verified) plus a 14-page PDF playbook. Launch Sale through Dec 27, 2026 — newest kits 60–65 at 70% off:",
     "Each kit is a 9-tab Excel/Google Sheets workbook (0 formula errors verified) plus a 14-page PDF playbook. Newest kits 60–65:"),
    (" — $12.90 → $3.87:", " — $12.90:"),
    (" — $9.90 → $2.97:", " — $9.90:"),
    (" — $14.90 → $4.47:", " — $14.90:"),
    (" — $11.90 → $2.90:", " — $11.90:"),
    (" — $12.90 → $3.90:", " — $12.90:"),
    (" — $11.90 → $3.90:", " — $11.90:"),
    ("($49 launch / $129 standard)", "($49 · $129 standard)"),
    ("($149 launch / $349 standard)", "($149 · $349 standard)"),
    ("- What does the Launch Sale cost? 70% off top kits through Dec 27, 2026: $2.97–$4.47 for kits 60–65, $2.90–$3.90 for kits 55, 56 and 59. Payhip applies the discount automatically on kits 60–65 (no code); use code FIRST10 on Gumroad/Payhip for the other kits; Etsy sale code FIRST10SALE70.",
     "- What do the kits cost? Regular prices are $7.90–$29 one-time: kits 60–65 $9.90–$14.90, and kits 55, 56 and 59 $11.90–$12.90. Same price on Payhip, Etsy, Gumroad, Ko-fi and Whop; no subscription."),
]

EXACT_SORTED = sorted(EXACT, key=lambda kv: -len(kv[0]))

# regex rules: (pattern, replacement)
REGEX = [
    # Gumroad /FIRST10 code path inside hrefs & URL text: drop the code segment
    (re.compile(r"(/l/[A-Za-z0-9_\-]+)/FIRST10(?=[?\"&<\s])"), r"\1"),
    # rc-k "(was $R)" -> regular price
    (re.compile(r"\$(\d+\.\d+) Etsy \(was \$(\d+\.\d+)\)"), r"$\2"),
]

# --------------------------------------------------------------------------- price rules
RE_ANCHOR = re.compile(r"<a\b([^>]*)>([^<]*)</a>")
RE_NUM = re.compile(r"(<span class=\"num\">)([^<]*)(</span>)")
RE_REGULAR_TAG = re.compile(r"\$(\d+\.\d+) \(regular \$(\d+\.\d+)\)")
RE_70WAS = re.compile(r"\$(\d+\.\d+) \(70% off, was \$(\d+\.\d+)\)")
RE_END_PRICE = re.compile(r"&mdash; (\$)(\d+\.\d+)$")


def page_primary_kit(t):
    m = re.search(r"<div class=\"rc-k\">N&deg;(\d+)", t) or re.search(r"<span class=\"num\">N&deg;(\d+)", t)
    return m.group(1) if m else None


def fix_prices(t):
    pkit = page_primary_kit(t)

    def anchor_repl(m):
        attrs, text = m.group(1), m.group(2)
        if not text or "Winter Sale" in text or "itch.io" in text:
            return m.group(0)
        new = RE_REGULAR_TAG.sub(lambda mm: "$" + mm.group(2), text)
        new = RE_70WAS.sub(lambda mm: "$" + mm.group(2), new)
        if new == text:
            mm = RE_END_PRICE.search(text)
            if mm:
                kit = re.search(r"data-kit=\"(?:kit-)?(\d+)", attrs)
                k = kit.group(1) if kit else pkit
                reg = KIT_REG.get(k)
                amount = mm.group(2)
                if reg and amount != reg:
                    new = text[:mm.start(2)] + reg
        if new != text:
            return "<a" + attrs + ">" + new + "</a>"
        return m.group(0)

    t = RE_ANCHOR.sub(anchor_repl, t)

    def num_repl(m):
        inner = m.group(2)
        if "Winter" in inner or "itch.io" in inner:
            return m.group(0)
        mm = re.match(r"N&deg;(\d+) &middot; \$(\d+\.\d+)(?: [^&<]*?)? &middot; ", inner)
        if not mm:
            return m.group(0)
        reg = KIT_REG.get(mm.group(1))
        if reg and mm.group(2) != reg:
            inner = inner.replace("$" + mm.group(2), "$" + reg, 1)
            return m.group(1) + inner + m.group(3)
        return m.group(0)

    t = RE_NUM.sub(num_repl, t)
    return t


def iter_pages(root):
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in sorted(fn):
            if f.endswith(".html") or f == "llms.txt":
                yield os.path.join(dp, f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    root = os.path.abspath(args.root)

    stats = {}
    changed = 0
    for path in iter_pages(root):
        rel = os.path.relpath(path, root)
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        t = src

        def sub(key, rx, repl=""):
            nonlocal t
            t, n = rx.subn(repl, t)
            if n:
                stats[key] = stats.get(key, 0) + n

        if rel.endswith(".html"):
            sub("A_guard", RE_GUARD)
            sub("A_clock", RE_CLOCK)
            sub("A_bar", RE_BAR)
            sub("A_salebar", RE_SALEBAR)
            sub("A_rc_sale", RE_A_SALE)
            sub("A_sale_only", RE_P_SALE)
            sub("A_kits_chip", RE_KITS_CHIP_SALE)

        # longest rules first so specific sentences win over short label rules
        for old, new in EXACT_SORTED:
            n = t.count(old)
            if n:
                t = t.replace(old, new)
                stats["C_exact"] = stats.get("C_exact", 0) + n
        for rx, repl in REGEX:
            sub("C_regex", rx, repl)
        if rel.endswith(".html") and rel != "kits.html":
            before = t
            t = fix_prices(t)
            if t != before:
                stats["C_price"] = stats.get("C_price", 0) + 1

        if t != src:
            changed += 1
            if not args.dry_run:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(t)

    print("changed files:", changed)
    for k in sorted(stats):
        print("  %-14s %d" % (k, stats[k]))


if __name__ == "__main__":
    main()
