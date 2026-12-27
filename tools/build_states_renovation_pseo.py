#!/usr/bin/env python3
"""Build the 51-jurisdiction (50 states + DC) pSEO home renovation cost, contractor
bid & ROI calculator pages.

Outputs
  work/feedgrid-mvp/states-renovation/{slug}-home-renovation-cost-calculator.html  (51)
  work/feedgrid-mvp/states-renovation/index.html                                   (hub)
  updates sitemap.xml (51 state URLs + hub = 52 new URLs, lastmod 2026-12-20)
  patches home-renovation-roi-bid-calculator.html and kits.html with links
  to ./states-renovation/index.html (idempotent)

The CSS is lifted from the national renovation calculator page so every state
page is visually identical to the base tool. The calculator JS is the same
calculateRenovation() core with state page additions: state defaults (median
home value, RSMeans cost index -> budget & bids, Zonda Cost vs. Value regional
recoup -> value added) and a state renovation sales-tax estimate.

Run:  python3 tools/build_states_renovation_pseo.py
"""
import html
import json
import os
import re

import state_reno_data as D
import reno_calc as C

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SITE = "https://lewis4800.github.io/feedgrid-mvp"
BASE_NAME = "home-renovation-roi-bid-calculator.html"
BASE_PATH = os.path.join(ROOT, BASE_NAME)
OUT_DIR = os.path.join(ROOT, "states-renovation")
LAST_MOD = "2026-12-20"
HUB_URL = SITE + "/states-renovation/index.html"

ETSY_LISTING = "https://korakitlab.etsy.com/listing/4644142674/home-renovation-budget-spreadsheet"
PAYHIP = "https://payhip.com/b/GnwaR"
SALE_LABEL = "Launch Sale: 20% Off on Etsy (Dec 20\u201327)"
KIT_ANCHOR = "kit-58-renovation"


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
    return "%s/states-renovation/%s-home-renovation-cost-calculator.html" % (SITE, sd["slug"])


def state_path(sd):
    return "states-renovation/%s-home-renovation-cost-calculator.html" % sd["slug"]


def read_base_css():
    with open(BASE_PATH, encoding="utf-8") as f:
        base = f.read()
    m = re.search(r"<style>(.*?)</style>", base, re.S)
    if not m:
        raise SystemExit("base calculator <style> block not found")
    return m.group(1)


def pct_txt(v):
    return "%g" % v


def pct_num(v):
    """Format a number already expressed in percent (e.g. 6 -> '6%', 4.5 -> '4.5%', 7.25 -> '7.25%')."""
    x = round(v * 1000) / 1000.0
    t = ("%.3f" % x).rstrip("0").rstrip(".")
    return t + "%"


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

  .hub-table{min-width:820px;font-size:12.5px}
  .hub-table th,.hub-table td{padding:7px 5px}
  .hub-table td.r{text-align:right;font-family:var(--mono)}
  .hub-table td.small{font-size:11.5px;color:var(--muted);font-weight:400}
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
def tax_short(sd):
    mode = sd["sales_mode"]
    if mode == "none":
        return "No state sales tax"
    if mode == "full":
        return "%s%% on the full contract" % pct_txt(sd["reno_tax_rate"])
    return "%s%% on materials &middot; labour not taxed" % pct_txt(sd["reno_tax_rate"])


def tax_sentence(sd):
    mode = sd["sales_mode"]
    r = pct_txt(sd["reno_tax_rate"])
    if mode == "none":
        return "no state sales tax applies to the work"
    if mode == "full":
        return ("%s%% applies to the full contract (labour included) and is collected on the invoice" % r)
    return ("%s%% applies to building materials only (labour is not taxed; the contractor pays the tax as the consumer and includes it in the bid)" % r)


def tax_field_hint(sd):
    mode = sd["sales_mode"]
    if mode == "none":
        return "%s has no state sales tax — local city or borough sales taxes may apply on top." % esc(sd["name"])
    if mode == "full":
        return ("%s %s%%: applied to the whole contract, labour included (contractor collects it on the invoice)."
                % (esc(sd["name"]), pct_txt(sd["reno_tax_rate"])))
    return ("%s %s%%: applied to the %s%% materials share of the bid only — labour is not taxed; the contractor pays the tax on materials."
            % (esc(sd["name"]), pct_txt(sd["reno_tax_rate"]), pct_txt(C.MATERIALS_SHARE_PCT)))


def tax_sub_label_py(sd, r):
    mode = r["salesMode"]
    if mode == "full":
        return "%s \u00d7 %s contract \u2014 labour included; contractor collects it on the invoice" % (
            pct_num(r["salesTaxPct"]), C.money0(r["bestBid"]))
    if mode == "materials":
        return "%s \u00d7 %s materials share of %s bid \u2014 labour not taxed; contractor pays it on materials" % (
            pct_num(r["salesTaxPct"]), pct_num(r["materialsSharePct"]), C.money0(r["bestBid"]))
    return "no state sales tax \u2014 local city or borough taxes may apply on top"


def state_values(sd):
    d = C.state_defaults(sd)
    r = C.calculate_renovation(d)
    rows = C.project_rows(sd)
    region = C.region_cvv(sd)
    return {
        "index": pct_txt(sd["cost_idx"]), "labor": pct_txt(sd["labor_idx"]), "mat": pct_txt(sd["mat_idx"]),
        "home": "{:,}".format(sd["home"]), "minor": C.money0(rows[0]["state"]), "major": C.money0(rows[1]["state"]),
        "bath": C.money0(rows[2]["state"]), "full": C.money0(rows[3]["state"]),
        "recoup": "%.1f" % (region["minor"][1] * 100.0),
        "sales": pct_txt(sd["reno_tax_rate"]),
        "allin": C.money0(r["allIn"]), "budget": C.money0(r["budget"]), "roi": C.roi_str(r["roi"]),
        "division": sd["division_label"],
    }


def res_cta_html(r, sd):
    return ("""
        <div class="res-cta" id="resCta" aria-label="Full spreadsheet OS">
          <a class="rc-sale" href="__ETSY__" target="_blank" rel="noopener">__SALE__ &rarr;</a>
          <p class="rc-price sale-only">Etsy 20% Off Launch Sale (Dec 20&ndash;27): <s>$11.90</s> &rarr; <b>$9.52</b></p>
          <div class="rc-k">N&deg;58 &middot; Home Renovation, Contractor Bid Comparison &amp; Room-by-Room Budget OS &middot; $11.90</div>
          <p class="rc-line">At the lowest bid (<span id="rcBidName">__BIDNAME__</span>, <b id="rcBid">__BID__</b>) the <b id="rcContPct">__CONTPCT__</b> contingency adds <b id="rcCont">__CONT__</b> for a <b id="rcAllIn">__ALLIN__</b> all-in cost &mdash; <b id="rcGap">__GAP__</b> <span id="rcGapWord">__GAPWORD__</span> your <b id="rcBudget">__BUDGET__</b> budget, or <b id="rcSqft">__SQFT__</b> a sq ft. Against <b id="rcAdded">__ADDED__</b> of added resale value that is <b id="rcRoi">__ROI__</b> ROI (<b id="rcRecoup">__RECOUP__</b> recouped). The full OS runs 10 room budgets, 85 estimate lines, a 20-line bid scorecard for 3 contractors, 42 materials with lead-time flags, 8 draws, 16 change orders and an ROI estimator, plus the new What-If Scenario Studio: 9 tabs, 2,622 formulas.</p>
          <a class="rc-btn" href="__ETSY__" target="_blank" rel="noopener" data-kit="kit-58-renovation">Get the full Renovation OS &mdash; $11.90 on Etsy</a>
          <p class="rc-trust"><span>Instant download</span><span>0 formula errors verified &middot; 2,622 live formulas</span><span>9-tab Excel &amp; Google Sheets + 14-page PDF playbook</span><span>New What-If Scenario Studio tab</span></p>
          <p class="rc-more">Kit card on the hub: <a href="../kits.html#kit-58-renovation">N&deg;58 Home Renovation OS &mdash; $11.90</a> &middot; Also on Payhip: <a href="__PAYHIP__" target="_blank" rel="noopener">Renovation OS &mdash; $11.90</a> &middot; on Etsy: <a href="__ETSY__" target="_blank" rel="noopener">Home Renovation Budget Spreadsheet &mdash; $11.90</a>.</p>
        </div>""" .replace("__ETSY__", ETSY_LISTING).replace("__SALE__", SALE_LABEL).replace("__PAYHIP__", PAYHIP)
        .replace("__BIDNAME__", esc(r["bestName"] or "Bid A")).replace("__BID__", C.money0(r["bestBid"]))
        .replace("__CONTPCT__", C.pct_w(r["contingencyPct"])).replace("__CONT__", C.money0(r["contingencyAmt"]))
        .replace("__ALLIN__", C.money0(r["allIn"]))
        .replace("__GAP__", C.money0(abs(r["budgetGap"]) if r["bids"] else 0))
        .replace("__GAPWORD__", ("over" if r["budgetGap"] < -0.005 else ("under" if r["budgetGap"] > 0.005 else "exactly on")) if r["bids"] else "against")
        .replace("__BUDGET__", C.money0(r["budget"])).replace("__SQFT__", C.money2(r["costPerSqft"]))
        .replace("__ADDED__", C.money0(r["valueAdded"])).replace("__ROI__", C.roi_str(r["roi"]))
        .replace("__RECOUP__", C.pct1(r["recoup"])))


def cta_grid_html(sd):
    return fill("""
    <section class="cta-grid two-up" aria-label="Next step">
      <div class="cta cta-main">
        <figure class="cta-shot"><img class="cta-prev" src="../assets/previews/kit-58.webp" width="640" height="480" decoding="async" alt="Home Renovation, Contractor Bid Comparison &amp; Room Budget OS — dashboard preview" /></figure>
        <div class="cta-body">
          <a class="sale-flag" href="{{etsy}}" target="_blank" rel="noopener">{{sale}}</a>
          <p class="cta-sale-price sale-only">Etsy 20% Off Launch Sale (Dec 20&ndash;27): <s>$11.90</s> &rarr; <b>$9.52</b></p>
          <span class="num">N&deg;58 &middot; $11.90 &middot; Etsy</span>
          <h3>Home Renovation, Contractor Bid Comparison &amp; Room-by-Room Budget OS (2026)</h3>
          <p>Nine-tab workbook + 14-page playbook: 2,622 formulas, 12 charts, plus the new What-If Scenario Studio. 10 room budgets, 85 estimate lines, a 20-line bid scorecard for 3 contractors, 42 materials with lead-time flags, 8 draws, 16 change orders and an ROI estimator. Excel &amp; Google Sheets, no macros.</p>
          <p class="cta-export">Put this {{state}} renovation inside the full 9-tab Excel &amp; Google Sheets OS</p>
          <p class="cta-trust"><span>Instant download</span><span>0 formula errors verified &middot; 2,622 live formulas</span><span>9-tab Excel &amp; Google Sheets + 14-page PDF playbook</span><span>New What-If Scenario Studio tab</span></p>
          <a class="btn" href="{{etsy}}" target="_blank" rel="noopener" data-kit="kit-58-renovation">Get the workbook &mdash; $11.90</a>
          <span class="url">etsy.com/listing/4644142674</span>
          <p class="alt-links">Kit card on the hub: <a href="../kits.html#kit-58-renovation">N&deg;58 Home Renovation OS</a> &middot; Also on <a href="{{payhip}}" target="_blank" rel="noopener">Payhip</a></p>
        </div>
      </div>
      <div class="cta">
        <span class="num">50 states + DC &middot; free</span>
        <h3>Compare another state &mdash; the full 51-jurisdiction hub</h3>
        <p>Every state's RSMeans cost index (labour and materials), median home value, renovation sales tax, contractor licensing rule, minor kitchen / major kitchen / bath / full-scope cost and the default kitchen &amp; baths ROI in one table &mdash; plus the national calculator with the same core.</p>
        <p>Related tools: <a href="../home-renovation-roi-bid-calculator.html">Home renovation ROI &amp; bid calculator (national)</a> &middot; <a href="../states/index.html">50-state LLC vs S-Corp hub</a> &middot; <a href="../states-mortgage/index.html">50-state mortgage &amp; property tax hub</a> &middot; <a href="../states-airbnb/index.html">50-state Airbnb STR tax hub</a>.</p>
        <a class="btn" href="./index.html">Browse All 50 State Home Renovation Cost Calculators &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/states-renovation/</span>
        <p class="alt-links">National version: <a href="../home-renovation-roi-bid-calculator.html">Home Renovation ROI, Contingency &amp; Contractor Bid Calculator</a> &middot; <a href="../kits.html">All 55 kits</a></p>
      </div>
    </section>""", {"etsy": ETSY_LISTING, "payhip": PAYHIP, "sale": SALE_LABEL, "state": esc(sd["name"])})


