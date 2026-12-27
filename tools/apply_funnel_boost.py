#!/usr/bin/env python3
"""
KoraKit Lab funnel boost — 2026-12-22.

HISTORICAL — one-off 2026-12-20~27 launch-sale wave script. The sale ended 2026-12-27;
the static sale copy was retired on 2026-12-28 by tools/retire_launch_sale_2026_12_28.py.
Do not rerun: its offer tables still hold the sale-era prices.

Rolls the 70%-off launch hook (Payhip code FIRST10 / Gumroad /
Etsy / Whop store) onto every calculator page, and wires the three
zero-traffic open marketplaces (itch.io, Teachers Pay Teachers, Buy Me a Coffee)
into the hub (kits.html) and the relevant calculators, all with the repo's
5-part UTM (utm_source · utm_medium · utm_campaign · utm_content · utm_term).

Scope: 23 root calculators + 204 state pSEO pages + 4 state hubs + kits.html + index.html.

Run from the repository root:   python3 tools/apply_funnel_boost.py [--dry]
"""
import os
import re
import sys
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
DRY = '--dry' in sys.argv

# ----------------------------------------------------------------- markets
PAYHIP_STORE = 'https://payhip.com/KoraKitLab'
GUMROAD_STORE = 'https://poloist28.gumroad.com/'
ETSY_SHOP = 'https://korakitlab.etsy.com/'
KOFI_SHOP = 'https://ko-fi.com/korakitlab/shop'
WHOP_STORE = 'https://whop.com/korakit-lab/'
ITCH_STORE = 'https://korakitlab.itch.io/'
ITCH_FREE = 'https://korakitlab.itch.io/free-business-calculators'
TPT_STORE = 'https://www.teacherspayteachers.com/store/korakit-lab'
TPT_FREE_TAX = ('https://www.teacherspayteachers.com/Product/'
                'Free-Quarterly-Estimated-Tax-Calculator-Spreadsheet-2026-18901113')
BMC_STORE = 'https://buymeacoffee.com/korakitlab/extras'

