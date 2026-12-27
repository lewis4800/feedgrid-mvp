#!/usr/bin/env python3
"""
KoraKit Lab — rebalance state pSEO marketplace CTAs (2026-12-22).

Before this pass the 204 state pages + 4 state hubs carried ~15 Payhip links
per page (launch bar, result CTA, guide main CTA, FAQ) — Etsy / Gumroad /
Whop / itch.io were only secondary. This pass rotates the PRIMARY market per
state page across

    Etsy · Gumroad · Whop · Payhip · itch.io (Winter Sale 70%)

so each market is the lead CTA on ~1/5 of the 208 pages, while every marketplace
still appears once in the "Also on" funnel lines. All marketplace anchors keep
the repo's 5-part UTM (utm_source=korakit_calc · utm_medium=web · campaign ·
content · term) — only utm_content names the placement as before.

Set → rotation offset: states 0 · states-airbnb 2 · states-mortgage 4 ·
states-renovation 1, so the four pages of the same state never share a primary.

Run from the repository root:   python3 tools/rebalance_pseo_markets.py [--dry]
"""

import os
import re
import sys
from urllib.parse import urlsplit, parse_qs, parse_qsl, urlencode, urlunsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
DRY = '--dry' in sys.argv

ORDER = ['etsy', 'gumroad', 'whop', 'payhip', 'itch']
MNAME = {'etsy': 'Etsy', 'gumroad': 'Gumroad', 'whop': 'Whop',
         'payhip': 'Payhip', 'itch': 'itch.io', 'tpt': 'Teachers Pay Teachers',
         'bmc': 'Buy Me a Coffee', 'kofi': 'Ko-fi'}
ITCH_SALE = 'https://itch.io/s/245424/winter-sale-2026'

SETS = [
    ('states', 0),
    ('states-airbnb', 2),
    ('states-mortgage', 4),
    ('states-renovation', 1),
]