FOOTER_LINKS = """<a href="../etsy-fee-calculator.html">Etsy fee</a> &middot; <a href="../1099-tax-calculator.html">1099 tax</a> &middot; <a href="../airbnb-cohost-calculator.html">Airbnb co-host</a> &middot; <a href="../homebuyer-cash-to-close-calculator.html">Homebuyer cash-to-close</a> &middot; <a href="../import-tariff-landed-cost-calculator.html">Import landed cost</a> &middot; <a href="../restaurant-food-cost-calculator.html">Restaurant food cost</a> &middot; <a href="../saas-unit-economics-runway-calculator.html">SaaS runway</a> &middot; <a href="../tiktok-shop-margin-calculator.html">TikTok Shop margin</a> &middot; <a href="../debt-snowball-avalanche-fire-calculator.html">Debt snowball &amp; FIRE</a> &middot; <a href="../small-business-quarterly-tax-calculator.html">Quarterly tax</a> &middot; <a href="../wedding-budget-vendor-calculator.html">Wedding budget</a> &middot; <a href="../home-renovation-roi-bid-calculator.html">Renovation ROI</a> &middot; <a href="../airbnb-str-tax-depreciation-calculator.html">Airbnb STR tax</a> &middot; <a href="../youtube-rpm-creator-profit-calculator.html">YouTube RPM &amp; profit</a> &middot; <a href="../gc-construction-job-cost-retainage-calculator.html">GC retainage &amp; draw</a> &middot; <a href="../mortgage-extra-payment-payoff-calculator.html">Mortgage payoff</a> &middot; <a href="../llc-vs-scorp-tax-savings-calculator.html">LLC vs S-Corp</a> &middot; <a href="../etsy-vs-shopify-profit-margin-calculator.html">Etsy vs Shopify</a> &middot; <a href="../401k-roth-ira-fire-retirement-calculator.html">401k &amp; FIRE</a> &middot; <a href="../freelance-hourly-rate-retainer-calculator.html">Freelance rate</a> &middot; <a href="../ecommerce-roas-break-even-calculator.html">ROAS break-even</a> &middot; <a href="../privacy.html">Privacy</a>"""


def footer_html():
    return """
  <footer>
    <span>&copy; 2026 KoraKit Lab &middot; Free tool &middot; Built by An Man &middot; <a href="mailto:polo4800@gmail.com">polo4800@gmail.com</a></span>
    <span><a href="./index.html">All 50 state home renovation calculators</a> &middot; <a href="../home-renovation-roi-bid-calculator.html">Home renovation ROI (national)</a> &middot; <a href="../states/index.html">50-state LLC vs S-Corp</a> &middot; <a href="../states-mortgage/index.html">50-state mortgage</a> &middot; <a href="../states-airbnb/index.html">50-state Airbnb STR tax</a> &middot; <a href="../kits.html">All kits</a> &middot; """ + FOOTER_LINKS + """</span>
  </footer>"""


# --------------------------------------------------------------------------- FAQ
def build_faq(sd, r, d, rows):
    name = esc(sd["name"])
    vals = state_values(sd)
    region = C.region_cvv(sd)
    r20 = C.calculate_renovation(dict(d, contingencyPct=20))
    r10 = C.calculate_renovation(dict(d, contingencyPct=10))
    all_in_b = [x["allIn"] for x in r["bids"]]
    diff = (sd["cost_idx"] - 1.0) * 100.0
    if diff > 0.05:
        diff_txt = "%.1f%% above" % diff
    elif diff < -0.05:
        diff_txt = "%.1f%% below" % abs(diff)
    else:
        diff_txt = "level with"
    faq = []

    faq.append((
        "How much does a kitchen or bath remodel cost in %s in 2026?" % name,
        "At %s&rsquo;s RSMeans cost index of <b>%s</b> (labour %s, materials %s; %s), the Zonda 2025 national averages scale to about <b>%s</b> for a midrange minor kitchen, <b>%s</b> for a midrange major kitchen, <b>%s</b> for a midrange bath and <b>%s</b> for a full-scope package (major kitchen + 2 baths + vinyl windows + asphalt roof). The calculator above starts from a %s kitchen &amp; baths budget (60,000 &times; %s, rounded), three sample bids of %s, %s and %s, the %s median %s home (U.S. Census ACS 2025) and a %s all-in cost at the lowest bid &mdash; a %s ROI on %s of added resale value."
        % (name, vals["index"], vals["labor"], vals["mat"], esc(sd["idx_label"]),
           vals["minor"], vals["major"], vals["bath"], vals["full"],
           vals["budget"], vals["index"], C.money0(d["bidA"]), C.money0(d["bidB"]), C.money0(d["bidC"]),
           vals["home"], name, vals["allin"], vals["roi"], C.money0(r["valueAdded"]))
    ))
    faq.append((
        "Why do %s renovation quotes run above or below the national average?" % name,
        "Two things move a quote. The <b>regional cost index</b>: %s&rsquo;s RSMeans City Cost Index is <b>%s</b> (%s), %s the 30-city national average, with labour at %s and materials at %s. And the <b>state renovation sales tax</b>: %s. On the %s sample budget the state tax estimate is about <b>%s</b>, already inside the %s all-in cost."
        % (name, vals["index"], esc(sd["idx_label"]), diff_txt, vals["labor"], vals["mat"],
           tax_sentence(sd), vals["budget"], C.money0(r["salesTax"]), vals["allin"])
    ))
    faq.append((
        "How much contingency should I hold on a %s renovation?" % name,
        "10&ndash;20%% of the hard cost is the usual band, with 15%% as the default here. On the %s lowest bid, 15%% is a <b>%s</b> reserve and a %s all-in cost; 20%% would be %s (%s all-in) and 10%% %s (%s all-in). Older homes and structural or plumbing surprises lean to 20%%; a cosmetic refresh can sit at 10%%. The highest hard-cost bid that fits the %s budget at 15%% is <b>%s</b>."
        % (C.money0(r["bestBid"]), C.money0(r["contingencyAmt"]), C.money0(r["allIn"]),
           C.money0(r20["contingencyAmt"]), C.money0(r20["allIn"]),
           C.money0(r10["contingencyAmt"]), C.money0(r10["allIn"]),
           C.money0(r["budget"]), C.money0(r["maxBidAllowed"]))
    ))
    faq.append((
        "How do I compare three contractor bids in %s?" % name,
        "Compare all-in cost (base bid + contingency), the gap to your budget, cost per square foot and ROI &mdash; not the base bid alone. On the %s sample, bids of %s, %s and %s come to <b>%s</b>, %s and %s all-in; the %s spread (%s) is a cue to check that all three cover the same line-for-line scope. Then check the contractor&rsquo;s credential under %s&rsquo;s rule (%s) before any deposit."
        % (name, C.money0(d["bidA"]), C.money0(d["bidB"]), C.money0(d["bidC"]),
           C.money0(all_in_b[0]), C.money0(all_in_b[1]), C.money0(all_in_b[2]),
           C.money0(r["spread"]), C.pct1(r["spreadPct"]), name, esc(sd["license_label"]))
    ))
    faq.append((
        "What ROI can I expect on a %s renovation?" % name,
        "The default uses Zonda&rsquo;s 2025 Cost vs. Value recoup for a minor kitchen in the %s region &mdash; <b>%.1f%%</b> of cost recouped &mdash; and the same table gives %.1f%% for a major kitchen, %.1f%% for a midrange bath and %.1f%% for the full-scope package. On the %s all-in sample that is %s of added resale value, a <b>%s ROI</b> and %s%% recouped. Major interior remodels recoup less than minor ones; exterior projects such as siding and garage doors recoup more."
        % (esc(sd["division_label"]), region["minor"][1] * 100.0, region["major"][1] * 100.0,
           region["bath"][1] * 100.0, rows[3]["recoup"] * 100.0,
           vals["allin"], C.money0(r["valueAdded"]), vals["roi"], vals["recoup"])
    ))
    faq.append((esc(sd["faq_q"]), esc(sd["faq_a"]).format(**vals)))
    return faq


