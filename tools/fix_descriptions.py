#!/usr/bin/env python3
"""Rewrite meta descriptions so every one is a complete 120-160 char sentence (2026-12-22).

Before: 130/235 descriptions ended mid-sentence with "…" (fix_seo_meta.py hard-trim at 160)
and 2 were under 120 chars. This pass:
  - root calculators / hubs / 4 long-name state pages: explicit, complete copy (below);
  - 51 states-airbnb pages: rebuilt from state_str_data (lodging rate, income tax, ADR,
    occupancy, year-1 cost-seg tax swing) -> 137-159 chars;
  - 51 states-renovation pages: rebuilt from state_reno_data (RSMeans index, median home,
    renovation sales tax) -> 136-152 chars;
  - untouched: states LLC pages that were already complete, states-mortgage pages that were
    already complete, 404.html (noindex), privacy.html (156).

Idempotent. Run from repo root:  python3 tools/fix_descriptions.py [--dry]
"""
import os
import re
import sys
import html

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
os.chdir(ROOT)
DRY = "--dry" in sys.argv
MINLEN, MAXLEN = 120, 160

EXPLICIT = {
    # ---- root calculators (complete sentences, primary keyword first)
    "airbnb-cohost-calculator.html": "Free 2026 Airbnb co-host calculator: nightly rate, occupancy, Airbnb's 15.5% single host fee, co-host % and turnover cost → monthly payout and owner net.",
    "airbnb-str-tax-depreciation-calculator.html": "Free 2026 Airbnb / VRBO tax calculator: purchase price, land %, rent, costs and marginal tax → 27.5-year depreciation vs cost segregation and year-1 tax swing.",
    "ecommerce-roas-break-even-calculator.html": "Free 2026 ecommerce ROAS calculator: AOV, COGS, shipping, payment fee % and return rate → contribution margin, break-even ROAS and max CPA.",
    "401k-roth-ira-fire-retirement-calculator.html": "Free 2026 401(k), Roth IRA and FIRE calculator: age, assets, salary, employer match and expected return → Coast FIRE, 4% rule and FIRE number.",
    "home-renovation-roi-bid-calculator.html": "Free home renovation calculator: budget, scope weights, 10–20% contingency and three contractor bids → all-in cost, ROI and the highest bid that fits.",
    "homebuyer-cash-to-close-calculator.html": "Free 2026 homebuyer calculator: home price, down payment %, rate, closing costs %, taxes and insurance → true cash to close, monthly P&I, PMI and LTV.",
    "gc-construction-job-cost-retainage-calculator.html": "Free 2026 contractor calculator: contract, change orders, billing % complete, retainage and paid to date, material, labor and sub cost → draw schedule.",
    "restaurant-food-cost-calculator.html": "Free 2026 restaurant food cost calculator: pack cost, yield % and portion → EP cost per gram, plate cost, food cost % and menu engineering matrix.",
    "saas-unit-economics-runway-calculator.html": "Free 2026 SaaS unit economics calculator: MRR, customers, gross margin, churn and CAC → ARPA, LTV, LTV:CAC, payback, NRR, Rule of 40 and cash runway.",
    "small-business-quarterly-tax-calculator.html": "Free 2026 Schedule C quarterly tax calculator for freelancers and single-member LLCs: net profit and state rate → SE tax, QBI deduction and Q1–Q4 payments.",
    "tiktok-shop-margin-calculator.html": "Free 2026 TikTok Shop profit calculator: price, COGS, referral fee, affiliate commission, FBT, ad ROAS and refunds → net margin and break-even ROAS.",
    "wedding-budget-vendor-calculator.html": "Free wedding budget calculator: total budget, guest count, region weights, catering per plate and service → cost per guest and what is left for other vendors.",
    "youtube-rpm-creator-profit-calculator.html": "Free YouTube RPM calculator: monthly views, RPM, sponsorships, editor costs and tax rate → AdSense revenue, sponsor share, take-home profit and break-even.",
    "import-tariff-landed-cost-calculator.html": "Free 2026 import landed cost calculator: FOB, freight, insurance, duty (MFN, Section 301), MPF, HMF, brokerage and 3PL → true landed cost per unit and margin.",
    "llc-vs-scorp-tax-savings-calculator.html": "Free 2026 LLC vs S-Corp calculator: net profit, state tax and reasonable salary → self-employment tax vs payroll tax, QBI, annual savings and break-even.",
    "mortgage-extra-payment-payoff-calculator.html": "Free 2026 mortgage payoff calculator: loan amount, rate, term and extra monthly, annual or lump-sum payments → interest saved, months cut and new payoff date.",
    "freelance-hourly-rate-retainer-calculator.html": "Free 2026 freelance hourly rate calculator: take-home target, self-employment and income tax %, billable hours and utilization → minimum and target rate.",
    "etsy-vs-shopify-profit-margin-calculator.html": "Free 2026 Etsy vs Shopify calculator: price, shipping, COGS, monthly orders and Offsite Ads → profit per order, fees, effective fee rate and break-even orders.",
    "1099-tax-calculator.html": "Free 2026 1099 quarterly tax calculator: expected net profit, last year's tax and AGI → IRS safe-harbor payment, 90%/100%/110% test and 1040-ES due dates.",
    # ---- hubs
    "kits.html": "All 55 KoraKit Lab digital kits and 3 Chrome extensions (58 products) plus 23 free calculators: Etsy and Airbnb profit spreadsheets, tax, bookkeeping and more.",
    "states/index.html": "All 50 US states + DC LLC vs S-Corp calculators for 2026: each state's top income tax rate, S-Corp entity-level tax, minimum fee and annual tax savings.",
    "states-airbnb/index.html": "All 50 states + DC Airbnb STR tax calculators for 2026: state lodging tax, top income tax, market ADR, occupancy, gross rent and year-1 tax swing.",
    "states-mortgage/index.html": "All 50 states + DC mortgage payoff and property tax calculators for 2026: effective property tax rate, median home, homeowners insurance and monthly PITI.",
    "states-renovation/index.html": "All 50 states + DC home renovation calculators for 2026: RSMeans cost index, median home value, renovation sales tax, project cost and default ROI.",
    # ---- the 4 state pages whose generated description was cut at 160
    "states/california-llc-vs-scorp-tax-calculator.html": "2026 California LLC vs S-Corp calculator: 13.3% state tax + 1.5% franchise tax. On $180,000 an S-Corp saves $5,996 after $3,300 costs; break-even $119,919.",
    "states/district-of-columbia-llc-vs-scorp-tax-calculator.html": "2026 District of Columbia LLC vs S-Corp calculator: 10.75% + 8.25% franchise tax. On $180,000 an S-Corp saves $10,552 after $2,750 costs; break-even $105,878.",
    "states/illinois-llc-vs-scorp-tax-calculator.html": "2026 Illinois LLC vs S-Corp calculator: 4.95% state tax + 1.5% replacement tax. On $180,000 an S-Corp saves $6,930 after $2,500 costs; break-even $114,552.",
    "states-mortgage/district-of-columbia-mortgage-extra-payment-calculator.html": "2026 DC mortgage calculator: 0.60% property tax rate (34th), $715,500 median home, $1,498/yr insurance → monthly PITI and extra-payment interest saved.",
}


