#!/usr/bin/env python3
"""
KoraKit Lab free-calculator site — UTM tagging for every outbound marketplace CTA.

Adds (once, idempotently) to every <a href> pointing at a KoraKit storefront
(Payhip, Etsy, Etsy shop subdomain, Ko-fi, Gumroad, Whop):
    utm_source=korakit_calc | korakit_hub | korakit_home | korakit_legal
    utm_medium=web
    utm_campaign=<page family / calculator topic>
    utm_content=<CTA placement>
    utm_term=<page slug>

It also repairs the 110 "Ko-fi" anchor labels that were left pointing at
payhip.com by the 2026-12-21 Launch Special Payhip CTA sync.

Run from the repository root:  python3 tools/apply_seo_utm.py [--dry]
"""
import os, re, sys
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode, quote
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
DRY = '--dry' in sys.argv

SITE = 'https://lewis4800.github.io/feedgrid-mvp/'
MARKET_HOSTS = {
    'payhip.com': 'payhip',
    'www.etsy.com': 'etsy', 'etsy.com': 'etsy', 'korakitlab.etsy.com': 'etsy_shop',
    'ko-fi.com': 'kofi',
    'poloist28.gumroad.com': 'gumroad',
    'www.whop.com': 'whop', 'whop.com': 'whop',
    'www.buymeacoffee.com': 'bmc', 'buymeacoffee.com': 'bmc',
}

# Ko-fi URLs restored for the "Ko-fi" labelled alt links (kit 55 / kit 56)
KOFI_RESTORE = {
    'https://payhip.com/b/bHxUR': 'https://ko-fi.com/s/3afc6f9dbb',  # N°55 Personal Finance & FIRE OS
    'https://payhip.com/b/R4OFL': 'https://ko-fi.com/s/2f98a63a18',  # N°56 Bookkeeping & Cash Flow OS
}

FAMILY_CAMPAIGN = {
    'states': 'pseo_llc_scorp',
    'states-mortgage': 'pseo_mortgage',
    'states-airbnb': 'pseo_airbnb_str',
    'states-renovation': 'pseo_renovation',
}


def sitemap_files():
    sm = open('sitemap.xml', encoding='utf-8').read()
    locs = re.findall(r'<loc>(.*?)</loc>', sm)
    files = []
    for loc in locs:
        rel = loc[len(SITE):]
        files.append('index.html' if rel == '' else rel)
    return files


def slug_of(f):
    if f == 'index.html':
        return 'home'
    return os.path.basename(f)[:-5]


def page_meta(f):
    """Return (utm_source, utm_campaign, utm_term, kind)."""
    slug = slug_of(f)
    if f == 'index.html':
        return 'korakit_home', 'home_feedgrid', 'home', 'home'
    if f == 'kits.html':
        return 'korakit_hub', 'hub_catalog', 'kits', 'kits'
    if f == 'privacy.html':
        return 'korakit_legal', 'privacy_page', 'privacy', 'privacy'
    if '/' not in f:
        topic = slug[:-len('-calculator')] if slug.endswith('-calculator') else slug
        return 'korakit_calc', 'calc_' + topic.replace('-', '_'), slug, 'calc'
    fam = f.split('/')[0]
    camp = FAMILY_CAMPAIGN[fam]
    if os.path.basename(f) == 'index.html':
        return 'korakit_calc', camp + '_hub', fam + '-hub', 'hub'
    return 'korakit_calc', camp, slug, 'state'


def spans(s, pattern):
    return [(m.start(), m.end()) for m in re.finditer(pattern, s, re.S)]


def inside(pos, sp):
    return any(a <= pos < b for a, b in sp)


def build_placements(s, kind):
    """Return list of (name, (start, end)) regions for the given page kind."""
    regions = []
    bar = spans(s, r'<div id="launch-special-bar"[^>]*>.*?</div>')
    if kind == 'kits':
        bar = spans(s, r'<div class="sale-bar"[^>]*>.*?</div>')
    for a, b in bar:
        regions.append(('top_launch_bar', (a, b)))

    if kind in ('calc', 'state', 'hub'):
        for a, b in spans(s, r'<section class="faq"[^>]*>.*?</section>'):
            regions.append(('faq_answer', (a, b)))
        # result CTA block
        i = s.find('id="resCta"')
        if i >= 0:
            j = s.find('<div class="stat-row"', i)
            if j < 0:
                j = s.find('</section>', i)
            regions.append(('result', (i, j)))
        for a, b in spans(s, r'<section class="cta-grid[^"]*"[^>]*>.*?</section>'):
            m = re.search(r'<div class="cta cta-main">', s[a:b])
            if m:
                k = a + m.start()
                n = s.find('<div class="cta">', k)
                if n < 0 or n > b:
                    n = b
                regions.append(('guide_main', (k, n)))
                regions.append(('guide_cross', (n, b)))
            else:
                regions.append(('guide_cross', (a, b)))
        for a, b in spans(s, r'<footer[^>]*>.*?</footer>'):
            regions.append(('footer', (a, b)))
    elif kind == 'kits':
        for a, b in spans(s, r'<div class="cta-row"[^>]*>.*?</div>'):
            regions.append(('hero_cta', (a, b)))
        for a, b in spans(s, r'<section[^>]*id="free-starters"[^>]*>.*?</section>'):
            regions.append(('free_starter_card', (a, b)))
        for a, b in spans(s, r'<section[^>]*id="free-samples"[^>]*>.*?</section>'):
            regions.append(('free_sample_card', (a, b)))
        for a, b in spans(s, r'<section[^>]*id="free-tools"[^>]*>.*?</section>'):
            regions.append(('free_tool_card', (a, b)))
        for a, b in spans(s, r'<section[^>]*id="products"[^>]*>.*?</section>'):
            for am in re.finditer(r'<article class="card"[^>]*>.*?</article>', s[a:b], re.S):
                regions.append(('product_card', (a + am.start(), a + am.end())))
            regions.append(('products_section', (a, b)))
        for a, b in spans(s, r'<section[^>]*id="stores"[^>]*>.*?</section>'):
            regions.append(('store_card', (a, b)))
        for a, b in spans(s, r'<section[^>]*id="faq"[^>]*>.*?</section>'):
            regions.append(('faq_store_link', (a, b)))
        for a, b in spans(s, r'<footer[^>]*>.*?</footer>'):
            regions.append(('footer_link', (a, b)))
    elif kind == 'home':
        regions.append(('home_cta', (0, len(s))))
    return regions