# ----------------------------------------------------------------- kits
# price = regular Payhip / Etsy list price used for 70% math.
# etsy70 = listing is inside Etsy sale FIRST10SALE70 (70% off, Dec 21-27).
# gumroad_first10 = Gumroad product is in the FIRST10 (70%) coupon.
# payhip_special = Payhip price already cut for the first 10 buyers (no code).
KITS = {
    '03A': dict(name='Etsy Seller True Profit & Fee Calculator OS', price=14.90,
                payhip=None, etsy='https://korakitlab.etsy.com/listing/4642620070',
                gumroad=None, whop=None, itch=ITCH_FREE, tpt=TPT_STORE, bmc=BMC_STORE),
    '20': dict(name='Freelance & 1099 Quarterly Tax, Write-Off & Profit Reserve OS', price=22.00,
               payhip=None, etsy='https://korakitlab.etsy.com/listing/4642611136',
               gumroad=None, whop=None, itch=ITCH_FREE, tpt=TPT_FREE_TAX, bmc=BMC_STORE),
    '27': dict(name='First-Time Homebuyer, Closing Cost & Moving Command OS', price=22.00,
               payhip=None, etsy='https://korakitlab.etsy.com/listing/4642604465/first-time-homebuyer-planner-2026',
               gumroad='https://poloist28.gumroad.com/l/first-time-homebuyer-os-2026',
               whop=None, itch=ITCH_FREE, tpt=TPT_STORE, bmc=BMC_STORE),
    '36': dict(name='Airbnb Co-Host Pitch, Fee & Owner Report OS', price=24.90,
               payhip='https://payhip.com/b/2T3hn',
               etsy='https://korakitlab.etsy.com/listing/4643059826/airbnb-co-host-fee-owner-report',
               gumroad='https://poloist28.gumroad.com/l/airbnb-cohost-fee-owner-report-2026',
               whop=None,
               itch='https://korakitlab.itch.io/airbnb-cohost-fee-owner-report-2026',
               tpt=TPT_STORE, bmc=BMC_STORE),
    '42': dict(name='Short-Term Rental Tax, Cost Segregation & Schedule E OS', price=10.90,
               payhip='https://payhip.com/b/0I467',
               etsy='https://korakitlab.etsy.com/listing/4643172770/airbnb-tax-spreadsheet-str-cost',
               gumroad='https://poloist28.gumroad.com/l/str-tax-cost-segregation-schedule-e-os-2026',
               whop='https://whop.com/korakit-lab/products/airbnb-short-term-rental-tax-depreciation-cashflow-os/',
               itch='https://korakitlab.itch.io/str-tax-cost-segregation-schedule-e-os-2026',
               tpt=TPT_STORE, bmc='https://buymeacoffee.com/korakitlab/extras?extra=612432'),
    '43': dict(name='Import Landed Cost, Tariff, FBA & SKU Margin OS', price=12.90,
               payhip='https://payhip.com/b/lOoC2',
               etsy='https://korakitlab.etsy.com/listing/4643246721/import-landed-cost-spreadsheet-amazon',
               gumroad='https://poloist28.gumroad.com/l/import-landed-cost-tariff-fba-sku-margin-os-2026',
               whop=None,
               itch='https://korakitlab.itch.io/import-landed-cost-tariff-fba-sku-margin-os-2026',
               tpt=TPT_STORE, bmc='https://buymeacoffee.com/korakitlab/extras?extra=612433'),
    '44': dict(name='Restaurant Food Cost, Yield & Menu Engineering OS', price=13.90,
               payhip='https://payhip.com/b/IoP3V',
               etsy='https://korakitlab.etsy.com/listing/4643237222/restaurant-food-cost-spreadsheet-recipe',
               gumroad='https://poloist28.gumroad.com/l/restaurant-food-cost-yield-menu-engineering-os-2026',
               whop=None,
               itch='https://korakitlab.itch.io/restaurant-food-cost-yield-menu-engineering-os-2026',
               tpt=TPT_STORE, bmc=BMC_STORE),
    '45': dict(name='YouTube & Podcast Creator RPM, Sponsor & Studio OS', price=9.90,
               payhip='https://payhip.com/b/9DRga',
               etsy='https://korakitlab.etsy.com/listing/4643270567',
               gumroad='https://poloist28.gumroad.com/l/youtube-podcast-creator-rpm-sponsor-studio-os-2026',
               whop=None, itch=ITCH_FREE,
               tpt='https://www.teacherspayteachers.com/Product/YouTube-Podcast-Creator-Spreadsheet-AdSense-Sponsors-Studio-Profit-18870049',
               bmc=BMC_STORE),
    '47': dict(name='SaaS Unit Economics, Burn Rate & Runway OS', price=17.90,
               payhip='https://payhip.com/b/lDEGi',
               etsy='https://korakitlab.etsy.com/listing/4643298873',
               gumroad='https://poloist28.gumroad.com/l/saas-unit-economics-burn-runway-cohort-os-2026',
               whop=None,
               itch='https://korakitlab.itch.io/saas-unit-economics-burn-runway-cohort-os-2026',
               tpt=TPT_STORE, bmc=BMC_STORE),
    '48': dict(name='Contractor Job Cost, Change Order & Draw Schedule OS', price=13.90,
               payhip='https://payhip.com/b/XP4eo',
               etsy='https://korakitlab.etsy.com/listing/4643290794',
               gumroad='https://poloist28.gumroad.com/l/contractor-job-cost-change-order-retainage-draw-os-2026',
               whop=None, itch=ITCH_FREE, tpt=TPT_STORE, bmc=BMC_STORE),
    '51': dict(name='TikTok Shop Affiliate, Creator Seeding & Net Margin OS', price=12.90,
               payhip='https://payhip.com/b/6ad35',
               etsy='https://korakitlab.etsy.com/listing/4643958951',
               gumroad='https://poloist28.gumroad.com/l/tiktok-shop-affiliate-seeding-net-margin-os-2026',
               whop=None, itch=ITCH_FREE, tpt=TPT_STORE,
               bmc='https://buymeacoffee.com/korakitlab/extras?extra=612430'),
    '55': dict(name='Personal Finance, Net Worth, Debt Snowball & FIRE OS', price=11.90,
               payhip='https://payhip.com/b/bHxUR',
               etsy='https://korakitlab.etsy.com/listing/4644030847',
               gumroad='https://poloist28.gumroad.com/l/personal-finance-net-worth-debt-snowball-fire-os-2026',
               whop='https://whop.com/korakit-lab/products/personal-finance-net-worth-fire-os-2026/',
               itch=ITCH_FREE,
               tpt='https://www.teacherspayteachers.com/Product/Personal-Finance-Net-Worth-Debt-Snowball-FIRE-Command-Center-Excel-18869696',
               bmc='https://buymeacoffee.com/korakitlab/extras?extra=612426',
               etsy70=True, payhip_special=2.90),
    '56': dict(name='Small Business Bookkeeping, Cash Flow & Quarterly Tax OS', price=12.90,
               payhip='https://payhip.com/b/R4OFL',
               etsy='https://korakitlab.etsy.com/listing/4644025326',
               gumroad='https://poloist28.gumroad.com/l/small-business-bookkeeping-cash-flow-quarterly-tax-os-2026',
               whop='https://whop.com/korakit-lab/products/small-business-bookkeeping-quarterly-tax-os-2026/',
               itch=ITCH_FREE,
               tpt='https://www.teacherspayteachers.com/Product/Small-Business-Bookkeeping-Spreadsheet-Cash-Flow-Quarterly-Tax-Excel-18869811',
               bmc='https://buymeacoffee.com/korakitlab/extras?extra=612428',
               etsy70=True, gumroad_first10=True, payhip_special=3.90),
    '57': dict(name='Wedding & Event Budget, Vendor Payment & Day-Of Timeline OS', price=7.90,
               payhip='https://payhip.com/b/V4C9I',
               etsy='https://korakitlab.etsy.com/listing/4644141598/wedding-budget-spreadsheet-vendor',
               gumroad='https://poloist28.gumroad.com/l/wedding-event-budget-vendor-payment-timeline-os-2026',
               whop='https://whop.com/korakit-lab/products/wedding-event-budget-vendor-payment-day-of-timeline-os/',
               itch=ITCH_FREE,
               tpt='https://www.teacherspayteachers.com/Product/Wedding-Event-Budget-Spreadsheet-Vendor-Payments-Guests-Timeline-18869937',
               bmc='https://buymeacoffee.com/korakitlab/extras?extra=612533'),
    '58': dict(name='Home Renovation, Contractor Bid Comparison & Room-by-Room Budget OS', price=11.90,
               payhip='https://payhip.com/b/GnwaR',
               etsy='https://korakitlab.etsy.com/listing/4644142674/home-renovation-budget-spreadsheet',
               gumroad='https://poloist28.gumroad.com/l/home-renovation-contractor-bid-comparison-budget-os-2026',
               whop='https://whop.com/korakit-lab/products/home-renovation-contractor-bid-comparison-budget-os/',
               itch=ITCH_FREE, tpt=TPT_STORE,
               bmc='https://buymeacoffee.com/korakitlab/extras?extra=612535'),
    '59': dict(name='Reseller Inventory, Cross-Listing & Flip Profit OS', price=11.90,
               payhip='https://payhip.com/b/kYi4s',
               etsy='https://korakitlab.etsy.com/listing/4644855195',
               gumroad='https://poloist28.gumroad.com/l/reseller-inventory-cross-listing-flip-profit-os-2026',
               whop='https://whop.com/korakit-lab/products/reseller-inventory-cross-listing-flip-profit-os-2026/',
               itch=ITCH_FREE, tpt=TPT_STORE, bmc=BMC_STORE,
               etsy70=True, gumroad_first10=True, payhip_special=3.90),
    '62': dict(name='2026 W-2 Tips & Overtime Deduction Tracker (Schedule 1-A)', price=9.90,
               payhip='https://payhip.com/b/W1ywp',
               etsy='https://korakitlab.etsy.com/listing/4645469929',
               gumroad='https://poloist28.gumroad.com/l/w2-tips-overtime-deduction-tracker-schedule-1a-2026',
               whop='https://whop.com/korakit-lab/2026-w-2-tips-overtime-deduction-tracker-schedule-1-a/',
               itch=ITCH_FREE, tpt=TPT_STORE, bmc=BMC_STORE,
               etsy70=True, gumroad_first10=True),
    '63': dict(name='Education Freedom Tax Credit 2027 Planner (IRC §25F)', price=12.90,
               payhip='https://payhip.com/b/kSX2i',
               etsy='https://korakitlab.etsy.com/listing/4645463130',
               gumroad='https://poloist28.gumroad.com/l/education-freedom-tax-credit-2027-planner-25f',
               whop='https://whop.com/korakit-lab/education-freedom-tax-credit-2027-planner-irc-25f/',
               itch=ITCH_FREE, tpt=TPT_FREE_TAX, bmc=BMC_STORE,
               etsy70=True, gumroad_first10=True),
    # kits 64-65 (live 2026-12-22) — used by the kits.html sale bar and top-bar Gumroad link
    '64': dict(name='Sports Betting & Prediction Market Tax Tracker 2026 (90% Loss Cap)', price=12.90,
               payhip='https://payhip.com/b/ziJZt',
               etsy='https://korakitlab.etsy.com/listing/4645496143',
               gumroad='https://poloist28.gumroad.com/l/sports-betting-prediction-market-tax-tracker-2026-90-loss-cap',
               whop='https://whop.com/korakit-lab/sports-betting-prediction-market-tax-tracker-2026-90-loss-cap/',
               itch=ITCH_FREE, tpt=TPT_STORE, bmc=BMC_STORE,
               etsy70=True, gumroad_first10=True),
    '65': dict(name='Adoption Tax Credit Command Center 2026 (Form 8839)', price=14.90,
               payhip='https://payhip.com/b/rTmjQ',
               etsy='https://korakitlab.etsy.com/listing/4645490328',
               gumroad='https://poloist28.gumroad.com/l/adoption-tax-credit-command-center-2026-form-8839',
               whop='https://whop.com/korakit-lab/adoption-tax-credit-command-center-2026-form-8839/',
               itch=ITCH_FREE, tpt=TPT_STORE, bmc=BMC_STORE,
               etsy70=True, gumroad_first10=True),
}