# --------------------------------------------------------------------------- state page
def build_state_page(sd, base_css):
    name = sd["name"]
    abbr = sd["abbr"]
    canon = state_url(sd)
    d = C.state_defaults(sd)
    r = C.calculate_renovation(d)
    rows = C.project_rows(sd)
    region = C.region_cvv(sd)
    vals = state_values(sd)
    faq = build_faq(sd, r, d, rows)
    presets = C.state_presets(sd)
    home_txt = "{:,}".format(sd["home"])

    # ---------- title / description / keywords
    title = ("%s Home Renovation Cost & ROI Calculator 2026 — Kitchen, Bath & Contractor Bid | KoraKit Lab" % name)
    desc = ("2026 %s home renovation calculator: RSMeans cost index %s (labour %s, materials %s), $%s median home, %s%% state "
            "renovation sales tax and the %s Cost vs. Value recoup. Pre-set kitchen & baths budget %s, three bids, %s all-in at the "
            "lowest bid, %s ROI, four project scales, %s contractor licensing notes and 6 %s FAQs."
            % (name, vals["index"], vals["labor"], vals["mat"], home_txt, pct_txt(sd["reno_tax_rate"]), sd["division_label"],
               C.money0(r["budget"]), C.money0(r["allIn"]), vals["roi"], name, name))
    keywords = ("%s home renovation cost calculator, %s remodel cost calculator, %s kitchen remodel cost, %s bathroom remodel cost, "
                "%s contractor bid calculator, %s renovation ROI, %s home renovation sales tax, %s contractor license"
                % ((sd["slug"].replace("-", " "),) * 8))

    h1 = ("In %s, a %s kitchen &amp; baths budget runs <em>%s all-in</em> &mdash; %s of added value is a %s ROI."
          % (esc(name), C.money0(r["budget"]), C.money0(r["allIn"]), C.money0(r["valueAdded"]), vals["roi"]))
    if sd["sales_mode"] == "none":
        tax_phrase = "<b>no state sales tax</b> (local taxes may apply)"
    elif sd["sales_mode"] == "full":
        tax_phrase = "<b>%s%% state tax on the full contract</b> (labour included)" % pct_txt(sd["reno_tax_rate"])
    else:
        tax_phrase = "<b>%s%% state sales tax on materials</b> (labour not taxed)" % pct_txt(sd["reno_tax_rate"])
    lede = ("This calculator is pre-set to <b>%s</b>: RSMeans cost index <b>%s</b> (labour %s, materials %s; %s), a <b>$%s</b> median "
            "home value (ACS 2025), %s, and the Zonda 2025 Cost vs. Value <b>%s</b> regional recoup of <b>%s%%</b>. The sample kitchen &amp; "
            "baths budget of <b>%s</b> (60,000 &times; %s) with bids of %s / %s / %s comes to <b>%s all-in</b> at the lowest bid &mdash; "
            "%s <span id=\"h1GapWord\">over</span> budget, <b>%s</b> a sq ft. See each bid's all-in cost, the highest bid that fits your "
            "budget, the room-by-room split, state tax estimate and resale ROI &mdash; recalculated as you type. Nothing you type is sent anywhere."
            % (esc(name), vals["index"], vals["labor"], vals["mat"], esc(sd["idx_label"]), home_txt, tax_phrase,
               esc(sd["division_label"]), vals["recoup"], C.money0(r["budget"]), vals["index"],
               C.money0(d["bidA"]), C.money0(d["bidB"]), C.money0(d["bidC"]), C.money0(r["allIn"]),
               C.money0(abs(r["budgetGap"])), C.money2(r["costPerSqft"])))

    facts = fill("""
      <div class="hero-facts">
        <div class="hf"><div class="k">RSMeans cost index</div><div class="v">{{index}}</div><div class="s">Labour {{labor}} &middot; materials {{mat}} &middot; {{idxlabel}}</div></div>
        <div class="hf"><div class="k">Median home value</div><div class="v">${{home}}</div><div class="s">U.S. Census ACS 2025 (B25077)</div></div>
        <div class="hf"><div class="k">Renovation sales tax</div><div class="v">{{sales}}%</div><div class="s">{{taxshort}}</div></div>
        <div class="hf"><div class="k">Default all-in &middot; ROI</div><div class="v">{{allin}}</div><div class="s">{{roi}} ROI &middot; {{recoup}}% recouped at resale</div></div>
      </div>""", {
        "index": vals["index"], "labor": vals["labor"], "mat": vals["mat"], "idxlabel": esc(sd["idx_label"]),
        "home": home_txt, "sales": pct_txt(sd["reno_tax_rate"]), "taxshort": tax_short(sd),
        "allin": C.money0(r["allIn"]), "roi": vals["roi"], "recoup": vals["recoup"],
    })

    # ---------- state renovation cost, tax & permit notes box
    lic_first = sd["license_note"].split(". ")[0] + "."
    state_box = fill("""
    <section class="state-box" id="stateBox" aria-label="{{name}} renovation cost, tax and permit notes 2026">
      <h2>{{name}} Renovation Cost, Tax &amp; Permit Notes (2026)</h2>
      <p class="sb-sub">Regional cost index, median home value, sales tax on a remodel and contractor licensing for {{name}}. Cost index: RSMeans City Cost Index Q4 2025 ({{idxlabel}}); home value: U.S. Census ACS 2025; sales tax: Tax Foundation 2026 and the {{name}} revenue department; licensing: {{srcName}}. Checked 20 December 2026 &mdash; city permit fees, local sales tax and local licence rules vary.</p>
      <div class="sb-grid">
        <div class="sb-item"><span class="k">Regional cost index</span><b>{{index}}</b><p>Labour {{labor}} &middot; materials {{mat}} &middot; {{idxlabel}} (RSMeans Q4 2025; national = 1.000).</p></div>
        <div class="sb-item"><span class="k">Median home value</span><b>${{home}}</b><p>U.S. Census ACS 2025 (B25077) &mdash; the calculator&rsquo;s default home value.</p></div>
        <div class="sb-item"><span class="k">Renovation sales tax</span><b>{{sales}}%</b><p>{{taxshort}}</p></div>
        <div class="sb-item"><span class="k">Contractor licence</span><b>{{liclabel}}</b><p>{{licfirst}}</p></div>
        <div class="sb-item"><span class="k">Default {{name}} kitchen &amp; baths</span><b>{{allin}} all-in</b><p>{{budget}} budget &rarr; lowest bid {{bidA}} + 15% contingency &rarr; {{recoup}}% recouped at resale.</p></div>
      </div>
      <div class="sb-notes">
        <div class="sb-note"><span class="k">How {{name}} taxes a remodel</span><p>{{salesnote}}</p></div>
        <div class="sb-note"><span class="k">Before you sign a {{name}} contractor contract</span><p>{{licnote}} {{watch}}</p></div>
      </div>
      <p class="sb-src">Official source: <a href="{{src_url}}" target="_blank" rel="noopener">{{srcName}}</a> &middot; Cost index: <a href="https://www.gordian.com/uploads/2025/11/Gordian_QuarterlyReport_2025_Q4_FINAL.pdf" target="_blank" rel="noopener">Gordian / RSMeans Quarterly Construction Cost Insights Q4 2025</a> &middot; Cost vs. Value: <a href="https://www.jlconline.com/cost-vs-value/2025/" target="_blank" rel="noopener">JLC 2025 Cost vs. Value Report (Zonda)</a> &middot; Home value: <a href="https://www.census.gov/programs-surveys/acs" target="_blank" rel="noopener">U.S. Census Bureau ACS 2025</a> &middot; Sales tax: <a href="https://taxfoundation.org/data/all/state/sales-tax-rates/" target="_blank" rel="noopener">Tax Foundation 2026</a>.</p>
    </section>""", {
        "name": esc(name), "idxlabel": esc(sd["idx_label"]), "index": vals["index"], "labor": vals["labor"], "mat": vals["mat"],
        "home": home_txt, "sales": pct_txt(sd["reno_tax_rate"]), "taxshort": tax_short(sd),
        "liclabel": esc(sd["license_label"]), "licfirst": esc(lic_first),
        "allin": C.money0(r["allIn"]), "budget": C.money0(r["budget"]), "bidA": C.money0(d["bidA"]), "recoup": vals["recoup"],
        "salesnote": esc(sd["sales_note"]), "licnote": esc(sd["license_note"]), "watch": esc(sd["watch"]),
        "src_url": esc(sd["src_url"]), "srcName": esc(sd["src_name"]),
    })

    # ---------- four project scale table
    prows = []
    for i, row in enumerate(rows):
        prows.append(
            '<tr id="project%d"><td>%s</td><td class="r">%s</td><td class="r">%s</td><td class="r">%s</td><td class="r">%s</td></tr>' % (
                i, esc(row["label"]), C.money0(row["us"]), C.money0(row["state"]), C.money0(row["resale"]), C.pct1(row["recoup"])))
    project_sec = fill("""
    <section class="ladder" id="projectSec" aria-label="Four renovation project scales in {{name}}">
      <h3>Four project scales in {{name}} &mdash; kitchen minor vs kitchen major vs bath vs full scope</h3>
      <p>Zonda / JLC 2025 Cost vs. Value <b>national</b> job costs, scaled by {{name}}&rsquo;s RSMeans cost index of <b>{{index}}</b> (labour {{labor}}, materials {{mat}}), with the recoup rate for the <b>{{division}}</b> region. {{name}} estimate = national job cost &times; {{index}} (rounded to $100); resale value added = {{name}} estimate &times; the regional recoup %.</p>
      <div class="table-scroll">
        <table id="projectTable" style="min-width:760px">
          <thead><tr><th>Project</th><th class="r">U.S. baseline (Zonda 2025)</th><th class="r">{{name}} est. cost (&times;{{index}})</th><th class="r">Resale value added</th><th class="r">Recouped</th></tr></thead>
          <tbody>
          {{rows}}
          </tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Full scope = major kitchen (midrange) + 2 midrange baths + vinyl window replacement + asphalt-shingle roof. Recoup = Zonda 2025 Cost vs. Value share of cost recouped for the {{division}} region (national averages in the U.S. baseline column). Resale value is Zonda&rsquo;s survey estimate of what an agent says a project adds to a sale price &mdash; not a guaranteed sale price.</p>
    </section>""", {
        "name": esc(name), "index": vals["index"], "labor": vals["labor"], "mat": vals["mat"],
        "division": esc(sd["division_label"]), "rows": "\n          ".join(prows),
    })

    # ---------- FAQ html + JSON-LD
    faq_html = "\n".join(
        '      <details class="qa"><summary>%s</summary>\n        <p>%s</p></details>' % (q, a) for q, a in faq)
    faq_ld = {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": strip_tags(q),
                        "acceptedAnswer": {"@type": "Answer", "text": html.unescape(strip_tags(a))}} for q, a in faq],
    }
    app_ld = {
        "@context": "https://schema.org", "@type": "WebApplication",
        "name": "KoraKit %s Home Renovation Cost & ROI Calculator (2026)" % name,
        "url": canon,
        "applicationCategory": "FinanceApplication",
        "operatingSystem": "Any browser",
        "browserRequirements": "Requires JavaScript",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        "description": ("Free 2026 %s home renovation cost calculator pre-set to the state's RSMeans cost index (%s; labour %s, materials %s), "
                        "%s median home value, %s%% renovation sales tax and the Zonda 2025 Cost vs. Value %s regional recoup: "
                        "budget, three contractor bids, contingency, all-in cost, four project scales (minor kitchen, major kitchen, bath, full scope), "
                        "room-by-room split, state tax estimate and resale ROI." % (
                            name, vals["index"], vals["labor"], vals["mat"], home_txt,
                            pct_txt(sd["reno_tax_rate"]), sd["division_label"])),
        "featureList": [
            "State defaults: RSMeans cost index %s (labour %s, materials %s; %s)" % (vals["index"], vals["labor"], vals["mat"], sd["idx_label"]),
            "Median home value default $%s (U.S. Census ACS 2025, B25077)" % home_txt,
            "Regional recoup default %s%% (Zonda / JLC 2025 Cost vs. Value, %s region)" % (vals["recoup"], sd["division_label"]),
            "State renovation sales tax default %s%% (%s)" % (pct_txt(sd["reno_tax_rate"]), sd["sales_mode"]),
            "Three contractor bids compared on base bid, contingency, all-in cost, budget gap, $/sq ft and ROI",
            "Highest hard-cost bid that fits the budget: budget ÷ (1 + contingency)",
            "Room-by-room budget split across 8 areas from five scope profiles; contingency and resale-gain sensitivity tables",
            "Four project-scale table: kitchen minor vs kitchen major vs bath vs full scope; %s contractor licensing notes and 6 state FAQ answers" % name,
        ],
        "about": {"@type": "Thing", "name": "%s home renovation cost and ROI" % name},
        "spatialCoverage": {"@type": "State" if abbr != "DC" else "AdministrativeArea", "name": name},
        "publisher": {"@type": "Organization", "name": "KoraKit Lab", "url": SITE + "/kits.html"},
        "inLanguage": "en",
    }
    crumb_ld = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "KoraKit Lab", "item": SITE + "/kits.html"},
            {"@type": "ListItem", "position": 2, "name": "50 US State Home Renovation Cost Calculators", "item": HUB_URL},
            {"@type": "ListItem", "position": 3, "name": "%s Home Renovation Cost & ROI Calculator" % name, "item": canon},
        ],
    }

    # ---------- inputs form
    form_html = fill("""
      <form class="card" id="form" autocomplete="off" novalidate>
        <div class="presets" role="group" aria-label="Example presets">
          <button type="button" data-preset="typical">{{state}} kitchen &amp; baths &middot; ${{pBudget}}</button>
          <button type="button" data-preset="whole">Whole home &middot; ${{pWhole}}</button>
          <button type="button" data-preset="basement">Basement / ADU &middot; ${{pBase}}</button>
          <button type="button" data-preset="outdoor">Exterior &amp; curb appeal &middot; ${{pOut}}</button>
        </div>

        <h2>Your {{state}} renovation numbers</h2>

        <div class="row2">
          <div class="field">
            <label for="budget">Renovation budget (all-in)</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="budget" inputmode="decimal" min="0" step="1000" value="{{budget}}" />
            </div>
            <span class="hint">{{state}} default: $60,000 &times; {{index}} cost index = ${{budgetTxt}} &mdash; what you can spend including the contingency.</span>
          </div>
          <div class="field">
            <label for="area">Finished area</label>
            <div class="input-wrap"><span class="pre">#</span>
              <input type="number" id="area" inputmode="numeric" min="0" step="50" value="1800" />
            </div>
            <span class="hint">Square feet touched by the project (whole-home uses total). National sample default: 1,800.</span>
          </div>
        </div>

        <div class="row2">
          <div class="field">
            <label for="scope">Scope profile</label>
            <select id="scope">
              <option value="kitchen" selected>Kitchen &amp; baths</option>
              <option value="whole">Whole home</option>
              <option value="basement">Basement / ADU</option>
              <option value="outdoor">Exterior &amp; curb appeal</option>
              <option value="systems">Energy &amp; systems</option>
            </select>
            <span class="hint">Sets the benchmark share of each of the 8 areas.</span>
          </div>
          <div class="field">
            <label for="contingency">Contingency</label>
            <div class="input-wrap"><span class="pre">%</span>
              <input type="number" id="contingency" inputmode="decimal" min="0" max="60" step="1" value="15" />
            </div>
            <span class="hint">10&ndash;20% is the usual band (15% default).</span>
          </div>
        </div>

        <div class="row3">
          <div class="field">
            <label for="bidA">Bid A</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="bidA" inputmode="decimal" min="0" step="500" value="{{bidA}}" />
            </div>
            <span class="hint">{{state}} sample bid: 58,000 &times; {{index}}.</span>
          </div>
          <div class="field">
            <label for="bidB">Bid B</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="bidB" inputmode="decimal" min="0" step="500" value="{{bidB}}" />
            </div>
            <span class="hint">Second quote: 63,500 &times; {{index}}.</span>
          </div>
          <div class="field">
            <label for="bidC">Bid C</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="bidC" inputmode="decimal" min="0" step="500" value="{{bidC}}" />
            </div>
            <span class="hint">Third quote: 71,000 &times; {{index}}.</span>
          </div>
        </div>

        <div class="row2">
          <div class="field">
            <label for="homeValue">Home value today</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="homeValue" inputmode="decimal" min="0" step="5000" value="{{home}}" />
            </div>
            <span class="hint">{{state}} median home value ${{homeTxt}} (U.S. Census ACS 2025). Change it to your own estimate.</span>
          </div>
          <div class="field">
            <label for="afterValue">Expected value after renovation</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="afterValue" inputmode="decimal" min="0" step="5000" value="{{after}}" />
            </div>
            <span class="hint">Median home + {{valueAdded}} added value ({{recoup}}% recoup, Zonda 2025 {{division}} region).</span>
          </div>
        </div>

        <div class="row2">
          <div class="field">
            <label for="salesTaxPct">State renovation sales tax %</label>
            <div class="input-wrap"><span class="pre">%</span>
              <input type="number" id="salesTaxPct" inputmode="decimal" min="0" max="100" step="0.01" value="{{sales}}" />
            </div>
            <span class="hint">{{taxHint}}</span>
          </div>
          <div class="field">
            <label for="materialsSharePct">Materials share of the bid %</label>
            <div class="input-wrap"><span class="pre">%</span>
              <input type="number" id="materialsSharePct" inputmode="decimal" min="0" max="100" step="1" value="40" />
            </div>
            <span class="hint">Share of the hard cost that is materials &mdash; only this share is taxed where labour is exempt. KoraKit planning assumption: 40%.</span>
          </div>
        </div>

        <p class="hint" style="margin:14px 0 0;color:var(--faint);font-size:11.5px">
          Model: all-in cost = bid &times; (1 + contingency). The lowest bid drives the headline; all three are compared on all-in cost, budget gap, $/sq ft and ROI.
          Value added = expected value after &minus; value today; ROI = (value added &minus; all-in) &divide; all-in; recouped = value added &divide; all-in.
          State renovation tax estimate = rate &times; materials share &times; lowest bid (materials mode) or rate &times; lowest bid (full-contract mode) &mdash; an estimate, usually already inside the bid.
          Room weights are KoraKit planning shares across five scope profiles, not quotes. Estimate only, not financial or contractor advice.
        </p>
      </form>""", {
        "state": esc(name), "index": vals["index"], "budget": d["budget"], "budgetTxt": "{:,}".format(d["budget"]),
        "bidA": d["bidA"], "bidB": d["bidB"], "bidC": d["bidC"], "home": d["homeValue"], "homeTxt": home_txt,
        "after": d["afterValue"], "valueAdded": C.money0(r["valueAdded"]), "recoup": vals["recoup"],
        "division": esc(sd["division_label"]), "sales": pct_txt(sd["reno_tax_rate"]), "taxHint": tax_field_hint(sd),
        "pBudget": "{:,}".format(presets["typical"]["budget"]), "pWhole": "{:,}".format(presets["whole"]["budget"]),
        "pBase": "{:,}".format(presets["basement"]["budget"]), "pOut": "{:,}".format(presets["outdoor"]["budget"]),
    })

    # ---------- result panel static values
    gapword = ("over" if r["budgetGap"] < -0.005 else ("under" if r["budgetGap"] > 0.005 else "exactly on")) if r["bids"] else "against"
    result_html = fill("""
      <section class="result" id="result" aria-live="polite">
        <h2>Estimated resale ROI at the lowest bid &middot; {{state}}</h2>
        <div class="bignum" id="roiBig">{{roiBig}}</div>
        <div class="biglab" id="roiLab">{{roiLab}}</div>

        {{resCta}}

        <div class="stat-row">
          <div class="stat">
            <div class="k">All-in at lowest bid</div>
            <div class="v gold" id="rsAllIn">{{allIn}}</div>
            <div class="s" id="rsAllInSub">{{bestName}} {{bestBid}} + {{contPct}} contingency {{contAmt}}</div>
          </div>
          <div class="stat">
            <div class="k">Over / (under) budget</div>
            <div class="v {{gapClass}}" id="rsGap">{{gap}}</div>
            <div class="s" id="rsGapSub">budget {{budget}} &middot; max bid {{maxBid}}</div>
          </div>
          <div class="stat">
            <div class="k">Resale value added</div>
            <div class="v acc" id="rsAdded">{{valueAdded}}</div>
            <div class="s" id="rsAddedSub">{{homeTxt}} &rarr; {{afterTxt}} &middot; recoups {{recoup}}</div>
          </div>
        </div>

        <table class="ledger" aria-label="Renovation cost and ROI">
          <tbody>
            <tr><td>Renovation budget</td><td class="r" id="lBudget">{{budget}}</td></tr>
            <tr><td>Finished area<span class="sub" id="lAreaSub">budget per sq ft {{budgetSqft}}</span></td><td class="r" id="lArea">1,800 sq ft</td></tr>
            <tr><td>Lowest bid<span class="sub" id="lBidSub">{{bestName}} &middot; {{bidSqft}} a sq ft before contingency</span></td><td class="r" id="lBid">{{bestBid}}</td></tr>
            <tr><td>Contingency<span class="sub" id="lContSub">{{contPct}} &times; {{bestBid}} &mdash; hold it back for change orders</span></td><td class="r" id="lCont">{{contAmt}}</td></tr>
            <tr class="total"><td>All-in project cost<span class="sub" id="lAllInSub">bid + contingency</span></td><td class="r" id="lAllIn">{{allIn}}</td></tr>
            <tr><td>vs budget<span class="sub" id="lGapSub">highest bid that fits {{budget}} at {{contPct}} is {{maxBid}}</span></td><td class="r neg" id="lGap">{{gap}}</td></tr>
            <tr class="sep"><td>Home value today</td><td class="r" id="lHome">{{homeTxt}}</td></tr>
            <tr><td>Expected value after renovation</td><td class="r" id="lAfter">{{afterTxt}}</td></tr>
            <tr><td>Resale value added<span class="sub" id="lAddedSub">{{gainPct}} of today&rsquo;s value</span></td><td class="r" id="lAdded">{{valueAdded}}</td></tr>
            <tr class="due"><td>Net gain after all-in cost<span class="sub" id="lNetSub">value added &minus; all-in</span></td><td class="r" id="lNet">{{netGain}}</td></tr>
            <tr><td>ROI on all-in cost<span class="sub" id="lRoiSub">(value added &minus; all-in) &divide; all-in</span></td><td class="r" id="lRoi">{{roi}}</td></tr>
            <tr><td>Value recouped<span class="sub" id="lRecoupSub">{{valueAdded}} &divide; {{allIn}}</span></td><td class="r" id="lRecoup">{{recoup}}</td></tr>
            <tr><td>All-in cost per sq ft<span class="sub" id="lSqftSub">{{allIn}} &divide; 1,800 sq ft</span></td><td class="r" id="lSqft">{{sqft}}</td></tr>
            <tr><td>State renovation sales tax (est.)<span class="sub" id="lTaxSub">{{taxSub}}</span></td><td class="r" id="lTax">{{taxAmt}}</td></tr>
          </tbody>
        </table>

        <table class="sched" aria-label="Contractor bids, all-in">
          <thead><tr><th>Bidder</th><th class="r" style="text-align:right">All-in</th><th class="r" style="text-align:right">vs budget</th><th class="r" style="text-align:right">ROI</th></tr></thead>
          <tbody id="bidBody"></tbody>
        </table>

        <div class="callout two">
          <div>
            <div class="t">Contingency reserve</div>
            <div class="n" id="cgCont">{{contAmt}}</div>
            <div class="s" id="cgContSub">{{contPct}} of {{bestBid}} &mdash; change orders draw from it</div>
          </div>
          <div>
            <div class="t">Max bid to stay on budget</div>
            <div class="n" id="cgMax">{{maxBid}}</div>
            <div class="s" id="cgMaxSub">{{budget}} &divide; {{divisor}} &mdash; any higher bid breaks the budget</div>
          </div>
        </div>

        <div class="warn" id="warn" hidden></div>

        <p class="note-foot">
          Sample figures are editable and start from {{state}} data: {{index}} RSMeans cost index (labour {{labor}}, materials {{mat}}; {{idxlabel}}), ${{homeTxt}} median home (ACS 2025),
          {{sales}}% renovation tax ({{salesModeLabel}}), {{recoup}} recoup from Zonda 2025 Cost vs. Value ({{division}}). Room weights are planning shares &mdash; use your own quotes for real numbers.
          Estimate only, not financial or contractor advice.
        </p>
        <p class="note-foot" id="sources">
          <b>Sources &amp; last checked: 20 December 2026.</b> National job costs and regional recoup: Zonda / Journal of Light Construction, 2025 Cost vs. Value Report (38th annual, 18 September 2025) &mdash; minor kitchen remodel (midrange) $28,458 / 112.9%, major kitchen (midrange) $82,793 / 50.9%, bath remodel (midrange) $26,138 / 80.0%, vinyl window replacement $22,073 / 75.5%, asphalt-shingle roof $31,871 / 67.5%, vinyl siding $17,950 / 96.5%; regional tables for the {{division}} region. Regional cost index: Gordian RSMeans Data City Cost Index Q4 2025 (total {{index}}, material {{mat}}, installation {{labor}}; {{idxlabel}}; national average = 1.000). Home value: U.S. Census Bureau ACS 2025 1-year, Table B25077. Sales tax: Tax Foundation, State and Local Sales Tax Rates as of January 1, 2026; renovation labour / materials treatment and contractor licensing: {{srcName}} and state revenue-department contractor guides.
          <a href="https://zondahome.com/2025-cost-vs-value-report/" target="_blank" rel="noopener">Zonda 2025 Cost vs. Value Report</a> &middot;
          <a href="https://www.jlconline.com/cost-vs-value/2025/" target="_blank" rel="noopener">JLC 2025 Cost vs. Value projects</a> &middot;
          <a href="https://www.gordian.com/uploads/2025/11/Gordian_QuarterlyReport_2025_Q4_FINAL.pdf" target="_blank" rel="noopener">Gordian / RSMeans Q4 2025 City Cost Index</a> &middot;
          <a href="https://taxfoundation.org/data/all/state/sales-tax-rates/" target="_blank" rel="noopener">Tax Foundation 2026 state sales taxes</a> &middot;
          <a href="https://www.census.gov/programs-surveys/acs" target="_blank" rel="noopener">U.S. Census ACS 2025</a> &middot;
          <a href="{{src_url}}" target="_blank" rel="noopener">{{srcName}}</a>
        </p>
      </section>""", {
        "state": esc(name), "roiBig": vals["roi"],
        "roiLab": "at %s \u2014 %s all-in for %s of added value \u00b7 %s net" % (
            r["bestName"] or "Bid A", C.money0(r["allIn"]), C.money0(r["valueAdded"]), C.signed_money0(r["netGain"])),
        "resCta": res_cta_html(r, sd),
        "allIn": C.money0(r["allIn"]), "bestName": r["bestName"] or "Bid A", "bestBid": C.money0(r["bestBid"]),
        "contPct": C.pct_w(r["contingencyPct"]), "contAmt": C.money0(r["contingencyAmt"]),
        "gap": C.signed_money0(r["budgetGap"]), "gapClass": "neg" if r["budgetGap"] < 0 else "acc",
        "budget": C.money0(r["budget"]), "maxBid": C.money0(r["maxBidAllowed"]),
        "valueAdded": C.money0(r["valueAdded"]), "homeTxt": home_txt,
        "afterTxt": C.money0(r["afterValue"]), "recoup": C.pct1(r["recoup"]),
        "budgetSqft": C.money2(r["budgetPerSqft"]), "bidSqft": C.money2(r["bidPerSqft"]),
        "gainPct": C.pct1(r["gainPct"]), "netGain": C.signed_money0(r["netGain"]),
        "roi": C.roi_str(r["roi"]), "sqft": C.money2(r["costPerSqft"]),
        "taxSub": esc(tax_sub_label_py(sd, r)), "taxAmt": C.money0(r["salesTax"]),
        "divisor": "%.2f" % (1 + r["contingencyPct"]),
        "index": vals["index"], "labor": vals["labor"], "mat": vals["mat"], "idxlabel": esc(sd["idx_label"]),
        "sales": pct_txt(sd["reno_tax_rate"]),
        "salesModeLabel": {"materials": "materials only, labour not taxed", "full": "full contract, labour included", "none": "no state sales tax"}[sd["sales_mode"]],
        "division": esc(sd["division_label"]), "src_url": esc(sd["src_url"]), "srcName": esc(sd["src_name"]),
    })

    # ---------- dynamic ladders (same four as the national calculator)
    dynamic_sections = fill("""
    <section class="ladder" aria-label="Contractor bid comparison">
      <h3>Contractor bids side by side &mdash; base bid, contingency, all-in, ROI ({{state}})</h3>
      <p>Three bids are compared on the same scope: all-in cost is what you actually pay once contingency is set aside. The lowest bid is highlighted.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Bid</th><th class="r">Base bid</th><th class="r">Contingency</th><th class="r">All-in</th><th class="r">vs budget</th><th class="r">$/sq ft</th><th class="r">ROI</th><th class="r">Recouped</th></tr></thead>
          <tbody id="bidLadderBody"></tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">All-in = base bid &times; (1 + contingency %). ROI = (value added &minus; all-in) &divide; all-in. Recouped = value added &divide; all-in. Blanks are bids not entered.</p>
    </section>

    <section class="ladder" aria-label="Room-by-room budget split">
      <h3>Room-by-room split &mdash; where the {{state}} budget goes in this scope profile</h3>
      <p>The scope profile spreads your budget across eight areas; the $/sq ft column divides each line by the finished area. The N&deg;58 workbook carries the same split with 10 room budgets and 85 estimate lines.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Area</th><th class="r">Scope share</th><th class="r">Budget plan</th><th class="r">$/sq ft</th></tr></thead>
          <tbody id="roomBody"></tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Budget plan = renovation budget &times; scope share. At the lowest bid's all-in cost the same split scales up by contingency &mdash; see the all-in $/sq ft in the result panel.</p>
    </section>

    <section class="ladder" aria-label="Contingency sensitivity">
      <h3>What each contingency level does to the {{state}} all-in cost</h3>
      <p>The same lowest bid with different contingency rates. Your current rate is the bold row. 10&ndash;20% is the usual band for renovations.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Contingency</th><th class="r">Reserve</th><th class="r">All-in</th><th class="r">vs budget</th><th class="r">ROI</th></tr></thead>
          <tbody id="contBody"></tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Reserve = lowest bid &times; contingency. A lower contingency makes the budget look better today; it does not remove the surprise later.</p>
    </section>

    <section class="ladder" aria-label="Resale gain sensitivity">
      <h3>What each resale gain does to the {{state}} ROI</h3>
      <p>Same all-in cost, different value added as a percent of today&rsquo;s home value. Your current expected gain is the bold row.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Gain vs today</th><th class="r">Value added</th><th class="r">Net gain</th><th class="r">ROI</th><th class="r">Recouped</th></tr></thead>
          <tbody id="gainBody"></tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Value added = home value today &times; gain %. Net gain = value added &minus; all-in cost.</p>
    </section>""", {"state": esc(name)})

    # ---------- explain boxes
    kitchen_plan = [c for c in r["cats"] if c["id"] == "kitchen"][0]
    explain = fill("""
    <section class="explain" aria-label="How the numbers are built">
      <h3>How the {{name}} numbers are built &mdash; four layers</h3>
      <div class="grid">
        <div class="box">
          <b>1 &middot; Regional cost index {{index}}</b>
          <p>RSMeans City Cost Index Q4 2025 for {{idxlabel}}: total {{index}}, labour {{labor}}, materials {{mat}} (national = 1.000). The national sample budget ($60,000) and bids ($58,000 / $63,500 / $71,000) are scaled by {{index}} &rarr; {{budget}} budget, {{bidA}} / {{bidB}} / {{bidC}}.</p>
        </div>
        <div class="box">
          <b>2 &middot; Bid + contingency envelope</b>
          <p>All-in = base bid &times; (1 + 15%). {{bestName}} {{bestBid}} &times; 1.15 = {{allIn}}, {{gapWord}} your {{budget}} budget by {{gapAbs}}. The highest hard-cost bid that fits = {{budget}} &divide; 1.15 = {{maxBid}}.</p>
        </div>
        <div class="box">
          <b>3 &middot; Room-by-room split</b>
          <p>Five scope profiles split 100% of the budget across eight areas. Kitchen &amp; baths puts 34% in the kitchen: {{kitchenPlan}} on {{budget}}, or {{kitchenSqft}} per sq ft of the 1,800 sq ft sample. The N&deg;58 workbook carries 10 room budgets and 85 estimate lines.</p>
        </div>
        <div class="box">
          <b>4 &middot; Resale ROI and the {{name}} tax layer</b>
          <p>Value added {{valueAdded}} = {{recoup}}% regional recoup (Zonda 2025, {{division}}) &rarr; ROI {{roi}}, recouped {{recoup}}%. {{name}} renovation sales tax: {{taxSentence}} &mdash; about {{taxAmt}} on the sample bid.</p>
        </div>
      </div>
    </section>""", {
        "name": esc(name), "index": vals["index"], "labor": vals["labor"], "mat": vals["mat"],
        "idxlabel": esc(sd["idx_label"]), "budget": C.money0(r["budget"]), "bidA": C.money0(d["bidA"]),
        "bidB": C.money0(d["bidB"]), "bidC": C.money0(d["bidC"]), "bestName": r["bestName"] or "Bid A",
        "bestBid": C.money0(r["bestBid"]), "allIn": C.money0(r["allIn"]), "gapWord": gapword,
        "gapAbs": C.money0(abs(r["budgetGap"])), "maxBid": C.money0(r["maxBidAllowed"]),
        "kitchenPlan": C.money0(kitchen_plan["plan"]), "kitchenSqft": C.money2(kitchen_plan["perSqft"]),
        "valueAdded": C.money0(r["valueAdded"]), "recoup": vals["recoup"], "roi": vals["roi"],
        "division": esc(sd["division_label"]), "taxSentence": tax_sentence(sd), "taxAmt": C.money0(r["salesTax"]),
    })

    # ---------- JS
    js_presets = {}
    for k, p in presets.items():
        js_presets[k] = {
            "budget": p["budget"], "area": p["area"], "scope": p["scope"], "contingency": p["contingencyPct"],
            "bidA": p["bidA"], "bidB": p["bidB"], "bidC": p["bidC"],
            "homeValue": p["homeValue"], "afterValue": p["afterValue"],
        }
    js = (STATE_JS_TEMPLATE
          .replace("__TYPICAL__", json.dumps(js_presets["typical"]))
          .replace("__PRESETS__", json.dumps(js_presets))
          .replace("__SALESMODE__", json.dumps(sd["sales_mode"]))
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
<meta name="theme-color" content="#F5F1EA" />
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
<meta name="twitter:title" content="{{name}} Home Renovation Cost &amp; ROI Calculator 2026 — free" />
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
    <span>KORAKIT LAB &middot; FREE TOOL &middot; {{abbr}} &middot; N&deg;58 &middot; 2026</span>
    <span><a href="./index.html">All 50 states + DC &rarr;</a> &middot; <a href="../kits.html">All 55 kits &rarr;</a></span>
  </div>

  <header class="hero">
    <p class="eyebrow">{{name}} home renovation &middot; 2026 cost, contractor bid &amp; ROI calculator</p>
    <h1>{{h1}}</h1>
    <p class="lede">{{lede}}</p>
    {{facts}}
    <p class="intro-links"><a href="./index.html">Compare all 50 states + DC &rarr;</a> <a href="../home-renovation-roi-bid-calculator.html">National renovation ROI &amp; bid calculator &rarr;</a> <a href="../kits.html#kit-58-renovation">N&deg;58 Home Renovation OS &mdash; $11.90</a></p>
  </header>

  <main>
    <div class="calc">
      {{form}}
      {{result}}
    </div>

    {{stateBox}}

    {{projectSec}}

    {{dynamic}}

    {{explain}}

    {{ctaGrid}}

    <section class="faq" id="faq">
      <h2>{{name}} renovation cost, bid &amp; contractor questions</h2>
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
        "ogTitle": esc("%s Home Renovation Cost & ROI Calculator 2026 — %s all-in, %s ROI" % (name, C.money0(r["allIn"]), vals["roi"])),
        "ogDesc": esc("Pre-set to %s: cost index %s (labour %s, materials %s), $%s median home, %s%% renovation sales tax, %s%% recoup. %s budget, bids %s/%s/%s → %s all-in, %s ROI."
                      % (name, vals["index"], vals["labor"], vals["mat"], home_txt, pct_txt(sd["reno_tax_rate"]), vals["recoup"],
                         C.money0(r["budget"]), C.money0(d["bidA"]), C.money0(d["bidB"]), C.money0(d["bidC"]),
                         C.money0(r["allIn"]), vals["roi"])),
        "twDesc": esc("%s renovation cost: RSMeans index %s · $%s median home · %s%% tax · %s all-in for kitchen & baths, %s ROI. Four project scales + contractor licensing notes."
                      % (name, vals["index"], home_txt, pct_txt(sd["reno_tax_rate"]), C.money0(r["allIn"]), vals["roi"])),
        "site": SITE, "name": esc(name), "abbr": abbr,
        "appLd": json.dumps(app_ld, ensure_ascii=False), "faqLd": json.dumps(faq_ld, ensure_ascii=False),
        "crumbLd": json.dumps(crumb_ld, ensure_ascii=False),
        "baseCss": base_css, "extraCss": EXTRA_CSS,
        "h1": h1, "lede": lede, "facts": facts, "form": form_html, "result": result_html,
        "stateBox": state_box, "projectSec": project_sec, "dynamic": dynamic_sections, "explain": explain,
        "ctaGrid": cta_grid_html(sd), "faqHtml": faq_html, "footer": footer_html(), "js": js,
    })
    return html_out