# --------------------------------------------------------------------------- #
# Kit data — verified on the live listings 2026-12-22:
#   Etsy 70% launch sale FIRST10SALE70 (55·56·59·60·61·62·63·64·65) · Etsy shop 20%
#   Gumroad FIRST10 (56·59·60·61·62·63·64·65) · Whop regular (all four)
#   Payhip Launch Special (55 $2.90 · 56 $3.90) / FIRST10 (42 $3.27 · 58 $3.57)
#   itch.io Winter Sale 2026 70% (42 on sale $3.27; other kits not listed → sale page)
# --------------------------------------------------------------------------- #
DEALS = {
    '56': dict(
        num='56',
        name='Small Business Bookkeeping, Cash Flow &amp; Quarterly Tax OS',
        short='Small Business OS',
        regular=12.90,
        m={
            'etsy': dict(price=3.87,
                         flag='Etsy 70% Launch Sale &mdash; $3.87, auto-applied (ends Dec 27)',
                         price_html='Etsy 70% launch price: <s>$12.90</s> &rarr; <b>$3.87</b> (applied automatically, no code)',
                         kprice='$3.87 Etsy 70% launch sale (was $12.90)',
                         num_word='$3.87 Etsy 70% sale',
                         bar='Etsy 70%: N&deg;56 $3.87',
                         funnel='Etsy 70% sale',
                         short_price='$3.87'),
            'gumroad': dict(price=3.87,
                            flag='Gumroad Launch Sale: code FIRST10 &mdash; $3.87 (first 10 buyers, ends Dec 27)',
                            price_html='Gumroad code FIRST10: <s>$12.90</s> &rarr; <b>$3.87</b> (first 10 buyers)',
                            kprice='$3.87 Gumroad FIRST10 (was $12.90)',
                            num_word='$3.87 Gumroad FIRST10',
                            bar='Gumroad /FIRST10: N&deg;56 $3.87',
                            funnel='Gumroad /FIRST10',
                            short_price='$3.87'),
            'whop': dict(price=12.90,
                         flag='Whop &mdash; $12.90 instant download (regular price; same 9-tab Excel + PDF)',
                         price_html='Whop: <b>$12.90</b> (regular price &middot; instant download)',
                         kprice='$12.90 regular (Whop)',
                         num_word='$12.90 regular',
                         bar='Whop (regular): N&deg;56 $12.90',
                         funnel='Whop',
                         short_price='$12.90'),
            'payhip': dict(price=3.90,
                           flag='Payhip Launch Special &mdash; $3.90 (was $12.90, ends Dec 27)',
                           price_html='Payhip Launch Special: <s>$12.90</s> &rarr; <b>$3.90</b>',
                           kprice='$3.90 Launch Special (was $12.90)',
                           num_word='$3.90 Launch Special',
                           bar='Payhip: N&deg;56 $3.90',
                           funnel='Payhip &mdash; $3.90 Launch Special',
                           short_price='$3.90'),
            'itch': None,
        }),
    '42': dict(
        num='42',
        name='Short-Term Rental Tax, Cost Segregation &amp; Schedule E OS',
        short='STR Tax OS',
        regular=10.90,
        m={
            'etsy': dict(price=8.72,
                         flag='Etsy 20% off through Dec 27 &mdash; $8.72',
                         price_html='Etsy 20% off through Dec 27: <s>$10.90</s> &rarr; <b>$8.72</b>',
                         kprice='$8.72 Etsy 20% sale (was $10.90)',
                         num_word='$8.72 Etsy 20% sale',
                         bar='Etsy 20%: N&deg;42 $8.72',
                         funnel='Etsy 20% sale',
                         short_price='$8.72'),
            'gumroad': dict(price=10.90,
                            flag='Gumroad &mdash; $10.90 (regular price)',
                            price_html='Gumroad: <b>$10.90</b> (regular price &middot; instant download)',
                            kprice='$10.90 regular (Gumroad)',
                            num_word='$10.90 regular',
                            bar='Gumroad (regular): N&deg;42 $10.90',
                            funnel='Gumroad',
                            short_price='$10.90'),
            'whop': dict(price=10.90,
                         flag='Whop &mdash; $10.90 instant download (regular price)',
                         price_html='Whop: <b>$10.90</b> (regular price &middot; instant download)',
                         kprice='$10.90 regular (Whop)',
                         num_word='$10.90 regular',
                         bar='Whop (regular): N&deg;42 $10.90',
                         funnel='Whop',
                         short_price='$10.90'),
            'payhip': dict(price=3.27,
                           flag='Payhip Launch Sale: code FIRST10 &mdash; $3.27 (first 10 buyers, ends Dec 27)',
                           price_html='Payhip code FIRST10: <s>$10.90</s> &rarr; <b>$3.27</b> (first 10 buyers)',
                           kprice='$3.27 Payhip FIRST10 (was $10.90)',
                           num_word='$3.27 Payhip FIRST10',
                           bar='Payhip /FIRST10: N&deg;42 $3.27',
                           funnel='Payhip (code FIRST10)',
                           short_price='$3.27'),
            'itch': dict(price=3.27,
                         flag='itch.io Winter Sale 2026 &mdash; 70% off, $3.27 (ends Jan 5)',
                         price_html='itch.io Winter Sale 2026: <s>$10.90</s> &rarr; <b>$3.27</b> (70% off, ends Jan 5)',
                         kprice='$3.27 itch.io Winter Sale 70% (was $10.90)',
                         num_word='$3.27 Winter Sale 70%',
                         bar='itch.io Winter Sale: N&deg;42 $3.27',
                         funnel='itch.io Winter Sale 70%',
                         short_price='$3.27'),
        }),
    '55': dict(
        num='55',
        name='Personal Finance, Net Worth, Debt Snowball &amp; FIRE OS',
        short='Personal Finance OS',
        regular=11.90,
        m={
            'etsy': dict(price=3.57,
                         flag='Etsy 70% Launch Sale &mdash; $3.57, auto-applied (ends Dec 27)',
                         price_html='Etsy 70% launch price: <s>$11.90</s> &rarr; <b>$3.57</b> (applied automatically, no code)',
                         kprice='$3.57 Etsy 70% launch sale (was $11.90)',
                         num_word='$3.57 Etsy 70% sale',
                         bar='Etsy 70%: N&deg;55 $3.57',
                         funnel='Etsy 70% sale',
                         short_price='$3.57'),
            'gumroad': dict(price=11.90,
                            flag='Gumroad &mdash; $11.90 (regular price)',
                            price_html='Gumroad: <b>$11.90</b> (regular price &middot; instant download)',
                            kprice='$11.90 regular (Gumroad)',
                            num_word='$11.90 regular',
                            bar='Gumroad (regular): N&deg;55 $11.90',
                            funnel='Gumroad',
                            short_price='$11.90'),
            'whop': dict(price=11.90,
                         flag='Whop &mdash; $11.90 instant download (regular price)',
                         price_html='Whop: <b>$11.90</b> (regular price &middot; instant download)',
                         kprice='$11.90 regular (Whop)',
                         num_word='$11.90 regular',
                         bar='Whop (regular): N&deg;55 $11.90',
                         funnel='Whop',
                         short_price='$11.90'),
            'payhip': dict(price=2.90,
                           flag='Payhip Launch Special &mdash; $2.90 (was $11.90, ends Dec 27)',
                           price_html='Payhip Launch Special: <s>$11.90</s> &rarr; <b>$2.90</b>',
                           kprice='$2.90 Launch Special (was $11.90)',
                           num_word='$2.90 Launch Special',
                           bar='Payhip: N&deg;55 $2.90',
                           funnel='Payhip &mdash; $2.90 Launch Special',
                           short_price='$2.90'),
            'itch': None,
        }),
    '58': dict(
        num='58',
        name='Home Renovation, Contractor Bid Comparison &amp; Room-by-Room Budget OS',
        short='Renovation OS',
        regular=11.90,
        m={
            'etsy': dict(price=9.52,
                         flag='Etsy 20% off through Dec 27 &mdash; $9.52',
                         price_html='Etsy 20% off through Dec 27: <s>$11.90</s> &rarr; <b>$9.52</b>',
                         kprice='$9.52 Etsy 20% sale (was $11.90)',
                         num_word='$9.52 Etsy 20% sale',
                         bar='Etsy 20%: N&deg;58 $9.52',
                         funnel='Etsy 20% sale',
                         short_price='$9.52'),
            'gumroad': dict(price=11.90,
                            flag='Gumroad &mdash; $11.90 (regular price)',
                            price_html='Gumroad: <b>$11.90</b> (regular price &middot; instant download)',
                            kprice='$11.90 regular (Gumroad)',
                            num_word='$11.90 regular',
                            bar='Gumroad (regular): N&deg;58 $11.90',
                            funnel='Gumroad',
                            short_price='$11.90'),
            'whop': dict(price=11.90,
                         flag='Whop &mdash; $11.90 instant download (regular price)',
                         price_html='Whop: <b>$11.90</b> (regular price &middot; instant download)',
                         kprice='$11.90 regular (Whop)',
                         num_word='$11.90 regular',
                         bar='Whop (regular): N&deg;58 $11.90',
                         funnel='Whop',
                         short_price='$11.90'),
            'payhip': dict(price=3.57,
                           flag='Payhip Launch Sale: code FIRST10 &mdash; $3.57 (first 10 buyers, ends Dec 27)',
                           price_html='Payhip code FIRST10: <s>$11.90</s> &rarr; <b>$3.57</b> (first 10 buyers)',
                           kprice='$3.57 Payhip FIRST10 (was $11.90)',
                           num_word='$3.57 Payhip FIRST10',
                           bar='Payhip /FIRST10: N&deg;58 $3.57',
                           funnel='Payhip (code FIRST10)',
                           short_price='$3.57'),
            'itch': None,
        }),
}