# ----------------------------------------------------------------- helpers
def utm(url, source, campaign, content, term, medium='web'):
    p = urlsplit(url)
    q = dict(parse_qsl(p.query, keep_blank_values=True))
    q['utm_source'] = source
    q['utm_medium'] = medium
    q['utm_campaign'] = campaign
    q['utm_content'] = content
    q['utm_term'] = term
    return urlunsplit((p.scheme, p.netloc, p.path or '/', urlencode(list(q.items())), p.fragment))


def esc(u):
    return u.replace('&', '&amp;')


def money(v):
    return ('%.2f' % (round(v + 1e-9, 2)))


def A(url, campaign, content, term, label, source='korakit_calc', style=None):
    st = (' style="%s"' % style) if style else ''
    return ('<a href="%s" target="_blank" rel="noopener"%s>%s</a>'
            % (esc(utm(url, source, campaign, content, term)), st, label))


# ----------------------------------------------------------------- sale copy
def sale_copy(kit_id):
    """Return (label, price_html, target_url) for the 70% launch-sale kits."""
    k = KITS[kit_id]
    if kit_id in ('62', '63'):
        # Payhip auto sale LAUNCH70_WAVE2_DEC22 (70% off, no code) — FIRST10 is excluded
        # from these 9 sale kits; the code only applies on Gumroad here.
        p = k['price']
        label = 'Launch Sale: 70% Off &mdash; auto-applied at checkout, no code needed (ends Dec 27)'
        price = ('Payhip auto 70%% off: <s>$%s</s> &rarr; <b>$%s</b> (no code) &middot; '
                 'Gumroad <b>$%s</b> &middot; '
                 'Etsy 70%% launch price <b>$%s</b>'
                 % (money(p), money(p * 0.3), money(p * 0.3), money(p * 0.3)))
        return label, price, k['payhip']
    if kit_id == '55':
        label = 'Launch Sale: 70% Off &mdash; first 10 buyers (ends Dec 27)'
        price = ('Payhip Launch Special: <s>$11.90</s> &rarr; <b>$2.90</b> &middot; '
                 'Etsy <b>$3.57</b>')
        return label, price, k['payhip']
    if kit_id == '56':
        label = 'Launch Sale: 70% Off &mdash; $3.90 Launch Special, no code needed (ends Dec 27)'
        price = ('Payhip Launch Special: <s>$12.90</s> &rarr; <b>$3.90</b> (no code) &middot; '
                 'Gumroad <b>$3.87</b> &middot; '
                 'Etsy 70% launch price <b>$3.87</b>')
        return label, price, k['payhip']
    if k.get('payhip'):
        p = k['price']
        label = 'Launch Sale: 70% Off &mdash; code FIRST10 on Payhip (first 10 buyers, ends Dec 27)'
        price = ('Payhip code FIRST10: <s>$%s</s> &rarr; <b>$%s</b> &middot; '
                 'Etsy 20%% off through Dec 27: <b>$%s</b>' % (money(p), money(p * 0.3), money(p * 0.8)))
        return label, price, k['payhip']
    return None  # kits without a verified Payhip listing (20, 27, 03A) keep the Etsy 20% flag


