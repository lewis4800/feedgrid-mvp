#!/usr/bin/env python3
"""Build the 51-jurisdiction (50 states + DC) pSEO mortgage payoff + property tax +
PITI calculator pages.

Outputs
  work/feedgrid-mvp/states-mortgage/{slug}-mortgage-extra-payment-calculator.html  (51)
  work/feedgrid-mvp/states-mortgage/index.html                                     (hub)
  updates sitemap.xml (51 state URLs + hub = 52 new URLs, lastmod 2026-12-20)
  patches mortgage-extra-payment-payoff-calculator.html and kits.html with links to
  ./states-mortgage/index.html (idempotent)

The CSS is lifted from the national mortgage calculator page so every state page
is visually identical to the base tool. The calculator JS is the same core() with
a state page addition: PITI (property tax on the home value at the state's
effective rate + homeowners insurance + HOA), pre-set to the state's median home
value, effective property tax rate and average homeowners insurance premium.

Run:  python3 tools/build_states_mortgage_pseo.py
"""
import html
import json
import os
import re

import state_mortgage_data as D
import mortgage_calc as C

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SITE = "https://lewis4800.github.io/feedgrid-mvp"
BASE_NAME = "mortgage-extra-payment-payoff-calculator.html"
BASE_PATH = os.path.join(ROOT, BASE_NAME)
OUT_DIR = os.path.join(ROOT, "states-mortgage")
LAST_MOD = "2026-12-20"
HUB_URL = SITE + "/states-mortgage/index.html"

ETSY_LISTING = "https://korakitlab.etsy.com/listing/4644030847"
KO_FI = "https://ko-fi.com/s/3afc6f9dbb"
PAYHIP = "https://payhip.com/b/bHxUR"
SALE_LABEL = "Launch Sale: 20% Off on Etsy (Dec 20\u201327)"
US_MEDIAN_HOME = 371100
NO_INCOME_TAX = {"AK", "FL", "NV", "NH", "SD", "TN", "TX", "WA", "WY"}


def esc(s):
    return html.escape(str(s), quote=True)


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s)


def state_url(sd):
    return "%s/states-mortgage/%s-mortgage-extra-payment-calculator.html" % (SITE, sd["slug"])


def state_path(sd):
    return "states-mortgage/%s-mortgage-extra-payment-calculator.html" % sd["slug"]


def read_base_css():
    with open(BASE_PATH, encoding="utf-8") as f:
        base = f.read()
    m = re.search(r"<style>(.*?)</style>", base, re.S)
    if not m:
        raise SystemExit("base calculator <style> block not found")
    return m.group(1)


def rank_text(sd):
    if sd["abbr"] == "DC":
        return "D.C. — 34th if ranked with states"
    n = int(re.sub(r"\D", "", sd["rank"]))
    suffix = {1: "st", 2: "nd", 3: "rd"}.get(n if n < 20 else n % 10, "th")
    return "#%d%s of 50 states" % (n, suffix)


def span(m):
    return C.span_text(m)


def fmt_state_text(txt, sd, tax_annual, tax_monthly):
    """Fill {home}/{ins}/{ptax}/{loan}/{tax_annual}/{tax_monthly} in state copy."""
    return txt.format(
        home="{:,}".format(sd["home"]), ins="{:,}".format(sd["ins"]), ptax="%.2f" % sd["ptax"],
        loan="{:,}".format(int(round(sd["home"] * 0.8 / 1000.0)) * 1000),
        tax_annual="{:,}".format(int(round(tax_annual))), tax_monthly="{:,.2f}".format(tax_monthly),
    )


# --------------------------------------------------------------------------- extra CSS
EXTRA_CSS = r"""
  .hero-facts{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:18px}
  .hero-facts .hf{background:var(--panel);border:1px solid var(--rule);border-radius:10px;padding:11px 12px;min-width:0}
  .hero-facts .hf .k{font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:var(--faint);font-weight:700}
  .hero-facts .hf .v{font-family:var(--serif);font-size:22px;line-height:1.15;margin-top:3px;font-weight:700}
  .hero-facts .hf .s{font-size:11.5px;color:var(--muted);margin-top:3px;line-height:1.35}
  .intro-links{display:flex;flex-wrap:wrap;gap:8px 14px;margin-top:12px;font-size:13.5px}
  .intro-links a{font-weight:700}

  .state-box{margin-top:14px;background:var(--panel);border:1px solid var(--rule);border-radius:14px;padding:20px 22px}
  .state-box h2{font-family:var(--serif);font-size:clamp(22px,3vw,28px);margin:0 0 4px}
  .state-box .sb-sub{font-size:12.5px;color:var(--muted);margin:0 0 12px;line-height:1.5}
  .sb-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr));gap:10px}
  .sb-item{background:#FCFAF4;border:1px solid var(--rule);border-radius:10px;padding:12px 13px;min-width:0}
  .sb-item .k{font-size:10px;letter-spacing:.11em;text-transform:uppercase;color:var(--accent);font-weight:700}
  .sb-item b{display:block;font-family:var(--serif);font-size:21px;line-height:1.18;margin:2px 0 4px}
  .sb-item p{font-size:12px;color:var(--muted);margin:0;line-height:1.45}
  .sb-notes{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:10px;margin-top:10px}
  .sb-note{background:#FCFAF4;border:1px solid var(--rule);border-radius:10px;padding:12px 14px;min-width:0}
  .sb-note .k{font-size:10px;letter-spacing:.11em;text-transform:uppercase;color:var(--accent);font-weight:700}
  .sb-note p{font-size:13px;color:var(--muted);line-height:1.55;margin:4px 0 0}
  .sb-src{font-size:11.5px;color:var(--faint);margin:12px 0 0;line-height:1.5}
  .sb-src a{color:var(--muted)}

  .stat-row{grid-template-columns:repeat(4,minmax(0,1fr))}
  .stat-row .stat:first-child{grid-column:auto}
  .stat .v{font-size:20px}

  table.ledger.piti{margin-top:14px}
  table.ledger.piti tr.total td.r{color:#8FE3B0}

  .cta-grid.two-up{grid-template-columns:repeat(2,minmax(0,1fr))}
  .cta-grid.two-up .cta-main{grid-column:auto;grid-template-columns:1fr;align-items:start;gap:14px}
  .cta-grid.two-up .cta-main .cta-prev{max-height:280px;object-fit:cover;object-position:top}

  .hub-table{min-width:760px}
  .hub-table td.r{text-align:right;font-family:var(--mono)}
  .hub-table td.small{font-size:11.5px;color:var(--muted);font-weight:400}
  .rank-pill{display:inline-block;font-family:var(--mono);font-size:11px;font-weight:700;background:#FCFAF4;border:1px solid var(--rule);border-radius:999px;padding:1px 7px;margin-left:4px;color:var(--muted)}
  .list-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px;margin-top:14px}
  .list-box{background:var(--panel);border:1px solid var(--rule);border-radius:14px;padding:18px 20px}
  .list-box h3{font-size:12px;letter-spacing:.16em;text-transform:uppercase;color:var(--accent);margin:0 0 8px;font-weight:700}
  .list-box ol,.list-box ul{margin:0;padding-left:20px;font-size:13.5px;line-height:1.7}
  .list-box li span{color:var(--muted);font-size:12px}
  .list-box a{color:var(--accent2);font-weight:600}

  @media (max-width:920px){
    .hero-facts{grid-template-columns:1fr 1fr}
    .cta-grid.two-up{grid-template-columns:1fr}
  }
  @media (max-width:560px){
    .stat-row{grid-template-columns:1fr 1fr}
    .stat-row .stat:first-child{grid-column:auto}
    .hero-facts{grid-template-columns:1fr 1fr}
    .sb-grid{grid-template-columns:1fr 1fr}
  }
"""


# --------------------------------------------------------------------------- shared bits
def res_cta_html(r, p):
    return """
        <div class="res-cta" id="resCta" aria-label="Full spreadsheet OS">
          <a class="rc-sale" href="%(etsy)s" target="_blank" rel="noopener">%(sale)s &rarr;</a>
          <p class="rc-price sale-only">Etsy 20%% Off Launch Sale (Dec 20&ndash;27): <s>$11.90</s> &rarr; <b>$9.52</b></p>
          <div class="rc-k">N&deg;55 &middot; Personal Finance, Net Worth, Debt Snowball &amp; FIRE OS &middot; $11.90 Launch Price</div>
          <p class="rc-line">This payoff cuts <b id="rcSave">%(save)s</b> of interest and <b id="rcMonths">%(months)s</b> off a <b id="rcLoan">%(loan)s</b> loan &mdash; a new payoff date of <b id="rcDate">%(date)s</b>. The full OS puts this mortgage inside your net worth: a 12-account balance sheet, 19 spending categories with a 50/30/20 scorecard, a six-debt snowball-vs-avalanche engine, 30 subscriptions with a CANCEL / REVIEW / KEEP verdict and a 50-year FIRE projection, plus the new What-If Scenario Studio: 9 tabs, 5,631 formulas.</p>
          <a class="rc-btn" href="%(kofi)s" target="_blank" rel="noopener" data-kit="kit-55-finance">Get the full Personal Finance OS (Excel + Google Sheets)</a>
          <p class="rc-trust"><span>Instant download</span><span>0 formula errors verified &middot; 5,631 live formulas</span><span>9-tab Excel &amp; Google Sheets + 14-page PDF playbook</span><span>New What-If Scenario Studio tab</span></p>
          <p class="rc-more">Kit card on the hub: <a href="../kits.html#kit-55-finance">N&deg;55 Personal Finance, Net Worth, Debt Snowball &amp; FIRE OS &mdash; $11.90</a> &middot; Also on Payhip: <a href="%(payhip)s" target="_blank" rel="noopener">Personal Finance OS &mdash; $11.90</a> &middot; on Etsy: <a href="%(etsy)s" target="_blank" rel="noopener">Personal Finance OS &mdash; $11.90</a>.</p>
        </div>""" % {
        "etsy": ETSY_LISTING, "kofi": KO_FI, "payhip": PAYHIP, "sale": SALE_LABEL,
        "save": C.money0(r["interestSaved"]), "months": "%d months" % r["monthsSaved"],
        "loan": C.money0(r["loan"]), "date": r["_extraDate"],
    }


def cta_grid_html(sd):
    return """
    <section class="cta-grid two-up" aria-label="Next step">
      <div class="cta cta-main">
        <figure class="cta-shot"><img class="cta-prev" src="../assets/previews/kit-55.webp" width="640" height="480" decoding="async" alt="Personal Finance, Net Worth, Debt Snowball &amp; FIRE OS — dashboard preview" /></figure>
        <div class="cta-body">
          <a class="sale-flag" href="%(etsy)s" target="_blank" rel="noopener">%(sale)s</a>
          <p class="cta-sale-price sale-only">Etsy 20%% Off Launch Sale (Dec 20&ndash;27): <s>$11.90</s> &rarr; <b>$9.52</b></p>
          <span class="num">N&deg;55 &middot; $11.90 Launch Price &middot; Ko-fi</span>
          <h3>Personal Finance, Net Worth, Debt Snowball &amp; FIRE OS (2026)</h3>
          <p>Nine-tab workbook + 14-page playbook: 5,631 formulas, 11 charts, plus the new What-If Scenario Studio. 19 spending categories with a 50/30/20 scorecard, a 72-month snowball-vs-avalanche engine, 12 asset accounts and allocation, 30 subscriptions with a CANCEL / REVIEW / KEEP verdict, and a 50-year FIRE projection. Excel &amp; Google Sheets, no macros.</p>
          <p class="cta-export">Put this %(state)s mortgage into the full 9-tab Excel &amp; Google Sheets OS</p>
          <p class="cta-trust"><span>Instant download</span><span>0 formula errors verified &middot; 5,631 live formulas</span><span>9-tab Excel &amp; Google Sheets + 14-page PDF playbook</span><span>New What-If Scenario Studio tab</span></p>
          <a class="btn" href="%(kofi)s" target="_blank" rel="noopener" data-kit="kit-55-finance">Get the workbook &mdash; $11.90</a>
          <span class="url">ko-fi.com/s/3afc6f9dbb</span>
          <p class="alt-links">Kit card on the hub: <a href="../kits.html#kit-55-finance">N&deg;55 Personal Finance OS</a> &middot; Also on <a href="%(payhip)s" target="_blank" rel="noopener">Payhip</a> &middot; <a href="%(etsy)s" target="_blank" rel="noopener">Etsy</a> (20%% off through Dec 27)</p>
        </div>
      </div>
      <div class="cta">
        <span class="num">50 states + DC &middot; free</span>
        <h3>Compare another state &mdash; the full 51-jurisdiction hub</h3>
        <p>Every state's 2026 effective property tax rate, median home value, average homeowners insurance, monthly PITI on a median home and the $200/mo payoff saving in one table &mdash; plus the national calculator with all 50 states.</p>
        <p>Running a business too? <a href="../llc-vs-scorp-tax-savings-calculator.html">LLC vs S-Corp tax calculator</a> &middot; <a href="../states/index.html">50-state LLC vs S-Corp hub</a>.</p>
        <a class="btn" href="./index.html">Browse All 50 State Mortgage Calculators &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/states-mortgage/</span>
        <p class="alt-links">National version: <a href="../mortgage-extra-payment-payoff-calculator.html">Mortgage Extra Payment &amp; Payoff Calculator</a> &middot; <a href="../kits.html">All 55 kits</a></p>
      </div>
    </section>""" % {"etsy": ETSY_LISTING, "kofi": KO_FI, "payhip": PAYHIP, "sale": SALE_LABEL, "state": esc(sd["name"])}