# kit 55 links for the LLC-vs-S-Corp cross-sell card (from apply_funnel_boost KITS)
KIT55_URLS = {
    'payhip': 'https://payhip.com/b/bHxUR',
    'etsy': 'https://korakitlab.etsy.com/listing/4644030847',
    'gumroad': 'https://poloist28.gumroad.com/l/personal-finance-net-worth-debt-snowball-fire-os-2026',
    'whop': 'https://whop.com/korakit-lab/products/personal-finance-net-worth-fire-os-2026/',
}

# generic itch.io link for sets whose featured kit is not listed on itch.io
ITCH_GENERIC = dict(
    flag='itch.io Winter Sale 2026 &mdash; 70% off 8 other KoraKit kits (ends Jan 5)',
    price_html='itch.io Winter Sale 2026: 8 other KoraKit kits 70% off (<b>$5.97&ndash;$7.47</b> &middot; ends Jan 5)',
    kprice='itch.io Winter Sale &mdash; 8 other kits 70% off',
    num_word='itch.io Winter Sale 70% (8 kits)',
    bar='itch.io Winter Sale 70% &rarr;',
    funnel='itch.io Winter Sale 70%',
    short_price=None,
)


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def rotate(seq, k):
    k %= len(seq)
    return list(seq[k:]) + list(seq[:k])


def esc_amp(u):
    return u.replace('&', '&amp;')