# ----------------------------------------------------------------- top bar
def build_top_bar(campaign, term, prefix, kit_id):
    k = KITS[kit_id]
    c = 'top_launch_bar'
    def a(url, label):
        return A(url, campaign, c, term, label, style='color:#fcd34d;text-decoration:underline')
    featured_etsy = k['etsy'] if k.get('etsy70') else KITS['55']['etsy']
    gumroad_first10 = ((k['gumroad'] + '/FIRST10') if k.get('gumroad_first10')
                       else (KITS['64']['gumroad'] + '/FIRST10'))
    parts = [
        a(KITS['55']['payhip'], 'N°55 Personal Finance &amp; FIRE OS $2.90') + ' <span style="opacity:.75">(regular $11.90)</span>',
        a(KITS['56']['payhip'], 'N°56 Bookkeeping &amp; Tax OS $3.90') + ' <span style="opacity:.75">(regular $12.90)</span>',
        a(KITS['59']['payhip'], 'N°59 Reseller Inventory OS $3.90') + ' <span style="opacity:.75">(regular $11.90)</span>',
        a(KITS['62']['payhip'], 'N°62 W-2 Tips &amp; Overtime $2.97 (auto 70% off, no code)'),
        a(featured_etsy, 'Etsy'),
        a(gumroad_first10, 'Gumroad'),
        a(WHOP_STORE, 'Whop store &rarr;'),
    ]
    free = '<a href="%skits.html#free-starters" style="color:#fff;text-decoration:underline">Free starter sheets &rarr;</a>' % prefix
    return ('<div id="launch-special-bar" role="note" aria-label="Launch Sale" '
            'style="background:#0b0e14;color:#fff;text-align:center;'
            "font:600 13px/1.6 -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;"
            'padding:9px 14px;border-bottom:2px solid #f59e0b">'
            '🔥 <b>Launch Sale &mdash; 70% OFF, first 10 buyers (ends Dec 27):</b> '
            + ' &middot; '.join(parts) + ' &middot; ' + free + '</div>')


def build_funnel_line(kit_id, campaign, term, prefix, content, css_class):
    k = KITS[kit_id]
    def a(url, label):
        return A(url, campaign, content, term, label)
    items = []
    if k.get('payhip'):
        if k.get('payhip_special'):
            payhip_label = 'Payhip &mdash; $%s Launch Special' % money(k['payhip_special'])
        elif kit_id in ('62', '63'):
            payhip_label = 'Payhip'
        else:
            payhip_label = 'Payhip'
        items.append(a(k['payhip'], payhip_label))
    else:
        items.append(a(PAYHIP_STORE, 'Payhip store'))
    if k.get('gumroad'):
        g = k['gumroad'] + ('/FIRST10' if k.get('gumroad_first10') else '')
        items.append(a(g, 'Gumroad' if k.get('gumroad_first10') else 'Gumroad'))
    else:
        items.append(a(GUMROAD_STORE, 'Gumroad'))
    items.append(a(k.get('etsy') or ETSY_SHOP, 'Etsy' if k.get('etsy70') else 'Etsy'))
    items.append(a(k.get('whop') or WHOP_STORE, 'Whop'))
    items.append(a(k.get('itch') or ITCH_FREE, 'itch.io'))
    items.append(a(k.get('tpt') or TPT_STORE, 'Teachers Pay Teachers'))
    items.append(a(k.get('bmc') or BMC_STORE, 'Buy Me a Coffee'))
    hub = '<a href="%skits.html">all 23 free tools &amp; every kit &rarr;</a>' % prefix
    return ('<p class="%s" data-funnel="markets">Also on: %s &middot; %s</p>'
            % (css_class, ' &middot; '.join(items), hub))


# ----------------------------------------------------------------- page edit
RC_SALE_RE = re.compile(r'<a class="rc-sale[^"]*"[^>]*>.*?</a>', re.S)
RC_PRICE_RE = re.compile(r'<p class="rc-price[^"]*"[^>]*>.*?</p>', re.S)
SALE_FLAG_RE = re.compile(r'<a class="sale-flag[^"]*"[^>]*>.*?</a>', re.S)
CTA_PRICE_RE = re.compile(r'<p class="cta-sale-price[^"]*"[^>]*>.*?</p>', re.S)


def keep_attrs(tag, names=('data-kit', 'data-store')):
    out = ''
    for n in names:
        m = re.search(n + r'="([^"]*)"', tag)
        if m:
            out += ' %s="%s"' % (n, m.group(1))
    return out


