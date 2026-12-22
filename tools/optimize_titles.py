#!/usr/bin/env python3
"""Trim every <title> to <= 60 decoded characters while keeping the primary keyword.

2026-12-22 SEO pass: 233/235 indexable pages had titles of 70-117 chars (avg 95.1),
so Google SERP cut them after the keyword and the "| KoraKit Lab" suffix was wasted.

Rules
  - root calculators / hubs: explicit map below (keyword-first, no brand suffix —
    Google appends the site name itself from og:site_name/domain).
  - 4 state families (208 pages): built from the state data modules so the state
    name + primary keyword stay first; a short tax hook is appended only if the
    whole title stays <= 60 chars.
  - <title> only. og:title / twitter:title keep their separate social copy.
  - Idempotent: run from repo root ->  python3 tools/optimize_titles.py [--dry]
"""
import os
import re
import sys
import html

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
os.chdir(ROOT)

MAXLEN = 60
DRY = "--dry" in sys.argv

ROOT_MAP = {
    "index.html": "Free US Tax & Profit Calculators 2026 — 23 Tools + 50 States",
    "kits.html": "KoraKit Lab — 55 Digital Kits, 3 Chrome Extensions, 23 Tools",
    "1099-tax-calculator.html": "1099 Quarterly Tax Calculator 2026 — Safe Harbor & 1040-ES",
    "401k-roth-ira-fire-retirement-calculator.html": "401(k), Roth IRA & FIRE Calculator 2026 — Coast FIRE",
    "airbnb-cohost-calculator.html": "Airbnb Co-Host Fee Calculator 2026 — 15.5% Fee & Payout",
    "airbnb-str-tax-depreciation-calculator.html": "Airbnb STR Tax & Depreciation Calculator 2026 — Cost Seg",
    "debt-snowball-avalanche-fire-calculator.html": "Debt Snowball vs Avalanche & FIRE Calculator 2026",
    "ecommerce-roas-break-even-calculator.html": "Ecommerce ROAS Break-Even & Max CPA Calculator 2026",
    "education-freedom-tax-credit-calculator.html": "Education Freedom Tax Credit Calculator 2027 — $1,700",
    "etsy-fee-calculator.html": "Etsy Fee Calculator 2026 — True Profit & Offsite Ads",
    "etsy-vs-shopify-profit-margin-calculator.html": "Etsy vs Shopify Fee & Profit Calculator 2026 — Break-Even",
    "freelance-hourly-rate-retainer-calculator.html": "Freelance Hourly Rate & Retainer Calculator 2026",
    "gc-construction-job-cost-retainage-calculator.html": "GC Job Cost & Retainage Calculator 2026 — Draw Schedule",
    "home-renovation-roi-bid-calculator.html": "Home Renovation ROI & Contractor Bid Calculator 2026",
    "homebuyer-cash-to-close-calculator.html": "First-Time Homebuyer Cash-to-Close & PMI Calculator 2026",
    "import-tariff-landed-cost-calculator.html": "Import Tariff & Landed Cost Calculator 2026 — Duty & Freight",
    "llc-vs-scorp-tax-savings-calculator.html": "LLC vs S-Corp Tax Savings Calculator 2026 — QBI & SE Tax",
    "mortgage-extra-payment-payoff-calculator.html": "Mortgage Extra Payment & Payoff Calculator 2026",
    "restaurant-food-cost-calculator.html": "Restaurant Food Cost Calculator 2026 — Plate Cost & Yield",
    "saas-unit-economics-runway-calculator.html": "SaaS Unit Economics & Runway Calculator 2026 — LTV:CAC",
    "small-business-quarterly-tax-calculator.html": "Schedule C Quarterly Tax Calculator 2026 — Q1–Q4 Payments",
    "tiktok-shop-margin-calculator.html": "TikTok Shop Fee & Net Margin Calculator 2026 — FBT & ROAS",
    "w2-tips-overtime-deduction-calculator.html": "W-2 Tips & Overtime Deduction Calculator 2026 — Schedule 1-A",
    "wedding-budget-vendor-calculator.html": "Wedding Budget & Vendor Split Calculator 2026 — Guest Cost",
    "youtube-rpm-creator-profit-calculator.html": "YouTube RPM & Creator Profit Calculator 2026 — AdSense & Tax",
    "states/index.html": "LLC vs S-Corp Tax Calculator by State 2026 — All 50 States",
    "states-airbnb/index.html": "Airbnb STR Tax Calculator by State 2026 — 50 States + DC",
    "states-mortgage/index.html": "Mortgage Payoff Calculator by State 2026 — 50 States + DC",
    "states-renovation/index.html": "Home Renovation Cost & ROI Calculator by State 2026",
}