def get_utm(s):
    m = re.search(r'href="(https?://[^"]*utm_source=korakit_calc[^"]*)"', s)
    if not m:
        raise ValueError('no UTM anchor found')
    q = parse_qs(urlsplit(m.group(1).replace('&amp;', '&')).query)
    return {'utm_source': q['utm_source'][0], 'utm_medium': q['utm_medium'][0],
            'utm_campaign': q['utm_campaign'][0], 'utm_term': q['utm_term'][0]}


def mkurl(base, utm, content):
    p = urlsplit(base)
    q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not k.startswith('utm_')]
    q += [('utm_source', utm['utm_source']), ('utm_medium', utm['utm_medium']),
          ('utm_campaign', utm['utm_campaign']), ('utm_content', content),
          ('utm_term', utm['utm_term'])]
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(q), ''))


def anchor(base, utm, content, label, style=None, attrs=''):
    st = (' style="%s"' % style) if style else ''
    return ('<a href="%s" target="_blank" rel="noopener"%s%s>%s</a>'
            % (esc_amp(mkurl(base, utm, content)), attrs, st, label))


def classify(url):
    host = urlsplit(url).netloc.lower()
    if 'payhip.com' in host:
        return 'payhip'
    if 'gumroad.com' in host:
        return 'gumroad'
    if 'etsy.com' in host:
        return 'etsy'
    if 'whop.com' in host:
        return 'whop'
    if 'itch.io' in host:
        return 'itch'
    if 'teacherspayteachers.com' in host:
        return 'tpt'
    if 'buymeacoffee.com' in host:
        return 'bmc'
    if 'ko-fi.com' in host:
        return 'kofi'
    return None


def parse_funnel(html):
    """Map market key -> base URL (UTM stripped, other params kept e.g. ?extra=)
    for the marketplace anchors in a funnel line. Returns (bases, hub_anchor_html)."""
    bases, hub = {}, None
    for m in re.finditer(r'<a href="([^"]+)"[^>]*>(.*?)</a>', html, re.S):
        raw = m.group(1).replace('&amp;', '&')
        if raw.startswith('http'):
            k = classify(raw)
            if k:
                p = urlsplit(raw)
                keep = [(key, val) for key, val in parse_qsl(p.query, keep_blank_values=True)
                        if not key.startswith('utm_')]
                bases[k] = urlunsplit((p.scheme, p.netloc, p.path, urlencode(keep), ''))
        elif 'kits.html' in raw:
            hub = m.group(0)
    return bases, hub


def display_url(url):
    p = urlsplit(url)
    host = p.netloc.replace('www.', '')
    if 'etsy.com' in host:
        return host + p.path
    if 'gumroad.com' in host:
        path = p.path
        suffix = ''
        if path.endswith('/FIRST10'):
            path = path[:-len('/FIRST10')]
            suffix = ' /FIRST10'
        seg = path.rstrip('/').split('/')[-1]
        return host + '/l/' + seg + suffix
    if 'payhip.com' in host:
        return host + p.path
    if 'whop.com' in host:
        return host + '/korakit-lab'
    if 'itch.io' in host:
        return host + p.path
    return host + p.path


def deal(kit, mk):
    d = DEALS[kit]['m'].get(mk)
    return d if d is not None else (None if mk == 'itch' else None)


def market_url(kit, mk, bases):
    if mk == 'itch' and DEALS[kit]['m'].get('itch') is None:
        return ITCH_SALE
    return bases[mk]


def market_info(kit, mk):
    """Return the deal dict for (kit, mk), with ITCH_GENERIC for kits not on itch."""
    if mk == 'tpt':
        return dict(funnel='Teachers Pay Teachers')
    if mk == 'bmc':
        return dict(funnel='Buy Me a Coffee')
    d = DEALS[kit]['m'].get(mk)
    if mk == 'itch' and d is None:
        return ITCH_GENERIC
    return d


def result_btn_text(kit, mk):
    info = market_info(kit, mk)
    short = DEALS[kit]['short']
    if info['short_price'] is None:
        return "See KoraKit Lab's itch.io Winter Sale &mdash; 70% off 8 other kits (ends Jan 5)"
    return 'Get the full %s on %s &mdash; %s' % (short, MNAME[mk], info['short_price'])


def guide_btn_text(kit, mk):
    info = market_info(kit, mk)
    if info['short_price'] is None:
        return 'See the itch.io Winter Sale &mdash; 70% off 8 other kits (ends Jan 5)'
    return 'Get the workbook on %s &mdash; %s' % (MNAME[mk], info['short_price'])