def process_page(path, prefix):
    s = open(path, encoding='utf-8').read()
    orig = s
    m = re.search(r'utm_campaign=([a-z0-9_]+)', s)
    t = re.search(r'utm_term=([a-z0-9-]+)', s)
    kit = (re.search(r'<div class="rc-k">.*?N&deg;(\w+)', s, re.S)
           or re.search(r'<span class="num">.*?N&deg;(\w+)', s, re.S)
           or re.search(r'N&deg;(\w+)', s))
    if not (m and t and kit):
        return None
    campaign, term, kit_id = m.group(1), t.group(1), kit.group(1)
    if kit_id not in KITS:
        return None
    k = KITS[kit_id]

    # 1) top launch bar (every page)
    new_bar = build_top_bar(campaign, term, prefix, kit_id)
    s, nb = re.subn(r'<div id="launch-special-bar"[^>]*>.*?</div>', lambda mm: new_bar, s, count=1, flags=re.S)

    # 2) sale copy (rc-sale / rc-price / sale-flag / cta-sale-price)
    sc = sale_copy(kit_id)
    if sc is not None:
        label, price_html, target = sc
        def rep_rc_sale(mm):
            tag = mm.group(0)
            return ('<a class="rc-sale"%s href="%s" target="_blank" rel="noopener">%s &rarr;</a>'
                    % (keep_attrs(tag), esc(utm(target, 'korakit_calc', campaign, 'result_sale_flag', term)), label))
        s, n1 = RC_SALE_RE.subn(rep_rc_sale, s, count=1)
        s, n2 = RC_PRICE_RE.subn(lambda mm: '<p class="rc-price sale-only">%s</p>' % price_html, s, count=1)
        def rep_flag(mm):
            tag = mm.group(0)
            return ('<a class="sale-flag"%s href="%s" target="_blank" rel="noopener">%s</a>'
                    % (keep_attrs(tag), esc(utm(target, 'korakit_calc', campaign, 'guide_sale_flag', term)), label))
        s, n3 = SALE_FLAG_RE.subn(rep_flag, s, count=1)
        s, n4 = CTA_PRICE_RE.subn(lambda mm: '<p class="cta-sale-price sale-only">%s</p>' % price_html, s, count=1)

    # 3) funnel line right after #resCta block
    if 'data-funnel="markets"' not in s:
        i = s.find('id="resCta"')
        if i >= 0:
            j = s.find('<div class="stat-row">', i)
            if j < 0:
                j = s.find('</section>', i)
            blk = s[i:j]
            pos = blk.rfind('</p>')
            if pos > 0:
                ins = blk[:pos + 4] + '\n          ' + build_funnel_line(
                    kit_id, campaign, term, prefix, 'result_markets', 'rc-more') + blk[pos + 4:]
                s = s[:i] + ins + s[j:]

        # 4) funnel line in the guide CTA card (after <span class="url">…</span>)
        gi = s.find('<div class="cta cta-main">')
        if gi >= 0:
            gj = s.find('<div class="cta">', gi)
            if gj < 0:
                gj = s.find('</section>', gi)
            gblk = s[gi:gj]
            um = re.search(r'<span class="url">.*?</span>', gblk, re.S)
            if um:
                gpos = um.end()
                gins = (gblk[:gpos] + '\n          ' + build_funnel_line(
                    kit_id, campaign, term, prefix, 'guide_markets', 'alt-links') + gblk[gpos:])
                s = s[:gi] + gins + s[gj:]

    if s != orig and not DRY:
        open(path, 'w', encoding='utf-8').write(s)
    return (kit_id, campaign, term, s != orig)