# --------------------------------------------------------------------------- state page JS
STATE_JS_TEMPLATE = r"""(function () {
  "use strict";

  var $ = function (id) { return document.getElementById(id); };
  var STATE_NAME = "__STATE__";
  var SALES_MODE = __SALESMODE__;

  var CATS = [
    { id: "kitchen", label: "Kitchen" },
    { id: "baths", label: "Bathrooms" },
    { id: "flooring", label: "Flooring & living areas" },
    { id: "exterior", label: "Windows, doors, siding & deck" },
    { id: "sys", label: "Electrical, plumbing & HVAC" },
    { id: "surfaces", label: "Paint, trim & drywall" },
    { id: "fees", label: "Permits, design & GC fee" },
    { id: "fixtures", label: "Fixtures, lighting & appliances" }
  ];

  var SCOPES = {
    kitchen: { label: "Kitchen & baths", weights: { kitchen: 0.34, baths: 0.22, flooring: 0.12, exterior: 0.08, sys: 0.07, surfaces: 0.06, fees: 0.06, fixtures: 0.05 } },
    whole: { label: "Whole home", weights: { kitchen: 0.18, baths: 0.14, flooring: 0.18, exterior: 0.14, sys: 0.12, surfaces: 0.09, fees: 0.08, fixtures: 0.07 } },
    basement: { label: "Basement / ADU", weights: { kitchen: 0.10, baths: 0.12, flooring: 0.20, exterior: 0.10, sys: 0.16, surfaces: 0.10, fees: 0.10, fixtures: 0.12 } },
    outdoor: { label: "Exterior & curb appeal", weights: { kitchen: 0.04, baths: 0.04, flooring: 0.10, exterior: 0.40, sys: 0.08, surfaces: 0.06, fees: 0.10, fixtures: 0.18 } },
    systems: { label: "Energy & systems", weights: { kitchen: 0.02, baths: 0.04, flooring: 0.06, exterior: 0.22, sys: 0.42, surfaces: 0.08, fees: 0.10, fixtures: 0.06 } }
  };

  var BID_NAMES = ["Bid A", "Bid B", "Bid C"];

  function num(el, fallback) { var v = parseFloat(el && el.value); return isFinite(v) ? v : fallback; }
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
  function pct1(v) { return (v * 100).toFixed(1) + "%"; }
  function roiStr(v) { return (v < 0 ? "\u2212" : "") + (Math.abs(v) * 100).toFixed(1) + "%"; }
  function pctW(w) { return (w * 100).toFixed(1).replace(/\.0$/, "") + "%"; }
  function pctNum(v) { return (Math.round(v * 1000) / 1000).toFixed(3).replace(/\.?0+$/, "") + "%"; }
  function intStr(n) { return Math.round(n).toString().replace(/\B(?=(?:\d{3})+(?!\d))/g, ","); }

  /* ---------- pure: renovation + state tax ---------- */
  function calculateRenovation(inp) {
    var skey = SCOPES[inp.scope] ? inp.scope : "kitchen";
    var scope = SCOPES[skey];
    var w = scope.weights;

    var budget = round2(max0(inp.budget));
    var area = max0(inp.area);
    var contPct = clamp(max0(inp.contingencyPct), 0, 100) / 100;
    var homeValue = round2(max0(inp.homeValue));
    var afterValue = round2(max0(inp.afterValue));

    var inputs = [max0(inp.bidA), max0(inp.bidB), max0(inp.bidC)];
    var bids = [];
    for (var i = 0; i < 3; i++) {
      if (inputs[i] > 0) {
        var b = round2(inputs[i]);
        var cAmt = round2(b * contPct);
        var all = round2(b + cAmt);
        bids.push({ idx: i, name: BID_NAMES[i], bid: b, contingency: cAmt, allIn: all });
      }
    }

    var minBid = 0, maxBidVal = 0, bestIdx = -1, maxBidAllowed = 0;
    if (bids.length) {
      minBid = bids[0].bid; maxBidVal = bids[0].bid; bestIdx = 0;
      for (var j = 1; j < bids.length; j++) {
        if (bids[j].bid < minBid) { minBid = bids[j].bid; bestIdx = j; }
        if (bids[j].bid > maxBidVal) maxBidVal = bids[j].bid;
      }
    }
    if (budget > 0) maxBidAllowed = round2(budget / (1 + contPct));

    var valueAdded = round2(afterValue - homeValue);
    var gainPct = homeValue > 0 ? valueAdded / homeValue : 0;

    var bestBid = 0, bestName = "", contAmt = 0, allIn = 0, budgetGap = 0, netGain = 0, roi = 0, recoup = 0;
    var costPerSqft = 0, bidPerSqft = 0, budgetPerSqft = area > 0 ? budget / area : 0;
    var spread = 0, spreadPct = 0, overBudget = false, overAmt = 0, bidCount = bids.length;

    for (var k = 0; k < bids.length; k++) {
      var x = bids[k];
      x.isBest = (k === bestIdx);
      x.valueAdded = valueAdded;
      x.budgetGap = round2(budget - x.allIn);
      x.over = budget > 0 && x.allIn > budget + 0.005;
      x.netGain = round2(valueAdded - x.allIn);
      x.roi = x.allIn > 0 ? x.netGain / x.allIn : 0;
      x.recoup = x.allIn > 0 ? valueAdded / x.allIn : 0;
      x.perSqft = area > 0 ? x.allIn / area : 0;
      x.bidPerSqft = area > 0 ? x.bid / area : 0;
    }

    if (bids.length) {
      var best = bids[bestIdx];
      bestBid = best.bid; bestName = best.name; contAmt = best.contingency; allIn = best.allIn;
      budgetGap = best.budgetGap; overBudget = best.over; overAmt = overBudget ? round2(best.allIn - budget) : 0;
      netGain = best.netGain; roi = best.roi; recoup = best.recoup;
      costPerSqft = best.perSqft; bidPerSqft = best.bidPerSqft;
      spread = round2(maxBidVal - minBid);
      spreadPct = minBid > 0 ? spread / minBid : 0;
    }

    var cats = [];
    for (var c = 0; c < CATS.length; c++) {
      var cat = CATS[c];
      var cw = w[cat.id];
      var plan = round2(budget * cw);
      cats.push({ id: cat.id, label: cat.label, weight: cw, plan: plan, perSqft: area > 0 ? plan / area : 0 });
    }

    /* state renovation sales tax estimate */
    var salesRate = clamp(isFinite(inp.salesTaxPct) ? inp.salesTaxPct : 0, 0, 100);
    var matShare = clamp(isFinite(inp.materialsSharePct) ? inp.materialsSharePct : 0, 0, 100) / 100;
    var salesMode = inp.salesMode || "materials";
    if (salesMode !== "materials" && salesMode !== "full" && salesMode !== "none") salesMode = "materials";
    var taxBase = 0;
    if (bids.length) {
      if (salesMode === "full") taxBase = bestBid;
      else if (salesMode === "materials") taxBase = round2(bestBid * matShare);
    }
    var salesTax = round2(taxBase * salesRate / 100);

    return {
      scope: skey, scopeLabel: scope.label,
      budget: budget, area: area, contingencyPct: contPct, homeValue: homeValue, afterValue: afterValue,
      bids: bids, bidCount: bidCount, bestName: bestName, bestBid: bestBid,
      contingencyAmt: contAmt, allIn: allIn, budgetGap: budgetGap, overBudget: overBudget, overAmt: overAmt,
      maxBidAllowed: maxBidAllowed, valueAdded: valueAdded, gainPct: gainPct, netGain: netGain,
      roi: roi, recoup: recoup, costPerSqft: costPerSqft, bidPerSqft: bidPerSqft, budgetPerSqft: budgetPerSqft,
      spread: spread, spreadPct: spreadPct, cats: cats,
      salesTaxPct: salesRate, materialsSharePct: matShare * 100, salesMode: salesMode,
      salesTaxBase: taxBase, salesTax: salesTax
    };
  }

  function read() {
    return {
      budget: Math.max(0, num($("budget"), 0)),
      area: Math.max(0, num($("area"), 0)),
      scope: $("scope").value,
      contingencyPct: clamp(num($("contingency"), 0), 0, 60),
      bidA: Math.max(0, num($("bidA"), 0)),
      bidB: Math.max(0, num($("bidB"), 0)),
      bidC: Math.max(0, num($("bidC"), 0)),
      homeValue: Math.max(0, num($("homeValue"), 0)),
      afterValue: Math.max(0, num($("afterValue"), 0)),
      salesTaxPct: clamp(num($("salesTaxPct"), 0), 0, 100),
      materialsSharePct: clamp(num($("materialsSharePct"), 40), 0, 100),
      salesMode: SALES_MODE
    };
  }

  function taxSubLabel(r) {
    if (r.salesMode === "full") return pctNum(r.salesTaxPct) + " \u00d7 " + money0(r.bestBid) + " contract \u2014 labour included; contractor collects it on the invoice";
    if (r.salesMode === "materials") return pctNum(r.salesTaxPct) + " \u00d7 " + pctNum(r.materialsSharePct) + " materials share of " + money0(r.bestBid) + " bid \u2014 labour not taxed; contractor pays it on materials";
    return "no state sales tax \u2014 local city or borough taxes may apply on top";
  }

  function renderBids(r) {
    var html = "";
    if (!r.bids.length) {
      html = "<tr><td colspan='4'>Enter at least one contractor bid.</td></tr>";
    } else {
      for (var i = 0; i < r.bids.length; i++) {
        var b = r.bids[i];
        html += "<tr" + (b.isBest ? ' class="best"' : "") + ">" +
          "<td><b>" + b.name + "</b>" + (b.isBest ? "<span class='st pick'>lowest</span>" : "") +
          "<span class='sub'>" + money0(b.bid) + " + " + money0(b.contingency) + " contingency</span></td>" +
          '<td class="r">' + money0(b.allIn) + "</td>" +
          '<td class="r ' + (b.budgetGap < 0 ? "neg" : "pos") + '">' + signedMoney0(b.budgetGap) + "</td>" +
          '<td class="r">' + roiStr(b.roi) + "</td></tr>";
      }
    }
    $("bidBody").innerHTML = html;

    var lad = "";
    for (var k = 0; k < r.bids.length; k++) {
      var x = r.bids[k];
      lad += "<tr" + (x.isBest ? ' class="bestrow"' : "") + ">" +
        "<td><b>" + x.name + "</b></td>" +
        '<td class="r">' + money0(x.bid) + "</td>" +
        '<td class="r">' + money0(x.contingency) + "</td>" +
        '<td class="r">' + money0(x.allIn) + "</td>" +
        '<td class="r">' + signedMoney0(x.budgetGap) + "</td>" +
        '<td class="r">' + money2(x.perSqft) + "</td>" +
        '<td class="r">' + roiStr(x.roi) + "</td>" +
        '<td class="r">' + pct1(x.recoup) + "</td></tr>";
    }
    if (!r.bids.length) lad = "<tr><td colspan='8'>Enter at least one contractor bid to compare.</td></tr>";
    $("bidLadderBody").innerHTML = lad;
  }

  function renderRooms(r) {
    var html = "";
    for (var i = 0; i < r.cats.length; i++) {
      var c = r.cats[i];
      html += "<tr><td>" + c.label + "</td>" +
        '<td class="r">' + pctW(c.weight) + "</td>" +
        '<td class="r">' + money0(c.plan) + "</td>" +
        '<td class="r">' + money2(c.perSqft) + "</td></tr>";
    }
    html += '<tr class="total"><td>Total</td><td class="r">100%</td><td class="r">' + money0(r.budget) + "</td>" +
      '<td class="r">' + money2(r.budgetPerSqft) + "</td></tr>";
    $("roomBody").innerHTML = html;
  }

  function contRow(pct, inp, isHere) {
    var x = calculateRenovation(Object.assign({}, inp, { contingencyPct: pct }));
    return "<tr" + (isHere ? ' class="here"' : "") + ">" +
      "<td>" + pct.toFixed(1).replace(/\.0$/, "") + "%</td>" +
      '<td class="r">' + money0(x.contingencyAmt) + "</td>" +
      '<td class="r">' + money0(x.allIn) + "</td>" +
      '<td class="r">' + signedMoney0(x.budgetGap) + "</td>" +
      '<td class="r">' + roiStr(x.roi) + "</td></tr>";
  }

  function gainRow(pct, inp, isHere) {
    var x = calculateRenovation(inp);
    var added = round2(x.homeValue * pct);
    var roi = x.allIn > 0 ? (added - x.allIn) / x.allIn : 0;
    var recoup = x.allIn > 0 ? added / x.allIn : 0;
    return "<tr" + (isHere ? ' class="here"' : "") + ">" +
      "<td>" + pctW(pct) + "</td>" +
      '<td class="r">' + money0(added) + "</td>" +
      '<td class="r">' + signedMoney0(added - x.allIn) + "</td>" +
      '<td class="r">' + roiStr(roi) + "</td>" +
      '<td class="r">' + pct1(recoup) + "</td></tr>";
  }

  function render() {
    var inp = read();
    var r = calculateRenovation(inp);
    var cpct = (r.contingencyPct * 100).toFixed(1).replace(/\.0$/, "");

    /* big number */
    if (r.bids.length) {
      $("roiBig").textContent = roiStr(r.roi);
      $("roiLab").textContent = "at " + r.bestName + " \u2014 " + money0(r.allIn) + " all-in for " + money0(r.valueAdded) + " of added value \u00b7 " + signedMoney0(r.netGain) + " net";
    } else {
      $("roiBig").textContent = "\u2014";
      $("roiLab").textContent = "enter at least one contractor bid to compare";
    }

    /* res CTA */
    $("rcBidName").textContent = r.bestName || "Bid A";
    $("rcBid").textContent = money0(r.bestBid);
    $("rcContPct").textContent = cpct + "%";
    $("rcCont").textContent = money0(r.contingencyAmt);
    $("rcAllIn").textContent = money0(r.allIn);
    $("rcGap").textContent = money0(r.bids.length ? Math.abs(r.budgetGap) : 0);
    $("rcGapWord").textContent = r.bids.length ? (r.budgetGap < -0.005 ? "over" : (r.budgetGap > 0.005 ? "under" : "exactly on")) : "against";
    $("rcBudget").textContent = money0(r.budget);
    $("rcSqft").textContent = money2(r.costPerSqft);
    $("rcAdded").textContent = money0(r.valueAdded);
    $("rcRoi").textContent = roiStr(r.roi);
    $("rcRecoup").textContent = pct1(r.recoup);

    /* stats */
    $("rsAllIn").textContent = money0(r.allIn);
    $("rsAllInSub").textContent = (r.bestName || "Bid A") + " " + money0(r.bestBid) + " + " + cpct + "% contingency " + money0(r.contingencyAmt);
    $("rsGap").textContent = signedMoney0(r.budgetGap);
    $("rsGap").className = "v " + (r.budgetGap < 0 ? "neg" : "acc");
    $("rsGapSub").textContent = "budget " + money0(r.budget) + " \u00b7 max bid " + money0(r.maxBidAllowed);
    $("rsAdded").textContent = money0(r.valueAdded);
    $("rsAddedSub").textContent = money0(r.homeValue) + " \u2192 " + money0(r.afterValue) + " \u00b7 recoups " + pct1(r.recoup);

    /* ledger */
    $("lBudget").textContent = money0(r.budget);
    $("lArea").textContent = intStr(r.area) + " sq ft";
    $("lAreaSub").textContent = "budget per sq ft " + money2(r.budgetPerSqft);
    $("lBid").textContent = money0(r.bestBid);
    $("lBidSub").textContent = (r.bestName || "lowest bid") + " \u00b7 " + money2(r.bidPerSqft) + " a sq ft before contingency";
    $("lCont").textContent = money0(r.contingencyAmt);
    $("lContSub").textContent = cpct + "% \u00d7 " + money0(r.bestBid) + " \u2014 hold it back for change orders";
    $("lAllIn").textContent = money0(r.allIn);
    $("lAllInSub").textContent = "bid + contingency";
    $("lGap").textContent = signedMoney0(r.budgetGap);
    $("lGap").className = "r " + (r.budgetGap < 0 ? "neg" : "pos");
    $("lGapSub").textContent = "highest bid that fits " + money0(r.budget) + " at " + cpct + "% is " + money0(r.maxBidAllowed);
    $("lHome").textContent = money0(r.homeValue);
    $("lAfter").textContent = money0(r.afterValue);
    $("lAdded").textContent = money0(r.valueAdded);
    $("lAddedSub").textContent = pct1(r.gainPct) + " of today\u2019s value";
    $("lNet").textContent = signedMoney0(r.netGain);
    $("lRoi").textContent = roiStr(r.roi);
    $("lRecoup").textContent = pct1(r.recoup);
    $("lRecoupSub").textContent = money0(r.valueAdded) + " \u00f7 " + money0(r.allIn);
    $("lSqft").textContent = money2(r.costPerSqft);
    $("lSqftSub").textContent = r.area > 0 ? money0(r.allIn) + " \u00f7 " + intStr(r.area) + " sq ft" : "enter the finished area in sq ft";
    $("lTax").textContent = money0(r.salesTax);
    $("lTaxSub").textContent = taxSubLabel(r);

    renderBids(r);
    renderRooms(r);

    /* callouts */
    $("cgCont").textContent = money0(r.contingencyAmt);
    $("cgContSub").textContent = cpct + "% of " + money0(r.bestBid) + " \u2014 change orders draw from it";
    $("cgMax").textContent = money0(r.maxBidAllowed);
    $("cgMaxSub").textContent = money0(r.budget) + " \u00f7 " + (1 + r.contingencyPct).toFixed(2) + " \u2014 any higher bid breaks the budget";

    /* ladders */
    var cs = [10, 12, 15, 18, 20];
    var curC = Math.round(r.contingencyPct * 1000) / 10;
    if (cs.indexOf(curC) === -1 && curC > 0) cs.push(curC);
    cs.sort(function (a, b) { return a - b; });
    $("contBody").innerHTML = cs.map(function (c) { return contRow(c, inp, Math.abs(c / 100 - r.contingencyPct) < 0.0005); }).join("");

    var gs = [0.05, 0.08, 0.10, 0.15, 0.20];
    var curG = Math.round(r.gainPct * 1000) / 1000;
    if (curG > 0 && gs.indexOf(curG) === -1) gs.push(curG);
    gs.sort(function (a, b) { return a - b; });
    $("gainBody").innerHTML = gs.map(function (g) { return gainRow(g, inp, Math.abs(g - r.gainPct) < 0.0005 || Math.abs(g - curG) < 0.0005); }).join("");

    /* warnings */
    var msgs = [];
    if (r.budget <= 0) msgs.push("Enter a renovation budget to compare bids and split the rooms.");
    if (!r.bids.length) msgs.push("Enter at least one contractor bid to compare (three quotes is the usual practice).");
    if (r.area <= 0) msgs.push("Enter the finished area in sq ft to see cost per square foot.");
    if (r.bidCount === 1) msgs.push("Only one bid entered \u2014 three quotes are the usual comparison; the other two bid columns are blank.");
    if (r.overBudget && r.bids.length) {
      msgs.push(r.bestName + "'s all-in " + money0(r.allIn) + " is " + money0(r.overAmt) + " over your " + money0(r.budget) + " budget. At " + cpct + "% contingency the highest bid that stays on budget is " + money0(r.maxBidAllowed) + " \u2014 or raise the budget to " + money0(r.allIn) + ".");
    } else if (r.bids.length && r.budgetGap > 0.005) {
      msgs.push(r.bestName + "'s all-in " + money0(r.allIn) + " leaves " + money0(r.budgetGap) + " under your " + money0(r.budget) + " budget (max bid " + money0(r.maxBidAllowed) + ").");
    }
    if (r.contingencyPct < 0.10) msgs.push("Contingency is " + pctW(r.contingencyPct) + " \u2014 below the 10\u201320% band usually held back for renovations (15% is the default). Older homes or structural work lean to 20%.");
    if (r.contingencyPct > 0.20) msgs.push("Contingency is " + pctW(r.contingencyPct) + " \u2014 above the usual 10\u201320% band; make sure it is padding for unknowns and not covering missing scope lines.");
    if (r.bids.length >= 2 && r.spreadPct > 0.20) {
      var maxName = "", minName = "";
      var maxB = -1;
      for (var m = 0; m < r.bids.length; m++) {
        if (r.bids[m].bid > maxB) { maxB = r.bids[m].bid; maxName = r.bids[m].name; }
        if (r.bids[m].isBest) minName = r.bids[m].name;
      }
      msgs.push(maxName + " is " + pct1(r.spreadPct) + " above " + minName + " (" + money0(r.spread) + " spread) \u2014 check that all three bids cover the same line-for-line scope before treating the lowest as apples to apples.");
    }
    if (r.bids.length) {
      if (r.valueAdded <= 0) msgs.push("Expected value after renovation (" + money0(r.afterValue) + ") is not above today\u2019s value (" + money0(r.homeValue) + ") \u2014 value added is " + signedMoney0(r.valueAdded) + ", so the ROI is negative at this bid.");
      else if (r.roi < 0) msgs.push("At " + r.bestName + " the added value (" + money0(r.valueAdded) + ") does not cover the " + money0(r.allIn) + " all-in cost: ROI is " + roiStr(r.roi) + " (" + pct1(r.recoup) + " recouped).");
    }
    var wEl = $("warn");
    if (msgs.length) { wEl.hidden = false; wEl.textContent = msgs.join(" "); } else { wEl.hidden = true; wEl.textContent = ""; }
  }

  /* ---------- presets ---------- */
  var TYPICAL = __TYPICAL__;
  var PRESETS = __PRESETS__;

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

  ["budget", "area", "scope", "contingency", "bidA", "bidB", "bidC", "homeValue", "afterValue", "salesTaxPct", "materialsSharePct"].forEach(function (id) {
    var el = $(id);
    el.addEventListener("input", render);
    el.addEventListener("change", render);
  });
  render();

  /* Expose for testing (no effect on the page) */
  window.KoraKitStateReno = { calculateRenovation: calculateRenovation, SCOPES: SCOPES, CATS: CATS, typical: TYPICAL, stateName: STATE_NAME, salesMode: SALES_MODE };
})();"""