ANCHOR_RE = re.compile(r'<a\b[^>]*?\bhref="(https?://[^"]+)"[^>]*>', re.I)


def market_of(url):
    try:
        h = urlsplit(url).netloc.lower()
    except Exception:
        return None
    return MARKET_HOSTS.get(h)


def class_of(tag):
    m = re.search(r'\bclass="([^"]*)"', tag)
    return m.group(1) if m else ''


def placement_for(pos, tag, regions, kind):
    cls = class_of(tag)
    if 'rc-sale' in cls:
        return 'result_sale_flag'
    if 'rc-btn' in cls:
        return 'result_cta'
    if 'sale-flag' in cls:
        return 'guide_sale_flag'
    # most specific (smallest) region first
    best = None
    for name, (a, b) in regions:
        if a <= pos < b:
            if best is None or (b - a) < best[2]:
                best = (name, (a, b), b - a)
    name = best[0] if best else 'body_link'
    if name == 'result':
        return 'result_more'
    if name == 'guide_main':
        return 'guide_main_cta' if 'btn' in cls.split() else 'guide_main_alt'
    if name == 'guide_cross':
        return 'guide_cross_cta' if 'btn' in cls.split() else 'guide_cross_alt'
    if name == 'product_card':
        return 'product_card_cta' if 'btn-primary' in cls else 'product_card_follow'
    if name == 'products_section':
        return 'products_follow_btn' if 'btn' in cls else 'products_other'
    if name == 'faq_answer':
        return 'faq_answer_link'
    if name == 'footer':
        return 'footer_link'
    return name


def add_utm(url, source, medium, campaign, content, term):
    parts = urlsplit(url)
    q = dict(parse_qsl(parts.query, keep_blank_values=True))
    if 'utm_source' in q:
        return url, False
    q.update([('utm_source', source), ('utm_medium', medium), ('utm_campaign', campaign),
              ('utm_content', content), ('utm_term', term)])
    query = urlencode(list(q.items()))
    path = parts.path or '/'
    return urlunsplit((parts.scheme, parts.netloc, path, query, parts.fragment)), True


def fix_kofi_label(s):
    n = 0
    def rep(m):
        nonlocal n
        href = m.group('href')
        if href in KOFI_RESTORE:
            n += 1
            return m.group(0).replace(href, KOFI_RESTORE[href])
        return m.group(0)
    pat = re.compile(r'<a\b[^>]*\bhref="(?P<href>https://payhip\.com/b/(?:bHxUR|R4OFL))"[^>]*>Ko-fi</a>')
    s2 = pat.sub(rep, s)
    return s2, n


def process_file(f):
    s = open(f, encoding='utf-8').read()
    orig = s
    s, kfix = fix_kofi_label(s)
    source, campaign, term, kind = page_meta(f)
    regions = build_placements(s, kind)
    counts = Counter()
    fixes = Counter()

    def rep(m):
        tag = m.group(0)
        url = m.group(1)
        mk = market_of(url)
        if not mk:
            return tag
        content = placement_for(m.start(), tag, regions, kind)
        new_url, changed = add_utm(url, source, 'web', campaign, content, term)
        if not changed:
            return tag
        counts[(mk, content)] += 1
        return tag.replace('href="%s"' % url, 'href="%s"' % new_url.replace('&', '&amp;'))

    s = ANCHOR_RE.sub(rep, s)
    if s != orig and not DRY:
        open(f, 'w', encoding='utf-8').write(s)
    return counts, kfix


def main():
    files = sitemap_files()
    total = Counter(); kfixtot = 0; touched = 0
    for f in files:
        if not os.path.exists(f):
            print('MISSING', f); continue
        c, k = process_file(f)
        if c or k:
            touched += 1
        total.update(c); kfixtot += k
    print('pages:', len(files), 'touched:', touched, 'kofi label fixes:', kfixtot)
    print('anchors tagged:', sum(total.values()))
    by_market = Counter(); by_content = Counter()
    for (mk, content), n in total.items():
        by_market[mk] += n; by_content[content] += n
    print('by market:', dict(by_market))
    print('by placement:')
    for k, v in by_content.most_common():
        print('  %-22s %5d' % (k, v))
    if DRY:
        print('(dry run — nothing written)')


if __name__ == '__main__':
    main()