FOOTER_LINKS = """<a href="../etsy-fee-calculator.html">Etsy fee</a> &middot; <a href="../1099-tax-calculator.html">1099 tax</a> &middot; <a href="../airbnb-cohost-calculator.html">Airbnb co-host</a> &middot; <a href="../homebuyer-cash-to-close-calculator.html">Homebuyer cash-to-close</a> &middot; <a href="../import-tariff-landed-cost-calculator.html">Import landed cost</a> &middot; <a href="../restaurant-food-cost-calculator.html">Restaurant food cost</a> &middot; <a href="../saas-unit-economics-runway-calculator.html">SaaS runway</a> &middot; <a href="../tiktok-shop-margin-calculator.html">TikTok Shop margin</a> &middot; <a href="../debt-snowball-avalanche-fire-calculator.html">Debt snowball &amp; FIRE</a> &middot; <a href="../small-business-quarterly-tax-calculator.html">Quarterly tax</a> &middot; <a href="../wedding-budget-vendor-calculator.html">Wedding budget</a> &middot; <a href="../home-renovation-roi-bid-calculator.html">Renovation ROI</a> &middot; <a href="../airbnb-str-tax-depreciation-calculator.html">Airbnb STR tax</a> &middot; <a href="../youtube-rpm-creator-profit-calculator.html">YouTube RPM &amp; profit</a> &middot; <a href="../gc-construction-job-cost-retainage-calculator.html">GC retainage &amp; draw</a> &middot; <a href="../llc-vs-scorp-tax-savings-calculator.html">LLC vs S-Corp</a> &middot; <a href="../etsy-vs-shopify-profit-margin-calculator.html">Etsy vs Shopify</a> &middot; <a href="../401k-roth-ira-fire-retirement-calculator.html">401k &amp; FIRE</a> &middot; <a href="../freelance-hourly-rate-retainer-calculator.html">Freelance rate</a> &middot; <a href="../ecommerce-roas-break-even-calculator.html">ROAS break-even</a> &middot; <a href="../privacy.html">Privacy</a>"""


def footer_html():
    return """
  <footer>
    <span>&copy; 2026 KoraKit Lab &middot; Free tool &middot; Built by An Man &middot; <a href="mailto:polo4800@gmail.com">polo4800@gmail.com</a></span>
    <span><a href="./index.html">All 50 state mortgage calculators</a> &middot; <a href="../mortgage-extra-payment-payoff-calculator.html">Mortgage payoff (national)</a> &middot; <a href="../states/index.html">50-state LLC vs S-Corp</a> &middot; <a href="../kits.html">All kits</a> &middot; """ + FOOTER_LINKS + """</span>
  </footer>"""


# --------------------------------------------------------------------------- FAQ
def build_faq(sd, r, p, brackets):
    name = sd["name"]
    abbr = sd["abbr"]
    home = sd["home"]
    ins = sd["ins"]
    ptax = sd["ptax"]
    tax_annual = p["annualTax"]
    tax_monthly = p["monthlyTax"]
    ins_m = p["monthlyIns"]
    b200, b500, b200l = brackets[1], brackets[2], brackets[3]
    ratio = ins / tax_annual if tax_annual else 0
    ratio_txt = ("%.1f&times; the property tax" % ratio) if ratio >= 1 else ("%.0f%% of the property tax" % (ratio * 100))
    salt_extra = (" Because %s levies no state individual income tax, the property tax bill is the main item under that cap." % esc(name)) if abbr in NO_INCOME_TAX else ""

    faq = []
    faq.append((
        "How much is property tax on a $%s home in %s?" % ("{:,}".format(home), esc(name)),
        "The average effective property tax rate in %s is <b>%s%%</b> (%s, Tax Foundation 2024, from U.S. Census ACS data). On the <b>$%s</b> median %s home that is about <b>%s a year</b> &mdash; %s a month held in escrow. The effective rate is what owner-occupants actually paid divided by home value; your own bill follows the county's assessed value &times; local mill rate, and the state rules are summarized in the %s box above."
        % (esc(name), ("%.2f" % ptax), rank_text(sd), "{:,}".format(home), esc(name), C.money0(tax_annual), C.money2(tax_monthly), esc(name))
    ))
    faq.append((
        "How much is homeowners insurance in %s?" % esc(name),
        "Homeowners insurance in %s averages about <b>%s a year</b> (%s a month) for a $300,000 dwelling with a $1,000 deductible (2025 state average, Quadrant/Bankrate data) &mdash; %s on the median home. Standard policies exclude flood, which is a separate policy. Your own quote depends on the home's age and roof, the deductible, claims history and distance from the coast."
        % (esc(name), C.money0(ins), C.money2(ins_m), ratio_txt)
    ))
    faq.append((
        "What is the monthly payment (PITI) on a $%s home in %s?" % ("{:,}".format(home), esc(name)),
        "With 20%% down on the $%s median %s home you finance <b>%s</b> at 6.50%% for 30 years: principal and interest <b>%s</b> a month. Add property tax of %s and homeowners insurance of %s, and the monthly <b>PITI is about %s</b> (%s a year) &mdash; before HOA dues or PMI. The calculator above uses these %s defaults; change the price, rate, tax rate or insurance and the PITI and payoff numbers update as you type."
        % ("{:,}".format(home), esc(name), C.money0(r["loan"]), C.money2(p["pi"]), C.money2(tax_monthly), C.money2(ins_m), C.money2(p["monthlyPITI"]), C.money0(p["annualPITI"]), esc(name))
    ))
    faq.append((
        "How much does an extra $200 or $500 a month save on a %s mortgage?" % esc(name),
        "On the %s sample loan at 6.50%% for 30 years: <b>+$200 a month</b> saves <b>%s</b> of interest and %s, paying off in <b>%s</b> instead of Dec 2056. <b>+$500 a month</b> saves <b>%s</b> and %s (paid off %s). Add a $5,000 one-time payment in month 12 on top of $200 a month and the saving rises to <b>%s</b> and %s. The four-bracket table below the calculator shows every row with the total extra paid."
        % (C.money0(r["loan"]), C.money0(b200["interestSaved"]), span(b200["monthsSaved"]), b200["payoff"],
           C.money0(b500["interestSaved"]), span(b500["monthsSaved"]), b500["payoff"],
           C.money0(b200l["interestSaved"]), span(b200l["monthsSaved"]))
    ))
    faq.append((
        "Is mortgage interest or property tax deductible in %s?" % esc(name),
        "Only if you itemize on Schedule A. IRS Publication 936 allows mortgage interest on home acquisition debt up to <b>$750,000</b> ($375,000 married filing separately) for debt secured after December 15, 2017. Your property tax bill (%s a year on the median home) and state income tax or sales tax share the SALT deduction, capped at <b>$40,400</b> for 2026 ($20,200 MFS), reduced for MAGI above $505,000 and returning to $10,000 in 2030.%s This calculator shows pre-tax numbers and is not tax advice."
        % (C.money0(tax_annual), salt_extra)
    ))
    faq.append((
        esc(sd["faq_q"]),
        esc(sd["faq_a"].format(
            tax_annual="{:,}".format(int(round(tax_annual))),
            tax_monthly="{:,.2f}".format(tax_monthly),
            home="{:,}".format(home), ins="{:,}".format(ins), loan="{:,}".format(int(r["loan"])),
            ptax="%.2f" % ptax,
        ))
    ))
    return faq


