#!/usr/bin/env python3
"""Build the 51-jurisdiction (50 states + DC) pSEO Airbnb STR tax & depreciation
calculator pages.

Outputs
  work/feedgrid-mvp/states-airbnb/{slug}-airbnb-str-tax-calculator.html  (51)
  work/feedgrid-mvp/states-airbnb/index.html                              (hub)
  updates sitemap.xml (51 state URLs + hub = 52 new URLs, lastmod 2026-12-20)
  patches airbnb-str-tax-depreciation-calculator.html and kits.html with links
  to ./states-airbnb/index.html (idempotent)

The CSS is lifted from the national Airbnb STR calculator page so every state
page is visually identical to the base tool. The calculator JS is the same
calculateStrTax() core with state page additions: state defaults (median home
price, ADR x occupancy rent, federal + state marginal rate, state lodging tax)
and a state lodging tax ledger line.

Run:  python3 tools/build_states_airbnb_pseo.py
"""
import html
import json
import os
import re

import state_str_data as D
import str_calc as C

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SITE = "https://lewis4800.github.io/feedgrid-mvp"
BASE_NAME = "airbnb-str-tax-depreciation-calculator.html"
BASE_PATH = os.path.join(ROOT, BASE_NAME)
OUT_DIR = os.path.join(ROOT, "states-airbnb")
LAST_MOD = "2026-12-20"
HUB_URL = SITE + "/states-airbnb/index.html"

ETSY_LISTING = "https://korakitlab.etsy.com/listing/4643172770/airbnb-tax-spreadsheet-str-cost"
KO_FI = "https://ko-fi.com/s/3b7522ee9b"
PAYHIP = "https://payhip.com/b/0I467"
SALE_LABEL = "Launch Sale: 20% Off on Etsy (Dec 20\u201327)"
AIRBNB_PAGE = "airbnb-str-tax-depreciation-calculator.html"


def esc(s):
    return html.escape(str(s), quote=True)


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s)


def fill(template, mapping):
    out = template
    for k, v in mapping.items():
        out = out.replace("{{%s}}" % k, str(v))
    return out


def state_url(sd):
    return "%s/states-airbnb/%s-airbnb-str-tax-calculator.html" % (SITE, sd["slug"])


def state_path(sd):
    return "states-airbnb/%s-airbnb-str-tax-calculator.html" % sd["slug"]


def read_base_css():
    with open(BASE_PATH, encoding="utf-8") as f:
        base = f.read()
    m = re.search(r"<style>(.*?)</style>", base, re.S)
    if not m:
        raise SystemExit("base calculator <style> block not found")
    return m.group(1)


def pct_txt(v):
    return "%g" % v


def state_values(sd):
    """Placeholders for the state FAQ text + copy."""
    d = C.state_defaults(sd)
    r = C.calculate_str_tax(d)
    return {
        "lodging": pct_txt(sd["lodging_rate"]),
        "lodging_tax": "{:,}".format(int(round(r["lodgingTax"]))),
        "income": pct_txt(sd["income"]),
        "marginal": pct_txt(sd["marginal"]),
        "rent": "${:,}".format(d["rent"]),
        "adr": str(sd["adr"]),
        "occ": pct_txt(sd["occ"]),
        "swing": "{:,}".format(int(round(r["taxSwing"]))),
        "dep": "{:,}".format(int(round(r["cs"]["dep"]))),
        "loss": "{:,}".format(int(round(-r["cs"]["taxable"]))) if r["cs"]["taxable"] < 0 else "0",
    }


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

  .cta-grid.two-up{grid-template-columns:repeat(2,minmax(0,1fr))}
  .cta-grid.two-up .cta-main{grid-column:auto;grid-template-columns:1fr;align-items:start;gap:14px}
  .cta-grid.two-up .cta-main .cta-prev{max-height:280px;object-fit:cover;object-position:top}

  .hub-table{min-width:820px}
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
    .hero-facts{grid-template-columns:1fr 1fr}
    .sb-grid{grid-template-columns:1fr 1fr}
  }