# --------------------------------------------------------------------------- hub page
def build_hub(base_css):
    rows_data = []
    for sd in sorted(D.STATES, key=lambda s: s["name"]):
        d = C.state_defaults(sd)
        r = C.calculate_renovation(d)
        rows = C.project_rows(sd)
        rows_data.append((sd, d, r, rows))

    rows = []
    for sd, d, r, rows4 in rows_data:
        rows.append(
            '<tr><td><a href="./%s-home-renovation-cost-calculator.html"><b>%s</b></a></td>'
            '<td class="r">%s</td>'
            '<td class="r">$%s</td>'
            '<td class="r">%s%%</td>'
            '<td class="r">%s</td>'
            '<td class="r">%s</td>'
            '<td class="r">%s</td>'
            '<td class="r">%s <span class="small">(%s)</span></td></tr>' % (
                sd["slug"], esc(sd["name"]), pct_txt(sd["cost_idx"]), "{:,}".format(sd["home"]),
                pct_txt(sd["reno_tax_rate"]), C.money0(rows4[0]["state"]), C.money0(rows4[2]["state"]),
                C.money0(r["allIn"]), C.roi_str(r["roi"]), C.pct1(r["recoup"])))
    table_rows = "\n          ".join(rows)

    by_idx = sorted(rows_data, key=lambda x: (-x[0]["cost_idx"], x[0]["name"]))
    high_idx = "".join('<li><a href="./%s-home-renovation-cost-calculator.html"><b>%s</b></a> &mdash; %s <span>(labour %s &middot; materials %s &middot; %s)</span></li>' % (
        sd["slug"], esc(sd["name"]), pct_txt(sd["cost_idx"]), pct_txt(sd["labor_idx"]), pct_txt(sd["mat_idx"]), esc(sd["idx_label"])) for sd, d, r, rr in by_idx[:10])
    low_idx = "".join('<li><a href="./%s-home-renovation-cost-calculator.html"><b>%s</b></a> &mdash; %s <span>(%s)</span></li>' % (
        sd["slug"], esc(sd["name"]), pct_txt(sd["cost_idx"]), esc(sd["idx_label"])) for sd, d, r, rr in by_idx[-10:][::-1])
    by_home = sorted(rows_data, key=lambda x: (-x[0]["home"], x[0]["name"]))
    high_home = "".join('<li><a href="./%s-home-renovation-cost-calculator.html"><b>%s</b></a> &mdash; $%s <span>(index %s)</span></li>' % (
        sd["slug"], esc(sd["name"]), "{:,}".format(sd["home"]), pct_txt(sd["cost_idx"])) for sd, d, r, rr in by_home[:10])
    by_roi = sorted(rows_data, key=lambda x: (-x[2]["recoup"], x[0]["name"]))
    high_roi = "".join('<li><a href="./%s-home-renovation-cost-calculator.html"><b>%s</b></a> &mdash; %s <span>(%s all-in &middot; %s recouped)</span></li>' % (
        sd["slug"], esc(sd["name"]), C.roi_str(r["roi"]), C.money0(r["allIn"]), C.pct1(r["recoup"])) for sd, d, r, rr in by_roi[:10])
    by_minor = sorted(rows_data, key=lambda x: (-x[3][0]["state"], x[0]["name"]))
    high_minor = "".join('<li><a href="./%s-home-renovation-cost-calculator.html"><b>%s</b></a> &mdash; %s <span>(national $28,458 &times; %s)</span></li>' % (
        sd["slug"], esc(sd["name"]), C.money0(rr[0]["state"]), pct_txt(sd["cost_idx"])) for sd, d, r, rr in by_minor[:10])

    faq = [
        ("What does each state home renovation calculator page include?",
         "Every one of the 50 state pages and the D.C. page is a live calculator pre-set to that jurisdiction&rsquo;s <b>RSMeans cost index</b> (Q4 2025 City Cost Index &mdash; total, labour and materials), <b>median home value</b> (U.S. Census ACS 2025, B25077), <b>renovation sales tax</b> (Tax Foundation 2026 and the state revenue department) and the <b>2025 Cost vs. Value regional recoup</b> (Zonda / JLC). It shows three contractor bids on base bid, contingency, all-in cost, budget gap, $/sq ft and ROI; the highest bid that fits the budget; the room-by-room split across 8 areas; contingency and resale-gain ladders; a state renovation sales-tax estimate; a four-project comparison table (minor kitchen vs major kitchen vs bath vs full scope); a state Renovation Cost, Tax &amp; Permit Notes box; contractor licensing notes and six state FAQs."),
        ("Where does the regional cost index come from?",
         "The Gordian RSMeans Data City Cost Index for Q4 2025 (Quarterly Construction Cost Insights Report, November 2025), where the 30-city national average = 1.000 and the index combines material, labour (installation) and equipment costs. For states with an RSMeans city in the report the state page uses that metro (Los Angeles 1.151, New York 1.287, San Francisco 1.288, Chicago 1.192, Boston 1.162, Seattle 1.094, Atlanta 0.922, Dallas 0.859, Minneapolis 1.089 and so on). States not separately surveyed use the equal-weighted average of the report&rsquo;s cities in their Census division, labelled as a division average on the page. RSMeans material indexes are nearly uniform (0.97&ndash;1.07) while labour indexes range from roughly 0.65 to 1.69, which is why labour moves a state&rsquo;s number the most."),
        ("Where do the project costs and recoup percentages come from?",
         "Zonda / Journal of Light Construction, 2025 Cost vs. Value Report (38th annual, 18 September 2025). National midrange averages: minor kitchen $28,458 (112.9% recouped), major kitchen $82,793 (50.9%), bath $26,138 (80.0%), vinyl windows $22,073 (75.5%), asphalt-shingle roof $31,871 (67.5%) and vinyl siding $17,950 (96.5%). The report also publishes job cost and recoup for nine regions; each state page uses the regional recoup for its Census division. The state estimate = national job cost &times; the state RSMeans index, and the full-scope row is major kitchen + 2 midrange baths + vinyl windows + asphalt roof."),
        ("How is the state renovation sales tax estimated?",
         "Most states do not tax labour on a residential remodel: the contractor buys materials as the consumer, pays sales tax on them and includes it in the bid. On those pages the estimate is rate &times; 40% materials share &times; the lowest bid. Four states tax the full contract &mdash; Hawaii (GET 4% + 0.5% county surcharge = 4.5%), New Mexico (gross receipts tax 4.875% state, 7.67% average with local), South Dakota (2% contractor&rsquo;s excise tax on gross receipts, on top of 4.2% sales tax on materials) and Washington (retail sales tax on the full contract, 6.5% + local, 9.51% average) &mdash; and the estimate there is rate &times; the lowest bid. Alaska, Delaware, Montana, New Hampshire and Oregon have no state sales tax. Local add-ons are noted on each page."),
        ("How are the default budget, bids and resale value set on a state page?",
         "The national sample ($60,000 kitchen &amp; baths budget, bids $58,000 / $63,500 / $71,000, 15% contingency, $520,000 home, $75,000 of added value) is scaled to the state: budget = $60,000 &times; the state cost index (rounded to $500), each bid = the same ratio &times; the indexed budget (rounded to $100), home value = the state&rsquo;s ACS median home, and added value = the lowest all-in cost &times; the regional minor-kitchen recoup (rounded to $500). So the default ROI on each state page reflects that region&rsquo;s Zonda Cost vs. Value recoup &mdash; from 94.5% in the West North Central region to 134.3% in New England."),
        ("What is in the N&deg;58 Home Renovation OS?",
         "A nine-tab Excel and Google Sheets workbook (2,622 formulas) plus a 14-page playbook, $11.90 ($9.52 with the 20% Etsy launch sale through Dec 27): 10 room budgets, 85 estimate lines, a 20-line bid scorecard for 3 contractors, 42 materials with lead-time flags, 8 draws, 16 change orders and an ROI estimator, plus the What-If Scenario Studio. It is on <a href=\"https://korakitlab.etsy.com/listing/4644142674/home-renovation-budget-spreadsheet\" target=\"_blank\" rel=\"noopener\">Etsy (listing 4644142674)</a> and <a href=\"https://payhip.com/b/GnwaR\" target=\"_blank\" rel=\"noopener\">Payhip (payhip.com/b/GnwaR)</a>."),
    ]
    faq_html = "\n".join('      <details class="qa"><summary>%s</summary>\n        <p>%s</p></details>' % (q, a) for q, a in faq)

    title = "50-State Home Renovation Cost & ROI Calculator Directory 2026 — All 50 States + DC | KoraKit Lab"
    desc = ("All 50 US states + DC home renovation calculators for 2026: each state's RSMeans cost index (labour and materials), median home value, "
            "renovation sales tax, contractor licensing rule, minor kitchen / major kitchen / bath / full-scope cost and the default kitchen & baths ROI. "
            "Three-bid comparison, room-by-room split, no signup.")
    kw = ("home renovation cost calculator by state, remodel cost calculator 50 states, kitchen remodel cost by state 2026, bathroom remodel cost by state, "
          "contractor bid calculator by state, home renovation sales tax by state, contractor license requirements by state, renovation ROI by state")

    item_list = {
        "@context": "https://schema.org", "@type": "ItemList",
        "name": "Home Renovation Cost & ROI Calculators — 50 US states + DC (2026)",
        "numberOfItems": 51,
        "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": "%s Home Renovation Cost & ROI Calculator 2026" % sd["name"],
                             "url": state_url(sd)} for i, (sd, d, r, rr) in enumerate(rows_data)],
    }
    coll_ld = {
        "@context": "https://schema.org", "@type": "CollectionPage",
        "name": title, "url": HUB_URL, "description": desc,
        "isPartOf": {"@type": "WebSite", "name": "KoraKit Lab", "url": SITE + "/kits.html"},
        "hasPart": {"@type": "ItemList", "numberOfItems": 51,
                    "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": state_url(sd), "name": sd["name"]} for i, (sd, d, r, rr) in enumerate(rows_data)]},
    }
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage",
              "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": strip_tags(a)}} for q, a in faq]}
    crumb_ld = {"@context": "https://schema.org", "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "KoraKit Lab", "item": SITE + "/kits.html"},
                    {"@type": "ListItem", "position": 2, "name": "50 US State Home Renovation Cost Calculators", "item": HUB_URL},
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
<meta name="theme-color" content="#F5F1EA" />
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
<meta name="twitter:title" content="50-State Home Renovation Cost &amp; ROI Calculator Directory (2026) — free" />
<meta name="twitter:description" content="All 50 states + DC: RSMeans cost index, median home value, renovation sales tax, contractor licensing, kitchen & bath cost and default ROI." />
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
    <span>KORAKIT LAB &middot; FREE TOOL &middot; 50 STATES + DC &middot; N&deg;58 &middot; 2026</span>
    <span><a href="../home-renovation-roi-bid-calculator.html">National calculator</a> &middot; <a href="../kits.html">All 55 kits &rarr;</a></span>
  </div>

  <header class="hero">
    <p class="eyebrow">Home renovation cost &amp; ROI &middot; state by state &middot; 2026 RSMeans cost index, sales tax &amp; Cost vs. Value recoup</p>
    <h1>Home renovation cost &amp; ROI in all 50 states + DC &mdash; <em>2026</em> calculators</h1>
    <p class="lede">The renovation math is the same everywhere; the <b>regional cost index</b>, <b>median home value</b>, <b>renovation sales tax</b> and <b>regional recoup rate</b> are what change the number. Pick your state for a calculator pre-set to its RSMeans cost index (labour and materials), ACS median home value, state renovation sales tax and Zonda 2025 Cost vs. Value recoup, with three-bid comparison, a <b>four-project table</b> (minor kitchen vs major kitchen vs bath vs full scope), a <b>state Renovation Cost, Tax &amp; Permit Notes</b> box and state FAQs. Nothing you type leaves your browser.</p>
    <div class="intro-links">
      <a href="../home-renovation-roi-bid-calculator.html">National Home Renovation ROI &amp; Bid Calculator (all states) &rarr;</a>
      <a href="../kits.html#kit-58-renovation">N&deg;58 Home Renovation OS &mdash; $11.90</a>
      <a href="../states/index.html">50-state LLC vs S-Corp tax hub &rarr;</a>
      <a href="../states-mortgage/index.html">50-state mortgage &amp; property tax hub &rarr;</a>
      <a href="../states-airbnb/index.html">50-state Airbnb STR tax hub &rarr;</a>
    </div>
  </header>

  <main>
    <section class="ladder" id="hubSec" aria-label="All 50 states + DC home renovation cost and ROI table">
      <h3>All 50 states + DC &mdash; cost index, median home, sales tax, project cost and default ROI</h3>
      <p>Each row uses the state&rsquo;s RSMeans City Cost Index (Q4 2025; the state&rsquo;s metro or, where the state is not separately surveyed, the Census-division average of the report&rsquo;s cities), the 2025 ACS median home value, the state sales / gross receipts tax rate applied to a remodel (Tax Foundation 2026), the Zonda 2025 national project costs scaled by that index, and the default kitchen &amp; baths all-in cost and ROI (lowest of three indexed bids + 15% contingency, against the regional minor-kitchen recoup).</p>
      <div class="table-scroll">
        <table id="hubTable" class="hub-table">
          <thead><tr><th>State</th><th class="r">Cost index</th><th class="r">Median home</th><th class="r">Sales tax</th><th class="r">Minor kitchen</th><th class="r">Bath (midrange)</th><th class="r">K&amp;B all-in</th><th class="r">ROI (recouped)</th></tr></thead>
          <tbody>
          {{tableRows}}
          </tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Cost index = RSMeans City Cost Index total, national average = 1.000 (Gordian Q4 2025). Sales tax = state rate applied to a residential remodel; Hawaii adds the 0.5% county surcharge (4.5% GET) and South Dakota applies its 2% contractor&rsquo;s excise tax on gross receipts, noted on each page. Default ROI = lowest indexed bid + 15% contingency against the regional minor-kitchen recoup (Zonda 2025 Cost vs. Value).</p>
    </section>

    <div class="list-grid">
      <div class="list-box">
        <h3>10 highest RSMeans cost index</h3>
        <ol>{{highIdx}}</ol>
      </div>
      <div class="list-box">
        <h3>10 lowest RSMeans cost index</h3>
        <ul>{{lowIdx}}</ul>
      </div>
      <div class="list-box">
        <h3>10 highest median home values</h3>
        <ol>{{highHome}}</ol>
      </div>
      <div class="list-box">
        <h3>10 highest default ROI</h3>
        <ol>{{highRoi}}</ol>
      </div>
      <div class="list-box">
        <h3>10 highest minor kitchen cost</h3>
        <ol>{{highMinor}}</ol>
      </div>
    </div>

    <section class="state-box" id="whatIsIn" aria-label="What is on every state page">
      <h2>What is on every state page</h2>
      <p class="sb-sub">Every jurisdiction page is built from the same public sources and the same calculator core as the national home renovation ROI tool.</p>
      <div class="sb-grid">
        <div class="sb-item"><span class="k">1 &middot; Live calculator</span><b>Renovation cost + ROI</b><p>Budget, area, scope, contingency, three bids, home value, after value, state sales tax % and materials share &mdash; pre-set to the state&rsquo;s numbers and recalculated as you type.</p></div>
        <div class="sb-item"><span class="k">2 &middot; Four project scales</span><b>Kitchen minor → full</b><p>Minor kitchen, major kitchen, midrange bath and a full-scope package at the state cost index with the regional Cost vs. Value recoup.</p></div>
        <div class="sb-item"><span class="k">3 &middot; State tax &amp; permit notes</span><b>Cost, tax &amp; licence</b><p>The RSMeans labour and material index, median home value, how the state taxes a remodel, the contractor licensing threshold and what to check before signing.</p></div>
        <div class="sb-item"><span class="k">4 &middot; Six state FAQs</span><b>With numbers</b><p>Cost by project scale, why quotes differ, contingency, comparing three bids, ROI &mdash; plus one state-specific licensing or tax question.</p></div>
        <div class="sb-item"><span class="k">5 &middot; Sources</span><b>Checked Dec 2026</b><p>Gordian / RSMeans Q4 2025 City Cost Index, Zonda / JLC 2025 Cost vs. Value, U.S. Census ACS 2025, Tax Foundation 2026 and the state licensing agency.</p></div>
      </div>
      <p class="sb-src">Sources: <a href="https://www.gordian.com/uploads/2025/11/Gordian_QuarterlyReport_2025_Q4_FINAL.pdf" target="_blank" rel="noopener">Gordian / RSMeans Quarterly Construction Cost Insights Q4 2025</a> &middot; <a href="https://zondahome.com/2025-cost-vs-value-report/" target="_blank" rel="noopener">Zonda 2025 Cost vs. Value Report</a> &middot; <a href="https://www.jlconline.com/cost-vs-value/2025/" target="_blank" rel="noopener">JLC 2025 Cost vs. Value projects</a> &middot; <a href="https://www.census.gov/programs-surveys/acs" target="_blank" rel="noopener">U.S. Census Bureau ACS 2025 (B25077)</a> &middot; <a href="https://taxfoundation.org/data/all/state/sales-tax-rates/" target="_blank" rel="noopener">Tax Foundation 2026 state sales taxes</a>.</p>
    </section>

    {{ctaMain}}

    <section class="faq" id="faq">
      <h2>About the 50-state home renovation cost &amp; ROI calculators</h2>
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
        "highIdx": high_idx, "lowIdx": low_idx, "highHome": high_home, "highRoi": high_roi, "highMinor": high_minor,
        "ctaMain": hub_cta_main(), "faqHtml": faq_html, "footer": hub_footer(),
    })
    return html_out