# --------------------------------------------------------------------------- state page
def build_state_page(sd, base_css):
    name = sd["name"]
    abbr = sd["abbr"]
    ptax = sd["ptax"]
    home = sd["home"]
    ins = sd["ins"]
    canon = state_url(sd)

    d = C.state_defaults(sd)
    r = C.calculate_mortgage(d)
    p = C.piti(d)
    brackets = C.bracket_rows(sd)
    start = C.parse_start(d["startMonth"])
    B, X = r["base"], r["extra"]
    base_last = C.date_at(start, B["months"] - 1)
    extra_last = C.date_at(start, X["months"] - 1)
    base_date = C.date_label(base_last)
    extra_date = C.date_label(extra_last)
    r["_extraDate"] = extra_date
    faq = build_faq(sd, r, p, brackets)

    b200, b500, b200l = brackets[1], brackets[2], brackets[3]
    tax_annual = p["annualTax"]
    tax_monthly = p["monthlyTax"]
    ins_m = p["monthlyIns"]
    pi = p["pi"]

    # ---------- title / description / keywords
    title = "%s Mortgage Payoff & Property Tax Calculator 2026 — PITI & Extra Payments | KoraKit Lab" % name
    desc = ("2026 %s mortgage calculator: pre-set to %s's %.2f%% effective property tax rate (%s) and $%s/yr home insurance. "
            "Median home $%s → %s loan at 6.50%%: %s/mo PITI, plus $200/mo and $500/mo extra-payment interest saved, a 4-bracket table and %s FAQ."
            % (name, name, ptax, rank_text(sd), "{:,}".format(ins), "{:,}".format(home),
               C.money0(r["loan"]), C.money0(p["monthlyPITI"]), name))
    keywords = ("%s mortgage calculator, %s property tax calculator, %s mortgage payoff calculator, %s PITI calculator 2026, "
                "%s extra payment calculator, %s homeowners insurance average, %s property tax rate 2026, %s median home value"
                % ((sd["slug"].replace("-", " "),) * 8))

    h1 = "In %s, $200 a month cuts <em>%s of interest</em> and %s off a typical %s mortgage." % (
        name, C.money0(b200["interestSaved"]), span(b200["monthsSaved"]), C.money0(r["loan"]))
    lede = ("This calculator is pre-set to <b>%s's %.2f%% effective property tax rate</b> (%s) and the state's average homeowners insurance of "
            "<b>$%s a year</b>, on the <b>$%s</b> median home (20%% down → <b>%s</b> loan at 6.50%% for 30 years). "
            "Add monthly, one-time or annual extra payments and see the <b>interest saved</b>, the <b>months cut</b>, the <b>new payoff date</b>, your "
            "<b>monthly PITI</b> (principal, interest, taxes and insurance) and the month-by-month schedule &mdash; recalculated as you type. "
            "Nothing you type is sent anywhere."
            % (esc(name), ptax, rank_text(sd), "{:,}".format(ins), "{:,}".format(home), C.money0(r["loan"])))

    facts = """
      <div class="hero-facts">
        <div class="hf"><div class="k">Effective property tax rate</div><div class="v">%.2f%%</div><div class="s">%s &middot; Tax Foundation 2024</div></div>
        <div class="hf"><div class="k">Median home value</div><div class="v">$%s</div><div class="s">U.S. Census ACS 2025 &middot; U.S. median $371,100</div></div>
        <div class="hf"><div class="k">Avg homeowners insurance</div><div class="v">$%s/yr</div><div class="s">2025 state average &middot; $300k dwelling</div></div>
        <div class="hf"><div class="k">Monthly PITI on median home</div><div class="v">%s/mo</div><div class="s">P&amp;I %s + tax %s + ins %s</div></div>
      </div>""" % (
        ptax, esc(rank_text(sd)), "{:,}".format(home), "{:,}".format(ins),
        C.money0(p["monthlyPITI"]), C.money0(pi), C.money0(tax_monthly), C.money0(ins_m))

    # ---------- result panel static values
    bonus_parts = []
    if r["lumpSum"] > 0:
        bonus_parts.append("%s in mo %d" % (C.money0(r["lumpSum"]), r["lumpMonth"]))
    if r["extraAnnual"] > 0:
        bonus_parts.append("%s / yr" % C.money0(r["extraAnnual"]))
    bonus_txt = " + ".join(bonus_parts) if bonus_parts else "&mdash;"
    monthly_rate = r["rate"] / 12 / 100
    co_parts = []
    if r["extraMonthly"] > 0:
        co_parts.append("$%s/mo" % "{:,}".format(int(round(r["extraMonthly"]))))
    if r["lumpSum"] > 0:
        co_parts.append("%s in month %d" % (C.money0(r["lumpSum"]), r["lumpMonth"]))
    if r["extraAnnual"] > 0:
        co_parts.append("%s every 12th month" % C.money0(r["extraAnnual"]))
    co_extra_sub = "%d payments" % X["months"] + (" &middot; " + " + ".join(co_parts) if co_parts else " &middot; no extra payments") + " &middot; paid off " + extra_date
    save_label = "interest saved &middot; paid off %s earlier &middot; %s instead of %s" % (span(r["monthsSaved"]), extra_date, base_date)

    result_html = """
      <section class="result" id="result" aria-live="polite">
        <h2>Interest saved, time cut and the new payoff date</h2>
        <div id="saveBig" class="bignum pos">%(saveBig)s</div>
        <div class="biglab" id="saveLab">%(saveLab)s</div>

        %(resCta)s

        <div class="stat-row">
          <div class="stat">
            <div class="k">Interest saved</div>
            <div class="v pos" id="rsSave">%(saveBig)s</div>
            <div class="s" id="rsSaveSub">baseline %(intBase0)s &rarr; with extra %(intExtra0)s</div>
          </div>
          <div class="stat">
            <div class="k">Time saved</div>
            <div class="v acc" id="rsTime">%(spanSaved)s</div>
            <div class="s" id="rsTimeSub">%(xMonths)d payments (%(xSpan)s) instead of %(bMonths)d (%(bSpan)s)</div>
          </div>
          <div class="stat">
            <div class="k">New payoff date</div>
            <div class="v" id="rsDate">%(extraDate)s</div>
            <div class="s" id="rsDateSub">from %(startLbl)s &middot; %(mSaved)d months earlier than %(baseDate)s</div>
          </div>
          <div class="stat">
            <div class="k">Monthly PITI (tax + insurance)</div>
            <div class="v" id="rsPiti">%(piti0)s/mo</div>
            <div class="s" id="rsPitiSub">P&amp;I %(pi0)s + tax %(taxM0)s + ins %(insM0)s</div>
          </div>
        </div>

        <div class="table-scroll">
          <table class="cmp" aria-label="Original loan vs loan with extra payments">
            <thead><tr><th>At <span id="cmpRate">%(rateTxt)s</span> for <span id="cmpTerm">%(termTxt)s</span> years</th><th>Original loan</th><th>With extra payments</th></tr></thead>
            <tbody>
              <tr><td>Monthly payment (P&amp;I)</td><td class="r" id="cmpPayBase">%(pay0)s</td><td class="r" id="cmpPayExtra">%(pay0)s</td></tr>
              <tr><td>Extra &mdash; monthly</td><td class="r" id="cmpEmBase">$0</td><td class="r" id="cmpEmExtra">+%(em0)s / mo</td></tr>
              <tr><td>Extra &mdash; one-time / annual</td><td class="r" id="cmpBonusBase">&mdash;</td><td class="r" id="cmpBonusExtra">%(bonusTxt)s</td></tr>
              <tr><td>Total interest</td><td class="r" id="cmpIntBase">%(intBase0)s</td><td class="r" id="cmpIntExtra">%(intExtra0)s</td></tr>
              <tr><td>Total paid (principal + interest)</td><td class="r" id="cmpPaidBase">%(paidBase0)s</td><td class="r" id="cmpPaidExtra">%(paidExtra0)s</td></tr>
              <tr><td>Payoff time</td><td class="r" id="cmpTermBase">%(bMonths)d mo &middot; %(bSpan)s</td><td class="r" id="cmpTermExtra">%(xMonths)d mo &middot; %(xSpan)s</td></tr>
              <tr><td>Payoff date</td><td class="r" id="cmpDateBase">%(baseDate)s</td><td class="r" id="cmpDateExtra">%(extraDate)s</td></tr>
              <tr><td>Total extra paid to principal</td><td class="r" id="cmpExtraBase">$0.00</td><td class="r" id="cmpExtraExtra">%(extraTotal0)s</td></tr>
              <tr class="total"><td>Interest saved with extra payments</td><td class="r">&mdash;</td><td class="r pos" id="cmpSaved">%(signedSaved)s</td></tr>
            </tbody>
          </table>
        </div>

        <table class="ledger" aria-label="Loan and extra payment ledger">
          <tbody>
            <tr><td>Loan amount</td><td class="r" id="lLoan">%(loan0)s</td></tr>
            <tr><td>Annual rate &middot; term<span class="sub" id="lRateSub">%(rate2)s%% &middot; %(termTxt)s years (%(bMonths)d payments)</span></td><td class="r" id="lRate">%(rateTxt)s</td></tr>
            <tr><td>Scheduled payment (P&amp;I)<span class="sub" id="lPaySub">%(loan0)s &times; %(mRatePct)s%% &divide; (1 &minus; %(mRate6)s<sup>&minus;%(bMonths)d</sup>)</span></td><td class="r" id="lPay">%(pay0)s</td></tr>
            <tr><td>Extra &mdash; monthly</td><td class="r" id="lEm">%(em0)s</td></tr>
            <tr><td>Extra &mdash; one-time<span class="sub" id="lLumpSub">applied in month %(lumpMonth)d &middot; %(lumpDate)s</span></td><td class="r" id="lLump">%(lump0)s</td></tr>
            <tr><td>Extra &mdash; annual<span class="sub">every 12th month</span></td><td class="r" id="lAnnual">%(annual0)s</td></tr>
            <tr><td>Total extra paid to principal<span class="sub" id="lExtraSub">over %(xMonths)d payments</span></td><td class="r" id="lExtraTotal">%(extraTotal0)s</td></tr>
            <tr><td>Total interest &mdash; original loan</td><td class="r" id="lIntBase">%(intBase0)s</td></tr>
            <tr><td>Total interest &mdash; with extra payments</td><td class="r" id="lIntExtra">%(intExtra0)s</td></tr>
            <tr class="total"><td>Interest saved<span class="sub" id="lSavedSub">%(pctOfBase)s of the original interest</span></td><td class="r" id="lSaved">%(saved2)s</td></tr>
            <tr><td>Payments to payoff<span class="sub" id="lTermSub">%(bMonths)d &rarr; %(xMonths)d &middot; %(mSaved)d payments saved (%(spanSaved)s)</span></td><td class="r" id="lMonths">%(xMonths)d</td></tr>
            <tr><td>Payoff date<span class="sub" id="lDateSub">%(baseDate)s &rarr; %(extraDate)s</span></td><td class="r" id="lDate">%(extraDate)s</td></tr>
          </tbody>
        </table>

        <table class="ledger piti" id="pitiLedger" aria-label="Monthly PITI breakdown — principal, interest, property tax and insurance">
          <tbody>
            <tr><td>Home value used for property tax<span class="sub" id="pitiHomeSub">%(_name)s median home &middot; ACS 2025</span></td><td class="r" id="pitiHome">%(home0)s</td></tr>
            <tr><td>Effective property tax rate<span class="sub" id="pitiRateSub">Tax Foundation 2024 &middot; %(_rank)s</span></td><td class="r" id="pitiRate">%(ptax2)s%%</td></tr>
            <tr><td>Property tax<span class="sub" id="pitiTaxSub">%(taxA0)s a year (%(home0)s &times; %(ptaxTxt)s%%)</span></td><td class="r" id="pitiTax">%(taxM0)s / mo</td></tr>
            <tr><td>Homeowners insurance<span class="sub" id="pitiInsSub">%(ins0)s a year &middot; 2025 state average</span></td><td class="r" id="pitiIns">%(insM0)s / mo</td></tr>
            <tr><td>HOA dues (optional)</td><td class="r" id="pitiHoa">$0.00 / mo</td></tr>
            <tr><td>Principal &amp; interest (scheduled payment)</td><td class="r" id="pitiPI">%(pay0)s</td></tr>
            <tr class="total"><td>Total monthly PITI<span class="sub" id="pitiAnnualSub">%(pitiAnnual0)s a year</span></td><td class="r pos" id="pitiTotal">%(piti0)s / mo</td></tr>
            <tr><td>With extra payment<span class="sub" id="pitiExtraSub">PITI + %(em0)s extra each month</span></td><td class="r" id="pitiExtra">%(pitiExtra0)s / mo</td></tr>
          </tbody>
        </table>

        <div class="callout two">
          <div>
            <div class="t">Total interest &middot; original loan</div>
            <div class="n" id="coBaseInt">%(intBaseRounded)s</div>
            <div class="s" id="coBaseSub">%(bMonths)d payments of %(pay0)s &middot; %(bSpan)s &middot; P&amp;I only</div>
          </div>
          <div>
            <div class="t">Total interest &middot; with extra payments</div>
            <div class="n" id="coExtraInt">%(intExtraRounded)s</div>
            <div class="s" id="coExtraSub">%(coExtraSub)s</div>
          </div>
        </div>

        <div class="warn" id="warn" hidden></div>

        <p class="note-foot">
          Sample figures are editable and come from one fictional loan &mdash; %(loan0)s at 6.50%% for 30 years, first payment Jan 2027 (USD).
          Property tax is the %(name2)s median home value &times; the %(ptaxTxt)s%% effective rate &divide; 12; homeowners insurance is the %(name2)s 2025 state average &divide; 12; HOA is $0 unless you enter one.
          Taxes, insurance, HOA dues, escrow and any prepayment penalty are assumptions, not predictions or advice &mdash; your county's assessed value and mill rate decide the real bill.
          Not tax, legal or financial advice &mdash; confirm your note terms and deduction rules with your lender and CPA.
        </p>
        <p class="note-foot" id="sources">
          <b>Sources &amp; last checked: 20 December 2026.</b> Effective property tax rate &mdash; Tax Foundation, &ldquo;Property Taxes by State and County, 2026&rdquo; (U.S. Census ACS 2024, B25082/B25090). Median home value &mdash; U.S. Census Bureau, American Community Survey 2025 1-year estimates, Table B25077. Average homeowners insurance &mdash; Quadrant Information Services 2025 state averages ($300,000 dwelling, $1,000 deductible; Bankrate/EverQuote state tables). Fixed-rate amortization, extra principal payments and prepayment penalties &mdash; Consumer Financial Protection Bureau (CFPB). Mortgage interest deduction, $750,000 acquisition-debt limit and Schedule A itemizing &mdash; IRS Publication 936; SALT cap $40,400 for 2026 &mdash; IRC &sect;164(b)(7) as amended by P.L. 119-21 and IRS 2026 Schedule A/1040-ES instructions. State property tax rules &mdash; %(srcName)s.
          <a href="https://taxfoundation.org/data/all/state/property-taxes-by-state-county/" target="_blank" rel="noopener">Tax Foundation: property taxes by state</a> &middot;
          <a href="https://www.census.gov/programs-surveys/acs" target="_blank" rel="noopener">U.S. Census ACS</a> &middot;
          <a href="https://www.consumerfinance.gov/consumer-tools/mortgages/" target="_blank" rel="noopener">CFPB: mortgages</a> &middot;
          <a href="https://www.irs.gov/publications/p936" target="_blank" rel="noopener">IRS Publication 936</a> &middot;
          <a href="%(_srcUrl)s" target="_blank" rel="noopener">%(srcName)s</a>
        </p>
      </section>""" % {
        "saveBig": C.money0(r["interestSaved"]), "saveLab": save_label, "resCta": res_cta_html(r, p),
        "intBase0": C.money0(B["totalInterest"]), "intExtra0": C.money0(X["totalInterest"]),
        "spanSaved": span(r["monthsSaved"]), "xMonths": X["months"], "xSpan": span(X["months"]),
        "bMonths": B["months"], "bSpan": span(B["months"]), "extraDate": extra_date, "baseDate": base_date,
        "startLbl": C.date_label(start), "mSaved": r["monthsSaved"],
        "piti0": C.money0(p["monthlyPITI"]), "pi0": C.money0(pi), "taxM0": C.money0(tax_monthly), "insM0": C.money0(ins_m),
        "rateTxt": C.rate_text(r["rate"]), "rate2": "%.2f" % r["rate"], "termTxt": r["term"],
        "pay0": C.money2(B["payment"]), "em0": C.money2(r["extraMonthly"]), "bonusTxt": bonus_txt,
        "paidBase0": C.money2(B["totalPaid"]), "paidExtra0": C.money2(X["totalPaid"]),
        "extraTotal0": C.money2(X["totalExtra"]), "signedSaved": C.signed_money2(r["interestSaved"]),
        "loan0": C.money0(r["loan"]), "mRatePct": "%.4f" % (monthly_rate * 100), "mRate6": "%.6f" % (1 + monthly_rate),
        "lumpMonth": r["lumpMonth"], "lumpDate": C.date_label(C.date_at(start, r["lumpMonth"] - 1)),
        "lump0": C.money2(r["lumpSum"]), "annual0": C.money2(r["extraAnnual"]),
        "pctOfBase": C.pct1(r["pctOfBase"]), "saved2": C.money2(r["interestSaved"]),
        "_name": esc(name), "_rank": esc(rank_text(sd)), "home0": C.money0(home), "ptax2": "%.2f" % ptax,
        "ptaxTxt": ("%g" % ptax), "taxA0": C.money2(tax_annual), "ins0": C.money0(ins),
        "pitiAnnual0": C.money0(p["annualPITI"]), "pitiExtra0": C.money0(p["monthlyPITI"] + r["extraMonthly"]),
        "intBaseRounded": C.money0(B["totalInterest"]), "intExtraRounded": C.money0(X["totalInterest"]),
        "coExtraSub": co_extra_sub, "name2": esc(name), "srcName": esc(sd["src_name"]), "_srcUrl": esc(sd["src_url"]),
    }

    # ---------- state box
    state_box = """
    <section class="state-box" id="stateBox" aria-label="%(name)s property tax and housing costs 2026">
      <h2>%(name)s property tax &amp; housing costs (2026)</h2>
      <p class="sb-sub">Effective rate and median home value from the Tax Foundation and U.S. Census ACS; homeowners insurance from the 2025 state average (Quadrant/Bankrate data). County and city mill rates vary &mdash; enter your own bill in the calculator above. Checked 20 December 2026.</p>
      <div class="sb-grid">
        <div class="sb-item"><span class="k">Effective property tax rate</span><b>%(ptax2)s%%</b><p>%(rank)s &middot; Tax Foundation 2024 average effective rate on owner-occupied homes.</p></div>
        <div class="sb-item"><span class="k">Median home value</span><b>$%(home0)s</b><p>U.S. Census ACS 2025 (B25077). U.S. median: $371,100.</p></div>
        <div class="sb-item"><span class="k">Median property tax bill</span><b>$%(taxA0)s / yr</b><p>$%(home0)s &times; %(ptaxTxt)s%% = %(taxM0)s a month in escrow.</p></div>
        <div class="sb-item"><span class="k">Avg homeowners insurance</span><b>$%(ins0)s / yr</b><p>%(insM0)s a month &middot; 2025 average for a $300,000 dwelling, $1,000 deductible.</p></div>
        <div class="sb-item"><span class="k">Monthly PITI on median home</span><b>%(piti0)s / mo</b><p>P&amp;I %(pi0)s + tax %(taxM0)s + insurance %(insM0)s &middot; %(loan0)s loan at 6.50%%, 30 years, 20%% down.</p></div>
      </div>
      <div class="sb-notes">
        <div class="sb-note"><span class="k">How %(name)s taxes homes</span><p>%(assess)s</p></div>
        <div class="sb-note"><span class="k">Worth knowing before you pay extra</span><p>%(watch)s</p></div>
      </div>
      <p class="sb-src">Official source: <a href="%(srcUrl)s" target="_blank" rel="noopener">%(srcName)s</a> &middot; Rates: <a href="https://taxfoundation.org/data/all/state/property-taxes-by-state-county/" target="_blank" rel="noopener">Tax Foundation, Property Taxes by State 2026</a> &middot; Home values: <a href="https://www.census.gov/programs-surveys/acs" target="_blank" rel="noopener">U.S. Census ACS 2025</a>. Local mill rates and assessed values set the real bill &mdash; appeal your notice with the county if the assessment looks wrong.</p>
    </section>""" % {
        "name": esc(name), "ptax2": "%.2f" % ptax, "rank": esc(rank_text(sd)),
        "home0": "{:,}".format(home), "taxA0": "{:,.2f}".format(tax_annual), "ptaxTxt": "%g" % ptax,
        "taxM0": "{:,.2f}".format(tax_monthly), "ins0": "{:,}".format(ins), "insM0": "{:,.2f}".format(ins_m),
        "piti0": C.money0(p["monthlyPITI"]), "pi0": C.money0(pi), "loan0": C.money0(r["loan"]),
        "assess": esc(fmt_state_text(sd["assess"], sd, tax_annual, tax_monthly)),
        "watch": esc(fmt_state_text(sd["watch"], sd, tax_annual, tax_monthly)),
        "srcUrl": esc(sd["src_url"]), "srcName": esc(sd["src_name"]),
    }

    # ---------- bracket table (4 rows)
    brows = []
    for i, b in enumerate(brackets):
        if i == 0:
            yrs = "&mdash;"
        else:
            yy, mm = divmod(b["monthsSaved"], 12)
            yrs = ("%d yr %d mo" % (yy, mm)) if (yy and mm) else ("%d yr" % yy if yy else "%d mo" % mm)
        brows.append(
            '<tr id="bracket%d"><td>%s</td><td class="r">%s</td><td class="r">%s<br><span style="font-weight:400;font-size:11px;color:var(--muted)">%d mo</span></td><td class="r">%d mo</td><td class="r">%s</td><td class="r">%s</td><td class="r">%s</td></tr>' % (
                i, esc(b["label"]), C.money2(b["totalExtra"]), b["payoff"], b["months"], b["monthsSaved"], yrs,
                C.money0(b["interestSaved"]), C.money2(b["totalInterest"])))
    bracket_sec = """
    <section class="ladder" id="bracketSec" aria-label="Four extra-payment brackets">
      <h3>Four extra-payment brackets on a typical %(name)s loan</h3>
      <p>Based on the <b>%(loan0)s</b> loan (80%% of the $%(home0)s median %(name)s home) at 6.50%% for 30 years, first payment Jan 2027 &mdash; principal and interest only, before property tax and insurance. Only the extra payment changes from row to row: nothing, $200 a month, $500 a month, then $200 a month plus a $5,000 one-time payment in month 12.</p>
      <div class="table-scroll">
        <table id="bracketTable" style="min-width:720px">
          <thead><tr><th>Extra payment</th><th class="r">Total extra paid</th><th class="r">New payoff</th><th class="r">Months saved</th><th class="r">Years saved</th><th class="r">Interest saved</th><th class="r">Total interest</th></tr></thead>
          <tbody>
          %(rows)s
          </tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Interest saved = the original loan's interest minus the interest with extra payments. Every extra dollar goes to principal, so both the interest saved and the months saved move together. On the sample loan the original 360 payments cost %(intBase0)s of interest.</p>
    </section>""" % {
        "name": esc(name), "loan0": C.money0(r["loan"]), "home0": "{:,}".format(home),
        "rows": "\n          ".join(brows), "intBase0": C.money2(B["totalInterest"]),
    }

    # ---------- FAQ html
    faq_html = "\n".join(
        '      <details class="qa"><summary>%s</summary>\n        <p>%s</p></details>' % (q, a) for q, a in faq)

    # ---------- explain boxes
    explain = """
    <section class="explain" aria-label="How the numbers work">
      <h3>How the %(name)s numbers work</h3>
      <div class="grid">
        <div class="box">
          <b>1 &middot; The monthly payment (P&amp;I)</b>
          <p>M = P &times; r &divide; (1 &minus; (1 + r)<sup>&minus;n</sup>): %(loan0)s &times; %(mRatePct)s%% &divide; (1 &minus; %(mRate6)s<sup>&minus;360</sup>) = <b>%(pay0)s</b>. Interest is charged on the remaining balance, so the first payment is mostly interest and the split flips over 30 years (CFPB).</p>
        </div>
        <div class="box">
          <b>2 &middot; Every extra dollar goes to principal</b>
          <p>An extra $200 in month 1 cuts the balance before the next interest charge, so every future month pays less interest. On the %(loan0)s sample, $200 a month alone saves <b>%(s200)s</b> and %(m200)s. Tell the servicer to apply extras to &ldquo;principal only&rdquo; (CFPB).</p>
        </div>
        <div class="box">
          <b>3 &middot; $500 a month and the year-end lump sum</b>
          <p>$500 a month saves <b>%(s500)s</b> and %(m500)s (paid off %(d500)s). Adding a $5,000 one-time payment in month 12 on top of $200 a month lifts the saving to <b>%(s200l)s</b> and %(m200l)s &mdash; the earlier a dollar lands, the more interest it stops.</p>
        </div>
        <div class="box">
          <b>4 &middot; Property tax, insurance and the tax deduction</b>
          <p>On a $%(home0)s %(name)s home the %(ptaxTxt)s%% effective rate is about <b>%(taxA0)s a year</b>, and insurance averages %(ins0)s. Mortgage interest is deductible only if you itemize (IRS Pub. 936, $750,000 acquisition-debt limit); property tax counts toward the 2026 SALT cap of <b>$40,400</b> ($20,200 MFS), phased down above $505,000 MAGI and back to $10,000 in 2030.</p>
        </div>
      </div>
    </section>""" % {
        "name": esc(name), "loan0": C.money0(r["loan"]), "mRatePct": "%.4f" % (monthly_rate * 100),
        "mRate6": "%.6f" % (1 + monthly_rate), "pay0": C.money2(B["payment"]),
        "s200": C.money0(b200["interestSaved"]), "m200": span(b200["monthsSaved"]),
        "s500": C.money0(b500["interestSaved"]), "m500": span(b500["monthsSaved"]), "d500": b500["payoff"],
        "s200l": C.money0(b200l["interestSaved"]), "m200l": span(b200l["monthsSaved"]),
        "home0": "{:,}".format(home), "ptaxTxt": "%g" % ptax, "taxA0": "{:,.2f}".format(tax_annual),
        "ins0": "{:,}".format(ins),
    }

    # ---------- JSON-LD
    faq_ld = {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": strip_tags(q),
                        "acceptedAnswer": {"@type": "Answer", "text": strip_tags(a)}} for q, a in faq],
    }
    app_ld = {
        "@context": "https://schema.org", "@type": "WebApplication",
        "name": "KoraKit %s Mortgage Payoff, Property Tax & PITI Calculator (2026)" % name,
        "url": canon,
        "applicationCategory": "FinanceApplication",
        "operatingSystem": "Any browser",
        "browserRequirements": "Requires JavaScript",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        "description": ("Free 2026 %s mortgage calculator pre-set to the state's %.2f%% effective property tax rate, $%s median home value and $%s average homeowners insurance: "
                        "monthly, one-time and annual extra payments → interest saved, months cut, new payoff date, monthly PITI and the month-by-month schedule."
                        % (name, ptax, "{:,}".format(home), "{:,}".format(ins))),
        "featureList": [
            "State defaults: effective property tax rate %.2f%%, median home value $%s, average homeowners insurance $%s" % (ptax, "{:,}".format(home), "{:,}".format(ins)),
            "Monthly PITI: principal & interest + property tax (home value × state effective rate) + homeowners insurance + HOA",
            "Extra payments: monthly amount, one-time lump sum in a chosen month, annual amount every 12th month",
            "Interest saved, months and years saved and the new payoff date against the original loan",
            "Four-bracket extra-payment table: no extra, +$200/mo, +$500/mo, +$200/mo + $5,000 one-time",
            "Month-by-month amortization schedule with every extra payment flagged",
            "Works offline after load, no signup, no data sent",
        ],
        "about": {"@type": "Thing", "name": "%s property tax and mortgage payoff" % name},
        "spatialCoverage": {"@type": "State" if abbr != "DC" else "AdministrativeArea", "name": name},
        "publisher": {"@type": "Organization", "name": "KoraKit Lab", "url": SITE + "/kits.html"},
        "inLanguage": "en",
    }
    crumb_ld = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "KoraKit Lab", "item": SITE + "/kits.html"},
            {"@type": "ListItem", "position": 2, "name": "50 US State Mortgage Calculators", "item": HUB_URL},
            {"@type": "ListItem", "position": 3, "name": "%s Mortgage Payoff & Property Tax Calculator" % name, "item": canon},
        ],
    }

    # ---------- inputs form
    form_html = """
      <form class="card" id="form" autocomplete="off" novalidate>
        <div class="presets" role="group" aria-label="Example presets">
          <button type="button" data-preset="typical">%(state)s typical &middot; $200/mo + $5k + $1.2k/yr</button>
          <button type="button" data-preset="fivehundred">$500/mo extra</button>
          <button type="button" data-preset="fifteen">15-year loan &middot; no extra</button>
          <button type="button" data-preset="none">No extra payments</button>
        </div>

        <h2>The loan &mdash; balance, rate and term</h2>
        <div class="row2">
          <div class="field">
            <label for="loan">Loan amount</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="loan" inputmode="decimal" min="0" step="1000" value="%(loan_int)d" />
            </div>
            <span class="hint">80%% of the $%(home0)s median home &mdash; change it to your balance.</span>
          </div>
          <div class="field">
            <label for="rate">Annual interest rate %%</label>
            <div class="input-wrap"><span class="pre">%%</span>
              <input type="number" id="rate" inputmode="decimal" min="0" max="30" step="0.05" value="6.5" />
            </div>
            <span class="hint">Sample fixed rate 6.50%% &mdash; use your own note rate.</span>
          </div>
        </div>

        <div class="row2">
          <div class="field">
            <label for="term">Loan term (years)</label>
            <div class="input-wrap"><span class="pre">yr</span>
              <input type="number" id="term" inputmode="decimal" min="1" max="50" step="1" value="30" />
            </div>
            <span class="hint">30 years = 360 monthly payments.</span>
          </div>
          <div class="field">
            <label for="startMonth">First payment month</label>
            <input type="month" id="startMonth" value="2027-01" />
            <span class="hint">Sets the payoff date labels &mdash; Jan 2027 on the sample.</span>
          </div>
        </div>

        <h2 class="sub-h">Extra payments &mdash; any or all three</h2>
        <div class="row2">
          <div class="field">
            <label for="extraMonthly">Extra monthly payment</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="extraMonthly" inputmode="decimal" min="0" step="25" value="200" />
            </div>
            <span class="hint">Added to principal every month &mdash; $200 on the sample.</span>
          </div>
          <div class="field">
            <label for="extraAnnual">Extra payment every 12th month</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="extraAnnual" inputmode="decimal" min="0" step="100" value="1200" />
            </div>
            <span class="hint">A yearly bonus or tax refund &mdash; applied in months 12, 24, 36 &hellip;</span>
          </div>
        </div>

        <div class="row2">
          <div class="field">
            <label for="lumpSum">One-time extra payment</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="lumpSum" inputmode="decimal" min="0" step="500" value="5000" />
            </div>
            <span class="hint">A single lump sum paid straight to principal.</span>
          </div>
          <div class="field">
            <label for="lumpMonth">One-time payment in month #</label>
            <div class="input-wrap"><span class="pre">#</span>
              <input type="number" id="lumpMonth" inputmode="numeric" min="1" max="600" step="1" value="12" />
            </div>
            <span class="hint">Month 12 = the 12th payment. Earlier saves more.</span>
          </div>
        </div>

        <h2 class="sub-h">Property tax, insurance &amp; HOA &mdash; for the monthly PITI</h2>
        <div class="row2">
          <div class="field">
            <label for="homeValue">Home value used for property tax</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="homeValue" inputmode="decimal" min="0" step="5000" value="%(home_int)d" />
            </div>
            <span class="hint">Default: %(state)s median home (ACS 2025). Tax = this value &times; the rate below.</span>
          </div>
          <div class="field">
            <label for="ptaxRate">Effective property tax rate %%</label>
            <div class="input-wrap"><span class="pre">%%</span>
              <input type="number" id="ptaxRate" inputmode="decimal" min="0" max="10" step="0.01" value="%(ptax_val)s" />
            </div>
            <span class="hint">Default: %(state)s effective rate (Tax Foundation 2024, %(rank)s). Use your county's rate if you know it.</span>
          </div>
        </div>
        <div class="row2">
          <div class="field">
            <label for="insAnnual">Homeowners insurance ($ / year)</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="insAnnual" inputmode="decimal" min="0" step="50" value="%(ins_int)d" />
            </div>
            <span class="hint">Default: %(state)s 2025 average premium for a $300,000 dwelling.</span>
          </div>
          <div class="field">
            <label for="hoaMonthly">HOA dues ($ / month)</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="hoaMonthly" inputmode="decimal" min="0" step="25" value="0" />
            </div>
            <span class="hint">Optional &mdash; $0 on the sample; add yours if you pay HOA dues.</span>
          </div>
        </div>

        <p class="hint" style="margin:14px 0 0;color:var(--faint);font-size:11.5px">
          Monthly payment (principal &amp; interest) M = P &times; r &divide; (1 &minus; (1 + r)<sup>&minus;n</sup>), r = annual rate &divide; 12, n = years &times; 12 &middot;
          total monthly PITI = P&amp;I + (home value &times; effective tax rate &divide; 12) + (insurance &divide; 12) + HOA &middot;
          extra payments: the monthly amount every month + the annual amount in months 12, 24, 36 &hellip; + the one-time amount in the chosen month &middot;
          interest saved = original total interest &minus; total interest with extra payments &middot; months saved = original payments &minus; payments with extra &middot;
          the last payment is the remaining balance plus that month&rsquo;s interest.
        </p>
      </form>"""

    # ---------- ladders + schedule (dynamic tbody empties)
    dynamic_sections = """
    <section class="ladder" aria-label="Monthly extra payment sensitivity">
      <h3>What each monthly extra does</h3>
      <p>Same %(loan0)s at 6.50%% for 30 years, and your one-time %(lump0)s in month %(lumpMonth)d and %(annual0)s every 12th month are kept &mdash; only the monthly extra changes. Your current <b id="extraNote">$200</b> a month is the bold row.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Extra / month</th><th class="r">New payoff</th><th class="r">Months saved</th><th class="r">Interest saved</th><th class="r">Total interest</th></tr></thead>
          <tbody id="extraBody"></tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Interest saved and total interest are for the whole loan; the original loan&rsquo;s interest stays the same. A row of $0 still carries the one-time and annual extras.</p>
    </section>

    <section class="ladder" aria-label="Interest rate sensitivity">
      <h3>What each interest rate does</h3>
      <p>The same %(loan0)s, 30-year loan and the same $200/mo + $5,000 in month 12 + $1,200/yr. Your rate is the bold row.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Rate</th><th class="r">Monthly payment</th><th class="r">Interest &middot; no extra</th><th class="r">Interest &middot; with extra</th><th class="r">Interest saved</th></tr></thead>
          <tbody id="rateBody"></tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Monthly payment = principal and interest only. A lower rate and extra payments pull in the same direction &mdash; the table holds your extra payments fixed.</p>
    </section>

    <section class="ladder sched-sec" id="schedule" aria-label="Month-by-month amortization schedule">
      <h3>Month-by-month payment schedule</h3>
      <div class="sched-ctrl">
        <label for="schedView">Show schedule:</label>
        <select id="schedView" aria-label="Schedule shown">
          <option value="extra" selected>With extra payments</option>
          <option value="base">Original loan (no extra)</option>
        </select>
        <span style="font-size:12.5px;color:var(--muted)" id="schedNote">%(xMonths)d rows &middot; months with a one-time or annual extra are highlighted</span>
      </div>
      <div class="sched-wrap">
        <table class="sched" aria-label="Monthly amortization schedule">
          <thead><tr><th>#</th><th>Month</th><th>Payment</th><th>Principal</th><th>Interest</th><th>Extra</th><th>Balance</th></tr></thead>
          <tbody id="schedBody"></tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Each row: interest = previous balance &times; monthly rate; principal = scheduled payment &minus; interest + extra; balance = previous balance &minus; principal. The final payment clears the remaining balance.</p>
    </section>""" % {
        "loan0": C.money0(r["loan"]), "lump0": C.money2(r["lumpSum"]), "lumpMonth": r["lumpMonth"],
        "annual0": C.money2(r["extraAnnual"]), "xMonths": X["months"],
    }

    form_filled = form_html % {
        "state": esc(name), "loan_int": int(r["loan"]), "home0": "{:,}".format(home),
        "home_int": home, "ptax_val": ("%.2f" % ptax).rstrip("0").rstrip("."),
        "rank": esc(rank_text(sd)), "ins_int": ins,
    }

    # ---------- JS
    js = (STATE_JS_TEMPLATE.replace("__LOAN__", str(int(r["loan"])))
          .replace("__HOME__", str(home))
          .replace("__PTAX__", ("%.2f" % ptax).rstrip("0").rstrip("."))
          .replace("__INS__", str(ins)))

    html_out = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>%(title)s</title>