"""


# --------------------------------------------------------------------------- shared bits
def res_cta_html(r, sd):
    return """
        <div class="res-cta" id="resCta" aria-label="Full spreadsheet OS">
          <a class="rc-sale" href="__ETSY__" target="_blank" rel="noopener">__SALE__ &rarr;</a>
          <p class="rc-price sale-only">Etsy 20% Off Launch Sale (Dec 20&ndash;27): <s>$10.90</s> &rarr; <b>$8.72</b></p>
          <div class="rc-k">N&deg;42 &middot; Short-Term Rental Tax, Cost Segregation &amp; Schedule E OS &middot; $10.90 Launch Price</div>
          <p class="rc-line">Cost segregation drops your __STATE__ Schedule E to <b id="rcLoss">__LOSS__</b> with <b id="rcDep">__DEP__</b> of year-1 depreciation &mdash; a <b id="rcSwing">__SWING__</b> tax swing against 27.5-year straight line alone. The full OS runs 18 cost-segregated assets, a 34-booking rental log, participation hours and Schedule E line by line, plus the new What-If Scenario Studio: 8 tabs, 818 formulas.</p>
          <a class="rc-btn" href="__KOFI__" target="_blank" rel="noopener" data-kit="kit-42">Get the full STR Tax OS (Excel + Google Sheets)</a>
          <p class="rc-trust"><span>Instant download</span><span>0 formula errors verified &middot; 818 live formulas</span><span>8-tab Excel &amp; Google Sheets + 14-page PDF playbook</span><span>New What-If Scenario Studio tab</span></p>
          <p class="rc-more">Kit card on the hub: <a href="../kits.html#kit-42">N&deg;42 Short-Term Rental Tax OS &mdash; $10.90</a> &middot; Also on Payhip: <a href="__PAYHIP__" target="_blank" rel="noopener">STR Tax OS &mdash; $10.90</a> &middot; on Etsy: <a href="__ETSY__" target="_blank" rel="noopener">Airbnb Tax Spreadsheet &mdash; $10.90</a>.</p>
        </div>""" .replace("__ETSY__", ETSY_LISTING).replace("__SALE__", SALE_LABEL) \
        .replace("__KOFI__", KO_FI).replace("__PAYHIP__", PAYHIP) \
        .replace("__STATE__", esc(sd["name"])) \
        .replace("__LOSS__", C.signed_money0(r["cs"]["taxable"])) \
        .replace("__DEP__", C.money0(r["cs"]["dep"])) \
        .replace("__SWING__", C.signed_money0(r["taxSwing"]))


def cta_grid_html(sd):
    return fill("""
    <section class="cta-grid two-up" aria-label="Next step">
      <div class="cta cta-main">
        <figure class="cta-shot"><img class="cta-prev" src="../assets/previews/kit-42-v3.webp" width="640" height="480" decoding="async" alt="Short-Term Rental Tax, Cost Segregation &amp; Schedule E OS — dashboard preview" /></figure>
        <div class="cta-body">
          <a class="sale-flag" href="{{etsy}}" target="_blank" rel="noopener">{{sale}}</a>
          <p class="cta-sale-price sale-only">Etsy 20% Off Launch Sale (Dec 20&ndash;27): <s>$10.90</s> &rarr; <b>$8.72</b></p>
          <span class="num">N&deg;42 &middot; $10.90 Launch Price &middot; Ko-fi</span>
          <h3>Short-Term Rental (Airbnb / VRBO) Tax, Cost Segregation &amp; Depreciation OS (2026)</h3>
          <p>Eight-tab workbook + 14-page playbook: 818 live formulas, 6 charts, plus the new What-If Scenario Studio. 18 cost-segregated assets across five MACRS classes, a 34-booking rental log, the 7-day test, participation hours with all seven material-participation tests, the 14-day rule and Schedule E line by line. Excel &amp; Google Sheets, no macros.</p>
          <p class="cta-export">Put this {{state}} STR inside the full 8-tab Excel &amp; Google Sheets OS</p>
          <p class="cta-trust"><span>Instant download</span><span>0 formula errors verified &middot; 818 live formulas</span><span>8-tab Excel &amp; Google Sheets + 14-page PDF playbook</span><span>New What-If Scenario Studio tab</span></p>
          <a class="btn" href="{{kofi}}" target="_blank" rel="noopener" data-kit="kit-42">Get the workbook &mdash; $10.90</a>
          <span class="url">ko-fi.com/s/3b7522ee9b</span>
          <p class="alt-links">Kit card on the hub: <a href="../kits.html#kit-42">N&deg;42 Short-Term Rental Tax OS</a> &middot; Also on <a href="{{payhip}}" target="_blank" rel="noopener">Payhip</a> &middot; <a href="{{etsy}}" target="_blank" rel="noopener">Etsy</a> (20% off through Dec 27)</p>
        </div>
      </div>
      <div class="cta">
        <span class="num">50 states + DC &middot; free</span>
        <h3>Compare another state &mdash; the full 51-jurisdiction hub</h3>
        <p>Every state's state lodging tax, top income tax rate, market ADR and occupancy, gross rent on that ADR and the year-1 cost-segregation tax swing in one table &mdash; plus the national calculator with the same core.</p>
        <p>Related tools: <a href="../airbnb-str-tax-depreciation-calculator.html">Airbnb STR tax (national)</a> &middot; <a href="../states/index.html">50-state LLC vs S-Corp hub</a> &middot; <a href="../states-mortgage/index.html">50-state mortgage &amp; property tax hub</a>.</p>
        <a class="btn" href="./index.html">Browse All 50 State Airbnb STR Tax Calculators &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/states-airbnb/</span>
        <p class="alt-links">National version: <a href="../airbnb-str-tax-depreciation-calculator.html">Airbnb STR Tax &amp; Depreciation Calculator</a> &middot; <a href="../kits.html">All 55 kits</a></p>
      </div>
    </section>""", {"etsy": ETSY_LISTING, "kofi": KO_FI, "payhip": PAYHIP, "sale": SALE_LABEL, "state": esc(sd["name"])})


FOOTER_LINKS = """<a href="../etsy-fee-calculator.html">Etsy fee</a> &middot; <a href="../1099-tax-calculator.html">1099 tax</a> &middot; <a href="../airbnb-cohost-calculator.html">Airbnb co-host</a> &middot; <a href="../homebuyer-cash-to-close-calculator.html">Homebuyer cash-to-close</a> &middot; <a href="../import-tariff-landed-cost-calculator.html">Import landed cost</a> &middot; <a href="../restaurant-food-cost-calculator.html">Restaurant food cost</a> &middot; <a href="../saas-unit-economics-runway-calculator.html">SaaS runway</a> &middot; <a href="../tiktok-shop-margin-calculator.html">TikTok Shop margin</a> &middot; <a href="../debt-snowball-avalanche-fire-calculator.html">Debt snowball &amp; FIRE</a> &middot; <a href="../small-business-quarterly-tax-calculator.html">Quarterly tax</a> &middot; <a href="../wedding-budget-vendor-calculator.html">Wedding budget</a> &middot; <a href="../home-renovation-roi-bid-calculator.html">Renovation ROI</a> &middot; <a href="../airbnb-str-tax-depreciation-calculator.html">Airbnb STR tax</a> &middot; <a href="../youtube-rpm-creator-profit-calculator.html">YouTube RPM &amp; profit</a> &middot; <a href="../gc-construction-job-cost-retainage-calculator.html">GC retainage &amp; draw</a> &middot; <a href="../mortgage-extra-payment-payoff-calculator.html">Mortgage payoff</a> &middot; <a href="../llc-vs-scorp-tax-savings-calculator.html">LLC vs S-Corp</a> &middot; <a href="../etsy-vs-shopify-profit-margin-calculator.html">Etsy vs Shopify</a> &middot; <a href="../401k-roth-ira-fire-retirement-calculator.html">401k &amp; FIRE</a> &middot; <a href="../freelance-hourly-rate-retainer-calculator.html">Freelance rate</a> &middot; <a href="../ecommerce-roas-break-even-calculator.html">ROAS break-even</a> &middot; <a href="../privacy.html">Privacy</a>"""


def footer_html():
    return """
  <footer>
    <span>&copy; 2026 KoraKit Lab &middot; Free tool &middot; Built by An Man &middot; <a href="mailto:polo4800@gmail.com">polo4800@gmail.com</a></span>
    <span><a href="./index.html">All 50 state Airbnb STR tax calculators</a> &middot; <a href="../airbnb-str-tax-depreciation-calculator.html">Airbnb STR tax (national)</a> &middot; <a href="../states/index.html">50-state LLC vs S-Corp</a> &middot; <a href="../states-mortgage/index.html">50-state mortgage</a> &middot; <a href="../kits.html">All kits</a> &middot; """ + FOOTER_LINKS + """</span>
  </footer>"""


# --------------------------------------------------------------------------- FAQ
def build_faq(sd, r, p):
    name = sd["name"]
    vals = state_values(sd)
    d = C.state_defaults(sd)
    std, cs = r["std"], r["cs"]
    faq = []

    faq.append((
        "How does cost segregation change the tax on an Airbnb in %s?" % esc(name),
        "It moves part of the building basis out of 27.5-year straight line into 5-, 7- and 15-year property. On the %s sample &mdash; $%s purchase, 22.5%% land, $%s building basis, $%s rent, $%s of operating costs, 92.16%% rental share and a %s%% marginal rate (24%% federal + %s%% %s) &mdash; 27.5-year only gives <b>%s</b> of year-1 depreciation and a <b>%s</b> Schedule E line 21. Reclassifying 26%% ($%s) with a 100%% bonus gives <b>%s</b> of depreciation, a <b>%s</b> Schedule E loss and <b>%s</b> of tax saved: a <b>%s</b> swing in year 1. Separately, %s's %s%% state lodging tax on the same rent is about $%s a year, collected from guests."
        % (esc(name), "{:,}".format(sd["home"]), "{:,}".format(int(round(r["buildingBasis"]))),
           "{:,}".format(d["rent"]), "{:,.2f}".format(d["opex"]), pct_txt(sd["marginal"]), pct_txt(sd["income"]), esc(name),
           C.money2(std["dep"]), C.signed_money0(std["taxable"]), "{:,}".format(int(round(r["bonusEligible"]))),
           C.money2(cs["dep"]), C.signed_money0(cs["taxable"]), C.money2(cs["saving"]), C.signed_money0(r["taxSwing"]),
           esc(name), pct_txt(sd["lodging_rate"]), vals["lodging_tax"])
    ))
    faq.append((
        "Which Airbnb assets go into 5, 7 and 15-year property in %s?" % esc(name),
        "<b>5-year:</b> furniture, appliances, carpet and flooring, window treatments, mattresses and linens, smart locks. <b>7-year:</b> office furniture and equipment, a hot tub. <b>15-year land improvements:</b> driveway, deck, porch, landscaping, fence, patio, outdoor lighting. The shell, roof, HVAC, plumbing and electrical stay at 27.5 years, and land is never depreciated (IRS Pub. 527 Table 2-1, Pub. 946). A study should be done by a qualified cost segregation provider &mdash; the shares here (9.5% / 1.6% / 14.9%) are planning inputs for the property itself &mdash; edit them if they do not fit your assets."
    ))
    faq.append((
        "Does the 7-day rule matter for an Airbnb in %s?" % esc(name),
        "Yes. A rental activity is passive even if you work in it &mdash; unless the average period of customer use is 7 days or less (or 30 days with significant personal services). Short stays take it out of the &ldquo;rental activity&rdquo; rule, so material participation decides whether the loss is non-passive: more than 500 hours, or more than 100 hours and at least as much as any other person (Pub. 925; Treas. Reg. &sect;1.469-5T). In %s that matters more than in the national sample: at the default %s%% combined marginal rate, a non-passive %s loss cuts tax by <b>%s</b>, while a passive owner's loss is suspended on Form 8582 and gives $0 this year. Non-passive losses also face the 2026 &sect;461(l) excess business loss limit of $256,000 single / $512,000 joint (Rev. Proc. 2025-32)."
        % (esc(name), pct_txt(sd["marginal"]), C.signed_money0(cs["taxable"]), C.money0(cs["saving"]))
    ))
    faq.append((
        "What is the 14-day rule for a short-term rental in %s?" % esc(name),
        "If you use the unit personally for more than the greater of 14 days or 10%% of the days it is rented at fair rent, it is treated as a residence and rental expenses are capped by the rental share (IRC &sect;280A(d)). If it is a residence and rented for fewer than 15 days, neither the rent nor the expenses are reported (&sect;280A(g)). The sample uses 12 personal days against 141 rental days, so it is not a residence and the rental share is 141 &divide; (141 + 12) = <b>92.16%%</b>, applied to every operating cost and to depreciation. %s's own state income tax (%s%%) applies on top of the federal result, and state rules on rental use can differ &mdash; check the %s notes above."
        % (esc(name), pct_txt(sd["income"]), esc(name))
    ))
    faq.append((
        "Is 100%% bonus depreciation still available for an Airbnb in %s in 2026?" % esc(name),
        "Yes. The One, Big, Beautiful Bill Act (P.L. 119-21, &sect;70301) replaced the phase-down with a permanent <b>100%% additional first-year depreciation</b> deduction for qualified property acquired after January 19, 2025; IRS Notice 2026-11 (January 14, 2026) gives interim guidance. It applies to the 5-, 7- and 15-year property in a cost segregation study &mdash; the 27.5-year building shell is not bonus-eligible. On the %s sample it turns $%s of reclassified basis into a <b>%s</b> year-1 bonus deduction (plus %s of 27.5-year depreciation on the remaining basis), a <b>%s</b> swing in year 1 at the %s%% %s marginal rate."
        % (esc(name), "{:,}".format(int(round(r["bonusEligible"]))), C.money0(r["bonusAmt"]), C.money0(r["b27Dep"]), C.signed_money0(r["taxSwing"]), pct_txt(sd["marginal"]), esc(name))
    ))
    faq.append((
        esc(sd["faq_q"]),
        esc(sd["faq_a"].format(**vals))
    ))
    return faq


# --------------------------------------------------------------------------- state page
def build_state_page(sd, base_css):
    name = sd["name"]
    abbr = sd["abbr"]
    canon = state_url(sd)
    vals = state_values(sd)
    d = C.state_defaults(sd)
    r = C.calculate_str_tax(d)
    std, cs = r["std"], r["cs"]
    scenarios = C.scenario_rows(sd)
    faq = build_faq(sd, r, d)
    std_dep = r["std"]["dep"]
    std_taxable = r["std"]["taxable"]
    cs_dep = r["cs"]["dep"]
    cs_taxable = r["cs"]["taxable"]
    mkt = sd["mkt"] or "Statewide median across all markets"

    # ---------- title / description / keywords
    title = "%s Airbnb STR Tax & Depreciation Calculator 2026 — Cost Segregation vs 27.5-Year | KoraKit Lab" % name
    desc = ("2026 %s Airbnb / VRBO tax calculator: pre-set to %s's %s%% state lodging tax (%s), %s%% top income tax (24%% + %s%% = %s%% marginal) "
            "and $%d ADR at %s%% occupancy ($%s rent). 27.5-year vs cost segregation with 100%% bonus: year-1 tax swing %s, a 4-scenario table, "
            "%s filing notes and 6 %s FAQs."
            % (name, name, pct_txt(sd["lodging_rate"]), sd["lodging_label"], pct_txt(sd["income"]), pct_txt(sd["income"]), pct_txt(sd["marginal"]),
               sd["adr"], pct_txt(sd["occ"]), "{:,}".format(d["rent"]), C.signed_money0(r["taxSwing"]), name, name))
    keywords = ("%s airbnb tax calculator, %s short-term rental tax, %s lodging tax, %s occupancy tax, %s cost segregation calculator, "
                "%s STR depreciation 2026, %s airbnb income tax, %s bonus depreciation" % ((sd["slug"].replace("-", " "),) * 8))

    h1 = "In %s, cost segregation swings year-1 tax by <em>%s</em> on a $%s Airbnb." % (
        name, C.signed_money0(r["taxSwing"]), "{:,}".format(d["rent"]))
    lodging_phrase = ("<b>%s%% state lodging tax</b> (%s)" % (pct_txt(sd["lodging_rate"]), esc(sd["lodging_label"]))
                      if sd["lodging_rate"] > 0 else "<b>no statewide lodging tax</b> (local city/county lodging taxes add on top)")
    lede = ("This calculator is pre-set to <b>%s</b>: %s, a <b>%s%% top income tax</b> (24%% federal + %s%% = <b>%s%% marginal</b>), "
            "the <b>$%s</b> median home (ACS 2025) and a market rent of <b>$%s</b> (%d &times; 365 nights &times; %s%% occupancy, $%d ADR). "
            "See the building basis split between <b>27.5-year straight-line depreciation</b> and a <b>cost segregation study with 100%% bonus depreciation</b> &mdash; "
            "Schedule E income or loss, the year-1 tax swing and the annual cash left after tax. Recalculated as you type; nothing you type is sent anywhere."
            % (esc(name), lodging_phrase, pct_txt(sd["income"]), pct_txt(sd["income"]), pct_txt(sd["marginal"]),
               "{:,}".format(sd["home"]), "{:,}".format(d["rent"]), sd["adr"], pct_txt(sd["occ"]), sd["adr"]))

    facts = fill("""
      <div class="hero-facts">
        <div class="hf"><div class="k">State lodging tax</div><div class="v">{{lodging}}%</div><div class="s">{{label}} &middot; local add-ons vary</div></div>
        <div class="hf"><div class="k">State income tax (top)</div><div class="v">{{income}}%</div><div class="s">{{range}} &middot; combined default {{marginal}}%</div></div>
        <div class="hf"><div class="k">Market ADR &middot; occupancy</div><div class="v">${{adr}} &middot; {{occ}}%</div><div class="s">{{mkt}} &middot; {{mkt_src}} &rarr; ${{rent}}/yr rent</div></div>
        <div class="hf"><div class="k">Year-1 tax swing &middot; cost seg.</div><div class="v">{{swing}}</div><div class="s">vs 27.5-year only &middot; Schedule E {{ctax}} vs {{stax}}</div></div>
      </div>""", {
        "lodging": pct_txt(sd["lodging_rate"]), "label": esc(sd["lodging_label"]),
        "income": pct_txt(sd["income"]), "range": esc(sd["income_range"]), "marginal": pct_txt(sd["marginal"]),
        "adr": sd["adr"], "occ": pct_txt(sd["occ"]), "mkt": esc(mkt), "mkt_src": esc(sd["mkt_src"]),
        "rent": "{:,}".format(d["rent"]), "swing": C.signed_money0(r["taxSwing"]),
        "ctax": C.signed_money0(cs_taxable), "stax": C.signed_money0(std_taxable),
    })

    # ---------- state STR tax & filing notes box
    state_box = fill("""
    <section class="state-box" id="stateBox" aria-label="{{name}} short-term rental tax and filing notes 2026">
      <h2>{{name}} STR Tax &amp; Filing Notes (2026)</h2>
      <p class="sb-sub">State lodging tax, marketplace collection, state income tax and market rent for {{name}}. State rates from Avalara MyLodgeTax and the state revenue department; ADR and occupancy from {{mkt_src}} ({{mkt}}). Checked 20 December 2026 &mdash; local lodging taxes and city rules vary.</p>
      <div class="sb-grid">
        <div class="sb-item"><span class="k">State lodging tax</span><b>{{lodging}}%</b><p>{{label}} &middot; {{stay}}</p></div>
        <div class="sb-item"><span class="k">Airbnb collects?</span><b>{{collect}}</b><p>{{airbnb}}</p></div>
        <div class="sb-item"><span class="k">State income tax</span><b>{{income}}%</b><p>{{range}} &middot; default marginal 24% federal + {{income}}% = {{marginal}}%.</p></div>
        <div class="sb-item"><span class="k">Market ADR &middot; occupancy</span><b>${{adr}} &middot; {{occ}}%</b><p>{{mkt}} &middot; {{mkt_src}} &rarr; gross rent ${{rent}} a year on {{adr}} &times; 365 &times; {{occ}}%.</p></div>
        <div class="sb-item"><span class="k">State lodging tax on that rent</span><b>${{lodging_tax}} / yr</b><p>{{lodging_item_sub}}</p></div>
      </div>
      <div class="sb-notes">
        <div class="sb-note"><span class="k">How {{name}} taxes short-term rentals</span><p>{{lodging_note}} {{local}}</p></div>
        <div class="sb-note"><span class="k">Worth knowing before you claim the loss</span><p>{{watch}} {{airbnb}}</p></div>
      </div>
      <p class="sb-src">Official source: <a href="{{src_url}}" target="_blank" rel="noopener">{{src_name}}</a> &middot; State lodging tax and marketplace collection: <a href="https://www.avalara.com/mylodgetax/en/resources/state-lodging-tax-requirements.html" target="_blank" rel="noopener">Avalara MyLodgeTax state-by-state guide</a> &middot; ADR and occupancy: <a href="https://airbtics.com/best-airbnb-markets-in-{{slug}}/" target="_blank" rel="noopener">{{mkt_src}} {{name}} market data</a> &middot; Home value: <a href="https://www.census.gov/programs-surveys/acs" target="_blank" rel="noopener">U.S. Census ACS 2025</a>.</p>
    </section>""", {
        "name": esc(name), "lodging": pct_txt(sd["lodging_rate"]), "label": esc(sd["lodging_label"]),
        "stay": esc(sd["stay"]), "collect": "Yes" if sd["abbr"] not in ("DE", "HI", "NV") else ("Intermediary" if sd["abbr"] == "DE" else "No"),
        "airbnb": esc(sd["airbnb"]), "income": pct_txt(sd["income"]), "range": esc(sd["income_range"]),
        "marginal": pct_txt(sd["marginal"]), "adr": sd["adr"], "occ": pct_txt(sd["occ"]),
        "mkt": esc(mkt), "mkt_src": esc(sd["mkt_src"]), "rent": "{:,}".format(d["rent"]),
        "lodging_tax": vals["lodging_tax"],
        "lodging_item_sub": (("%s%% of $%s gross rents &mdash; collected from guests on top of the rate and remitted by the marketplace or host." % (pct_txt(sd["lodging_rate"]), "{:,}".format(d["rent"])))
                             if sd["lodging_rate"] > 0 else
                             ("No statewide lodging tax &mdash; city and county lodging/TOT taxes add on top and are not included in this figure.")),
        "lodging_note": esc(sd["lodging_note"]), "local": esc(sd["local"]),
        "watch": esc(sd["watch"]), "src_url": esc(sd["src_url"]), "src_name": esc(sd["src_name"]),
        "slug": sd["slug"],
    })

    # ---------- four-scenario table
    srows = []
    for i, s in enumerate(scenarios):
        cls = ' class="here"' if i == 3 else ""
        found_note = ""
        if not s["participation"] and s["taxable"] < 0:
            subst = " &middot; $%s suspended" % "{:,}".format(int(round(s["suspended"])))
        else:
            subst = ""
        srows.append(
            '<tr id="scenario%d"%s><td>%s</td><td class="r">%s</td><td class="r">%s</td><td class="r">%s%s</td><td class="r">%s</td></tr>' % (
                i, cls, esc(s["label"]), C.money0(s["dep"]), C.signed_money0(s["taxable"]),
                C.signed_money0(s["saving"]), subst, C.money0(s["afterTaxCash"])))
    scenario_sec = fill("""
    <section class="ladder" id="scenarioSec" aria-label="Four STR tax scenarios">
      <h3>Four {{name}} scenarios &mdash; 27.5-year only vs cost segregation, passive vs material participation</h3>
      <p>Based on the <b>${{home}}</b> {{name}} median home (22.5% land &rarr; ${{basis}} building basis), <b>${{rent}}</b> market rent and ${{opex}} of operating costs at the 92.16% rental share and the <b>{{marginal}}%</b> combined marginal rate (24% federal + {{income}}% {{name}}). Only cost segregation and material participation change from row to row; your current default is the bold row.</p>
      <div class="table-scroll">
        <table id="scenarioTable" style="min-width:760px">
          <thead><tr><th>Scenario</th><th class="r">Year-1 depreciation (rental share)</th><th class="r">Schedule E line 21</th><th class="r">Year-1 tax effect</th><th class="r">After-tax cash flow</th></tr></thead>
          <tbody>
          {{rows}}
          </tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Tax effect: + saved, &minus; due. A passive owner's loss is suspended on Form 8582 and gives $0 in year 1. Year-1 depreciation is the rental-share portion (line 18). The state lodging tax ({{lodging}}% = ${{lodging_tax}} on the sample rent) is collected from guests on top of rent and is not part of the Schedule E loss.</p>
    </section>""", {
        "name": esc(name), "home": "{:,}".format(sd["home"]), "basis": "{:,}".format(int(round(r["buildingBasis"]))),
        "rent": "{:,}".format(d["rent"]), "opex": "{:,.2f}".format(d["opex"]),
        "marginal": pct_txt(sd["marginal"]), "income": pct_txt(sd["income"]),
        "rows": "\n          ".join(srows), "lodging": pct_txt(sd["lodging_rate"]), "lodging_tax": vals["lodging_tax"],
    })

    # ---------- FAQ html
    faq_html = "\n".join(
        '      <details class="qa"><summary>%s</summary>\n        <p>%s</p></details>' % (q, a) for q, a in faq)

    # ---------- JSON-LD
    faq_ld = {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": strip_tags(q),
                        "acceptedAnswer": {"@type": "Answer", "text": html.unescape(strip_tags(a))}} for q, a in faq],
    }
    app_ld = {
        "@context": "https://schema.org", "@type": "WebApplication",
        "name": "KoraKit %s Airbnb STR Tax & Depreciation Calculator (2026)" % name,
        "url": canon,
        "applicationCategory": "FinanceApplication",
        "operatingSystem": "Any browser",
        "browserRequirements": "Requires JavaScript",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        "description": ("Free 2026 %s Airbnb / VRBO tax calculator pre-set to the state's %s%% state lodging tax, %s%% top income tax "
                        "(%s%% combined marginal), $%s median home value and $%d ADR at %s%% occupancy: 27.5-year straight-line vs cost segregation "
                        "with 100%% bonus depreciation, Schedule E income or loss, the year-1 tax swing and a four-scenario table."
                        % (name, pct_txt(sd["lodging_rate"]), pct_txt(sd["income"]), pct_txt(sd["marginal"]),
                           "{:,}".format(sd["home"]), sd["adr"], pct_txt(sd["occ"]))),
        "featureList": [
            "State defaults: %s%% state lodging tax (%s), %s%% state income tax (24%% + %s%% = %s%% marginal)" % (
                pct_txt(sd["lodging_rate"]), sd["lodging_label"], pct_txt(sd["income"]), pct_txt(sd["income"]), pct_txt(sd["marginal"])),
            "Market rent default: %d ADR x 365 nights x %s%% occupancy = $%s gross rents" % (sd["adr"], pct_txt(sd["occ"]), "{:,}".format(d["rent"])),
            "Purchase price default: $%s median home value (U.S. Census ACS 2025), 22.5%% land / 77.5%% building basis" % "{:,}".format(sd["home"]),
            "27.5-year straight-line residential rental depreciation with the mid-month convention",
            "Cost segregation across 5-, 7- and 15-year MACRS classes with 100% bonus depreciation (OBBBA, IRS Notice 2026-11)",
            "Schedule E income or loss, year-1 tax swing and after-tax cash flow; passive vs material participation",
            "Four-scenario table: 27.5-year only vs cost segregation, passive vs material participation",
            "State lodging tax collected from guests, state filing notes and 6 state FAQ answers; works offline, no signup, no data sent",
        ],
        "about": {"@type": "Thing", "name": "%s short-term rental tax and depreciation" % name},
        "spatialCoverage": {"@type": "State" if abbr != "DC" else "AdministrativeArea", "name": name},
        "publisher": {"@type": "Organization", "name": "KoraKit Lab", "url": SITE + "/kits.html"},
        "inLanguage": "en",
    }
    crumb_ld = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "KoraKit Lab", "item": SITE + "/kits.html"},
            {"@type": "ListItem", "position": 2, "name": "50 US State Airbnb STR Tax Calculators", "item": HUB_URL},
            {"@type": "ListItem", "position": 3, "name": "%s Airbnb STR Tax & Depreciation Calculator" % name, "item": canon},
        ],
    }

    # ---------- inputs form
    form_html = fill("""
      <form class="card" id="form" autocomplete="off" novalidate>
        <div class="presets" role="group" aria-label="Example presets">
          <button type="button" data-preset="typical">{{state}} typical &middot; cost seg. + 100% bonus</button>
          <button type="button" data-preset="nocs">No cost segregation &middot; 27.5 only</button>
          <button type="button" data-preset="passive">Passive owner &middot; loss suspended</button>
          <button type="button" data-preset="nobonus">Cost seg. &middot; 0% bonus (MACRS)</button>
        </div>

        <h2>The property &mdash; price, land and basis</h2>

        <div class="row2">
          <div class="field">
            <label for="price">Purchase price</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="price" inputmode="decimal" min="0" step="1000" value="{{price}}" />
            </div>
            <span class="hint">Default: {{state}} median home value ${{price_txt}} (U.S. Census ACS 2025). Change it to what you paid.</span>
          </div>
          <div class="field">
            <label for="month">Placed-in-service month</label>
            <select id="month" aria-label="Placed-in-service month">
              <option value="1">January</option>
              <option value="2">February</option>
              <option value="3">March</option>
              <option value="4" selected>April</option>
              <option value="5">May</option>
              <option value="6">June</option>
              <option value="7">July</option>
              <option value="8">August</option>
              <option value="9">September</option>
              <option value="10">October</option>
              <option value="11">November</option>
              <option value="12">December</option>
            </select>
            <span class="hint">Mid-month convention: year-1 rate = (12.5 &minus; month) &divide; 12 &divide; 27.5. Sample: April.</span>
          </div>
        </div>

        <div class="row2">
          <div class="field">
            <label for="landPct">Land %</label>
            <div class="input-wrap"><span class="pre">%</span>
              <input type="number" id="landPct" inputmode="decimal" min="0" max="100" step="0.1" value="22.5" />
            </div>
            <span class="hint">Never depreciable. Edit either share and the other follows to 100%.</span>
          </div>
          <div class="field">
            <label for="buildingPct">Building %</label>
            <div class="input-wrap"><span class="pre">%</span>
              <input type="number" id="buildingPct" inputmode="decimal" min="0" max="100" step="0.1" value="77.5" />
            </div>
            <span class="hint">Building basis = price &times; building % = ${{basis_txt}} on the sample.</span>
          </div>
        </div>

        <h2 class="sub-h">The rental year &mdash; rent, costs, tax</h2>

        <div class="row2">
          <div class="field">
            <label for="rent">Annual gross rents</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="rent" inputmode="decimal" min="0" step="100" value="{{rent}}" />
            </div>
            <span class="hint">{{state}} default: ${{adr}} ADR &times; 365 nights &times; {{occ}}% occupancy = ${{rent_txt}}. Nightly rent plus cleaning fees, before platform fees.</span>
          </div>
          <div class="field">
            <label for="opex">Annual operating expenses</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="opex" inputmode="decimal" min="0" step="100" value="{{opex}}" />
            </div>
            <span class="hint">Taxes, insurance, mortgage interest, platform fees, cleaning, utilities, repairs &mdash; before depreciation, 100% basis.</span>
          </div>
        </div>

        <div class="row2">
          <div class="field">
            <label for="rentalSharePct">Rental-use share %</label>
            <div class="input-wrap"><span class="pre">%</span>
              <input type="number" id="rentalSharePct" inputmode="decimal" min="0" max="100" step="0.01" value="92.16" />
            </div>
            <span class="hint">Rental days &divide; (rental + personal days) &mdash; 92.16% = 141 &divide; (141 + 12). Applied to costs and depreciation.</span>
          </div>
          <div class="field">
            <label for="marginalRatePct">Marginal tax rate %</label>
            <div class="input-wrap"><span class="pre">%</span>
              <input type="number" id="marginalRatePct" inputmode="decimal" min="0" max="100" step="0.1" value="{{marginal}}" />
            </div>
            <span class="hint">Default: 24% federal + {{income}}% {{state}} top rate = {{marginal}}%.</span>
          </div>
        </div>

        <div class="row2">
          <div class="field">
            <label for="lodgingRate">State lodging tax %</label>
            <div class="input-wrap"><span class="pre">%</span>
              <input type="number" id="lodgingRate" inputmode="decimal" min="0" max="100" step="0.01" value="{{lodging}}" />
            </div>
            <span class="hint">{{lodging_hint}}</span>
          </div>
          <div class="field">
            <label for="mp">Material participation (average stay &le; 7 days)</label>
            <select id="mp" aria-label="Material participation">
              <option value="yes" selected>Yes &mdash; non-passive (100 h / 500 h test passed; loss offsets other income)</option>
              <option value="no">No &mdash; passive (loss suspended on Form 8582)</option>
            </select>
            <span class="hint">Stays of 7 days or less on average take the unit out of the passive rental-activity rule; then the hours tests decide.</span>
          </div>
        </div>

        <details class="adv">
          <summary>Cost segregation &mdash; 5 / 7 / 15-year shares and bonus rate</summary>
          <div class="row3">
            <div class="field">
              <label for="s5Pct">5-year % of basis</label>
              <div class="input-wrap"><span class="pre">%</span>
                <input type="number" id="s5Pct" inputmode="decimal" min="0" max="100" step="0.1" value="9.5" />
              </div>
              <span class="hint">Furniture, appliances, flooring, linens.</span>
            </div>
            <div class="field">
              <label for="s7Pct">7-year % of basis</label>
              <div class="input-wrap"><span class="pre">%</span>
                <input type="number" id="s7Pct" inputmode="decimal" min="0" max="100" step="0.1" value="1.6" />
              </div>
              <span class="hint">Office furniture, hot tub.</span>
            </div>
            <div class="field">
              <label for="s15Pct">15-year % of basis</label>
              <div class="input-wrap"><span class="pre">%</span>
                <input type="number" id="s15Pct" inputmode="decimal" min="0" max="100" step="0.1" value="14.9" />
              </div>
              <span class="hint">Driveway, deck, landscaping, fence, patio, lighting.</span>
            </div>
          </div>
          <div class="row2">
            <div class="field">
              <label for="bonusPct">Bonus depreciation rate %</label>
              <div class="input-wrap"><span class="pre">%</span>
                <input type="number" id="bonusPct" inputmode="decimal" min="0" max="100" step="1" value="100" />
              </div>
              <span class="hint">2026: 100% under the OBBBA for property acquired after Jan 19, 2025 (IRS Notice 2026-11). 0% = regular MACRS only.</span>
            </div>
          </div>
        </details>

        <p class="hint" style="margin:14px 0 0;color:var(--faint);font-size:11.5px">
          Building basis = price &times; building % &middot; 27.5-year property uses straight line and the mid-month convention (Pub. 527 Table 2-2d) &middot;
          5-, 7- and 15-year property uses the 100% bonus (or GDS half-year rates from Pub. 946 Table A-1 when the bonus is below 100%) &middot;
          rental share multiplies operating costs and depreciation &middot; Schedule E line 21 = rents &minus; rental-share costs &minus; rental-share depreciation &middot;
          tax effect = line 21 &times; marginal rate when non-passive; a passive loss is suspended &middot; after-tax cash flow = rents &minus; rental-share costs &minus; tax effect &middot;
          state lodging tax = gross rents &times; the state lodging rate, collected from guests and remitted separately (not part of Schedule E).
        </p>
      </form>""", {
        "state": esc(name), "price": sd["home"], "price_txt": "{:,}".format(sd["home"]),
        "basis_txt": "{:,}".format(int(round(r["buildingBasis"]))),
        "rent": d["rent"], "rent_txt": "{:,}".format(d["rent"]), "adr": sd["adr"], "occ": pct_txt(sd["occ"]),
        "opex": "{:.2f}".format(d["opex"]), "marginal": pct_txt(sd["marginal"]), "income": pct_txt(sd["income"]),
        "lodging": pct_txt(sd["lodging_rate"]), "label": esc(sd["lodging_label"]),
        "lodging_hint": ("%s: %s%% %s. Pass-through collected from guests; local add-ons not included." % (esc(name), pct_txt(sd["lodging_rate"]), esc(sd["lodging_label"]))
                         if sd["lodging_rate"] > 0 else
                         ("%s has no statewide lodging tax &mdash; enter your city/county TOT or lodging rate to estimate it." % esc(name))),
    })

    # ---------- result panel static values
    result_html = fill("""
      <section class="result" id="result" aria-live="polite">
        <h2>Cost segregation vs 27.5-year straight line &middot; {{state}}</h2>
        <div id="taxSwingBig" class="bignum pos">{{swingBig}}</div>
        <div class="biglab" id="taxSwingLab">year-1 tax swing &mdash; cost segregation vs 27.5-year only &middot; Schedule E {{csTax}} vs {{stdTax}}</div>

        {{resCta}}

        <div class="stat-row">
          <div class="stat">
            <div class="k">27.5-year only &middot; depreciation</div>
            <div class="v" id="rsStdDep">{{stdDep}}</div>
            <div class="s" id="rsStdSub">Schedule E {{stdTax}} &middot; tax {{stdTaxLbl}}</div>
          </div>
          <div class="stat">
            <div class="k">Cost segregation &middot; depreciation</div>
            <div class="v acc" id="rsCsDep">{{csDep}}</div>
            <div class="s" id="rsCsSub">Schedule E {{csTax}} &middot; tax {{csTaxLbl}}</div>
          </div>
          <div class="stat">
            <div class="k">After-tax cash flow &middot; cost seg.</div>
            <div class="v pos" id="rsCsCash">{{csCash}}</div>
            <div class="s" id="rsCsCashSub">vs {{stdCash}} without cost segregation &middot; {{cashDiff}} a year</div>
          </div>
        </div>

        <div class="table-scroll">
          <table class="cmp" aria-label="27.5-year straight line vs cost segregation">
            <thead><tr><th>Year 1</th><th>27.5-year only</th><th>Cost segregation</th></tr></thead>
            <tbody>
              <tr><td>Depreciation &mdash; full year</td><td class="r" id="cmpStdDep">{{stdDep2}}</td><td class="r" id="cmpCsDep">{{csDep2}}</td></tr>
              <tr><td>Depreciation &mdash; rental share (line 18)</td><td class="r" id="cmpStdDepR">{{stdDepR}}</td><td class="r" id="cmpCsDepR">{{csDepR}}</td></tr>
              <tr><td>Schedule E line 21 &mdash; income or (loss)</td><td class="r" id="cmpStdTaxable">{{stdTax}}</td><td class="r" id="cmpCsTaxable">{{csTax}}</td></tr>
              <tr class="total"><td>Tax effect &mdash; saving + / tax &minus;</td><td class="r acc" id="cmpStdTax">{{stdSaving2}}</td><td class="r pos" id="cmpCsTax">{{csSaving2}}</td></tr>
              <tr><td>Annual net cash flow after tax</td><td class="r" id="cmpStdCash">{{stdCash2}}</td><td class="r" id="cmpCsCash">{{csCash2}}</td></tr>
            </tbody>
          </table>
        </div>

        <table class="ledger" aria-label="Building basis and cost segregation split">
          <tbody>
            <tr><td>Purchase price</td><td class="r" id="lPrice">{{price0}}</td></tr>
            <tr><td>Land<span class="sub" id="lLandSub">22.5% of purchase price &middot; never depreciable</span></td><td class="r" id="lLand">{{land0}}</td></tr>
            <tr class="total"><td>Building basis<span class="sub" id="lBasisSub">77.5% of purchase price</span></td><td class="r" id="lBasis">{{basis0}}</td></tr>
            <tr><td>27.5-year property<span class="sub" id="lB27Sub">straight line, mid-month (April)</span></td><td class="r" id="lB27">{{b27}}</td></tr>
            <tr><td>5-year property</td><td class="r" id="lB5">{{b5}}</td></tr>
            <tr><td>7-year property</td><td class="r" id="lB7">{{b7}}</td></tr>
            <tr><td>15-year property</td><td class="r" id="lB15">{{b15}}</td></tr>
            <tr><td>Reclassified (5 + 7 + 15)<span class="sub" id="lAccelSub">26% of building basis</span></td><td class="r" id="lAccel">{{accel}}</td></tr>
            <tr><td>Year-1 bonus depreciation<span class="sub" id="lBonusSub">100% additional first-year deduction on the reclassified basis</span></td><td class="r" id="lBonus">{{bonus}}</td></tr>
            <tr><td>Rental-use share<span class="sub">applied to operating costs and depreciation &mdash; 14-day rule</span></td><td class="r" id="lShare">92.16%</td></tr>
            <tr><td>Pre-tax net cash flow<span class="sub" id="lCashSub">{{rent0}} rent &minus; {{opexRental}} rental-share costs</span></td><td class="r" id="lCash">{{preTaxCash}}</td></tr>
            <tr><td>State lodging tax collected from guests<span class="sub" id="lLodgingSub">{{lodging}}% of gross rents &middot; pass-through, not host income; Airbnb remits where it collects</span></td><td class="r" id="lLodging">{{lodgingTax}}</td></tr>
          </tbody>
        </table>

        <div class="callout two">
          <div>
            <div class="t">Year-1 depreciation &middot; cost segregation</div>
            <div class="n" id="coCsDep">{{csDep}}</div>
            <div class="s" id="coCsDepSub">27.5-yr {{b27Dep}} + 100% bonus {{bonusAmt}}</div>
          </div>
          <div>
            <div class="t">Year-1 depreciation &middot; 27.5-year only</div>
            <div class="n" id="coStdDep">{{stdDep}}</div>
            <div class="s" id="coStdDepSub">{{firstYearRate}} first-year rate on {{basis0}} (placed in service April)</div>
          </div>
        </div>

        <div class="warn" id="warn" hidden></div>

        <p class="note-foot">
          Sample figures are editable and start from {{state}} data: ${{price_txt}} median home (ACS 2025), 22.5% land, {{occupancyLabel}} {{adr}} ADR at {{occ}}% occupancy &rarr; ${{rent_txt}} rent, 92.16% rental share and a {{marginal}}% marginal rate (24% federal + {{income}}% {{state}}). Bonus rates, bonus-eligible shares, rents, costs and tax rates are assumptions, not predictions or advice. Not tax advice &mdash; confirm with a CPA before filing.
        </p>
        <p class="note-foot" id="sources">
          <b>Sources &amp; last checked: 20 December 2026.</b> 27.5-year residential rental property, straight-line method, mid-month convention and Table 2-2d first-year rates &mdash; IRS Publication 527 (2025); 5-, 7- and 15-year MACRS classes and half-year percentages &mdash; IRS Publication 946 (2025), Table A-1; 100% additional first-year depreciation for qualified property acquired after 19 January 2025 &mdash; One, Big, Beautiful Bill Act (P.L. 119-21, &sect;70301) and IRS Notice 2026-11 (14 January 2026); rental-activity exception at an average customer use of 7 days or less and the material-participation tests &mdash; IRS Publication 925, Form 8582 instructions and Treas. Reg. &sect;1.469-5T; personal-use limits and the under-15-day rule &mdash; IRC &sect;280A(d), &sect;280A(g) and IRS Topic 415; Schedule E lines 3, 18, 20, 21 and 22 &mdash; Instructions for Schedule E (Form 1040) (2026); 2026 &sect;461(l) excess business loss threshold of $256,000 ($512,000 joint) &mdash; Rev. Proc. 2025-32. {{state}} state lodging tax ({{lodging}}% {{label}}), stay limit and marketplace collection &mdash; {{srcName}} and Avalara MyLodgeTax state-by-state guide. State income tax {{income}}% &mdash; Tax Foundation / state revenue department 2026 rates. Market ADR ${{adr}} and {{occ}}% occupancy &mdash; {{mkt_src}}, {{mkt}}.
          <a href="https://www.irs.gov/publications/p527" target="_blank" rel="noopener">IRS Pub. 527</a> &middot;
          <a href="https://www.irs.gov/publications/p946" target="_blank" rel="noopener">IRS Pub. 946</a> &middot;
          <a href="https://www.irs.gov/newsroom/treasury-irs-issue-guidance-on-the-additional-first-year-depreciation-deduction-amended-as-part-of-the-one-big-beautiful-bill" target="_blank" rel="noopener">IRS Notice 2026-11</a> &middot;
          <a href="https://www.avalara.com/mylodgetax/en/resources/state-lodging-tax-requirements.html" target="_blank" rel="noopener">Avalara MyLodgeTax</a> &middot;
          <a href="{{srcUrl}}" target="_blank" rel="noopener">{{srcName}}</a> &middot;
          <a href="https://airbtics.com/best-airbnb-markets-in-{{slug}}/" target="_blank" rel="noopener">{{mkt_src}} {{state}} market data</a>
        </p>
      </section>""", {
        "state": esc(name), "swingBig": C.signed_money0(r["taxSwing"]), "resCta": res_cta_html(r, sd),
        "csTax": C.signed_money0(cs_taxable), "stdTax": C.signed_money0(std_taxable),
        "stdDep": C.money0(std["dep"]), "csDep": C.money0(cs["dep"]),
        "stdTaxLbl": tax_label(std["saving"]), "csTaxLbl": tax_label(cs["saving"]),
        "csCash": C.money0(cs["afterTaxCash"]), "stdCash": C.money0(std["afterTaxCash"]),
        "cashDiff": C.signed_money0(cs["afterTaxCash"] - std["afterTaxCash"]),
        "stdDep2": C.money2(std["dep"]), "csDep2": C.money2(cs["dep"]),
        "stdDepR": C.money2(std["depRental"]), "csDepR": C.money2(cs["depRental"]),
        "stdSaving2": C.signed_money2(std["saving"]), "csSaving2": C.signed_money2(cs["saving"]),
        "stdCash2": C.money2(std["afterTaxCash"]), "csCash2": C.money2(cs["afterTaxCash"]),
        "price0": C.money0(sd["home"]), "land0": C.money0(r["landValue"]), "basis0": C.money0(r["buildingBasis"]),
        "b27": C.money2(r["b27"]), "b5": C.money2(r["b5"]), "b7": C.money2(r["b7"]), "b15": C.money2(r["b15"]),
        "accel": C.money2(r["bonusEligible"]), "bonus": C.money2(r["bonusAmt"]),
        "rent0": C.money0(d["rent"]), "opexRental": C.money2(std["opexRental"]),
        "preTaxCash": C.money2(std["cashBeforeTax"]),
        "lodging": pct_txt(sd["lodging_rate"]), "lodgingTax": C.money2(r["lodgingTax"]),
        "b27Dep": C.money0(r["b27Dep"]), "bonusAmt": C.money0(r["bonusAmt"]),
        "firstYearRate": C.pct3(r["firstYearRate"]),
        "price_txt": "{:,}".format(sd["home"]), "occupancyLabel": esc(mkt.split(" (")[0]),
        "adr": sd["adr"], "occ": pct_txt(sd["occ"]), "rent_txt": "{:,}".format(d["rent"]),
        "marginal": pct_txt(sd["marginal"]), "income": pct_txt(sd["income"]),
        "label": esc(sd["lodging_label"]), "srcName": esc(sd["src_name"]), "srcUrl": esc(sd["src_url"]),
        "mkt_src": esc(sd["mkt_src"]), "mkt": esc(mkt), "slug": sd["slug"],
    })

    # ---------- dynamic ladders (same three as the national calculator)
    dynamic_sections = """
    <section class="ladder" aria-label="Cost segregation share sensitivity">
      <h3>What each cost-segregation share does in {{state}}</h3>
      <p>Same {{state}} property, same ${{rent_txt}} rent &mdash; only the share of building basis reclassified into 5 / 7 / 15-year property changes (split in the same proportions). Your current share is the bold row.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Reclassified</th><th class="r">Year-1 depreciation</th><th class="r">Schedule E line 21</th><th class="r">Tax effect &middot; yr 1</th><th class="r">After-tax cash flow</th></tr></thead>
          <tbody id="shareBody"></tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Tax effect is the year-1 tax change against a 27.5-year-only return: + saved, &minus; due. A passive loss is suspended, so the tax effect is $0 on a loss.</p>
    </section>

    <section class="ladder" aria-label="Five years of depreciation">
      <h3>Five years of depreciation &mdash; 27.5-year only vs cost segregation</h3>
      <p>Year 1 takes the bonus; from year 2 the smaller 27.5-year basis means cost segregation deducts less each year. Over 27.5 years both total the building basis &mdash; cost segregation only moves the deduction earlier.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Year</th><th class="r">27.5-year only</th><th class="r">Cost segregation</th><th class="r">Extra / (less) depreciation</th><th class="r">Tax effect</th></tr></thead>
          <tbody id="yearBody"></tbody>
          <tfoot id="yearFoot"></tfoot>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Tax effect = extra depreciation &times; rental share &times; marginal rate when non-passive; suspended when passive. Straight-line years 2&ndash;27 carry {{annual27}} a year on this basis.</p>
    </section>

    <section class="ladder" aria-label="Bonus depreciation rate sensitivity">
      <h3>What each bonus-depreciation rate does in year 1</h3>
      <p>The same reclassified property under different additional first-year rates. 100% is the 2026 default for property acquired after January 19, 2025 (OBBBA; IRS Notice 2026-11); 0% applies regular GDS half-year rates.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Bonus rate</th><th class="r">Year-1 depreciation</th><th class="r">Extra vs 27.5-only</th><th class="r">Schedule E line 21</th><th class="r">Tax effect &middot; yr 1</th></tr></thead>
          <tbody id="bonusBody"></tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Under 100%, the non-bonus part of 5 / 7 / 15-year property follows IRS Publication 946 Table A-1 (200% DB for 5- and 7-year, 150% DB for 15-year, half-year convention).</p>
    </section>"""
    annual27 = (r["buildingBasis"] * (1 - 0.26) / 27.5) if False else (r["b27"] / 27.5)
    dynamic_sections = fill(dynamic_sections, {
        "state": esc(name), "rent_txt": "{:,}".format(d["rent"]), "annual27": C.money2(annual27),
    })

    # ---------- explain boxes
    explain = fill("""
    <section class="explain" aria-label="How the numbers work">
      <h3>How the {{name}} numbers work</h3>
      <div class="grid">
        <div class="box">
          <b>1 &middot; Building basis, not purchase price</b>
          <p>Land is never depreciable. Basis = price &times; building % &mdash; ${{price_txt}} &times; 77.5% = ${{basis_txt}}. Match the land / building split to your closing statement or assessed values; the two share fields always add to 100%.</p>
        </div>
        <div class="box">
          <b>2 &middot; 27.5-year straight line, mid-month</b>
          <p>Residential rental property is recovered over 27.5 years with the mid-month convention (Pub. 527, Table 2-2d). Placed in service in April &rarr; (12.5 &minus; 4) &divide; 12 &divide; 27.5 = 2.576% &rarr; ${{stdDep}} in year 1.</p>
        </div>
        <div class="box">
          <b>3 &middot; Cost segregation + 100% bonus</b>
          <p>Reclassify 26% of the basis (${{accel}}) into 5-, 7- and 15-year property: furniture, appliances, flooring; a hot tub; driveway, deck, landscaping. The OBBBA made 100% additional first-year depreciation permanent for property acquired after 19 January 2025 &rarr; ${{bonus}} in year 1 plus ${{b27Dep}} of 27.5-year depreciation on the rest.</p>
        </div>
        <div class="box">
          <b>4 &middot; Schedule E, three tests &mdash; and the {{name}} layer</b>
          <p>Average stay of 7 days or less takes the unit out of the passive rental-activity rule; then 500 hours (or 100 hours and at least as much as anyone else) makes the loss non-passive and able to offset other income, up to the &sect;461(l) limit ($256,000 single / $512,000 joint in 2026). Otherwise the loss is suspended on Form 8582. In {{name}} the state lodging tax is <b>{{lodging}}% {{label}}</b> (${{lodgingTax}} on the sample rent, collected from guests) and the state income tax tops out at {{income}}%, making the default marginal rate <b>{{marginal}}%</b>.</p>
        </div>
      </div>
    </section>""", {
        "name": esc(name), "price_txt": "{:,}".format(sd["home"]), "basis_txt": "{:,}".format(int(round(r["buildingBasis"]))),
        "stdDep": C.money0(std["dep"]), "accel": C.money0(r["bonusEligible"]), "bonus": C.money0(r["bonusAmt"]),
        "b27Dep": C.money0(r["b27Dep"]), "lodging": pct_txt(sd["lodging_rate"]), "label": esc(sd["lodging_label"]),
        "lodgingTax": C.money0(r["lodgingTax"]), "income": pct_txt(sd["income"]), "marginal": pct_txt(sd["marginal"]),
    })

    # ---------- JS
    js = (STATE_JS_TEMPLATE
          .replace("__PRICE__", str(sd["home"]))
          .replace("__RENT__", str(d["rent"]))
          .replace("__OPEX__", "%.2f" % d["opex"])
          .replace("__SHARE__", "92.16")
          .replace("__RATE__", pct_txt(sd["marginal"]))
          .replace("__MONTH__", "4")
          .replace("__LODGING__", pct_txt(sd["lodging_rate"]))
          .replace("__STATE__", name.replace("\\", "\\\\").replace('"', '\\"')))

    html_out = fill("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{{title}}</title>
<meta name="description" content="{{desc}}" />
<meta name="keywords" content="{{keywords}}" />
<meta name="author" content="KoraKit Lab" />
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1" />
<meta name="theme-color" content="#F4F1E9" />
<link rel="canonical" href="{{canon}}" />
<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,600;0,700;1,600&family=Inter:wght@400;500;600;700&display=swap" />

<!-- OpenGraph -->
<meta property="og:type" content="website" />
<meta property="og:site_name" content="KoraKit Lab" />
<meta property="og:locale" content="en_US" />
<meta property="og:title" content="{{ogTitle}}" />
<meta property="og:description" content="{{ogDesc}}" />
<meta property="og:url" content="{{canon}}" />
<meta property="og:image" content="{{site}}/assets/korakit-og.png" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="{{name}} Airbnb STR Tax &amp; Depreciation Calculator 2026 — free" />
<meta name="twitter:description" content="{{twDesc}}" />
<meta name="twitter:image" content="{{site}}/assets/korakit-og.png" />

<script type="application/ld+json">
{{appLd}}
</script>
<script type="application/ld+json">
{{faqLd}}
</script>
<script type="application/ld+json">
{{crumbLd}}
</script>
<style>{{baseCss}}</style>
<style>{{extraCss}}</style>
</head>
<body>
<div class="wrap">
  <div class="meta-row">
    <span>KORAKIT LAB &middot; FREE TOOL &middot; {{abbr}} &middot; N&deg;42 &middot; 2026</span>
    <span><a href="./index.html">All 50 states + DC &rarr;</a> &middot; <a href="../kits.html">All 55 kits &rarr;</a></span>
  </div>

  <header class="hero">
    <p class="eyebrow">{{name}} Airbnb &amp; VRBO tax &middot; 2026 cost segregation vs 27.5-year depreciation</p>
    <h1>{{h1}}</h1>
    <p class="lede">{{lede}}</p>
    {{facts}}
    <p class="intro-links"><a href="./index.html">Compare all 50 states + DC &rarr;</a> <a href="../airbnb-str-tax-depreciation-calculator.html">National Airbnb STR tax calculator &rarr;</a> <a href="../kits.html#kit-42">N&deg;42 Short-Term Rental Tax OS &mdash; $10.90</a></p>
  </header>

  <main>
    <div class="calc">
      {{form}}
      {{result}}
    </div>

    {{stateBox}}

    {{scenarioSec}}

    {{dynamic}}

    {{explain}}

    {{ctaGrid}}

    <section class="faq" id="faq">
      <h2>{{name}} Airbnb tax, depreciation &amp; filing questions</h2>
{{faqHtml}}
    </section>
  </main>

  {{footer}}
</div>

<script>
{{js}}
</script>
<script>
/* Launch-week sale flags retire themselves after 2026-12-27 23:59 KST */
(function(){ if (Date.now() > Date.parse('2026-12-27T23:59:59+09:00')) { Array.prototype.forEach.call(document.querySelectorAll('.sale-flag,.rc-sale,.sale-only,#launch-special-bar,.sale-bar'), function(e){ e.remove(); }); } })();
</script>
</body>
</html>
""", {
        "title": esc(title), "desc": esc(desc), "keywords": esc(keywords), "canon": canon,
        "ogTitle": esc("%s Airbnb STR Tax & Depreciation Calculator 2026 — cost segregation swings %s" % (name, C.signed_money0(r["taxSwing"]))),
        "ogDesc": esc("Pre-set to %s: %s%% state lodging tax, %s%% top income tax (%s%% marginal), $%s median home and $%d ADR at %s%% occupancy ($%s rent). 27.5-year vs cost segregation with 100%% bonus: %s year-1 swing."
                      % (name, pct_txt(sd["lodging_rate"]), pct_txt(sd["income"]), pct_txt(sd["marginal"]), "{:,}".format(sd["home"]),
                         sd["adr"], pct_txt(sd["occ"]), "{:,}".format(d["rent"]), C.signed_money0(r["taxSwing"]))),
        "twDesc": esc("%s Airbnb tax %.2f%% lodging · %.2f%% income tax · $%d ADR, %s%% occupancy: 27.5-year vs cost segregation (100%% bonus), 4-scenario table and state filing notes."
                      % (name, sd["lodging_rate"], sd["income"], sd["adr"], pct_txt(sd["occ"]))),
        "site": SITE, "name": esc(name), "abbr": abbr,
        "appLd": json.dumps(app_ld, ensure_ascii=False), "faqLd": json.dumps(faq_ld, ensure_ascii=False),
        "crumbLd": json.dumps(crumb_ld, ensure_ascii=False),
        "baseCss": base_css, "extraCss": EXTRA_CSS,
        "h1": h1, "lede": lede, "facts": facts, "form": form_html, "result": result_html,
        "stateBox": state_box, "scenarioSec": scenario_sec, "dynamic": dynamic_sections, "explain": explain,
        "ctaGrid": cta_grid_html(sd), "faqHtml": faq_html, "footer": footer_html(), "js": js,
    })
    return html_out