# ----------------------------------------------------------------- kits.html
def process_kits():
    path = 'kits.html'
    s = open(path, encoding='utf-8').read()
    orig = s
    c = 'hub_catalog'
    term = 'kits'
    src = 'korakit_hub'

    def hu(url, content, label):
        return A(url, c, content, term, label, source=src)

    # ---- 1) sale bar
    pay = lambda i, label: hu(KITS[i]['payhip'], 'top_launch_bar', label)
    bar = (
        '    <div class="sale-bar" id="sale" role="note" aria-label="Launch Sale">\n'
        '      <span class="sale-tag">🔥 Launch Sale</span>\n'
        '      <span><b>70% OFF &mdash; first 10 buyers only, ends Dec 27:</b>\n'
        '        ' + pay('55', 'N°55 Personal Finance OS $2.90') + ' <small>(was $11.90)</small> &middot;\n'
        '        ' + pay('56', 'N°56 Bookkeeping &amp; Tax OS $3.90') + ' <small>(was $12.90)</small> &middot;\n'
        '        ' + pay('59', 'N°59 Reseller Inventory OS $3.90') + ' <small>(was $11.90)</small> &middot;\n'
        '        ' + pay('62', 'N°62 W-2 Tips Tracker $2.97') + ' &middot;\n'
        '        ' + pay('63', 'N°63 Education Freedom $3.87') + ' &middot;\n'
        '        ' + pay('64', 'N°64 Sports Betting Tax $3.87') + ' &middot;\n'
        '        ' + pay('65', 'N°65 Adoption Tax Credit $4.47') + ' &middot;\n'
        '        ' + hu(KITS['55']['etsy'], 'top_launch_bar', 'Etsy') + ' &middot;\n'
        '        ' + hu(KITS['64']['gumroad'] + '/FIRST10', 'top_launch_bar', 'Gumroad') + ' &middot;\n'
        '        ' + hu(WHOP_STORE, 'top_launch_bar', 'Whop store &rarr;') + '\n'
        '      </span>\n'
        '      <a href="#free-starters">Free starter sheets &rarr;</a>\n'
        '    </div>'
    )
    s, n = re.subn(r'    <div class="sale-bar" id="sale"[^>]*>.*?</div>', lambda mm: bar, s, count=1, flags=re.S)
    assert n == 1, 'sale-bar not found'

    # ---- 2) hero stats 4 -> 5 marketplaces
    old = '<span class="stat"><b>4</b> marketplaces</span>'
    assert old in s
    s = s.replace(old, '<span class="stat"><b>5</b> marketplaces</span>', 1)

    # ---- 3) hero CTA row: add Payhip + Whop
    old = ('<a class="btn btn-ghost" href="https://korakitlab.etsy.com/?utm_source=korakit_hub&amp;utm_medium=web'
           '&amp;utm_campaign=hub_catalog&amp;utm_content=hero_cta&amp;utm_term=kits" target="_blank" rel="noopener">'
           'Etsy shop &rarr;</a>\n      </div>')
    assert old in s, 'hero cta row tail not found'
    new = ('<a class="btn btn-ghost" href="https://korakitlab.etsy.com/?utm_source=korakit_hub&amp;utm_medium=web'
           '&amp;utm_campaign=hub_catalog&amp;utm_content=hero_cta&amp;utm_term=kits" target="_blank" rel="noopener">'
           'Etsy shop &rarr;</a>\n'
           '        ' + hu(PAYHIP_STORE, 'hero_cta', 'Payhip &mdash; code FIRST10 &rarr;') + '\n'
           '        ' + hu(WHOP_STORE, 'hero_cta', 'Whop store &rarr;') + '\n'
           '      </div>')
    # the anchors need the btn class
    new = new.replace('href="' + esc(utm(PAYHIP_STORE, src, c, 'hero_cta', term)) + '" target="_blank" rel="noopener">',
                      'class="btn btn-ghost" href="' + esc(utm(PAYHIP_STORE, src, c, 'hero_cta', term)) + '" target="_blank" rel="noopener">')
    new = new.replace('href="' + esc(utm(WHOP_STORE, src, c, 'hero_cta', term)) + '" target="_blank" rel="noopener">',
                      'class="btn btn-ghost" href="' + esc(utm(WHOP_STORE, src, c, 'hero_cta', term)) + '" target="_blank" rel="noopener">')
    s = s.replace(old, new, 1)

    # ---- 4) free-starters paragraph
    m = re.search(r'<section id="free-starters"[^>]*>\s*<h2>.*?</h2>\s*<p>.*?</p>', s, re.S)
    assert m, 'free-starters intro not found'
    intro = (
        '<section id="free-starters" class="free-box" aria-label="Free starter sheets">\n'
        '      <h2>🎁 Free starter sheets — $0, instant download</h2>\n'
        '      <p>Start with a free 2-tab Excel sheet, then upgrade at the Launch Sale price (first 10 buyers only, ends Dec 27 &mdash; '
        'code FIRST10 on Payhip &amp; Gumroad, Etsy sale FIRST10SALE70): '
        + pay('55', 'N°55 Personal Finance &amp; FIRE OS $2.90') + ' (regular $11.90) &middot; '
        + pay('56', 'N°56 Small Business Bookkeeping &amp; Tax OS $3.90') + ' (regular $12.90) &middot; '
        + pay('59', 'N°59 Reseller Inventory &amp; Flip Profit OS $3.90') + ' (regular $11.90) &middot; '
        + pay('62', 'N°62 W-2 Tips &amp; Overtime Tracker $2.97') + ' &middot; '
        + pay('63', 'N°63 Education Freedom Tax Credit $3.87') + ' &middot; '
        + pay('64', 'N°64 Sports Betting Tax Tracker $3.87') + ' &middot; '
        + pay('65', 'N°65 Adoption Tax Credit $4.47') + '.</p>'
    )
    s = s[:m.start()] + intro + s[m.end():]

    # ---- 5) Whop free starter cards in the free-starters grid
    anchor = ('<a class="sample-card" href="https://poloist28.gumroad.com/l/freelance-small-biz-quarterly-tax-estimator-free'
              '?utm_source=korakit_hub&amp;utm_medium=web&amp;utm_campaign=hub_catalog&amp;utm_content=free_starter_card&amp;utm_term=kits"'
              ' target="_blank" rel="noopener" style="text-decoration:none;display:block"><strong>Free Starter 2 — Quarterly Tax Estimator (Gumroad) &rarr;</strong>'
              'Same free 2-tab sheet &middot; name-your-price $0</a>')
    assert anchor in s, 'free starter gumroad card 2 not found'
    whop_cards = (
        '\n        <a class="sample-card" href="' + esc(utm('https://whop.com/korakit-lab/products/2026-monthly-budget-net-worth-snapshot-free-starter-sheet/',
            src, c, 'free_starter_card', term)) + '" target="_blank" rel="noopener" style="text-decoration:none;display:block">'
        '<strong>Free Starter 1 — Monthly Budget &amp; Net Worth Snapshot (Whop) &rarr;</strong>Same $0 2-tab Excel sheet &middot; instant download via Whop</a>\n'
        '        <a class="sample-card" href="' + esc(utm('https://whop.com/korakit-lab/products/2026-freelance-small-biz-quarterly-tax-estimator-free-starter-sheet/',
            src, c, 'free_starter_card', term)) + '" target="_blank" rel="noopener" style="text-decoration:none;display:block">'
        '<strong>Free Starter 2 — Quarterly Tax Estimator (Whop) &rarr;</strong>Same $0 2-tab Excel sheet &middot; instant download via Whop</a>'
    )
    s = s.replace(anchor, anchor + whop_cards, 1)

    # ---- 6) Where to buy section (5 core stores + 3 open marketplaces)
    si = s.find('<section id="stores">')
    sj = s.find('</section>', si)
    assert si > 0 and sj > si
    def store_card(url, title, url_txt, meta, content):
        return ('      <a class="store" href="' + esc(utm(url, src, c, content, term)) + '" target="_blank" rel="noopener">\n'
                '        <strong>' + title + '</strong>\n'
                '        <span class="store-url">' + url_txt + '</span>\n'
                '        <span class="store-meta">' + meta + '</span>\n'
                '      </a>\n')
    stores_new = (
        '<section id="stores">\n'
        '      <div class="section-title">\n'
        '        <h2>Where to buy</h2>\n'
        '        <span>Same price, same files, five checkouts</span>\n'
        '      </div>\n'
        '      <p class="section-note">Buy from whichever account you already use. Each store has its own card, PayPal and tax handling. '
        'The 70% Launch Sale runs through Dec 27: code <b>FIRST10</b> on Payhip &amp; Gumroad, Etsy sale FIRST10SALE70.</p>\n'
        '      <div class="stores">\n'
        + store_card(ETSY_SHOP, 'Etsy', 'korakitlab.etsy.com',
                     '63 active listings &middot; 70% sale FIRST10SALE70 on 9 top kits &middot; 20% shop-wide through Dec 27', 'store_card')
        + store_card(GUMROAD_STORE, 'Gumroad', 'poloist28.gumroad.com',
                     '45 active listings &middot; code FIRST10 = 70% off top kits &middot; Card, PayPal, Apple Pay', 'store_card')
        + store_card(PAYHIP_STORE, 'Payhip', 'payhip.com/KoraKitLab',
                     '67 active listings &middot; code FIRST10 = 70% off (first 10 buyers) &middot; PayPal &middot; EU/UK VAT handled', 'store_card')
        + store_card(KOFI_SHOP, 'Ko-fi', 'ko-fi.com/korakitlab',
                     '65 active listings &middot; Fastest single-file checkout', 'store_card')
        + store_card(WHOP_STORE, 'Whop', 'whop.com/korakit-lab',
                     '19 listings &middot; 55·56·57·58·42·62·63·64·65 OS + bundles &middot; instant download via Whop Files', 'store_card')
        + '      </div>\n'
        '      <div class="section-title" style="margin-top:22px">\n'
        '        <h2>Also on open marketplaces</h2>\n'
        '        <span>Newer shops &middot; every visit and download helps them rank</span>\n'
        '      </div>\n'
        '      <div class="stores">\n'
        + store_card(ITCH_FREE, 'itch.io', 'korakitlab.itch.io',
                     '9 listings &middot; free Business Calculators hub + 8 OS kits &middot; pay-what-you-want', 'open_market_card')
        + store_card(TPT_STORE, 'Teachers Pay Teachers', 'teacherspayteachers.com/store/korakit-lab',
                     '6 listings &middot; free Quarterly Tax Estimator + Personal Finance, Bookkeeping, Wedding &amp; YouTube kits for teachers', 'open_market_card')
        + store_card(BMC_STORE, 'Buy Me a Coffee', 'buymeacoffee.com/korakitlab',
                     '7 listings &middot; Personal Finance, Bookkeeping, STR, Import, TikTok Shop, Wedding &amp; Renovation OS', 'open_market_card')
        + '      </div>\n'
        '      <p class="section-note">Free samples on the open marketplaces: '
        + hu(ITCH_FREE, 'open_market_card', 'itch.io free Business Calculators hub') + ' &middot; '
        + hu(TPT_FREE_TAX, 'open_market_card', 'TpT free 2026 Quarterly Tax Estimator') + ' &middot; '
        + hu(BMC_STORE, 'open_market_card', 'Buy Me a Coffee shop') + '</p>\n'
        '      <p class="section-note" id="store-counts">Live listings by store as of 2026-12-22: Etsy 63 &middot; Payhip 67 &middot; Ko-fi 65 '
        '&middot; Gumroad 45 &middot; Whop 19 &middot; Polar 21 &middot; Teachers Pay Teachers 6 &middot; itch.io 9 &middot; Buy Me a Coffee 7 '
        '&middot; Amazon KDP 2 (in review). Products: kits 55&ndash;65 plus bundles, free starters and 3 Chrome extensions. '
        'The 70% Launch Sale (code FIRST10 on Payhip &amp; Gumroad, Etsy FIRST10SALE70) runs through Dec 27.</p>\n'
        '    </section>'
    )
    s = s[:si] + stores_new + s[sj + len('</section>'):]

    # ---- 7) FAQ: marketplace answer + new open-marketplaces question
    old_faq = ('<p>The same kit is priced the same across stores; pick the one you already have an account with. Etsy adds local tax at checkout, '
               'Gumroad and Payhip accept cards and PayPal, and Ko-fi is the fastest for a single file.</p>')
    assert old_faq in s, 'faq marketplace answer not found'
    new_faq = ('<p>The same kit is priced the same across stores; pick the one you already have an account with. Etsy adds local tax at checkout, '
               'Gumroad and Payhip accept cards and PayPal, Whop delivers the files through its Files app, and Ko-fi is the fastest for a single file. '
               'During the Launch Sale (through Dec 27) use code <b>FIRST10</b> for 70% off on Payhip and Gumroad; the Etsy (FIRST10SALE70) '
               'applies automatically to the top kits.</p>')
    s = s.replace(old_faq, new_faq, 1)
    faq_close = '      <details>\n        <summary>Is there anything free to try first?</summary>'
    assert faq_close in s
    new_q = ('      <details>\n        <summary>Where else can I find KoraKit Lab?</summary>\n'
             '        <p>We are also on the newer open marketplaces: '
             + hu(ITCH_FREE, 'faq_store_link', 'itch.io (free Business Calculators hub + 8 OS kits)') + ', '
             + hu(TPT_STORE, 'faq_store_link', 'Teachers Pay Teachers (6 classroom-friendly listings)') + ' and '
             + hu(BMC_STORE, 'faq_store_link', 'Buy Me a Coffee (7 OS kits)') + '. Same files, same price &mdash; buying there helps these new shops rank.</p>\n'
             '      </details>\n')
    s = s.replace(faq_close, new_q + faq_close, 1)

    # ---- 8) JSON-LD sameAs
    old_same = ('  "sameAs": [\n    "https://korakitlab.etsy.com",\n    "https://poloist28.gumroad.com",\n'
                '    "https://payhip.com/KoraKitLab",\n    "https://ko-fi.com/korakitlab/shop"\n  ]')
    assert old_same in s, 'kits sameAs not found'
    s = s.replace(old_same,
        '  "sameAs": [\n    "https://korakitlab.etsy.com",\n    "https://poloist28.gumroad.com",\n'
        '    "https://payhip.com/KoraKitLab",\n    "https://ko-fi.com/korakitlab/shop",\n'
        '    "https://whop.com/korakit-lab/",\n    "https://korakitlab.itch.io/",\n'
        '    "https://www.teacherspayteachers.com/store/korakit-lab",\n    "https://buymeacoffee.com/korakitlab"\n  ]', 1)

    # ---- 9) footer links
    old_foot = ('        <a href="https://ko-fi.com/korakitlab/shop?utm_source=korakit_hub&amp;utm_medium=web&amp;utm_campaign=hub_catalog'
                '&amp;utm_content=footer_link&amp;utm_term=kits" target="_blank" rel="noopener">Ko-fi</a> &middot;')
    assert old_foot in s, 'footer kofi not found'
    new_foot = old_foot + ('\n        ' + hu(WHOP_STORE, 'footer_link', 'Whop') + ' &middot;\n'
                           '        ' + hu(ITCH_FREE, 'footer_link', 'itch.io') + ' &middot;\n'
                           '        ' + hu(TPT_STORE, 'footer_link', 'Teachers Pay Teachers') + ' &middot;\n'
                           '        ' + hu(BMC_STORE, 'footer_link', 'Buy Me a Coffee') + ' &middot;')
    s = s.replace(old_foot, new_foot, 1)

    if s != orig and not DRY:
        open(path, 'w', encoding='utf-8').write(s)
    return s != orig