def hub_cta_main():
    return fill("""
    <section class="cta-grid two-up" aria-label="Next step" style="margin-top:26px">
      <div class="cta cta-main">
        <figure class="cta-shot"><img class="cta-prev" src="../assets/previews/kit-58.webp" width="640" height="480" decoding="async" alt="Home Renovation, Contractor Bid Comparison &amp; Room Budget OS — dashboard preview" /></figure>
        <div class="cta-body">
          <a class="sale-flag" href="{{etsy}}" target="_blank" rel="noopener">{{sale}}</a>
          <p class="cta-sale-price sale-only">Etsy 20% Off Launch Sale (Dec 20&ndash;27): <s>$11.90</s> &rarr; <b>$9.52</b></p>
          <span class="num">N&deg;58 &middot; $11.90 &middot; Etsy</span>
          <h3>Home Renovation, Contractor Bid Comparison &amp; Room-by-Room Budget OS (2026)</h3>
          <p>Nine-tab workbook + 14-page playbook: 2,622 formulas, 12 charts, plus the new What-If Scenario Studio. 10 room budgets, 85 estimate lines, a 20-line bid scorecard for 3 contractors, 42 materials with lead-time flags, 8 draws, 16 change orders and an ROI estimator. Excel &amp; Google Sheets, no macros.</p>
          <p class="cta-export">Put your state renovation inside the full 9-tab Excel &amp; Google Sheets OS</p>
          <p class="cta-trust"><span>Instant download</span><span>0 formula errors verified &middot; 2,622 live formulas</span><span>9-tab Excel &amp; Google Sheets + 14-page PDF playbook</span><span>New What-If Scenario Studio tab</span></p>
          <a class="btn" href="{{etsy}}" target="_blank" rel="noopener" data-kit="kit-58-renovation">Get the workbook &mdash; $11.90</a>
          <span class="url">etsy.com/listing/4644142674</span>
          <p class="alt-links">Kit card on the hub: <a href="../kits.html#kit-58-renovation">N&deg;58 Home Renovation OS</a> &middot; Also on <a href="{{payhip}}" target="_blank" rel="noopener">Payhip</a></p>
        </div>
      </div>
      <div class="cta">
        <span class="num">National calculator</span>
        <h3>One home renovation ROI &amp; bid calculator for every state</h3>
        <p>The national tool with the same core, the N&deg;58 sample kitchen &amp; baths, room-by-room split and contingency / resale-gain ladders &mdash; state pages add the RSMeans cost index, median home value, sales tax and Cost vs. Value recoup layer.</p>
        <a class="btn" href="../home-renovation-roi-bid-calculator.html">Open the national renovation ROI calculator &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/home-renovation-roi-bid-calculator.html</span>
        <p class="alt-links">Other state hubs: <a href="../states/index.html">LLC vs S-Corp</a> &middot; <a href="../states-mortgage/index.html">Mortgage &amp; property tax</a> &middot; <a href="../states-airbnb/index.html">Airbnb STR tax</a> &middot; <a href="../kits.html">All 55 kits</a></p>
      </div>
    </section>""", {"etsy": ETSY_LISTING, "payhip": PAYHIP, "sale": SALE_LABEL})