def tax_label(saving):
    if abs(saving) < 0.005:
        return "$0"
    return ("saved " + C.money0(saving)) if saving > 0 else (C.money0(-saving) + " due")


# --------------------------------------------------------------------------- state page JS
STATE_JS_TEMPLATE = r"""(function () {
  "use strict";

  var $ = function (id) { return document.getElementById(id); };
  var STATE_NAME = "__STATE__";

  var MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

  /* IRS Pub. 946 (2025) Table A-1 — half-year convention */
  var MACRS = {
    5:  [0.20, 0.32, 0.192, 0.1152, 0.1152, 0.0576],
    7:  [0.1429, 0.2449, 0.1749, 0.1249, 0.0893, 0.0892, 0.0893, 0.0446],
    15: [0.05, 0.095, 0.0855, 0.077, 0.0693, 0.0623, 0.059, 0.059, 0.0591, 0.059, 0.0591, 0.059, 0.0591, 0.059, 0.0591, 0.0295]
  };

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
    var s = Math.round(Math.abs(v)).toString().replace(/\B(?=(?:\d{3})+(?!\d))/g, ",");
    return (neg ? "\u2212$" : "$") + s;
  }
  function money2(v) {
    var neg = v < 0;
    var s = round2(Math.abs(v)).toFixed(2).replace(/\B(?=(?:\d{3})+(?!\d))/g, ",");
    return (neg ? "\u2212$" : "$") + s;
  }
  function signedMoney0(v) {
    if (Math.abs(v) < 0.005) return "$0";
    return (v > 0 ? "+" : "\u2212") + "$" + Math.round(Math.abs(v)).toString().replace(/\B(?=(?:\d{3})+(?!\d))/g, ",");
  }
  function signedMoney2(v) {
    if (Math.abs(v) < 0.005) return "$0.00";
    return (v > 0 ? "+" : "\u2212") + money2(Math.abs(v));
  }
  function pct1(v) { return (v * 100).toFixed(1) + "%"; }
  function pct2(v) { return (v * 100).toFixed(2) + "%"; }
  function pct3(v) { return (v * 100).toFixed(3) + "%"; }
  function pctW(w) { return (Math.round(w * 10) / 10).toFixed(1).replace(/\.0$/, "") + "%"; }

  /* ---------- pure: depreciation schedules ---------- */
  function sl27Schedule(basis, month) {
    var arr = [];
    if (!(basis > 0)) return arr;
    var m = clamp(Math.round(month), 1, 12);
    var f = (12.5 - m) / 12;
    var life = 27.5;
    arr.push(basis * (f / life));
    var rem = life - f;
    while (rem > 1e-9) {
      var take = Math.min(1, rem);
      arr.push(basis * (take / life));
      rem -= take;
    }
    return arr;
  }
  function macrsSchedule(cost, life, bonusRate) {
    var tr = MACRS[life];
    var out = [];
    var bonus = cost * bonusRate;
    var rest = cost - bonus;
    for (var i = 0; i < tr.length; i++) out.push(rest * tr[i]);
    out[0] += bonus;
    return out;
  }
  function addSched(a, b) {
    var n = Math.max(a.length, b.length), out = [];
    for (var i = 0; i < n; i++) out.push((i < a.length ? a[i] : 0) + (i < b.length ? b[i] : 0));
    return out;
  }
  function schedAt(arr, i) { return i < arr.length ? arr[i] : 0; }

  /* ---------- pure: Airbnb STR tax model ---------- */
  function calculateStrTax(inp) {
    var price = max0(inp.price);
    var landPct = clamp(isFinite(inp.landPct) ? inp.landPct : 0, 0, 100);
    var buildingPct = 100 - landPct;
    var buildingBasis = price * buildingPct / 100;
    var landValue = price - buildingBasis;

    var rent = max0(inp.rent);
    var opex = max0(inp.opex);
    var rentalShare = clamp(isFinite(inp.rentalSharePct) ? inp.rentalSharePct : 0, 0, 100) / 100;
    var rate = clamp(isFinite(inp.marginalRatePct) ? inp.marginalRatePct : 0, 0, 100) / 100;
    var month = clamp(Math.round(isFinite(inp.month) ? inp.month : 1), 1, 12);
    var lodgingRate = clamp(isFinite(inp.lodgingRate) ? inp.lodgingRate : 0, 0, 100);

    var s5 = max0(inp.s5Pct), s7 = max0(inp.s7Pct), s15 = max0(inp.s15Pct);
    var totalSharePct = s5 + s7 + s15;
    var b5, b7, b15, b27, rescaled = false;
    if (totalSharePct > 100) {
      rescaled = true;
      b5 = buildingBasis * s5 / totalSharePct;
      b7 = buildingBasis * s7 / totalSharePct;
      b15 = buildingBasis * s15 / totalSharePct;
      b27 = 0;
    } else {
      b5 = buildingBasis * s5 / 100;
      b7 = buildingBasis * s7 / 100;
      b15 = buildingBasis * s15 / 100;
      b27 = buildingBasis * (1 - totalSharePct / 100);
    }
    var bonusRate = clamp(isFinite(inp.bonusPct) ? inp.bonusPct : 0, 0, 100) / 100;

    var std27 = sl27Schedule(buildingBasis, month);
    var cs27 = sl27Schedule(b27, month);
    var sched5 = macrsSchedule(b5, 5, bonusRate);
    var sched7 = macrsSchedule(b7, 7, bonusRate);
    var sched15 = macrsSchedule(b15, 15, bonusRate);
    var csSched = addSched(addSched(cs27, sched5), addSched(sched7, sched15));

    var nonPassive = !!inp.materialParticipation;

    function year1(sched) {
      var depRaw = sched.length ? sched[0] : 0;
      var depRentalRaw = depRaw * rentalShare;
      var opexRentalRaw = opex * rentalShare;
      var taxableRaw = rent - opexRentalRaw - depRentalRaw;
      var taxEffectRaw, savingRaw, suspendedRaw = 0;
      if (nonPassive) {
        taxEffectRaw = taxableRaw * rate;
        savingRaw = -taxEffectRaw;
      } else {
        if (taxableRaw < 0) { taxEffectRaw = 0; savingRaw = 0; suspendedRaw = -taxableRaw; }
        else { taxEffectRaw = taxableRaw * rate; savingRaw = -taxEffectRaw; }
      }
      var cashRaw = rent - opexRentalRaw;
      var afterRaw = cashRaw - taxEffectRaw;
      return {
        depRaw: depRaw, savingRaw: savingRaw, taxEffectRaw: taxEffectRaw,
        dep: round2(depRaw), depRental: round2(depRentalRaw), opexRental: round2(opexRentalRaw),
        taxable: round2(taxableRaw), taxEffect: round2(taxEffectRaw), saving: round2(savingRaw),
        suspended: round2(suspendedRaw), cashBeforeTax: round2(cashRaw), afterTaxCash: round2(afterRaw)
      };
    }

    var std = year1(std27);
    var cs = year1(csSched);
    var taxSwing = round2(cs.savingRaw - std.savingRaw);

    var years = [], cumStd = 0, cumCs = 0, cumDiff = 0, cumBenefit = 0;
    for (var y = 0; y < 5; y++) {
      var sdRaw = schedAt(std27, y), cdRaw = schedAt(csSched, y);
      var diffRaw = cdRaw - sdRaw;
      var benRaw = nonPassive ? diffRaw * rentalShare * rate : 0;
      cumStd += sdRaw; cumCs += cdRaw; cumDiff += diffRaw; cumBenefit += benRaw;
      years.push({
        year: y + 1, std: round2(sdRaw), cs: round2(cdRaw), diff: round2(diffRaw), benefit: round2(benRaw),
        cumStd: round2(cumStd), cumCs: round2(cumCs), cumDiff: round2(cumDiff), cumBenefit: round2(cumBenefit)
      });
    }

    var bonusAmt = round2((b5 + b7 + b15) * bonusRate);
    var b27Dep = round2(cs27.length ? cs27[0] : 0);
    var firstYearRate = ((12.5 - month) / 12) / 27.5;
    var lodgingTax = round2(rent * lodgingRate / 100);

    return {
      price: round2(price), landPct: landPct, buildingPct: buildingPct,
      landValue: round2(landValue), buildingBasis: round2(buildingBasis),
      b27: round2(b27), b5: round2(b5), b7: round2(b7), b15: round2(b15),
      totalSharePct: totalSharePct, rescaled: rescaled, bonusPct: bonusRate * 100,
      bonusAmt: bonusAmt, b27Dep: b27Dep, firstYearRate: firstYearRate,
      month: month, monthName: MONTHS[month - 1],
      rent: round2(rent), opex: round2(opex), rentalShare: rentalShare, rate: rate,
      materialParticipation: nonPassive, lodgingRate: lodgingRate, lodgingTax: lodgingTax,
      std: std, cs: cs, taxSwing: taxSwing, years: years,
      bonusEligible: round2(b5 + b7 + b15)
    };
  }

  /* ---------- UI ---------- */
  function read() {
    return {
      price: Math.max(0, num($("price"), 0)),
      landPct: clamp(num($("landPct"), 0), 0, 100),
      rent: Math.max(0, num($("rent"), 0)),
      opex: Math.max(0, num($("opex"), 0)),
      rentalSharePct: clamp(num($("rentalSharePct"), 100), 0, 100),
      marginalRatePct: clamp(num($("marginalRatePct"), 0), 0, 100),
      month: clamp(parseInt($("month").value, 10) || 1, 1, 12),
      materialParticipation: $("mp").value !== "no",
      lodgingRate: clamp(num($("lodgingRate"), 0), 0, 100),
      s5Pct: Math.max(0, num($("s5Pct"), 0)),
      s7Pct: Math.max(0, num($("s7Pct"), 0)),
      s15Pct: Math.max(0, num($("s15Pct"), 0)),
      bonusPct: clamp(num($("bonusPct"), 0), 0, 100)
    };
  }

  function taxLabel(saving) {
    if (Math.abs(saving) < 0.005) return "$0";
    return saving > 0 ? ("saved " + money0(saving)) : (money0(-saving) + " due");
  }

  function shareRow(level, inp, currentShare, baseShare, mix, nonPassive) {
    var j = Object.assign({}, inp, {
      s5Pct: level * mix[0], s7Pct: level * mix[1], s15Pct: level * mix[2]
    });
    var x = calculateStrTax(j);
    var here = Math.abs(level - currentShare) < 0.05;
    return "<tr" + (here ? ' class="here"' : "") + ">" +
      "<td>" + pctW(level) + " reclassified</td>" +
      '<td class="r">' + money0(x.cs.dep) + "</td>" +
      '<td class="r">' + signedMoney0(x.cs.taxable) + "</td>" +
      '<td class="r">' + signedMoney0(x.cs.saving) + "</td>" +
      '<td class="r">' + money0(x.cs.afterTaxCash) + "</td></tr>";
  }

  function bonusRow(b, inp, currentBonus, nonPassive) {
    var j = Object.assign({}, inp, { bonusPct: b });
    var x = calculateStrTax(j);
    var here = Math.abs(b - currentBonus) < 0.5;
    var extra = x.cs.dep - x.std.dep;
    return "<tr" + (here ? ' class="here"' : "") + ">" +
      "<td>" + pctW(b) + " bonus</td>" +
      '<td class="r">' + money0(x.cs.dep) + "</td>" +
      '<td class="r">' + signedMoney0(extra) + "</td>" +
      '<td class="r">' + signedMoney0(x.cs.taxable) + "</td>" +
      '<td class="r">' + (nonPassive ? signedMoney0(x.cs.saving) : (x.cs.taxable < 0 ? "$0 (suspended)" : signedMoney0(x.cs.saving))) + "</td></tr>";
  }

  function render() {
    var inp = read();
    var r = calculateStrTax(inp);
    var mp = r.materialParticipation;

    /* headline: year-1 tax swing */
    $("taxSwingBig").textContent = signedMoney0(r.taxSwing);
    $("taxSwingBig").className = "bignum " + (r.taxSwing >= 0 ? "pos" : "neg");
    if (!mp) {
      $("taxSwingLab").textContent = "year-1 tax difference \u2014 passive owner: the " + signedMoney0(r.cs.taxable) +
        " loss is suspended under \u00a7469 (Form 8582) and gives no year-1 tax benefit";
    } else if (r.bonusEligible < 0.005 && r.totalSharePct < 0.005) {
      $("taxSwingLab").textContent = "no cost segregation \u2014 both columns are the 27.5-year straight line: Schedule E " + signedMoney0(r.cs.taxable);
    } else {
      $("taxSwingLab").textContent = "year-1 tax swing \u2014 cost segregation vs 27.5-year only \u00b7 Schedule E " +
        signedMoney0(r.cs.taxable) + " vs " + signedMoney0(r.std.taxable);
    }

    /* res CTA */
    $("rcLoss").textContent = signedMoney0(r.cs.taxable);
    $("rcDep").textContent = money0(r.cs.dep);
    $("rcSwing").textContent = signedMoney0(r.taxSwing);

    /* stats */
    $("rsStdDep").textContent = money0(r.std.dep);
    $("rsStdSub").textContent = "Schedule E " + signedMoney0(r.std.taxable) + " \u00b7 tax " + taxLabel(r.std.saving);
    $("rsCsDep").textContent = money0(r.cs.dep);
    $("rsCsSub").textContent = "Schedule E " + signedMoney0(r.cs.taxable) + " \u00b7 " +
      (mp ? ("tax " + taxLabel(r.cs.saving)) : ("loss suspended " + money0(r.cs.suspended)));
    $("rsCsCash").textContent = money0(r.cs.afterTaxCash);
    $("rsCsCashSub").textContent = "vs " + money0(r.std.afterTaxCash) + " without cost segregation \u00b7 " +
      signedMoney0(r.cs.afterTaxCash - r.std.afterTaxCash) + " a year";

    /* compare table */
    $("cmpStdDep").textContent = money2(r.std.dep);
    $("cmpCsDep").textContent = money2(r.cs.dep);
    $("cmpStdDepR").textContent = money2(r.std.depRental);
    $("cmpCsDepR").textContent = money2(r.cs.depRental);
    $("cmpStdTaxable").textContent = signedMoney0(r.std.taxable);
    $("cmpCsTaxable").textContent = signedMoney0(r.cs.taxable);
    $("cmpStdTax").textContent = signedMoney2(r.std.saving);
    $("cmpCsTax").textContent = signedMoney2(r.cs.saving);
    $("cmpStdCash").textContent = money2(r.std.afterTaxCash);
    $("cmpCsCash").textContent = money2(r.cs.afterTaxCash);

    /* basis ledger */
    $("lPrice").textContent = money0(r.price);
    $("lLand").textContent = money0(r.landValue);
    $("lLandSub").textContent = pctW(r.landPct) + " of purchase price \u00b7 never depreciable";
    $("lBasis").textContent = money0(r.buildingBasis);
    $("lBasisSub").textContent = pctW(r.buildingPct) + " of purchase price";
    $("lB27").textContent = money2(r.b27);
    $("lB27Sub").textContent = "straight line, mid-month (" + r.monthName + ")";
    $("lB5").textContent = money2(r.b5);
    $("lB7").textContent = money2(r.b7);
    $("lB15").textContent = money2(r.b15);
    $("lAccel").textContent = money2(r.bonusEligible);
    $("lAccelSub").textContent = pctW(r.totalSharePct) + " of building basis" + (r.rescaled ? " \u00b7 rescaled to 100%" : "");
    $("lBonus").textContent = money2(r.bonusAmt);
    $("lBonusSub").textContent = pctW(r.bonusPct) + " additional first-year deduction on the reclassified basis";
    $("lShare").textContent = pct2(r.rentalShare);
    $("lCash").textContent = money2(r.std.cashBeforeTax);
    $("lCashSub").textContent = money0(r.rent) + " rent \u2212 " + money2(r.std.opexRental) + " rental-share costs";
    $("lLodging").textContent = money2(r.lodgingTax);
    $("lLodgingSub").textContent = r.lodgingRate > 0
      ? (pctW(r.lodgingRate) + "% of gross rents \u00b7 pass-through, not host income; Airbnb remits where it collects")
      : "no state lodging tax \u00b7 local city/county lodging taxes may apply on top";

    /* callouts */
    $("coCsDep").textContent = money0(r.cs.dep);
    $("coCsDepSub").textContent = "27.5-yr " + money0(r.b27Dep) + " + " + pctW(r.bonusPct) + " bonus " + money0(r.bonusAmt) +
      (r.cs.dep - r.b27Dep - r.bonusAmt > 0.5 ? " + regular MACRS " + money0(r.cs.dep - r.b27Dep - r.bonusAmt) : "");
    $("coStdDep").textContent = money0(r.std.dep);
    $("coStdDepSub").textContent = pct3(r.firstYearRate) + " first-year rate on " + money0(r.buildingBasis) + " (placed in service " + r.monthName + ")";

    /* sensitivity — share */
    var total = r.totalSharePct;
    var mix = total > 0 ? [inp.s5Pct / total, inp.s7Pct / total, inp.s15Pct / total] : [9.5 / 26, 1.6 / 26, 14.9 / 26];
    var base = total > 0 ? total : 26;
    var levels = [0, base * 0.5, base, base * 1.5, base * 2, base * 2.5].map(function (v) { return Math.min(100, Math.round(v * 10) / 10); });
    levels = levels.filter(function (v, i, a) { return a.indexOf(v) === i; }).sort(function (a, b) { return a - b; });
    if (total > 0 && levels.indexOf(Math.round(total * 10) / 10) === -1) levels.push(Math.round(total * 10) / 10);
    levels.sort(function (a, b) { return a - b; });
    $("shareBody").innerHTML = levels.map(function (lv) { return shareRow(lv, inp, total, base, mix, mp); }).join("");

    /* five-year table */
    $("yearBody").innerHTML = r.years.map(function (yr) {
      return "<tr><td>Year " + yr.year + "</td>" +
        '<td class="r">' + money0(yr.std) + "</td>" +
        '<td class="r">' + money0(yr.cs) + "</td>" +
        '<td class="r">' + signedMoney0(yr.diff) + "</td>" +
        '<td class="r">' + (mp ? signedMoney0(yr.benefit) : "$0 (suspended)") + "</td></tr>";
    }).join("");
    var last = r.years[r.years.length - 1];
    $("yearFoot").innerHTML = '<tr class="here"><td>Total, years 1\u20135</td>' +
      '<td class="r">' + money0(last.cumStd) + "</td>" +
      '<td class="r">' + money0(last.cumCs) + "</td>" +
      '<td class="r">' + signedMoney0(last.cumDiff) + "</td>" +
      '<td class="r">' + (mp ? signedMoney0(last.cumBenefit) : "$0 (suspended)") + "</td></tr>";

    /* bonus rate table */
    var bonusRates = [0, 40, 60, 100];
    $("bonusBody").innerHTML = bonusRates.map(function (b) { return bonusRow(b, inp, inp.bonusPct, mp); }).join("");

    /* warnings */
    var msgs = [];
    if (r.buildingBasis < 0.005) msgs.push("Land is 100% of the purchase price \u2014 there is no depreciable building basis.");
    if (r.totalSharePct < 0.005) msgs.push("No property reclassified: cost segregation equals 27.5-year straight line. Enter the 5-, 7- or 15-year shares to see the bonus depreciation effect.");
    if (r.rescaled) msgs.push("The 5-, 7- and 15-year shares add up to more than 100% \u2014 they were rescaled to fit the building basis.");
    if (!mp) {
      if (r.cs.taxable < 0) msgs.push("Passive owner: the " + money2(r.cs.taxable) + " Schedule E loss is suspended under \u00a7469 and carried forward on Form 8582. It offsets passive income, or becomes deductible on a fully taxable disposition \u2014 it gives no year-1 tax saving at this rate.");
      if (r.std.taxable > 0) msgs.push("Passive owner: the 27.5-year-only result is " + money0(r.std.taxable) + " of Schedule E income, taxed at " + pct1(r.rate) + " = " + money0(r.std.taxEffect) + ".");
    } else {
      if (r.cs.taxable < -256000 && Math.abs(r.cs.taxable) > 256000) msgs.push("The Schedule E loss of " + money0(-r.cs.taxable) + " is over the 2026 \u00a7461(l) excess business loss threshold ($256,000 single / $512,000 joint) \u2014 the excess becomes an NOL carryover.");
      if (r.std.taxable < 0 && r.cs.taxable < 0) msgs.push("Both scenarios show a Schedule E loss \u2014 the loss offsets other income only if the average stay is 7 days or less and material participation is met.");
    }
    if (r.rentalShare < 0.9999) msgs.push("Rental-use share " + pct2(r.rentalShare) + " applied: personal use stays within the greater of 14 days or 10% of rental days, so expenses and depreciation are allocated under \u00a7280A.");
    if (r.bonusPct > 0 && r.bonusEligible > 0.005) msgs.push(pctW(r.bonusPct) + " bonus depreciation assumes the property was acquired after 19 January 2025 (OBBBA) and placed in service in the tax year; confirm the acquisition date and your CPA's cost segregation study.");
    var w = $("warn");
    if (msgs.length) { w.hidden = false; w.textContent = msgs.join(" "); } else { w.hidden = true; w.textContent = ""; }
  }

  /* ---------- presets ---------- */
  var TYPICAL = {
    price: __PRICE__, landPct: 22.5, rent: __RENT__, opex: __OPEX__, rentalSharePct: __SHARE__,
    marginalRatePct: __RATE__, month: __MONTH__, mp: "yes", lodgingRate: __LODGING__,
    s5Pct: 9.5, s7Pct: 1.6, s15Pct: 14.9, bonusPct: 100
  };
  var PRESETS = {
    typical: TYPICAL,
    nocs: Object.assign({}, TYPICAL, { s5Pct: 0, s7Pct: 0, s15Pct: 0 }),
    passive: Object.assign({}, TYPICAL, { mp: "no" }),
    nobonus: Object.assign({}, TYPICAL, { bonusPct: 0 })
  };

  document.querySelectorAll(".presets button").forEach(function (b) {
    b.addEventListener("click", function () {
      var p = PRESETS[b.getAttribute("data-preset")];
      if (!p) return;
      ["price", "rent", "opex", "rentalSharePct", "marginalRatePct", "s5Pct", "s7Pct", "s15Pct", "bonusPct", "lodgingRate"].forEach(function (k) {
        var el = $(k);
        if (el) el.value = p[k];
      });
      $("landPct").value = p.landPct;
      $("buildingPct").value = round2(100 - p.landPct);
      $("month").value = String(p.month);
      $("mp").value = p.mp;
      render();
    });
  });

  /* land / building share sync */
  $("landPct").addEventListener("input", function () {
    var v = clamp(num($("landPct"), 0), 0, 100);
    $("buildingPct").value = round2(100 - v);
    render();
  });
  $("buildingPct").addEventListener("input", function () {
    var v = clamp(num($("buildingPct"), 0), 0, 100);
    $("landPct").value = round2(100 - v);
    render();
  });

  ["price", "rent", "opex", "rentalSharePct", "marginalRatePct", "lodgingRate", "s5Pct", "s7Pct", "s15Pct", "bonusPct", "month", "mp"].forEach(function (id) {
    var el = $(id);
    el.addEventListener("input", render);
    el.addEventListener("change", render);
  });

  render();

  /* Expose for testing (no effect on the page) */
  window.KoraKitStateStr = { calculateStrTax: calculateStrTax, sl27Schedule: sl27Schedule, typical: TYPICAL, stateName: STATE_NAME };
})();"""