def funnel_label(kit, mk):
    return market_info(kit, mk)['funnel']


def build_funnel(kit, order_all, bases, utm, content, css, hub_anchor, extra_attr=''):
    """`Also on: ... · hub` line with the primary market first."""
    parts = []
    for mk in order_all:
        if mk == 'itch':
            base = market_url(kit, mk, bases)
            parts.append(anchor(base, utm, content, funnel_label(kit, mk)))
        else:
            parts.append(anchor(bases[mk], utm, content, funnel_label(kit, mk)))  # etsy/gumroad/whop/payhip/tpt/bmc
    if hub_anchor:
        parts.append(hub_anchor)
    return '<p class="%s"%s>Also on: %s</p>' % (css, extra_attr, ' &middot; '.join(parts))


def build_bar(kit, page_order, bases, utm, kits_prefix):
    items = []
    for mk in page_order:
        base = market_url(kit, mk, bases)
        label = market_info(kit, mk)['bar']
        items.append(anchor(base, utm, 'top_launch_bar', label,
                            style='color:#fcd34d;text-decoration:underline'))
    more = ('<a href="%skits.html#sale" style="color:#fcd34d;text-decoration:underline">'
            'all launch deals &rarr;</a>' % kits_prefix)
    free = ('<a href="%skits.html#free-starters" style="color:#fff;text-decoration:underline">'
            'Free starter sheets &rarr;</a>' % kits_prefix)
    return ('<div id="launch-special-bar" role="note" aria-label="Launch Sale" '
            'style="background:#0b0e14;color:#fff;text-align:center;'
            "font:600 13px/1.6 -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;"
            'padding:9px 14px;border-bottom:2px solid #f59e0b">'
            '\U0001f525 <b>Launch Sale &mdash; 70% OFF at Payhip &middot; Etsy &middot; Gumroad '
            '(ends Dec 27) &middot; itch.io Winter Sale 70% (ends Jan 5):</b> '
            + ' &middot; '.join(items) + ' &middot; ' + more + ' &middot; ' + free + '</div>')


def build_also_pair(kit, page_order, bases, utm, content):
    """Two secondary markets after the primary (for the rc-more / alt-links line)."""
    sec = [mk for mk in page_order[1:] if mk in MNAME][:2]
    out = []
    for mk in sec:
        base = market_url(kit, mk, bases)
        info = market_info(kit, mk)
        if mk == 'itch' and 'short_price' not in info:
            label = 'itch.io Winter Sale 70%'
        elif info.get('short_price'):
            label = '%s &mdash; %s' % (MNAME[mk], info['short_price'])
        else:
            label = MNAME[mk]
        out.append((mk, anchor(base, utm, content, label)))
    return out


# --------------------------------------------------------------------------- #
# page edit
# --------------------------------------------------------------------------- #
RC_SALE_RE = re.compile(r'<a class="rc-sale"[^>]*>.*?</a>', re.S)
RC_PRICE_RE = re.compile(r'<p class="rc-price[^"]*"[^>]*>.*?</p>', re.S)
RC_K_RE = re.compile(r'<div class="rc-k">.*?</div>', re.S)
RC_BTN_RE = re.compile(r'<a class="rc-btn"[^>]*>.*?</a>', re.S)
RC_MORE_PLAIN_RE = re.compile(r'<p class="rc-more">.*?</p>', re.S)
RESULT_FUNNEL_RE = re.compile(r'<p class="rc-more" data-funnel="markets">.*?</p>', re.S)