def pct(v):
    return ("%.2f" % v).rstrip("0").rstrip(".") + "%"


def build_airbnb():
    import state_str_data as D
    import str_calc as C
    out = {}
    for sd in D.STATES:
        d = C.state_defaults(sd)
        r = C.calculate_str_tax(d)
        swing = C.signed_money0(r["taxSwing"])
        occ = pct(sd["occ"])[:-1]
        out["states-airbnb/%s-airbnb-str-tax-calculator.html" % sd["slug"]] = (
            "2026 %s Airbnb STR tax calculator: %s lodging tax, %s income tax, $%s ADR at %s%% occupancy"
            " — year-1 cost segregation swing %s."
            % (sd["name"], pct(sd["lodging_rate"]), pct(sd["income"]), sd["adr"], occ, swing))
    return out


def build_reno():
    import state_reno_data as D
    import build_states_renovation_pseo as B
    out = {}
    for sd in D.STATES:
        v = B.state_values(sd)
        out["states-renovation/%s-home-renovation-cost-calculator.html" % sd["slug"]] = (
            "2026 %s home renovation cost calculator: RSMeans index %s, $%s median home, %s%% sales tax."
            " All-in cost, ROI, 3 contractor bids."
            % (sd["name"], v["index"], v["home"], v["sales"]))
    return out


def main():
    targets = dict(EXPLICIT)
    for k, v in list(build_airbnb().items()) + list(build_reno().items()):
        if k in targets:
            raise SystemExit("overlap " + k)
        targets[k] = v
    bad = [(p, len(t)) for p, t in targets.items() if not (MINLEN <= len(t) <= MAXLEN)]
    if bad:
        raise SystemExit("out of range: %s" % bad[:10])
    dups = {}
    for p, t in targets.items():
        dups.setdefault(t, []).append(p)
    dups = {t: ps for t, ps in dups.items() if len(ps) > 1}
    if dups:
        raise SystemExit("duplicate descriptions: %s" % list(dups.items())[:3])

    changed = 0
    missing = []
    for p, new in sorted(targets.items()):
        if not os.path.isfile(p):
            missing.append(p)
            continue
        s = open(p, encoding="utf-8").read()
        m = re.search(r'(<meta name="description" content=")([^"]*)(")', s)
        if not m:
            missing.append(p)
            continue
        cur = html.unescape(m.group(2))
        if cur == new:
            continue
        changed += 1
        if DRY:
            print("~ %s\n    %d %s\n -> %d %s" % (p, len(cur), cur, len(new), new))
            continue
        esc = html.escape(new, quote=True)
        s = s[:m.start(2)] + esc + s[m.end(2):]
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(s)
    print("descriptions targeted=%d changed=%d missing=%s" % (len(targets), changed, missing[:5]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