def fit(base, hooks):
    """base + ' — ' + first hook that keeps the total <= MAXLEN; else base."""
    for h in hooks:
        t = base + " — " + h
        if len(t) <= MAXLEN:
            return t
    return base


def build_state_titles():
    import state_data as D
    import state_str_data as A
    import state_mortgage_data as M
    import state_reno_data as R

    out = {}
    for sd in D.STATES:
        name, ent, abbr = sd["name"], sd["entity_rate"], sd["abbr"]
        rate_disp = D.rate_display(sd)          # e.g. '5%', '13.3%'
        ent_pct = ("%.4g%%" % ent) if ent else None
        base = "%s LLC vs S-Corp Tax Calculator 2026" % name
        if ent > 0:
            se = {"CA": "1.5% franchise tax", "IL": "1.5% replacement tax",
                  "DC": "DC franchise tax"}.get(abbr, "%s entity tax" % ent_pct)
            hooks = ["%s state tax + %s" % (rate_disp, se), "%s + %s" % (rate_disp, se),
                     "%s state tax" % rate_disp, "%s tax" % rate_disp]
        elif sd["tax_type"] == "none":
            hooks = ["no income tax", "no state tax", "no tax"]
        elif sd["tax_type"] == "flat":
            hooks = ["%s flat state tax" % rate_disp, "%s flat tax" % rate_disp, "%s tax" % rate_disp]
        else:
            hooks = ["%s top state tax" % rate_disp, "%s state tax" % rate_disp, "%s tax" % rate_disp]
        out["states/%s-llc-vs-scorp-tax-calculator.html" % sd["slug"]] = fit(base, hooks)

    for sd in A.STATES:
        name = sd["name"]
        b = "%s Airbnb STR Tax & Depreciation Calculator 2026" % name
        if len(b) > MAXLEN:
            b = "%s Airbnb STR Tax Calculator 2026" % name
        out["states-airbnb/%s-airbnb-str-tax-calculator.html" % sd["slug"]] = b

    for sd in M.STATES:
        name = sd["name"]
        b = "%s Mortgage Payoff & Property Tax Calculator 2026" % name
        if len(b) > MAXLEN:
            b = "%s Mortgage & Property Tax Calculator 2026" % name
        if len(b) > MAXLEN:
            b = "%s Mortgage Payoff Calculator 2026" % name
        out["states-mortgage/%s-mortgage-extra-payment-calculator.html" % sd["slug"]] = b

    for sd in R.STATES:
        name = sd["name"]
        b = "%s Home Renovation Cost & ROI Calculator 2026" % name
        if len(b) > MAXLEN:
            b = "%s Home Renovation Cost Calculator 2026" % name
        if len(b) > MAXLEN:
            b = "%s Renovation Cost & ROI Calculator 2026" % name
        out["states-renovation/%s-home-renovation-cost-calculator.html" % sd["slug"]] = b
    return out


def main():
    targets = dict(ROOT_MAP)
    st = build_state_titles()
    overlap = set(targets) & set(st)
    if overlap:
        raise SystemExit("duplicate targets: %s" % sorted(overlap)[:5])
    targets.update(st)

    bad = [(p, len(t), t) for p, t in targets.items() if len(t) > MAXLEN]
    if bad:
        raise SystemExit("titles over %d chars: %s" % (MAXLEN, bad[:10]))
    dup = {}
    for p, t in targets.items():
        dup.setdefault(t, []).append(p)
    dup = {t: ps for t, ps in dup.items() if len(ps) > 1}
    if dup:
        raise SystemExit("duplicate titles: %s" % list(dup.items())[:5])

    changed = 0
    missing = []
    for p, new in sorted(targets.items()):
        if not os.path.isfile(p):
            missing.append(p)
            continue
        s = open(p, encoding="utf-8").read()
        m = re.search(r"<title>(.*?)</title>", s, re.S)
        if not m:
            missing.append(p + " (no <title>)")
            continue
        cur = html.unescape(m.group(1).strip())
        if cur == new:
            continue
        changed += 1
        if DRY:
            print("~ %s\n    %d %s\n -> %d %s" % (p, len(cur), cur, len(new), new))
            continue
        esc = html.escape(new, quote=False)
        s = s[:m.start(1)] + esc + s[m.end(1):]
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(s)
    print("titles targeted=%d changed=%d missing=%s" % (len(targets), changed, missing[:5]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