def process_page(path, idx, set_off):
    s = open(path, encoding='utf-8').read()
    orig = s

    # featured kit id
    m = re.search(r'<div class="rc-k">N&deg;(\w+)', s) or re.search(r'N&deg;(\d+)', s)
    kit = m.group(1)
    if kit not in DEALS:
        return None

    utm = get_utm(s)
    # funnel line (result_markets first; on hubs only guide_markets exists)
    fm = (re.search(r'<p class="rc-more" data-funnel="markets">(.*?)</p>', s, re.S)
          or re.search(r'<p class="alt-links" data-funnel="markets">(.*?)</p>', s, re.S))
    if not fm:
        return None
    bases, hub_anchor = parse_funnel(fm.group(1))

    # kits.html prefix on this page ("" for root, "../" for states/*)
    mk_ = re.search(r'href="((?:\.\./)?)kits\.html#free-starters"', s)
    kits_prefix = mk_.group(1) if mk_ else '../'

    # make sure every target market base exists
    for mk in ORDER:
        if mk == 'itch':
            continue
        if mk not in bases:
            return None
    full_order = rotate(ORDER, (idx + set_off) % 5)
    primary = full_order[0]

    # ---- 1) launch bar (every page)
    new_bar = build_bar(kit, full_order, bases, utm, kits_prefix)
    s, n = re.subn(r'<div id="launch-special-bar"[^>]*>.*?</div>', lambda mm: new_bar, s, count=1, flags=re.S)
    assert n == 1, 'launch bar not found: ' + path

    # ---- 2) result CTA block (state pages, not hubs)
    if 'id="resCta"' in s:
        rinfo = market_info(kit, primary)
        base = market_url(kit, primary, bases)
        new_sale = ('<a class="rc-sale" href="%s" target="_blank" rel="noopener">%s &rarr;</a>'
                    % (esc_amp(mkurl(base, utm, 'result_sale_flag')), rinfo['flag']))
        s, n = RC_SALE_RE.subn(lambda mm: new_sale, s, count=1)
        assert n == 1, 'rc-sale missing: ' + path

        s, n = RC_PRICE_RE.subn(
            lambda mm: '<p class="rc-price sale-only">%s</p>' % rinfo['price_html'], s, count=1)
        assert n == 1, 'rc-price missing: ' + path

        s, n = RC_K_RE.subn(
            lambda mm: '<div class="rc-k">N&deg;%s &middot; %s &middot; %s</div>'
                       % (DEALS[kit]['num'], DEALS[kit]['name'], rinfo['kprice']),
            s, count=1)
        assert n == 1, 'rc-k missing: ' + path

        def rep_rc_btn(mm):
            tag = mm.group(0)
            dk = re.search(r'data-kit="([^"]*)"', tag)
            dk_attr = (' data-kit="%s"' % dk.group(1)) if dk else ''
            return ('<a class="rc-btn" href="%s" target="_blank" rel="noopener"%s>%s</a>'
                    % (esc_amp(mkurl(base, utm, 'result_cta')), dk_attr, result_btn_text(kit, primary)))
        s, n = RC_BTN_RE.subn(rep_rc_btn, s, count=1)
        assert n == 1, 'rc-btn missing: ' + path

        # plain rc-more line: hub card + two secondary markets
        mplain = RC_MORE_PLAIN_RE.search(s)
        hub_card = None
        if mplain:
            hm = re.search(r'<a href="[^"]*kits\.html#[^"]*">.*?</a>', mplain.group(0), re.S)
            hub_card = hm.group(0) if hm else None
        if hub_card:
            pair = build_also_pair(kit, full_order, bases, utm, 'result_more')
            new_more = ('<p class="rc-more">Kit card on the hub: %s &middot; Also on %s: %s &middot; on %s: %s.</p>'
                        % (hub_card, MNAME[pair[0][0]], pair[0][1], MNAME[pair[1][0]], pair[1][1]))
            s = RC_MORE_PLAIN_RE.sub(lambda mm: new_more, s, count=1)

        # result_markets funnel — primary first, then the rest
        order_all = full_order + ['tpt', 'bmc']
        new_funnel = build_funnel(kit, order_all, bases, utm, 'result_markets',
                                  'rc-more', hub_anchor, ' data-funnel="markets"')
        s, n = RESULT_FUNNEL_RE.subn(lambda mm: new_funnel, s, count=1)
        assert n == 1, 'result funnel missing: ' + path

    # ---- 3) guide main CTA block (cta-main)
    gi = s.find('<div class="cta cta-main">')
    if gi >= 0:
        gj = s.find('<div class="cta">', gi)
        if gj < 0:
            gj = s.find('</section>', gi)
        blk = s[gi:gj]
        ginfo = market_info(kit, primary)
        gbase = market_url(kit, primary, bases)

        # sale-flag
        def rep_flag(mm):
            tag = mm.group(0)
            dk = re.search(r'data-kit="([^"]*)"', tag)
            return ('<a class="sale-flag" href="%s" target="_blank" rel="noopener">%s</a>'
                    % (esc_amp(mkurl(gbase, utm, 'guide_sale_flag')), ginfo['flag']))
        blk, n = re.subn(r'<a class="sale-flag"[^>]*>.*?</a>', rep_flag, blk, count=1, flags=re.S)
        assert n == 1, 'sale-flag missing: ' + path

        blk, n = re.subn(r'<p class="cta-sale-price[^"]*"[^>]*>.*?</p>',
                         lambda mm: '<p class="cta-sale-price sale-only">%s</p>' % ginfo['price_html'],
                         blk, count=1, flags=re.S)
        assert n == 1, 'cta-sale-price missing: ' + path

        blk, n = re.subn(r'<span class="num">.*?</span>',
                         lambda mm: '<span class="num">N&deg;%s &middot; %s &middot; %s</span>'
                                    % (DEALS[kit]['num'], ginfo['num_word'], MNAME[primary]),
                         blk, count=1, flags=re.S)
        assert n == 1, 'cta-main num missing: ' + path

        def rep_gbtn(mm):
            tag = mm.group(0)
            dk = re.search(r'data-kit="([^"]*)"', tag)
            dk_attr = (' data-kit="%s"' % dk.group(1)) if dk else ''
            return ('<a class="btn" href="%s" target="_blank" rel="noopener"%s>%s</a>'
                    % (esc_amp(mkurl(gbase, utm, 'guide_main_cta')), dk_attr, guide_btn_text(kit, primary)))
        blk, n = re.subn(r'<a class="btn"[^>]*data-kit="[^"]*"[^>]*>.*?</a>', rep_gbtn, blk, count=1, flags=re.S)
        assert n == 1, 'guide main btn missing: ' + path

        blk, n = re.subn(r'<span class="url">.*?</span>',
                         lambda mm: '<span class="url">%s</span>' % display_url(gbase),
                         blk, count=1, flags=re.S)
        assert n == 1, 'guide url span missing: ' + path

        order_all = full_order + ['tpt', 'bmc']
        new_gfunnel = build_funnel(kit, order_all, bases, utm, 'guide_markets',
                                   'alt-links', hub_anchor, ' data-funnel="markets"')
        blk, n = re.subn(r'<p class="alt-links" data-funnel="markets">.*?</p>',
                         lambda mm: new_gfunnel, blk, count=1, flags=re.S)
        assert n == 1, 'guide funnel missing: ' + path

        # plain alt-links: hub card + two secondary markets
        mplain = re.search(r'<p class="alt-links">Kit card on the hub:.*?</p>', blk, re.S)
        if mplain:
            hub_card = re.search(r'<a href="[^"]*kits\.html#[^"]*">.*?</a>', mplain.group(0), re.S)
            hub_card = hub_card.group(0) if hub_card else None
            pair = build_also_pair(kit, full_order, bases, utm, 'guide_main_alt')
            new_alt = ('<p class="alt-links">Kit card on the hub: %s &middot; Also on %s &middot; %s</p>'
                       % (hub_card, pair[0][1], pair[1][1])) if hub_card else None
            if new_alt:
                blk = blk.replace(mplain.group(0), new_alt, 1)

        s = s[:gi] + blk + s[gj:]

    # ---- 4) kit 55 cross-sell card (LLC-vs-S-Corp pages + hub only)
    if 'kit-55-finance' in s:
        ci = s.find('<div class="cta">')
        # find the cta div that holds kit-55-finance
        cstart = None
        for mm in re.finditer(r'<div class="cta">', s):
            seg = s[mm.start():mm.start() + 2500]
            if 'kit-55-finance' in seg:
                cstart = mm.start()
                break
        if cstart is not None:
            cend = s.find('</div>', s.find('alt-links', cstart))
            blk = s[cstart:cend + 6]
            c55 = [mk for mk in full_order if mk in KIT55_URLS] + \
                  [mk for mk in ORDER if mk in KIT55_URLS and mk not in full_order]
            p55 = c55[0]
            d55 = DEALS['55']['m'][p55]
            u55 = KIT55_URLS[p55]

            blk, n = re.subn(r'<span class="num">.*?</span>',
                             lambda mm: '<span class="num">N&deg;55 &middot; %s &middot; %s</span>'
                                        % (d55['num_word'], MNAME[p55]),
                             blk, count=1, flags=re.S)
            assert n == 1, 'cross num missing: ' + path

            price_note = '' if d55['short_price'] == '$11.90' else ' (regular $11.90)'
            blk, n = re.subn(r'<a class="btn"[^>]*data-kit="kit-55-finance"[^>]*>.*?</a>',
                             lambda mm: ('<a class="btn" href="%s" target="_blank" rel="noopener" '
                                         'data-kit="kit-55-finance">See the Personal Finance OS on %s &mdash; %s%s</a>'
                                         % (esc_amp(mkurl(u55, utm, 'guide_cross_cta')),
                                            MNAME[p55], d55['short_price'], price_note)),
                             blk, count=1, flags=re.S)
            assert n == 1, 'cross btn missing: ' + path

            # url span: display + rotated "Also on" + Ko-fi + mortgage calculator link
            um = re.search(r'<span class="url">.*?</span>', blk, re.S)
            kofi = re.search(r'<a href="https://ko-fi\.com/[^"]*"[^>]*>Ko-fi</a>', um.group(0))
            calc = re.search(r'<a href="\.\./mortgage-extra-payment-payoff-calculator\.html">.*?</a>', um.group(0))
            others = [mk for mk in c55 if mk != p55][:2]
            alts = [anchor(KIT55_URLS[mk], utm, 'guide_cross_alt', MNAME[mk]) for mk in others]
            if kofi:
                alts.append(kofi.group(0))
            if calc:
                alts.append(calc.group(0))
            new_span = ('<span class="url">%s &middot; Also on %s</span>'
                        % (display_url(u55), ' &middot; '.join(alts)))
            blk = blk[:um.start()] + new_span + blk[um.end():]
            s = s[:cstart] + blk + s[cend + 6:]

    # ---- 5) FAQ kit answer (LLC-vs-S-Corp pages + hub only)
    if 'faq_answer_link' in s:
        # neutral price phrase (lowest launch price) — both JSON-LD and the visible answer
        s = s.replace('$3.90 Launch Special (regular $12.90, first 10 buyers; payhip.com/b/R4OFL)',
                      '$3.87 on the launch sale (regular $12.90)')
        faq_order = [mk for mk in full_order if mk in ('etsy', 'gumroad', 'whop', 'payhip')]
        um = display_url(bases['payhip'])
        labels = {'etsy': 'Etsy (listing %s)' % bases['etsy'].rstrip('/').split('/')[-1],
                  'gumroad': 'Gumroad', 'whop': 'Whop',
                  'payhip': 'Payhip (%s)' % um}
        # JSON-LD plain text sentence
        jpat = re.compile(r'It is on Etsy \(listing \d+\), Ko-fi and Payhip \([^)]*\)\.')
        jm = jpat.search(s)
        if jm:
            plain = 'It is on %s, %s and Ko-fi.' % (
                ', '.join(labels[mk] for mk in faq_order[:2]),
                ', '.join(labels[mk] for mk in faq_order[2:]))
            s = s[:jm.start()] + plain + s[jm.end():]
        # rotated visible "It is on Etsy (…), Ko-fi and Payhip (…)." sentence
        pat = re.compile(
            r'It is on <a [^>]*>Etsy \(listing \d+\)</a>, <a [^>]*>Ko-fi</a> and '
            r'<a [^>]*>Payhip \([^<]*\)</a>\.', re.S)
        m = pat.search(s)
        if m:
            kofi = re.search(r'<a [^>]*>Ko-fi</a>', m.group(0))
            links = [anchor(bases[mk], utm, 'faq_answer_link', labels[mk]) for mk in faq_order]
            sent = 'It is on %s, %s, %s, %s and %s.' % (
                links[0], links[1], links[2], links[3],
                kofi.group(0) if kofi else 'Ko-fi')
            s = s[:m.start()] + sent + s[m.end():]

    if s != orig and not DRY:
        open(path, 'w', encoding='utf-8').write(s)
    return kit, primary, s != orig


def main():
    changed = 0
    total = 0
    primaries = {}
    for d, off in SETS:
        files = [f for f in sorted(os.listdir(d)) if f.endswith('.html') and f != 'index.html']
        for i, fn in enumerate(files):
            r = process_page(os.path.join(d, fn), i, off)
            if r:
                total += 1
                changed += int(r[2])
                primaries.setdefault(d, {}).setdefault(r[1], 0)
                primaries[d][r[1]] += 1
        r = process_page(os.path.join(d, 'index.html'), 0, off)
        if r:
            total += 1
            changed += int(r[2])
            primaries.setdefault(d, {}).setdefault(r[1], 0)
            primaries[d][r[1]] += 1

    print('processed %d pages (%d changed)%s' % (total, changed, ' [DRY]' if DRY else ''))
    for d, c in primaries.items():
        print('  %-18s %s' % (d, dict(sorted(c.items()))))


if __name__ == '__main__':
    main()