<meta name="description" content="%(desc)s" />
<meta name="keywords" content="%(keywords)s" />
<meta name="author" content="KoraKit Lab" />
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1" />
<meta name="theme-color" content="#F3F1EA" />
<link rel="canonical" href="%(canon)s" />
<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,600;0,700;1,600&family=Inter:wght@400;500;600;700&display=swap" />

<!-- OpenGraph -->
<meta property="og:type" content="website" />
<meta property="og:site_name" content="KoraKit Lab" />
<meta property="og:locale" content="en_US" />
<meta property="og:title" content="%(ogTitle)s" />
<meta property="og:description" content="%(ogDesc)s" />
<meta property="og:url" content="%(canon)s" />
<meta property="og:image" content="%(site)s/assets/korakit-og.png" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="%(name)s Mortgage Payoff &amp; Property Tax Calculator 2026 — free" />
<meta name="twitter:description" content="%(twDesc)s" />
<meta name="twitter:image" content="%(site)s/assets/korakit-og.png" />

<script type="application/ld+json">
%(appLd)s
</script>
<script type="application/ld+json">
%(faqLd)s
</script>
<script type="application/ld+json">
%(crumbLd)s
</script>
<style>%(baseCss)s</style>
<style>%(extraCss)s</style>
</head>
<body>
<div class="wrap">
  <div class="meta-row">
    <span>KORAKIT LAB &middot; FREE TOOL &middot; %(abbr)s &middot; N&deg;55 &middot; 2026</span>
    <span><a href="./index.html">All 50 states + DC &rarr;</a> &middot; <a href="../kits.html">All 55 kits &rarr;</a></span>
  </div>

  <header class="hero">
    <p class="eyebrow">%(name)s mortgage prepayment &middot; 2026 extra payment, property tax &amp; PITI math</p>
    <h1>%(h1)s</h1>
    <p class="lede">%(lede)s</p>
    %(facts)s
  </header>

  <main>
    <div class="calc">
      %(form)s
      %(result)s
    </div>

    %(stateBox)s

    %(bracketSec)s

    %(dynamic)s

    %(explain)s

    %(ctaGrid)s

    <section class="faq" id="faq">
      <h2>%(name)s mortgage, property tax &amp; PITI questions</h2>