def hub_footer():
    return """
  <footer>
    <span>&copy; 2026 KoraKit Lab &middot; Free tool &middot; Built by An Man &middot; <a href="mailto:polo4800@gmail.com">polo4800@gmail.com</a></span>
    <span><a href="../home-renovation-roi-bid-calculator.html">Home renovation ROI (national)</a> &middot; <a href="../states/index.html">50-state LLC vs S-Corp</a> &middot; <a href="../states-mortgage/index.html">50-state mortgage</a> &middot; <a href="../states-airbnb/index.html">50-state Airbnb STR tax</a> &middot; <a href="../kits.html">All kits</a> &middot; """ + FOOTER_LINKS + """</span>
  </footer>"""


# --------------------------------------------------------------------------- sitemap + patches
def update_sitemap():
    path = os.path.join(ROOT, "sitemap.xml")
    with open(path, encoding="utf-8") as f:
        xml = f.read()
    # remove any existing states-renovation entries so the script is idempotent
    xml = re.sub(r"\s*<url>\s*<loc>https://lewis4800\.github\.io/feedgrid-mvp/states-renovation/[^<]*</loc>.*?</url>", "", xml, flags=re.S)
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
    if "states-renovation/index.html" in s:
        return False
    changed = False
    # 1) hero line under the lede
    anchor = "nothing you type is sent anywhere.</p>\n  </header>"
    if anchor in s:
        s = s.replace(anchor, "nothing you type is sent anywhere.</p>\n    <p class=\"intro-links\" style=\"margin-top:10px;font-size:13.5px\"><a href=\"./states-renovation/index.html\" style=\"font-weight:700\">Browse All 50 State Home Renovation Cost Calculators &rarr;</a> &mdash; this calculator pre-set to your state&rsquo;s 2026 RSMeans cost index, median home value, renovation sales tax and Zonda Cost vs. Value recoup.</p>\n  </header>", 1)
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
        <h3>Home renovation cost &amp; ROI calculator for every state</h3>
        <p>California, Texas, Florida, New York, Hawaii, Massachusetts and 44 more &mdash; each state page is pre-set to its RSMeans cost index (labour and materials), median home value, renovation sales tax and Zonda Cost vs. Value recoup, with four project scales, contractor licensing notes and six state FAQs.</p>
        <a class="btn" href="./states-renovation/index.html">Browse All 50 State Home Renovation Cost Calculators &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/states-renovation/</span>
      </div>
    </section>'''
    if old_card in s:
        s = s.replace(old_card, new_card, 1)
        changed = True
    # 3) footer link
    old_foot = '<a href="./home-renovation-roi-bid-calculator.html">Renovation ROI</a> &middot; <a href="./airbnb-str-tax-depreciation-calculator.html">'
    if old_foot in s:
        s = s.replace(old_foot, '<a href="./home-renovation-roi-bid-calculator.html">Renovation ROI</a> &middot; <a href="./states-renovation/index.html">50-state renovation cost</a> &middot; <a href="./airbnb-str-tax-depreciation-calculator.html">', 1)
        changed = True
    if changed:
        with open(path, "w", encoding="utf-8") as f:
            f.write(s)
    return changed


RENO_HUB_LINK = """
    <p id="renovation-states-hub-link" style="margin:18px 0 0;padding:14px 16px;background:var(--panel,#EBE8E0);border:1px solid var(--rule,#D6D1C9);border-radius:10px;font-size:13.5px;line-height:1.55">
      <a href="./states-renovation/index.html"><b>Browse All 50 State Home Renovation Cost Calculators &rarr;</b></a> &mdash; the home renovation cost, contractor bid &amp; ROI calculator for all 50 states and DC: each state&rsquo;s RSMeans cost index (labour and materials), median home value, renovation sales tax, contractor licensing rule and Zonda 2025 Cost vs. Value recoup &mdash; minor kitchen, major kitchen, bath and full-scope costs in one table.
    </p>
"""


def patch_kits():
    path = os.path.join(ROOT, "kits.html")
    with open(path, encoding="utf-8") as f:
        s = f.read()
    if "states-renovation/index.html" in s:
        return False
    anchor = '''    <section class="faq" id="faq">'''
    if anchor not in s:
        raise SystemExit("kits.html: faq anchor not found")
    s = s.replace(anchor, RENO_HUB_LINK + "\n" + anchor, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(s)
    return True


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    base_css = read_base_css()
    written = 0
    for sd in D.STATES:
        page = build_state_page(sd, base_css)
        with open(os.path.join(OUT_DIR, "%s-home-renovation-cost-calculator.html" % sd["slug"]), "w", encoding="utf-8") as f:
            f.write(page)
        written += 1
    with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(build_hub(base_css))
    n, total = update_sitemap()
    pb = patch_base()
    pk = patch_kits()
    print("state renovation pages written: %d (+ hub states-renovation/index.html)" % written)
    print("sitemap urls added: %d | total urls: %d" % (n, total))
    print("patched base calculator:", pb, "| patched kits.html:", pk)


if __name__ == "__main__":
    main()