# ----------------------------------------------------------------- index.html
def process_index():
    path = 'index.html'
    s = open(path, encoding='utf-8').read()
    orig = s
    c = 'home_feedgrid'
    term = 'home'
    src = 'korakit_home'

    def hh(url, content, label):
        return A(url, c, content, term, label, source=src)

    # 1) sameAs
    old_same = ('    "sameAs": [\n      "https://korakitlab.etsy.com",\n      "https://poloist28.gumroad.com",\n'
                '      "https://payhip.com/KoraKitLab",\n      "https://ko-fi.com/korakitlab/shop"\n    ]')
    assert old_same in s, 'index sameAs not found'
    s = s.replace(old_same,
        '    "sameAs": [\n      "https://korakitlab.etsy.com",\n      "https://poloist28.gumroad.com",\n'
        '      "https://payhip.com/KoraKitLab",\n      "https://ko-fi.com/korakitlab/shop",\n'
        '      "https://whop.com/korakit-lab/",\n      "https://korakitlab.itch.io/",\n'
        '      "https://www.teacherspayteachers.com/store/korakit-lab",\n      "https://buymeacoffee.com/korakitlab"\n    ]', 1)

    # 2) footer KoraKit strip: 70% launch sale line + open market line
    marker = '    <p class="foot-kit-links">\n      <a href="https://poloist28.gumroad.com/l/etsy-true-profit-2026'
    assert marker in s, 'foot-kit-links marker not found'
    deal = (
        '    <p class="foot-kit-links foot-kit-deal">\n'
        '      🔥 <b>KoraKit Lab kits — instant download at regular price:</b>\n'
        '      ' + hh(KITS['55']['payhip'], 'home_cta', 'Payhip N°55 $2.90') + '\n'
        '      ' + hh(KITS['56']['payhip'], 'home_cta', 'N°56 $3.90') + '\n'
        '      ' + hh(KITS['59']['payhip'], 'home_cta', 'N°59 $3.90') + '\n'
        '      ' + hh(KITS['62']['payhip'], 'home_cta', 'N°62 $2.97 (auto 70% off)') + '\n'
        '      ' + hh(KITS['55']['etsy'], 'home_cta', 'Etsy') + '\n'
        '      ' + hh(KITS['64']['gumroad'] + '/FIRST10', 'home_cta', 'Gumroad') + '\n'
        '      ' + hh(WHOP_STORE, 'home_cta', 'Whop store →') + '\n'
        '    </p>\n'
        '    <p class="foot-kit-links foot-kit-open">\n'
        '      Also on open marketplaces:\n'
        '      ' + hh(ITCH_FREE, 'home_open_markets', 'itch.io') + '\n'
        '      ' + hh(TPT_FREE_TAX, 'home_open_markets', 'Teachers Pay Teachers (free tax sheet)') + '\n'
        '      ' + hh(BMC_STORE, 'home_open_markets', 'Buy Me a Coffee') + '\n'
        '    </p>\n'
    )
    s = s.replace(marker, deal + marker, 1)

    if s != orig and not DRY:
        open(path, 'w', encoding='utf-8').write(s)
    return s != orig


def main():
    files = []
    for f in sorted(os.listdir('.')):
        if f.endswith('-calculator.html'):
            files.append((f, './'))
    for fam in ('states', 'states-mortgage', 'states-airbnb', 'states-renovation'):
        for f in sorted(os.listdir(fam)):
            if f.endswith('.html'):
                files.append((fam + '/' + f, '../'))

    from collections import Counter
    by_kit = Counter()
    touched = 0
    skipped = []
    for f, prefix in files:
        r = process_page(f, prefix)
        if r is None:
            skipped.append(f)
            continue
        by_kit[r[0]] += 1
        if r[3]:
            touched += 1
    print('pages:', len(files), 'touched:', touched, 'skipped:', len(skipped), skipped[:10])
    print('by kit:', dict(by_kit))

    k = process_kits()
    i = process_index()
    print('kits.html changed:', k, '| index.html changed:', i)
    if DRY:
        print('(dry run — nothing written)')


if __name__ == '__main__':
    main()