# --------------------------------------------------------------------------- hub page
def build_hub(base_css):
    rows_data = []
    for sd in sorted(D.STATES, key=lambda s: s["name"]):
        d = C.state_defaults(sd)
        r = C.calculate_str_tax(d)
        rows_data.append((sd, d, r))

    rows = []
    for sd, d, r in rows_data:
        rows.append(
            '<tr><td><a href="./%s-airbnb-str-tax-calculator.html"><b>%s</b></a></td>'
            '<td class="r">%s%%</td>'
            '<td class="r">%s%%</td>'
            '<td class="r">$%d</td><td class="r">%s%%</td>'
            '<td class="r">$%s</td>'
            '<td class="r">%s <span class="small">(%s)</span></td></tr>' % (
                sd["slug"], esc(sd["name"]), pct_txt(sd["lodging_rate"]),
                pct_txt(sd["income"]), sd["adr"], pct_txt(sd["occ"]), "{:,}".format(d["rent"]),
                C.signed_money0(r["taxSwing"]), C.signed_money0(r["cs"]["taxable"])))
    table_rows = "\n          ".join(rows)

    by_lodging = sorted(rows_data, key=lambda x: (-x[0]["lodging_rate"], x[0]["name"]))
    high_lodge = "".join('<li><a href="./%s-airbnb-str-tax-calculator.html"><b>%s</b></a> &mdash; %s%% <span>(%s &middot; $%s on a $%s rent year)</span></li>' % (
        sd["slug"], esc(sd["name"]), pct_txt(sd["lodging_rate"]), esc(sd["lodging_label"]),
        "{:,}".format(int(round(r["lodgingTax"]))), "{:,}".format(d["rent"])) for sd, d, r in by_lodging[:10])
    low_lodge = "".join('<li><a href="./%s-airbnb-str-tax-calculator.html"><b>%s</b></a> &mdash; %s%% <span>(%s)</span></li>' % (
        sd["slug"], esc(sd["name"]), pct_txt(sd["lodging_rate"]), esc(sd["lodging_label"])) for sd, d, r in by_lodging[-8:][::-1])
    by_income = sorted(rows_data, key=lambda x: (-x[0]["income"], x[0]["name"]))
    high_income = "".join('<li><a href="./%s-airbnb-str-tax-calculator.html"><b>%s</b></a> &mdash; %s%% <span>(combined marginal default %s%% &middot; %s)</span></li>' % (
        sd["slug"], esc(sd["name"]), pct_txt(sd["income"]), pct_txt(sd["marginal"]), esc(sd["income_range"])) for sd, d, r in by_income[:10])
    by_adr = sorted(rows_data, key=lambda x: (-x[0]["adr"], x[0]["name"]))
    high_adr = "".join('<li><a href="./%s-airbnb-str-tax-calculator.html"><b>%s</b></a> &mdash; $%d <span>(%s%% occupancy &rarr; $%s rent)</span></li>' % (
        sd["slug"], esc(sd["name"]), sd["adr"], pct_txt(sd["occ"]), "{:,}".format(d["rent"])) for sd, d, r in by_adr[:10])
    by_swing = sorted(rows_data, key=lambda x: (-x[2]["taxSwing"], x[0]["name"]))
    high_swing = "".join('<li><a href="./%s-airbnb-str-tax-calculator.html"><b>%s</b></a> &mdash; %s <span>(Schedule E %s &middot; %s%% marginal)</span></li>' % (
        sd["slug"], esc(sd["name"]), C.signed_money0(r["taxSwing"]), C.signed_money0(r["cs"]["taxable"]), pct_txt(sd["marginal"])) for sd, d, r in by_swing[:10])

    faq = [
        ("What does each state Airbnb tax calculator page include?",
         "Every one of the 50 state pages and the D.C. page is a live calculator pre-set to that jurisdiction's <b>state lodging tax</b> (Avalara MyLodgeTax and the state revenue department), <b>top state income tax rate</b> (Tax Foundation / state revenue department 2026), <b>median home value</b> (U.S. Census ACS 2025) and a <b>market rent</b> built from the state&rsquo;s average daily rate and occupancy (Airbtics / AirDNA). It shows 27.5-year straight-line depreciation vs a cost segregation study with 100% bonus depreciation, the Schedule E line 21 income or loss, the year-1 tax swing, a four-scenario table (27.5-year only vs cost segregation, passive vs material participation), a state STR Tax &amp; Filing Notes box, share / five-year / bonus-rate ladders and six state FAQs."),
        ("Where do the state lodging tax rates come from?",
         "Statewide lodging, occupancy and sales-tax rates are from Avalara MyLodgeTax&rsquo;s state-by-state guide (checked December 2026), the Rental Analytics lodging-tax table sourced to state revenue departments (retrieved October 2026) and the state statutes cited on each page: D.C. 15.95% through September 30, 2027; Rhode Island 14% for whole-home short-term rentals from January 1, 2026 (7% sales + 5% whole-home STR tax + 2% local hotel tax); Hawaii GET 4% + TAT 11% from January 1, 2026 plus county add-ons (~18.5%); Oregon 1.5% through December 31, 2026 rising to 2.75% in 2027. The rate on each page is the state-level layer only &mdash; local city and county lodging taxes add on top and are noted in the state box."),
        ("Where do the ADR and occupancy numbers come from?",
         "Average daily rate (ADR) and occupancy are the Airbtics state market overview for September 2025 to August 2026 — the median across all short-term rental markets in the state (airbtics.com, retrieved December 20, 2026). Georgia uses Savannah (64% occupancy, $231 ADR) from Airbtics&rsquo; market rankboard; North Dakota uses Fargo (65%, $139) and Rhode Island uses Providence (61%, $182) from AirDNA&rsquo;s state pages (trailing twelve months to November 2026, updated December 15, 2026). Default gross rent = ADR × 365 nights × occupancy, rounded to the nearest $100, and operating costs default to the national sample&rsquo;s 69.38% of gross rents."),
        ("How is the default marginal tax rate set on each state page?",
         "The default marginal rate is the 24% federal rate used on the national calculator plus the state&rsquo;s 2026 top marginal individual income tax rate: for example North Carolina 24% + 3.99% = 27.99%, California 24% + 13.3% = 37.3%, and the nine no-income-tax states (Alaska, Florida, Nevada, New Hampshire, South Dakota, Tennessee, Texas, Washington and Wyoming) stay at the 24% federal rate alone. Special rates such as Massachusetts&rsquo; 4% surtax above $1.1 million and Washington&rsquo;s capital gains tax do not apply to rental income at these levels. Edit the field to your own bracket."),
        ("How is the year-1 tax swing calculated?",
         "27.5-year only: building basis (price × 77.5%) × the mid-month first-year rate for April (2.576%). Cost segregation: 26% of the building basis (9.5% five-year + 1.6% seven-year + 14.9% fifteen-year) taken as 100% bonus depreciation, plus 27.5-year depreciation on the remaining 74%. Both are multiplied by the 92.16% rental share, subtracted from rent less rental-share operating costs to get Schedule E line 21, and taxed at the state&rsquo;s combined marginal rate when the activity is non-passive. The state lodging tax is collected from guests on top of rent and is not part of the Schedule E loss."),
        ("What is in the N°42 Short-Term Rental Tax OS?",
         "An eight-tab Excel and Google Sheets workbook (818 formulas) plus a 14-page playbook, $10.90 ($8.72 with the 20% Etsy launch sale through Dec 27): 18 cost-segregated assets across five MACRS classes, a 34-booking rental log, the 7-day test, participation hours with all seven material-participation tests, the 14-day rule, Schedule E line by line and the new What-If Scenario Studio. It is on <a href=\"https://korakitlab.etsy.com/listing/4643172770/airbnb-tax-spreadsheet-str-cost\" target=\"_blank\" rel=\"noopener\">Etsy (listing 4643172770)</a>, <a href=\"https://ko-fi.com/s/3b7522ee9b\" target=\"_blank\" rel=\"noopener\">Ko-fi</a> and <a href=\"https://payhip.com/b/0I467\" target=\"_blank\" rel=\"noopener\">Payhip (payhip.com/b/0I467)</a>."),
    ]
    faq_html = "\n".join('      <details class="qa"><summary>%s</summary>\n        <p>%s</p></details>' % (q, a) for q, a in faq)

    title = "50-State Airbnb STR Tax & Depreciation Calculator Directory 2026 — All 50 States + DC | KoraKit Lab"
    desc = ("All 50 US states + DC Airbnb / short-term rental tax calculators for 2026: each state's lodging tax, top income tax rate, "
            "market ADR and occupancy, gross rent, and the year-1 cost-segregation tax swing against 27.5-year straight-line depreciation. "
            "Four-scenario table, state filing notes, no signup.")
    kw = ("airbnb tax calculator by state, short-term rental tax calculator 50 states, lodging tax by state 2026, cost segregation calculator by state, "
          "STR depreciation calculator state, airbnb occupancy tax by state, airbnb income tax by state, state lodging tax rate 2026")

    item_list = {
        "@context": "https://schema.org", "@type": "ItemList",
        "name": "Airbnb STR Tax & Depreciation Calculators — 50 US states + DC (2026)",
        "numberOfItems": 51,
        "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": "%s Airbnb STR Tax & Depreciation Calculator 2026" % sd["name"],
                             "url": state_url(sd)} for i, (sd, d, r) in enumerate(rows_data)],
    }
    coll_ld = {
        "@context": "https://schema.org", "@type": "CollectionPage",
        "name": title, "url": HUB_URL, "description": desc,
        "isPartOf": {"@type": "WebSite", "name": "KoraKit Lab", "url": SITE + "/kits.html"},
        "hasPart": {"@type": "ItemList", "numberOfItems": 51,
                    "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": state_url(sd), "name": sd["name"]} for i, (sd, d, r) in enumerate(rows_data)]},
    }
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage",
              "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": strip_tags(a)}} for q, a in faq]}
    crumb_ld = {"@context": "https://schema.org", "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "KoraKit Lab", "item": SITE + "/kits.html"},
                    {"@type": "ListItem", "position": 2, "name": "50 US State Airbnb STR Tax Calculators", "item": HUB_URL},
                ]}

    html_out = fill("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{{title}}</title>
<meta name="description" content="{{desc}}" />
<meta name="keywords" content="{{kw}}" />
<meta name="author" content="KoraKit Lab" />
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1" />
<meta name="theme-color" content="#F4F1E9" />
<link rel="canonical" href="{{hubUrl}}" />
<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,600;0,700;1,600&family=Inter:wght@400;500;600;700&display=swap" />
<meta property="og:type" content="website" />
<meta property="og:site_name" content="KoraKit Lab" />
<meta property="og:locale" content="en_US" />
<meta property="og:title" content="{{title}}" />
<meta property="og:description" content="{{desc}}" />
<meta property="og:url" content="{{hubUrl}}" />
<meta property="og:image" content="{{site}}/assets/korakit-og.png" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="50-State Airbnb STR Tax &amp; Depreciation Calculator Directory (2026) — free" />
<meta name="twitter:description" content="All 50 states + DC: state lodging tax, top income tax rate, market ADR and occupancy, gross rent and the year-1 cost-segregation tax swing." />
<meta name="twitter:image" content="{{site}}/assets/korakit-og.png" />
<script type="application/ld+json">
{{itemLd}}
</script>
<script type="application/ld+json">
{{collLd}}
</script>
<script type="application/ld+json">
{{faqLd}}
</script>
<script type="application/ld+json">
{{crumbLd}}
</script>
<style>{{baseCss}}</style>
<style>{{extraCss}}</style>
</head>
<body>
<div class="wrap">
  <div class="meta-row">
    <span>KORAKIT LAB &middot; FREE TOOL &middot; 50 STATES + DC &middot; N&deg;42 &middot; 2026</span>
    <span><a href="../airbnb-str-tax-depreciation-calculator.html">National calculator</a> &middot; <a href="../kits.html">All 55 kits &rarr;</a></span>
  </div>

  <header class="hero">
    <p class="eyebrow">Airbnb &amp; VRBO STR tax &middot; state by state &middot; 2026 lodging tax, income tax &amp; cost segregation</p>
    <h1>Airbnb STR tax &amp; depreciation in all 50 states + DC &mdash; <em>2026</em> calculators</h1>
    <p class="lede">The depreciation math is the same everywhere; the <b>state lodging tax</b>, <b>top income tax rate</b> and the <b>market rent</b> are what change the year-1 tax swing. Pick your state for a calculator pre-set to its lodging tax, income tax, median home price and market ADR &times; occupancy rent, with a <b>four-scenario table</b> (27.5-year only vs cost segregation, passive vs material participation), a <b>state STR Tax &amp; Filing Notes</b> box and state FAQs. Nothing you type leaves your browser.</p>
    <div class="intro-links">
      <a href="../airbnb-str-tax-depreciation-calculator.html">National Airbnb STR Tax &amp; Depreciation Calculator (all states) &rarr;</a>
      <a href="../kits.html#kit-42">N&deg;42 Short-Term Rental Tax OS &mdash; $10.90</a>
      <a href="../states/index.html">50-state LLC vs S-Corp tax hub &rarr;</a>
      <a href="../states-mortgage/index.html">50-state mortgage &amp; property tax hub &rarr;</a>
    </div>
  </header>

  <main>
    <section class="ladder" id="hubSec" aria-label="All 50 states + DC Airbnb STR tax and depreciation table">
      <h3>All 50 states + DC &mdash; lodging tax, income tax, market ADR and occupancy, gross rent and year-1 tax swing</h3>
      <p>Each row uses the state&rsquo;s statewide lodging/sales tax rate on short-term rentals (Avalara MyLodgeTax, checked Dec 2026), its 2026 top individual income tax rate, the state&rsquo;s market ADR and occupancy (Airbtics Sep 2025&ndash;Aug 2026; AirDNA for ND and RI), gross rent = ADR &times; 365 &times; occupancy, and the year-1 tax swing from a cost segregation study with 100% bonus depreciation against 27.5-year straight line on the state&rsquo;s median home at its combined marginal rate (24% federal + state).</p>
      <div class="table-scroll">
        <table id="hubTable" class="hub-table">
          <thead><tr><th>State</th><th class="r">State lodging tax</th><th class="r">Top income tax</th><th class="r">Market ADR</th><th class="r">Occupancy</th><th class="r">Gross rent / yr</th><th class="r">Year-1 tax swing</th></tr></thead>
          <tbody>
          {{tableRows}}
          </tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">State lodging tax is the state-level rate on short-term rental receipts (state lodging / occupancy tax plus state sales tax where it applies); local add-ons are not included &mdash; they are noted on each state page. Year-1 tax swing = cost segregation with 100% bonus vs 27.5-year straight-line only, non-passive, on the state median home and market rent at 92.16% rental share.</p>
    </section>

    <div class="list-grid">
      <div class="list-box">
        <h3>10 highest state lodging tax rates</h3>
        <ol>{{highLodge}}</ol>
      </div>
      <div class="list-box">
        <h3>Lowest state lodging tax rates</h3>
        <ul>{{lowLodge}}</ul>
      </div>
      <div class="list-box">
        <h3>10 highest income tax rates</h3>
        <ol>{{highIncome}}</ol>
      </div>
      <div class="list-box">
        <h3>10 highest market ADR states</h3>
        <ol>{{highAdr}}</ol>
      </div>
      <div class="list-box">
        <h3>10 biggest year-1 tax swings</h3>
        <ol>{{highSwing}}</ol>
      </div>
    </div>

    <section class="state-box" id="whatIsIn" aria-label="What is on every state page">
      <h2>What is on every state page</h2>
      <p class="sb-sub">Every jurisdiction page is built from the same public sources and the same calculator core as the national Airbnb STR tax tool.</p>
      <div class="sb-grid">
        <div class="sb-item"><span class="k">1 &middot; Live calculator</span><b>STR tax + depreciation</b><p>Purchase price, land %, rent, operating costs, rental share, marginal rate, state lodging tax and the 5 / 7 / 15-year shares &mdash; recalculated as you type.</p></div>
        <div class="sb-item"><span class="k">2 &middot; Four scenarios</span><b>27.5-yr vs cost seg.</b><p>27.5-year only vs cost segregation, passive vs material participation: year-1 depreciation, Schedule E line 21, tax effect and after-tax cash flow.</p></div>
        <div class="sb-item"><span class="k">3 &middot; State filing notes</span><b>Lodging tax &amp; Airbnb</b><p>The state lodging tax, whether Airbnb collects it, taxable stay length, local add-ons, state income tax and what to know before claiming the loss.</p></div>
        <div class="sb-item"><span class="k">4 &middot; Six state FAQs</span><b>With numbers</b><p>Cost segregation on the state sample, 5/7/15-year assets, the 7-day and 14-day rules, 100% bonus depreciation and one state-specific filing question.</p></div>
        <div class="sb-item"><span class="k">5 &middot; Sources</span><b>Checked Dec 2026</b><p>Avalara MyLodgeTax state guide, state revenue departments, Tax Foundation 2026 rates, U.S. Census ACS 2025 and Airbtics / AirDNA market data.</p></div>
      </div>
      <p class="sb-src">Sources: <a href="https://www.avalara.com/mylodgetax/en/resources/state-lodging-tax-requirements.html" target="_blank" rel="noopener">Avalara MyLodgeTax — state-by-state lodging tax guide</a> &middot; <a href="https://rentalanalytics.com/laws/lodging-tax/" target="_blank" rel="noopener">Rental Analytics — lodging tax by state (state revenue departments)</a> &middot; <a href="https://www.census.gov/programs-surveys/acs" target="_blank" rel="noopener">U.S. Census Bureau ACS 2025 (B25077)</a> &middot; <a href="https://airbtics.com/" target="_blank" rel="noopener">Airbtics state market data (Sep 2025&ndash;Aug 2026)</a> &middot; <a href="https://www.airdna.co/vacation-rental-data/app/us" target="_blank" rel="noopener">AirDNA (United States, updated Dec 15, 2026)</a> &middot; <a href="https://www.irs.gov/publications/p527" target="_blank" rel="noopener">IRS Publication 527</a>.</p>
    </section>

    {{ctaMain}}

    <section class="faq" id="faq">
      <h2>About the 50-state Airbnb STR tax &amp; depreciation calculators</h2>
{{faqHtml}}
    </section>
  </main>

  {{footer}}
</div>
<script>
/* Launch-week sale flags retire themselves after 2026-12-27 23:59 KST */
(function(){ if (Date.now() > Date.parse('2026-12-27T23:59:59+09:00')) { Array.prototype.forEach.call(document.querySelectorAll('.sale-flag:not(.special-keep),.rc-sale:not(.special-keep),.sale-only:not(.special-keep),#launch-special-bar,.sale-bar'), function(e){ e.remove(); }); } })();
</script>
</body>
</html>
""", {
        "title": esc(title), "desc": esc(desc), "kw": esc(kw), "hubUrl": HUB_URL, "site": SITE,
        "itemLd": json.dumps(item_list, ensure_ascii=False), "collLd": json.dumps(coll_ld, ensure_ascii=False),
        "faqLd": json.dumps(faq_ld, ensure_ascii=False), "crumbLd": json.dumps(crumb_ld, ensure_ascii=False),
        "baseCss": base_css, "extraCss": EXTRA_CSS, "tableRows": table_rows,
        "highLodge": high_lodge, "lowLodge": low_lodge, "highIncome": high_income,
        "highAdr": high_adr, "highSwing": high_swing,
        "ctaMain": hub_cta_main(), "faqHtml": faq_html, "footer": hub_footer(),
    })
    return html_out


def hub_cta_main():
    return fill("""
    <section class="cta-grid two-up" aria-label="Next step" style="margin-top:26px">
      <div class="cta cta-main">
        <figure class="cta-shot"><img class="cta-prev" src="../assets/previews/kit-42-v3.webp" width="640" height="480" decoding="async" alt="Short-Term Rental Tax, Cost Segregation &amp; Schedule E OS — dashboard preview" /></figure>
        <div class="cta-body">
          <a class="sale-flag" href="{{etsy}}" target="_blank" rel="noopener">{{sale}}</a>
          <p class="cta-sale-price sale-only">Etsy 20% Off Launch Sale (Dec 20&ndash;27): <s>$10.90</s> &rarr; <b>$8.72</b></p>
          <span class="num">N&deg;42 &middot; $10.90 Launch Price &middot; Ko-fi</span>
          <h3>Short-Term Rental (Airbnb / VRBO) Tax, Cost Segregation &amp; Depreciation OS (2026)</h3>
          <p>Eight-tab workbook + 14-page playbook: 818 live formulas, 6 charts, plus the new What-If Scenario Studio. 18 cost-segregated assets across five MACRS classes, a 34-booking rental log, the 7-day test, participation hours with all seven material-participation tests, the 14-day rule and Schedule E line by line. Excel &amp; Google Sheets, no macros.</p>
          <p class="cta-export">Put your state STR inside the full 8-tab Excel &amp; Google Sheets OS</p>
          <p class="cta-trust"><span>Instant download</span><span>0 formula errors verified &middot; 818 live formulas</span><span>8-tab Excel &amp; Google Sheets + 14-page PDF playbook</span><span>New What-If Scenario Studio tab</span></p>
          <a class="btn" href="{{kofi}}" target="_blank" rel="noopener" data-kit="kit-42">Get the workbook &mdash; $10.90</a>
          <span class="url">ko-fi.com/s/3b7522ee9b</span>
          <p class="alt-links">Kit card on the hub: <a href="../kits.html#kit-42">N&deg;42 Short-Term Rental Tax OS</a> &middot; Also on <a href="{{payhip}}" target="_blank" rel="noopener">Payhip</a> &middot; <a href="{{etsy}}" target="_blank" rel="noopener">Etsy</a> (20% off through Dec 27)</p>
        </div>
      </div>
      <div class="cta">
        <span class="num">National calculator</span>
        <h3>One Airbnb STR tax calculator for every state</h3>
        <p>The national tool with the same cost-segregation core, the N&deg;42 sample cabin, three sensitivity ladders and the 27.5-year vs 100% bonus comparison &mdash; state pages add the lodging tax, income tax and market rent layer.</p>
        <a class="btn" href="../airbnb-str-tax-depreciation-calculator.html">Open the national Airbnb STR tax calculator &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/airbnb-str-tax-depreciation-calculator.html</span>
        <p class="alt-links">Mortgage owner? <a href="../mortgage-extra-payment-payoff-calculator.html">Mortgage payoff</a> &middot; <a href="../states-mortgage/index.html">50-state mortgage hub</a> &middot; <a href="../states/index.html">50-state LLC vs S-Corp hub</a> &middot; <a href="../kits.html">All 55 kits</a></p>
      </div>
    </section>""", {"etsy": ETSY_LISTING, "kofi": KO_FI, "payhip": PAYHIP, "sale": SALE_LABEL})


def hub_footer():
    return """
  <footer>
    <span>&copy; 2026 KoraKit Lab &middot; Free tool &middot; Built by An Man &middot; <a href="mailto:polo4800@gmail.com">polo4800@gmail.com</a></span>
    <span><a href="../airbnb-str-tax-depreciation-calculator.html">Airbnb STR tax (national)</a> &middot; <a href="../states/index.html">50-state LLC vs S-Corp</a> &middot; <a href="../states-mortgage/index.html">50-state mortgage</a> &middot; <a href="../kits.html">All kits</a> &middot; """ + FOOTER_LINKS + """</span>
  </footer>"""


# --------------------------------------------------------------------------- sitemap + patches
def update_sitemap():
    path = os.path.join(ROOT, "sitemap.xml")
    with open(path, encoding="utf-8") as f:
        xml = f.read()
    # remove any existing states-airbnb entries so the script is idempotent
    xml = re.sub(r"\s*<url>\s*<loc>https://lewis4800\.github\.io/feedgrid-mvp/states-airbnb/[^<]*</loc>.*?</url>", "", xml, flags=re.S)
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
    locs = re.findall(r"<loc>(.*?)</loc>", xml)
    return len(entries), len(locs)


def patch_base():
    path = os.path.join(ROOT, BASE_NAME)
    with open(path, encoding="utf-8") as f:
        s = f.read()
    if "states-airbnb/index.html" in s:
        return False
    changed = False
    # 1) hero line under the lede
    anchor = "      and the annual cash left after tax. Recalculated as you type. Nothing you type is sent anywhere.</p>"
    if anchor in s:
        s = s.replace(anchor, anchor + '\n    <p class="intro-links" style="margin-top:10px;font-size:13.5px"><a href="./states-airbnb/index.html" style="font-weight:700">Browse All 50 State Airbnb STR Tax Calculators &rarr;</a> &mdash; this calculator pre-set to your state&rsquo;s 2026 lodging tax, top income tax rate, market ADR &times; occupancy rent and year-1 cost-segregation tax swing.</p>', 1)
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
        <h3>Airbnb STR tax &amp; depreciation calculator for every state</h3>
        <p>California, Texas, Florida, Hawaii, New York, Colorado and 45 more &mdash; each state page is pre-set to its lodging tax, top income tax rate, market ADR &times; occupancy rent and median home, with a four-scenario table and state filing notes.</p>
        <a class="btn" href="./states-airbnb/index.html">Browse All 50 State Airbnb STR Tax Calculators &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/states-airbnb/</span>
      </div>
    </section>'''
    if old_card in s:
        s = s.replace(old_card, new_card, 1)
        changed = True
    # 3) footer link
    old_foot = '<a href="./airbnb-str-tax-depreciation-calculator.html">Airbnb STR tax</a> &middot;'
    if old_foot in s:
        s = s.replace(old_foot, '<a href="./airbnb-str-tax-depreciation-calculator.html">Airbnb STR tax</a> &middot; <a href="./states-airbnb/index.html">50-state Airbnb STR tax</a> &middot;', 1)
        changed = True
    if changed:
        with open(path, "w", encoding="utf-8") as f:
            f.write(s)
    return changed


AIRBNB_HUB_LINK = """
    <p id="airbnb-states-hub-link" style="margin:18px 0 0;padding:14px 16px;background:var(--panel,#EBE8E0);border:1px solid var(--rule,#D6D1C9);border-radius:10px;font-size:13.5px;line-height:1.55">
      <a href="./states-airbnb/index.html"><b>Browse All 50 State Airbnb STR Tax Calculators &rarr;</b></a> &mdash; the Airbnb / short-term rental tax &amp; depreciation calculator for all 50 states and DC: each state&rsquo;s 2026 lodging tax, top income tax rate, market ADR &times; occupancy rent, median home value and the year-1 cost-segregation tax swing.
    </p>
"""


def patch_kits():
    path = os.path.join(ROOT, "kits.html")
    with open(path, encoding="utf-8") as f:
        s = f.read()
    if "states-airbnb/index.html" in s:
        return False
    anchor = '''    <section class="faq" id="faq">'''
    if anchor not in s:
        raise SystemExit("kits.html: faq anchor not found")
    s = s.replace(anchor, AIRBNB_HUB_LINK + "\n" + anchor, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(s)
    return True


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    base_css = read_base_css()
    written = 0
    for sd in D.STATES:
        page = build_state_page(sd, base_css)
        with open(os.path.join(OUT_DIR, "%s-airbnb-str-tax-calculator.html" % sd["slug"]), "w", encoding="utf-8") as f:
            f.write(page)
        written += 1
    with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(build_hub(base_css))
    n, total = update_sitemap()
    pb = patch_base()
    pk = patch_kits()
    print("state airbnb pages written: %d (+ hub states-airbnb/index.html)" % written)
    print("sitemap urls added: %d | total urls: %d" % (n, total))
    print("patched base calculator:", pb, "| patched kits.html:", pk)


if __name__ == "__main__":
    main()