%(faqHtml)s
    </section>
  </main>

  %(footer)s
</div>

<script>
%(js)s
</script>
<script>
/* Launch-week sale flags retire themselves after 2026-12-27 23:59 KST */
(function(){ if (Date.now() > Date.parse('2026-12-27T23:59:59+09:00')) { Array.prototype.forEach.call(document.querySelectorAll('.sale-flag,.rc-sale,.sale-only,#launch-special-bar,.sale-bar'), function(e){ e.remove(); }); } })();
</script>
</body>
</html>
""" % {
        "title": esc(title), "desc": esc(desc), "keywords": esc(keywords), "canon": canon,
        "ogTitle": esc("%s Mortgage Payoff & Property Tax Calculator 2026 — $200/mo saves %s" % (name, C.money0(b200["interestSaved"]))),
        "ogDesc": esc("Pre-set to %s's %.2f%% effective property tax rate and $%s/yr insurance: median home $%s → %s loan at 6.50%% → %s/mo PITI. Extra payments save %s and %s." % (
            name, ptax, "{:,}".format(ins), "{:,}".format(home), C.money0(r["loan"]), C.money0(p["monthlyPITI"]),
            C.money0(r["interestSaved"]), span(r["monthsSaved"]))),
        "twDesc": esc("%s property tax %.2f%% (%s), median home $%s, avg insurance $%s/yr: PITI calculator plus $200/$500 extra-payment savings and payoff date." % (
            name, ptax, rank_text(sd), "{:,}".format(home), "{:,}".format(ins))),
        "site": SITE, "name": esc(name), "abbr": abbr,
        "appLd": json.dumps(app_ld, ensure_ascii=False), "faqLd": json.dumps(faq_ld, ensure_ascii=False),
        "crumbLd": json.dumps(crumb_ld, ensure_ascii=False),
        "baseCss": base_css, "extraCss": EXTRA_CSS,
        "h1": h1, "lede": lede, "facts": facts, "form": form_filled, "result": result_html,
        "stateBox": state_box, "bracketSec": bracket_sec, "dynamic": dynamic_sections, "explain": explain,
        "ctaGrid": cta_grid_html(sd), "faqHtml": faq_html, "footer": footer_html(), "js": js,
    }
    return html_out


# --------------------------------------------------------------------------- state page JS
STATE_JS_TEMPLATE = r"""(function () {
  "use strict";

  var $ = function (id) { return document.getElementById(id); };

  function num(el, fallback) {
    var v = parseFloat(el && el.value);
    return isFinite(v) ? v : fallback;
  }
  function max0(v) { return Math.max(0, isFinite(v) ? v : 0); }
  function clamp(v, lo, hi) { return Math.min(hi, Math.max(lo, v)); }
  function rh(x) { return Math.floor(x + 0.5 + 1e-9); }
  function round2(v) { return rh(v * 100) / 100; }

  function money0(v) {
    var neg = v < 0;
    var s = Math.round(Math.abs(v)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    return (neg ? "\u2212$" : "$") + s;
  }
  function money2(v) {
    var neg = v < 0;
    var s = round2(Math.abs(v)).toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    return (neg ? "\u2212$" : "$") + s;
  }
  function signedMoney0(v) {
    if (Math.abs(v) < 0.005) return "$0";
    return (v > 0 ? "+" : "\u2212") + "$" + Math.round(Math.abs(v)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  }
  function signedMoney2(v) {
    if (Math.abs(v) < 0.005) return "$0.00";
    return (v > 0 ? "+" : "\u2212") + money2(Math.abs(v));
  }
  function pct1(v) { return (v * 100).toFixed(1) + "%"; }
  function rateText(r) { return (Math.round(r * 100) / 100) + "%"; }
  function plainNum(n) { return n.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  function rate2(r) { return (Math.round(r * 100) / 100).toFixed(2) + "%"; }

  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

  function parseStart(s) {
    var m = /^(\d{4})-(\d{1,2})/.exec(s || "");
    if (m) {
      var y = parseInt(m[1], 10), mo = parseInt(m[2], 10) - 1;
      if (isFinite(y) && mo >= 0 && mo <= 11) return { y: y, m: mo };
    }
    return { y: 2027, m: 0 };
  }
  function dateAt(start, k) {
    var t = start.y * 12 + start.m + k;
    return { y: Math.floor(t / 12), m: ((t % 12) + 12) % 12 };
  }
  function dateLabel(d) { return MONTHS[d.m] + " " + d.y; }
  function spanText(m) {
    if (m <= 0) return "0 mo";
    var y = Math.floor(m / 12), mo = m % 12;
    if (y && mo) return y + " yr " + mo + " mo";
    if (y) return y + " yr";
    return mo + " mo";
  }

  /* ---------- pure: amortization with optional extra payments ---------- */
  function amortize(principal, annualRatePct, years, extraMonthly, lumpSum, lumpMonth, extraAnnual) {
    var n = Math.max(0, Math.round(years * 12));
    var P = max0(principal);
    var r = max0(annualRatePct) / 100 / 12;
    var out = {
      valid: n > 0 && P > 0, n: n, payment: 0, months: 0, totalInterest: 0, totalPaid: 0,
      totalExtra: 0, rows: [], lumpsApplied: false, lumpIgnored: false
    };
    if (!out.valid) return out;
    var M = r === 0 ? P / n : P * r / (1 - Math.pow(1 + r, -n));
    out.payment = M;
    var bal = P, month = 0, ti = 0, tp = 0, te = 0;
    var em = max0(extraMonthly), lump = max0(lumpSum), annual = max0(extraAnnual);
    var lm = Math.round(lumpMonth);
    while (bal > 0.005 && month < n) {
      month++;
      var interest = bal * r;
      var sched = M - interest;
      if (sched < 0) sched = 0;
      var extra = em;
      if (annual > 0 && month % 12 === 0) extra += annual;
      if (lump > 0 && lm === month) { extra += lump; out.lumpsApplied = true; }
      var principalPaid = sched + extra;
      var extraUsed = extra;
      if (principalPaid >= bal) {
        principalPaid = bal;
        extraUsed = Math.max(0, principalPaid - sched);
      }
      var payment = interest + principalPaid;
      bal = bal - principalPaid;
      ti += interest; tp += payment; te += extraUsed;
      out.rows.push({
        m: month, interest: interest, principal: principalPaid, extra: extraUsed,
        payment: payment, bal: Math.max(0, bal)
      });
    }
    out.months = month;
    out.totalInterest = ti;
    out.totalPaid = tp;
    out.totalExtra = te;
    out.lumpIgnored = lump > 0 && lm > month;
    return out;
  }

  function calculateMortgage(inp) {
    var loan = max0(inp.loan);
    var rate = clamp(isFinite(inp.rate) ? inp.rate : 0, 0, 30);
    var term = clamp(isFinite(inp.term) ? inp.term : 0, 0, 50);
    var em = max0(inp.extraMonthly);
    var lump = max0(inp.lumpSum);
    var lumpMonth = Math.round(clamp(isFinite(inp.lumpMonth) ? inp.lumpMonth : 1, 1, 600));
    var annual = max0(inp.extraAnnual);
    var base = amortize(loan, rate, term, 0, 0, 1, 0);
    var withX = amortize(loan, rate, term, em, lump, lumpMonth, annual);
    var savedRaw = base.totalInterest - withX.totalInterest;
    var monthsSaved = base.months - withX.months;
    var hasExtra = em > 0 || lump > 0 || annual > 0;
    return {
      loan: round2(loan), rate: rate, term: term, extraMonthly: round2(em), lumpSum: round2(lump),
      lumpMonth: lumpMonth, extraAnnual: round2(annual), hasExtra: hasExtra,
      base: base, extra: withX, interestSaved: round2(savedRaw), monthsSaved: monthsSaved,
      savedYears: Math.floor(monthsSaved / 12), savedMonths: monthsSaved % 12,
      pctOfBase: base.totalInterest > 0 ? savedRaw / base.totalInterest : 0
    };
  }

  /* ---------- pure: monthly PITI (scheduled P&I + property tax + insurance + HOA) ---------- */
  function pitiCalc(inp, payment) {
    var home = max0(inp.homeValue);
    var ptax = clamp(isFinite(inp.ptaxRate) ? inp.ptaxRate : 0, 0, 10);
    var ins = max0(inp.insAnnual);
    var hoa = max0(inp.hoaMonthly);
    var annualTax = round2(home * ptax / 100);
    var mTax = annualTax / 12;
    var mIns = ins / 12;
    var pi = max0(payment);
    var total = pi + mTax + mIns + hoa;
    return {
      homeValue: round2(home), ptaxRate: ptax, pi: pi, annualTax: annualTax, monthlyTax: mTax,
      monthlyIns: mIns, hoa: hoa, monthlyPITI: total, annualPITI: total * 12
    };
  }

  /* ---------- UI ---------- */
  function read() {
    return {
      loan: Math.max(0, num($("loan"), 0)),
      rate: clamp(num($("rate"), 0), 0, 30),
      term: clamp(num($("term"), 0), 0, 50),
      extraMonthly: Math.max(0, num($("extraMonthly"), 0)),
      lumpSum: Math.max(0, num($("lumpSum"), 0)),
      lumpMonth: Math.round(clamp(num($("lumpMonth"), 1), 1, 600)),
      extraAnnual: Math.max(0, num($("extraAnnual"), 0)),
      homeValue: Math.max(0, num($("homeValue"), 0)),
      ptaxRate: clamp(num($("ptaxRate"), 0), 0, 10),
      insAnnual: Math.max(0, num($("insAnnual"), 0)),
      hoaMonthly: Math.max(0, num($("hoaMonthly"), 0))
    };
  }

  var EXTRA_LEVELS = [0, 100, 200, 300, 500];
  var RATE_LEVELS = [5.5, 6.0, 6.5, 7.0, 7.5];

  function uniqSorted(arr) {
    return arr.filter(function (v, i, a) { return a.indexOf(v) === i; }).sort(function (a, b) { return a - b; });
  }

  function extraRow(lv, inp, current, start) {
    var x = calculateMortgage(Object.assign({}, inp, { extraMonthly: lv }));
    var here = Math.abs(lv - current) < 0.005;
    var rows = x.extra.rows;
    var last = rows.length ? rows[rows.length - 1].m : 0;
    var date = dateLabel(dateAt(start, Math.max(0, last - 1)));
    return "<tr" + (here ? ' class="here"' : "") + ">" +
      "<td>$" + plainNum(Math.round(lv)) + " / mo</td>" +
      '<td class="r">' + date + " &middot; " + x.extra.months + " mo</td>" +
      '<td class="r">' + x.monthsSaved + " mo</td>" +
      '<td class="r">' + money0(x.interestSaved) + "</td>" +
      '<td class="r">' + money0(x.extra.totalInterest) + "</td></tr>";
  }

  function rateRow(rt, inp) {
    var x = calculateMortgage(Object.assign({}, inp, { rate: rt }));
    var here = Math.abs(rt - inp.rate) < 0.0005;
    return "<tr" + (here ? ' class="here"' : "") + ">" +
      "<td>" + rateText(rt) + "</td>" +
      '<td class="r">' + money2(x.base.payment) + "</td>" +
      '<td class="r">' + money0(x.base.totalInterest) + "</td>" +
      '<td class="r">' + money0(x.extra.totalInterest) + "</td>" +
      '<td class="r">' + money0(x.interestSaved) + "</td></tr>";
  }

  function renderSchedule(r, start) {
    var view = $("schedView") ? $("schedView").value : "extra";
    var sc = view === "base" ? r.base : r.extra;
    var rows = sc.rows;
    var html = "";
    for (var i = 0; i < rows.length; i++) {
      var row = rows[i];
      var cls = [];
      if (view === "extra" && row.extra > r.extraMonthly + 0.005) cls.push("hit");
      if (i === rows.length - 1) cls.push("last");
      var d = dateLabel(dateAt(start, row.m - 1));
      html += "<tr" + (cls.length ? ' class="' + cls.join(" ") + '"' : "") + ">" +
        "<td>" + row.m + "</td><td>" + d + "</td>" +
        "<td>" + money2(row.payment) + "</td>" +
        "<td>" + money2(row.principal) + "</td>" +
        "<td>" + money2(row.interest) + "</td>" +
        "<td>" + (row.extra > 0.005 ? money2(row.extra) : "\u2014") + "</td>" +
        "<td>" + money2(row.bal) + "</td></tr>";
    }
    $("schedBody").innerHTML = html;
  }

  function render() {
    var inp = read();
    var start = parseStart($("startMonth").value);
    var r = calculateMortgage(inp);
    var B = r.base, X = r.extra;
    var valid = B.valid;
    var baseLast = valid ? dateAt(start, B.months - 1) : start;
    var extraLast = valid ? dateAt(start, X.months - 1) : start;
    var baseDate = dateLabel(baseLast), extraDate = dateLabel(extraLast);
    var savedPos = r.interestSaved >= -0.005;

    /* headline: interest saved */
    $("saveBig").textContent = money0(r.interestSaved);
    $("saveBig").className = "bignum " + (savedPos ? "pos" : "neg");
    if (!valid) {
      $("saveLab").textContent = "enter a loan amount and a term of at least 1 year";
    } else if (!r.hasExtra) {
      $("saveLab").textContent = "no extra payment entered \u00b7 the schedule matches the original loan \u00b7 " +
        B.months + " payments \u00b7 " + money0(B.totalInterest) + " interest";
    } else if (r.monthsSaved <= 0 && r.interestSaved <= 0.005) {
      $("saveLab").textContent = "extra payments entered, but they do not shorten this loan yet \u00b7 " + B.months + " payments";
    } else {
      $("saveLab").textContent = "interest saved \u00b7 paid off " + spanText(r.monthsSaved) + " earlier \u00b7 " +
        extraDate + " instead of " + baseDate;
    }

    /* res CTA */
    $("rcSave").textContent = money0(r.interestSaved);
    $("rcMonths").textContent = r.monthsSaved + (r.monthsSaved === 1 ? " month" : " months");
    $("rcLoan").textContent = money0(r.loan);
    $("rcDate").textContent = extraDate;

    /* stats */
    $("rsSave").textContent = money0(r.interestSaved);
    $("rsSave").className = "v " + (savedPos ? "pos" : "neg");
    $("rsSaveSub").textContent = "baseline " + money0(B.totalInterest) + " \u2192 with extra " + money0(X.totalInterest);
    $("rsTime").textContent = spanText(r.monthsSaved);
    $("rsTimeSub").textContent = X.months + " payments (" + spanText(X.months) + ") instead of " + B.months + " (" + spanText(B.months) + ")";
    $("rsDate").textContent = extraDate;
    $("rsDateSub").textContent = "from " + dateLabel(start) + " \u00b7 " + r.monthsSaved + " months earlier than " + baseDate;

    /* comparison table */
    $("cmpRate").textContent = rateText(r.rate);
    $("cmpTerm").textContent = r.term;
    $("cmpPayBase").textContent = money2(B.payment);
    $("cmpPayExtra").textContent = money2(X.payment);
    $("cmpEmBase").textContent = "$0";
    $("cmpEmExtra").textContent = r.extraMonthly > 0 ? ("+" + money2(r.extraMonthly) + " / mo") : "$0";
    $("cmpBonusBase").textContent = "\u2014";
    var bonusParts = [];
    if (r.lumpSum > 0) bonusParts.push(money0(r.lumpSum) + " in mo " + r.lumpMonth);
    if (r.extraAnnual > 0) bonusParts.push(money0(r.extraAnnual) + " / yr");
    $("cmpBonusExtra").textContent = bonusParts.length ? bonusParts.join(" + ") : "\u2014";
    $("cmpIntBase").textContent = money2(B.totalInterest);
    $("cmpIntExtra").textContent = money2(X.totalInterest);
    $("cmpPaidBase").textContent = money2(B.totalPaid);
    $("cmpPaidExtra").textContent = money2(X.totalPaid);
    $("cmpTermBase").textContent = B.months + " mo \u00b7 " + spanText(B.months);
    $("cmpTermExtra").textContent = X.months + " mo \u00b7 " + spanText(X.months);
    $("cmpDateBase").textContent = baseDate;
    $("cmpDateExtra").textContent = extraDate;
    $("cmpExtraBase").textContent = money2(0);
    $("cmpExtraExtra").textContent = money2(X.totalExtra);
    $("cmpSaved").textContent = signedMoney2(r.interestSaved);

    /* ledger */
    $("lLoan").textContent = money0(r.loan);
    $("lRate").textContent = rateText(r.rate);
    $("lRateSub").textContent = r.rate.toFixed(2) + "% \u00b7 " + r.term + " years (" + B.n + " payments)";
    $("lPay").textContent = money2(B.payment);
    var monthly = r.rate / 12 / 100;
    $("lPaySub").innerHTML = money0(r.loan) + " \u00d7 " + (monthly * 100).toFixed(4) + "% \u00f7 (1 \u2212 " +
      (1 + monthly).toFixed(6) + "<sup>\u2212" + B.n + "</sup>)";
    $("lEm").textContent = money2(r.extraMonthly);
    $("lLump").textContent = money2(r.lumpSum);
    $("lLumpSub").textContent = r.lumpSum > 0
      ? ("applied in month " + r.lumpMonth + " \u00b7 " + dateLabel(dateAt(start, r.lumpMonth - 1)))
      : "no one-time payment";
    $("lAnnual").textContent = money2(r.extraAnnual);
    $("lExtraTotal").textContent = money2(X.totalExtra);
    $("lExtraSub").textContent = "over " + X.months + " payments";
    $("lIntBase").textContent = money2(B.totalInterest);
    $("lIntExtra").textContent = money2(X.totalInterest);
    $("lSaved").textContent = money2(r.interestSaved);
    $("lSavedSub").textContent = pct1(r.pctOfBase) + " of the original interest";
    $("lMonths").textContent = X.months;
    $("lTermSub").textContent = B.months + " \u2192 " + X.months + " \u00b7 " + r.monthsSaved + " payments saved (" + spanText(r.monthsSaved) + ")";
    $("lDate").textContent = extraDate;
    $("lDateSub").textContent = baseDate + " \u2192 " + extraDate;

    /* PITI */
    var p = pitiCalc(inp, B.payment);
    $("rsPiti").textContent = money0(p.monthlyPITI) + "/mo";
    $("rsPitiSub").textContent = "P&I " + money0(p.pi) + " + tax " + money0(p.monthlyTax) + " + ins " + money0(p.monthlyIns) +
      (p.hoa > 0.005 ? " + HOA " + money0(p.hoa) : "");
    $("pitiHome").textContent = money0(p.homeValue);
    $("pitiRate").textContent = p.ptaxRate.toFixed(2) + "%";
    $("pitiTax").textContent = money2(p.monthlyTax) + " / mo";
    $("pitiTaxSub").textContent = money2(p.annualTax) + " a year (" + money0(p.homeValue) + " \u00d7 " + p.ptaxRate + "%)";
    $("pitiIns").textContent = money2(p.monthlyIns) + " / mo";
    $("pitiInsSub").textContent = money2(inp.insAnnual) + " a year";
    $("pitiHoa").textContent = money2(p.hoa) + " / mo";
    $("pitiPI").textContent = money2(p.pi);
    $("pitiTotal").textContent = money0(p.monthlyPITI) + " / mo";
    $("pitiAnnualSub").textContent = money0(p.annualPITI) + " a year";
    $("pitiExtra").textContent = money0(p.monthlyPITI + r.extraMonthly) + " / mo";
    $("pitiExtraSub").textContent = "PITI + " + money2(r.extraMonthly) + " extra each month";

    /* callouts */
    $("coBaseInt").textContent = money0(B.totalInterest);
    $("coBaseSub").textContent = B.months + " payments of " + money2(B.payment) + " \u00b7 " + spanText(B.months) + " \u00b7 P&I only";
    $("coExtraInt").textContent = money0(X.totalInterest);
    var parts = [];
    if (r.extraMonthly > 0) parts.push("$" + plainNum(Math.round(r.extraMonthly)) + "/mo");
    if (r.lumpSum > 0) parts.push(money0(r.lumpSum) + " in month " + r.lumpMonth);
    if (r.extraAnnual > 0) parts.push(money0(r.extraAnnual) + " every 12th month");
    $("coExtraSub").textContent = X.months + " payments" +
      (parts.length ? " \u00b7 " + parts.join(" + ") : " \u00b7 no extra payments") +
      " \u00b7 paid off " + extraDate;

    /* ladders */
    var emLevels = uniqSorted(EXTRA_LEVELS.concat([Math.round(r.extraMonthly)]));
    $("extraBody").innerHTML = emLevels.map(function (lv) { return extraRow(lv, inp, r.extraMonthly, start); }).join("");
    $("extraNote").textContent = "$" + plainNum(Math.round(r.extraMonthly));

    var rtLevels = RATE_LEVELS.slice();
    var foundRate = false;
    for (var q = 0; q < rtLevels.length; q++) { if (Math.abs(rtLevels[q] - r.rate) < 0.0005) foundRate = true; }
    if (!foundRate) rtLevels.push(r.rate);
    rtLevels.sort(function (a, b) { return a - b; });
    $("rateBody").innerHTML = rtLevels.map(function (rt) { return rateRow(rt, inp); }).join("");

    /* monthly schedule */
    renderSchedule(r, start);
    var shown = $("schedView").value === "base" ? B : X;
    $("schedNote").textContent = shown.months + " rows \u00b7 " + (shown === X && r.hasExtra ? "months with a one-time or annual extra are highlighted" : "no extra payments in this schedule");

    /* warnings */
    var msgs = [];
    if (!valid) msgs.push("Enter a loan amount and a term of at least 1 year to see the payoff schedule.");
    if (valid && !r.hasExtra) msgs.push("No extra payment entered \u2014 the schedule matches the original loan. Add a monthly, one-time or annual amount to see what it saves.");
    if (valid && r.hasExtra && X.lumpIgnored) msgs.push("The one-time " + money0(r.lumpSum) + " payment in month " + r.lumpMonth + " falls after the loan is already paid off (month " + X.months + ") \u2014 it is never applied.");
    if (valid && r.hasExtra && r.rate === 0) msgs.push("0% interest \u2014 every payment goes to principal, so interest saved is $0 and only the months saved count (" + r.monthsSaved + " months).");
    if (valid && r.hasExtra && r.interestSaved < -0.005) msgs.push("With these extra payments the loan costs " + money0(-r.interestSaved) + " more interest than the original schedule \u2014 check the inputs.");
    if (valid && r.hasExtra && X.months <= 1) msgs.push("Your extra payments cover the whole balance \u2014 the loan is paid off with the first payment (" + dateLabel(start) + ").");
    if (valid && r.hasExtra && r.monthsSaved === 0 && r.interestSaved <= 0.005) msgs.push("Extra payments entered but they do not shorten this loan \u2014 check the amounts and the one-time month.");
    if (valid && p.monthlyPITI > 0 && p.ptaxRate === 0) msgs.push("Property tax rate is 0% \u2014 the PITI figure excludes property tax. Enter your county's effective rate.");
    if (valid && p.homeValue <= 0) msgs.push("Home value is $0 \u2014 property tax is not included in the PITI figure.");
    var w = $("warn");
    if (msgs.length) { w.hidden = false; w.textContent = msgs.join(" "); } else { w.hidden = true; w.textContent = ""; }
  }

  /* ---------- presets ---------- */
  var TYPICAL = {
    loan: __LOAN__, rate: 6.5, term: 30, startMonth: "2027-01",
    extraMonthly: 200, extraAnnual: 1200, lumpSum: 5000, lumpMonth: 12,
    homeValue: __HOME__, ptaxRate: __PTAX__, insAnnual: __INS__, hoaMonthly: 0
  };
  var PRESETS = {
    typical: TYPICAL,
    fivehundred: Object.assign({}, TYPICAL, { extraMonthly: 500, extraAnnual: 0, lumpSum: 0 }),
    fifteen: Object.assign({}, TYPICAL, { term: 15, extraMonthly: 0, extraAnnual: 0, lumpSum: 0 }),
    none: Object.assign({}, TYPICAL, { extraMonthly: 0, extraAnnual: 0, lumpSum: 0 })
  };

  document.querySelectorAll(".presets button").forEach(function (b) {
    b.addEventListener("click", function () {
      var p = PRESETS[b.getAttribute("data-preset")];
      if (!p) return;
      Object.keys(p).forEach(function (k) {
        var el = $(k);
        if (el) el.value = p[k];
      });
      render();
    });
  });

  ["loan", "rate", "term", "startMonth", "extraMonthly", "extraAnnual", "lumpSum", "lumpMonth",
   "homeValue", "ptaxRate", "insAnnual", "hoaMonthly"].forEach(function (id) {
    var el = $(id);
    el.addEventListener("input", render);
    el.addEventListener("change", render);
  });
  if ($("schedView")) {
    $("schedView").addEventListener("change", render);
  }

  render();

  /* Expose for testing (no effect on the page) */
  window.KoraKitStateMortgage = { calculateMortgage: calculateMortgage, amortize: amortize, pitiCalc: pitiCalc, typical: TYPICAL };
})();"""


# --------------------------------------------------------------------------- hub page
def build_hub(base_css):
    rows_data = []
    for sd in sorted(D.STATES, key=lambda s: s["name"]):
        d = C.state_defaults(sd)
        r = C.calculate_mortgage(d)
        p = C.piti(d)
        br = C.bracket_rows(sd)[1]  # +$200/mo
        rows_data.append((sd, r, p, br))

    rows = []
    for sd, r, p, br in rows_data:
        rank_txt = "D.C." if sd["abbr"] == "DC" else "#%s" % sd["rank"]
        rows.append(
            '<tr><td><a href="./%s-mortgage-extra-payment-calculator.html"><b>%s</b></a></td>'
            '<td class="r">%.2f%%<span class="rank-pill">%s</span></td>'
            '<td class="r">$%s</td><td class="r">$%s</td><td class="r">$%s</td>'
            '<td class="r">$%s</td><td class="r">%s <span class="small">(%s)</span></td></tr>' % (
                sd["slug"], esc(sd["name"]), sd["ptax"], esc(rank_txt), "{:,}".format(sd["home"]),
                C.money0(p["annualTax"]), "{:,}".format(sd["ins"]), C.money0(p["monthlyPITI"]),
                C.money0(br["interestSaved"]), span(br["monthsSaved"])))
    table_rows = "\n          ".join(rows)

    by_ptax = sorted(rows_data, key=lambda x: -x[0]["ptax"])
    high10 = "".join('<li><a href="./%s-mortgage-extra-payment-calculator.html"><b>%s</b></a> &mdash; %.2f%% <span>(%s &middot; %s/yr on a $%s home &middot; %s/mo PITI)</span></li>' % (
        sd["slug"], esc(sd["name"]), sd["ptax"], "D.C." if sd["abbr"] == "DC" else ("#" + sd["rank"]),
        C.money0(p["annualTax"]), "{:,}".format(sd["home"]), C.money0(p["monthlyPITI"])) for sd, r, p, br in by_ptax[:10])
    low6 = "".join('<li><a href="./%s-mortgage-extra-payment-calculator.html"><b>%s</b></a> &mdash; %.2f%% <span>(%s/yr on a $%s home)</span></li>' % (
        sd["slug"], esc(sd["name"]), sd["ptax"], C.money0(p["annualTax"]), "{:,}".format(sd["home"])) for sd, r, p, br in by_ptax[-6:][::-1])
    by_piti = sorted(rows_data, key=lambda x: -x[2]["monthlyPITI"])
    piti10 = "".join('<li><a href="./%s-mortgage-extra-payment-calculator.html"><b>%s</b></a> &mdash; %s/mo <span>(P&amp;I %s + tax %s + ins %s)</span></li>' % (
        sd["slug"], esc(sd["name"]), C.money0(p["monthlyPITI"]), C.money0(p["pi"]), C.money0(p["monthlyTax"]), C.money0(p["monthlyIns"])) for sd, r, p, br in by_piti[:10])
    by_ins = sorted(rows_data, key=lambda x: -x[0]["ins"])
    ins10 = "".join('<li><a href="./%s-mortgage-extra-payment-calculator.html"><b>%s</b></a> &mdash; $%s/yr <span>(%.1f&times; the property tax on a median home)</span></li>' % (
        sd["slug"], esc(sd["name"]), "{:,}".format(sd["ins"]), sd["ins"] / p["annualTax"]) for sd, r, p, br in by_ins[:10])

    faq = [
        ("What does each state mortgage calculator page include?",
         "Every one of the 50 state pages and the D.C. page is a live calculator pre-set to that jurisdiction's <b>effective property tax rate</b> (Tax Foundation 2024, from U.S. Census ACS data), <b>median home value</b> (ACS 2025) and <b>average homeowners insurance</b> premium (2025 state average). It shows the monthly PITI (principal, interest, property tax, insurance and optional HOA), the interest saved and months cut by a monthly, one-time or annual extra payment, a four-bracket table (no extra, +$200/mo, +$500/mo, +$200/mo + $5,000 one-time), the month-by-month schedule, a state property-tax watch-out box and six state FAQs."),
        ("Where do the property tax rates come from?",
         "Effective property tax rates are the Tax Foundation's 2024 state table (&ldquo;Property Taxes by State and County, 2026&rdquo;, from U.S. Census ACS datasets B25082 and B25090): total owner-occupied property taxes paid divided by total home value. They are averages — your county's assessed value and mill rate decide the real bill, and the state box on each page explains the main exemption or cap that applies."),
        ("Why is the median home value different from the local market?",
         "Median home values are the U.S. Census Bureau's 2025 American Community Survey 1-year estimates (Table B25077) for each state, not a county or metro figure. A $530,800 New Jersey median covers Newark and Mendham alike. Enter your own price in the home-value field and the calculator recomputes the property tax and PITI instantly."),
        ("How is monthly PITI calculated on these pages?",
         "PITI = principal and interest (M = P × r ÷ (1 − (1 + r)<sup>−n</sup>) on the 30-year loan at the sample 6.50% rate) + property tax (home value × effective tax rate ÷ 12) + homeowners insurance (annual premium ÷ 12) + HOA dues. The sample assumes 20% down (the loan is 80% of the median home) so there is no PMI. Extra payments do not change principal and interest — they shorten how long you pay it."),
        ("Which states have the highest and lowest property taxes?",
         "New Jersey and Illinois top the 2024 effective-rate table at 1.88%, followed by Connecticut (1.54%), Vermont (1.51%) and New Hampshire (1.50%). The lowest are Hawaii (0.29%), Alabama (0.37%), Arizona and Utah (0.48%), South Carolina (0.49%), and Nevada, Colorado and Idaho (0.50%). The lists on this page show the 10 highest, the 6 lowest, the 10 highest monthly PITI and the 10 highest insurance states."),
        ("What is in the N°55 Personal Finance, Net Worth, Debt Snowball & FIRE OS?",
         "A nine-tab Excel and Google Sheets workbook (5,631 formulas, 11 charts) plus a 14-page playbook, $11.90 ($9.52 with the 20% Etsy launch sale through Dec 27): Budget & Cash Flow with 19 spending categories and a 50/30/20 scorecard, a 72-month snowball-vs-avalanche debt engine, Net Worth & Assets with 12 accounts, 30 subscriptions with a CANCEL / REVIEW / KEEP verdict, a 50-year FIRE simulator, Year in Review and the What-If Scenario Studio. It is on <a href=\"https://korakitlab.etsy.com/listing/4644030847\" target=\"_blank\" rel=\"noopener\">Etsy (listing 4644030847)</a>, <a href=\"https://ko-fi.com/s/3afc6f9dbb\" target=\"_blank\" rel=\"noopener\">Ko-fi</a> and <a href=\"https://payhip.com/b/bHxUR\" target=\"_blank\" rel=\"noopener\">Payhip (payhip.com/b/bHxUR)</a>."),
    ]
    faq_html = "\n".join('      <details class="qa"><summary>%s</summary>\n        <p>%s</p></details>' % (q, a) for q, a in faq)

    title = "50-State Mortgage Payoff & Property Tax Calculator Directory 2026 — All 50 States + DC | KoraKit Lab"
    desc = ("All 50 US states + DC mortgage payoff and property tax calculators for 2026: each state's effective property tax rate, "
            "median home value, average homeowners insurance, monthly PITI on a median home and the $200/mo extra-payment interest saved. "
            "Four-bracket extra-payment table, state tax FAQ, no signup.")
    kw = ("mortgage calculator by state, property tax calculator by state 2026, 50 state mortgage payoff calculator, "
          "PITI calculator by state, homeowners insurance by state, effective property tax rate by state, extra payment calculator state, median home value by state 2025")

    item_list = {
        "@context": "https://schema.org", "@type": "ItemList",
        "name": "Mortgage Payoff & Property Tax Calculators — 50 US states + DC (2026)",
        "numberOfItems": 51,
        "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": "%s Mortgage Payoff & Property Tax Calculator 2026" % sd["name"],
                             "url": state_url(sd)} for i, (sd, r, p, br) in enumerate(rows_data)],
    }
    coll_ld = {
        "@context": "https://schema.org", "@type": "CollectionPage",
        "name": title, "url": HUB_URL, "description": desc,
        "isPartOf": {"@type": "WebSite", "name": "KoraKit Lab", "url": SITE + "/kits.html"},
        "hasPart": {"@type": "ItemList", "numberOfItems": 51,
                    "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": state_url(sd), "name": sd["name"]} for i, (sd, r, p, br) in enumerate(rows_data)]},
    }
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage",
              "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": strip_tags(a)}} for q, a in faq]}
    crumb_ld = {"@context": "https://schema.org", "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "KoraKit Lab", "item": SITE + "/kits.html"},
                    {"@type": "ListItem", "position": 2, "name": "50 US State Mortgage Calculators", "item": HUB_URL},
                ]}

    html_out = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>%(title)s</title>
<meta name="description" content="%(desc)s" />
<meta name="keywords" content="%(kw)s" />
<meta name="author" content="KoraKit Lab" />
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1" />
<meta name="theme-color" content="#F3F1EA" />
<link rel="canonical" href="%(hubUrl)s" />
<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,600;0,700;1,600&family=Inter:wght@400;500;600;700&display=swap" />
<meta property="og:type" content="website" />
<meta property="og:site_name" content="KoraKit Lab" />
<meta property="og:locale" content="en_US" />
<meta property="og:title" content="%(title)s" />
<meta property="og:description" content="%(desc)s" />
<meta property="og:url" content="%(hubUrl)s" />
<meta property="og:image" content="%(site)s/assets/korakit-og.png" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="50-State Mortgage Payoff &amp; Property Tax Calculator Directory (2026) — free" />
<meta name="twitter:description" content="All 50 states + DC: effective property tax rate, median home value, average insurance, monthly PITI and $200/mo extra-payment savings." />
<meta name="twitter:image" content="%(site)s/assets/korakit-og.png" />
<script type="application/ld+json">
%(itemLd)s
</script>
<script type="application/ld+json">
%(collLd)s
</script>
<script type="application/ld+json">
%(faqLd)s
</script>
<script type="application/ld+json">
%(crumbLd)s
</script>
<style>%(baseCss)s</style>
<style>%(extraCss)s</style>
</head>
<body>
<div class="wrap">
  <div class="meta-row">
    <span>KORAKIT LAB &middot; FREE TOOL &middot; 50 STATES + DC &middot; N&deg;55 &middot; 2026</span>
    <span><a href="../mortgage-extra-payment-payoff-calculator.html">National calculator</a> &middot; <a href="../kits.html">All 55 kits &rarr;</a></span>
  </div>

  <header class="hero">
    <p class="eyebrow">Mortgage payoff &amp; property tax &middot; state by state &middot; 2026 effective rates, PITI &amp; extra-payment savings</p>
    <h1>Mortgage payoff &amp; property tax in all 50 states + DC &mdash; <em>2026</em> calculators</h1>
    <p class="lede">The mortgage math is the same everywhere; the <b>property tax rate</b>, <b>median home value</b> and <b>homeowners insurance</b> are what change the monthly PITI. Pick your state for a calculator pre-set to its <b>effective property tax rate</b>, <b>median home value</b> and <b>average insurance premium</b>, with a <b>four-bracket extra-payment table</b> ($200/$500 a month), a state property-tax watch-out box and state FAQ. Nothing you type leaves your browser.</p>
    <div class="intro-links">
      <a href="../mortgage-extra-payment-payoff-calculator.html">National Mortgage Extra Payment &amp; Payoff Calculator (all states) &rarr;</a>
      <a href="../kits.html#kit-55-finance">N&deg;55 Personal Finance, Net Worth, Debt Snowball &amp; FIRE OS &mdash; $11.90</a>
      <a href="../states/index.html">50-state LLC vs S-Corp tax hub &rarr;</a>
    </div>
  </header>

  <main>
    <section class="ladder" id="hubSec" aria-label="All 50 states + DC mortgage and property tax table">
      <h3>All 50 states + DC &mdash; effective property tax rate, median home, insurance and monthly PITI</h3>
      <p>Each row uses the state's 2025 ACS median home value, 20%% down (loan = 80%% of the median home), a 6.50%% 30-year fixed rate, the 2024 effective property tax rate, the 2025 average homeowners insurance premium and the $200/mo extra-payment saving on that loan.</p>
      <div class="table-scroll">
        <table id="hubTable" class="hub-table">
          <thead><tr><th>State</th><th class="r">Effective property tax rate</th><th class="r">Median home</th><th class="r">Property tax / yr</th><th class="r">Avg insurance / yr</th><th class="r">Monthly PITI</th><th class="r">$200/mo saves</th></tr></thead>
          <tbody>
          %(tableRows)s
          </tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Ranks are the Tax Foundation's 2024 effective-rate ranking among the 50 states (1 = highest); D.C. is not ranked with states and would sit around 34th at 0.60%%. Monthly PITI = principal &amp; interest + property tax + homeowners insurance on the median home, before HOA dues or PMI. Interest saved is for the $200/mo bracket only, with no lump sum or annual extra.</p>
    </section>

    <div class="list-grid">
      <div class="list-box">
        <h3>10 highest property tax states</h3>
        <ol>%(high10)s</ol>
      </div>
      <div class="list-box">
        <h3>6 lowest property tax states</h3>
        <ul>%(low6)s</ul>
      </div>
      <div class="list-box">
        <h3>10 highest monthly PITI states</h3>
        <ol>%(piti10)s</ol>
      </div>
      <div class="list-box">
        <h3>10 most expensive states for home insurance</h3>
        <ol>%(ins10)s</ol>
      </div>
    </div>

    <section class="state-box" id="whatIsIn" aria-label="What is on every state page">
      <h2>What is on every state page</h2>
      <p class="sb-sub">Every jurisdiction page is built from the same three public sources and the same calculator core as the national mortgage payoff tool.</p>
      <div class="sb-grid">
        <div class="sb-item"><span class="k">1 &middot; Live calculator</span><b>Mortgage + PITI</b><p>Loan, rate, term, monthly / one-time / annual extra payments, home value, effective property tax rate, insurance and HOA &mdash; recalculated as you type.</p></div>
        <div class="sb-item"><span class="k">2 &middot; Four-bracket table</span><b>$200 / $500</b><p>No extra, +$200/mo, +$500/mo and +$200/mo with a $5,000 one-time payment in month 12: total extra paid, payoff date, months saved and interest saved.</p></div>
        <div class="sb-item"><span class="k">3 &middot; State watch-out box</span><b>Tax rules</b><p>The state's assessment ratio or cap, homestead exemption and what it means for escrow and paying extra (Prop 13, Save Our Homes, Texas $140,000, and 48 more).</p></div>
        <div class="sb-item"><span class="k">4 &middot; Six state FAQs</span><b>With numbers</b><p>Property tax bill, insurance, monthly PITI, $200/$500 savings, the 2026 SALT cap and one state-specific question &mdash; answered with the state's own figures.</p></div>
        <div class="sb-item"><span class="k">5 &middot; Sources</span><b>Checked Dec 2026</b><p>Tax Foundation effective rates (Census ACS 2024), Census ACS 2025 median home value, 2025 insurance averages, CFPB and IRS Publication 936.</p></div>
      </div>
      <p class="sb-src">Sources: <a href="https://taxfoundation.org/data/all/state/property-taxes-by-state-county/" target="_blank" rel="noopener">Tax Foundation, Property Taxes by State and County 2026</a> &middot; <a href="https://www.census.gov/programs-surveys/acs" target="_blank" rel="noopener">U.S. Census Bureau ACS 2025 (B25077)</a> &middot; Quadrant Information Services 2025 homeowners insurance state averages &middot; <a href="https://www.consumerfinance.gov/consumer-tools/mortgages/" target="_blank" rel="noopener">CFPB mortgages</a> &middot; <a href="https://www.irs.gov/publications/p936" target="_blank" rel="noopener">IRS Publication 936</a>.</p>
    </section>

    %(ctaMain)s
    %(ctaTwo)s

    <section class="faq" id="faq">
      <h2>About the 50-state mortgage payoff &amp; property tax calculators</h2>
%(faqHtml)s
    </section>
  </main>

  %(footer)s
</div>
<script>
/* Launch-week sale flags retire themselves after 2026-12-27 23:59 KST */
(function(){ if (Date.now() > Date.parse('2026-12-27T23:59:59+09:00')) { Array.prototype.forEach.call(document.querySelectorAll('.sale-flag:not(.special-keep),.rc-sale:not(.special-keep),.sale-only:not(.special-keep),#launch-special-bar,.sale-bar'), function(e){ e.remove(); }); } })();
</script>
</body>
</html>
""" % {
        "title": esc(title), "desc": esc(desc), "kw": esc(kw), "hubUrl": HUB_URL, "site": SITE,
        "itemLd": json.dumps(item_list, ensure_ascii=False), "collLd": json.dumps(coll_ld, ensure_ascii=False),
        "faqLd": json.dumps(faq_ld, ensure_ascii=False), "crumbLd": json.dumps(crumb_ld, ensure_ascii=False),
        "baseCss": base_css, "extraCss": EXTRA_CSS, "tableRows": table_rows,
        "high10": high10, "low6": low6, "piti10": piti10, "ins10": ins10,
        "ctaMain": hub_cta_main(), "ctaTwo": hub_cta_two(), "faqHtml": faq_html, "footer": hub_footer(),
    }
    return html_out


def hub_cta_main():
    return """
    <section class="cta-grid two-up" aria-label="Next step" style="margin-top:26px">
      <div class="cta cta-main">
        <figure class="cta-shot"><img class="cta-prev" src="../assets/previews/kit-55.webp" width="640" height="480" decoding="async" alt="Personal Finance, Net Worth, Debt Snowball &amp; FIRE OS — dashboard preview" /></figure>
        <div class="cta-body">
          <a class="sale-flag" href="%(etsy)s" target="_blank" rel="noopener">%(sale)s</a>
          <p class="cta-sale-price sale-only">Etsy 20%% Off Launch Sale (Dec 20&ndash;27): <s>$11.90</s> &rarr; <b>$9.52</b></p>
          <span class="num">N&deg;55 &middot; $11.90 Launch Price &middot; Ko-fi</span>
          <h3>Personal Finance, Net Worth, Debt Snowball &amp; FIRE OS (2026)</h3>
          <p>Nine-tab workbook + 14-page playbook: 5,631 formulas, 11 charts, plus the new What-If Scenario Studio. 19 spending categories with a 50/30/20 scorecard, a 72-month snowball-vs-avalanche engine, 12 asset accounts and allocation, 30 subscriptions with a CANCEL / REVIEW / KEEP verdict, and a 50-year FIRE projection. Excel &amp; Google Sheets, no macros.</p>
          <p class="cta-export">Put your mortgage inside your full net worth in the 9-tab Excel &amp; Google Sheets OS</p>
          <p class="cta-trust"><span>Instant download</span><span>0 formula errors verified &middot; 5,631 live formulas</span><span>9-tab Excel &amp; Google Sheets + 14-page PDF playbook</span><span>New What-If Scenario Studio tab</span></p>
          <a class="btn" href="%(kofi)s" target="_blank" rel="noopener" data-kit="kit-55-finance">Get the workbook &mdash; $11.90</a>
          <span class="url">ko-fi.com/s/3afc6f9dbb</span>
          <p class="alt-links">Kit card on the hub: <a href="../kits.html#kit-55-finance">N&deg;55 Personal Finance OS</a> &middot; Also on <a href="%(payhip)s" target="_blank" rel="noopener">Payhip</a> &middot; <a href="%(etsy)s" target="_blank" rel="noopener">Etsy</a> (20%% off through Dec 27)</p>
        </div>
      </div>
      <div class="cta">
        <span class="num">National calculator</span>
        <h3>One mortgage extra payment calculator for every state</h3>
        <p>The national tool with the same amortization core, monthly / one-time / annual extra payments and the month-by-month schedule &mdash; state pages add the property tax, insurance and PITI layer.</p>
        <a class="btn" href="../mortgage-extra-payment-payoff-calculator.html">Open the national mortgage payoff calculator &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/mortgage-extra-payment-payoff-calculator.html</span>
        <p class="alt-links">Business owner? <a href="../llc-vs-scorp-tax-savings-calculator.html">LLC vs S-Corp tax savings</a> &middot; <a href="../states/index.html">50-state LLC vs S-Corp hub</a> &middot; <a href="../kits.html">All 55 kits</a></p>
      </div>
    </section>""" % {"etsy": ETSY_LISTING, "kofi": KO_FI, "payhip": PAYHIP, "sale": SALE_LABEL}


def hub_cta_two():
    return ""


def hub_footer():
    return """
  <footer>
    <span>&copy; 2026 KoraKit Lab &middot; Free tool &middot; Built by An Man &middot; <a href="mailto:polo4800@gmail.com">polo4800@gmail.com</a></span>
    <span><a href="../mortgage-extra-payment-payoff-calculator.html">Mortgage payoff (national)</a> &middot; <a href="../states/index.html">50-state LLC vs S-Corp</a> &middot; <a href="../kits.html">All kits</a> &middot; """ + FOOTER_LINKS + """</span>
  </footer>"""


# --------------------------------------------------------------------------- sitemap + patches
def update_sitemap():
    path = os.path.join(ROOT, "sitemap.xml")
    with open(path, encoding="utf-8") as f:
        xml = f.read()
    # remove any existing states-mortgage entries so the script is idempotent
    xml = re.sub(r"\s*<url>\s*<loc>https://lewis4800\.github\.io/feedgrid-mvp/states-mortgage/[^<]*</loc>.*?</url>", "", xml, flags=re.S)
    entries = ["""  <url>
    <loc>%s</loc>
    <lastmod>%s</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.8</priority>
  </url>""" % (HUB_URL, LAST_MOD)]
    for sd in sorted(D.STATES, key=lambda s: s["name"]):
        entries.append("""  <url>
    <loc>%s</loc>
    <lastmod>%s</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>""" % (state_url(sd), LAST_MOD))
    block = "\n".join(entries) + "\n"
    if "</urlset>" not in xml:
        raise SystemExit("sitemap.xml has no </urlset>")
    xml = xml.replace("</urlset>", block + "</urlset>")
    with open(path, "w", encoding="utf-8") as f:
        f.write(xml)
    return len(entries)


def patch_base():
    path = os.path.join(ROOT, BASE_NAME)
    with open(path, encoding="utf-8") as f:
        s = f.read()
    if "states-mortgage/index.html" in s:
        return False
    changed = False
    # 1) hero line under the lede
    anchor = "      <b>month-by-month schedule</b> &mdash; recalculated as you type. Nothing you type is sent anywhere.</p>"
    if anchor in s:
        s = s.replace(anchor, anchor + '\n    <p class="intro-links" style="margin-top:10px;font-size:13.5px"><a href="./states-mortgage/index.html" style="font-weight:700">Browse All 50 State Mortgage Calculators &rarr;</a> &mdash; this calculator pre-set to your state&rsquo;s 2026 effective property tax rate, median home value, average homeowners insurance and monthly PITI.</p>', 1)
        changed = True
    # 2) CTA card: add a 50-state hub card after the "All 55 kits" card
    old_card = '''        <a class="btn" href="./kits.html">Browse the hub &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/kits.html</span>
      </div>
    </section>'''
    new_card = '''        <a class="btn" href="./kits.html">Browse the hub &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/kits.html</span>
      </div>
      <div class="cta">
        <span class="num">50 states + DC</span>
        <h3>Mortgage payoff &amp; property tax calculator for every state</h3>
        <p>California, Texas, Florida, New York, New Jersey and 46 more &mdash; each state page is pre-set to its effective property tax rate, median home value and average homeowners insurance, with monthly PITI and a $200/$500 extra-payment table.</p>
        <a class="btn" href="./states-mortgage/index.html">Browse All 50 State Mortgage Calculators &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/states-mortgage/</span>
      </div>
    </section>'''
    if old_card in s:
        s = s.replace(old_card, new_card, 1)
        changed = True
    # 3) footer link
    old_foot = '<a href="./mortgage-extra-payment-payoff-calculator.html">Mortgage payoff</a> &middot;'
    if old_foot in s:
        s = s.replace(old_foot, '<a href="./mortgage-extra-payment-payoff-calculator.html">Mortgage payoff</a> &middot; <a href="./states-mortgage/index.html">50-state mortgage payoff</a> &middot;', 1)
        changed = True
    if changed:
        with open(path, "w", encoding="utf-8") as f:
            f.write(s)
    return changed


MORTGAGE_HUB_LINK = """
    <p id="mortgage-states-hub-link" style="margin:18px 0 0;padding:14px 16px;background:var(--panel,#EBE8E0);border:1px solid var(--rule,#D6D1C9);border-radius:10px;font-size:13.5px;line-height:1.55">
      <a href="./states-mortgage/index.html"><b>Browse All 50 State Mortgage Calculators &rarr;</b></a> &mdash; the mortgage payoff, property tax &amp; PITI calculator for all 50 states and DC: each state&rsquo;s 2026 effective property tax rate, median home value, average homeowners insurance, monthly PITI on a median home and the $200/mo extra-payment saving.
    </p>
"""


def patch_kits():
    path = os.path.join(ROOT, "kits.html")
    with open(path, encoding="utf-8") as f:
        s = f.read()
    if "states-mortgage/index.html" in s:
        return False
    anchor = '''    <section class="faq" id="faq">'''
    if anchor not in s:
        raise SystemExit("kits.html: faq anchor not found")
    s = s.replace(anchor, MORTGAGE_HUB_LINK + "\n" + anchor, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(s)
    return True


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    base_css = read_base_css()
    written = 0
    for sd in D.STATES:
        page = build_state_page(sd, base_css)
        with open(os.path.join(OUT_DIR, "%s-mortgage-extra-payment-calculator.html" % sd["slug"]), "w", encoding="utf-8") as f:
            f.write(page)
        written += 1
    with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(build_hub(base_css))
    n = update_sitemap()
    pb = patch_base()
    pk = patch_kits()
    print("state mortgage pages written: %d (+ hub states-mortgage/index.html)" % written)
    print("sitemap urls added: %d" % n)
    print("patched base calculator:", pb, "| patched kits.html:", pk)


if __name__ == "__main__":
    main()
