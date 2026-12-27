#!/usr/bin/env python3
"""Verification for tools/rebalance_pseo_markets.py (2026-12-22).

Checks the 204 state pages + 4 state hubs after the marketplace CTA rebalance:
  - the PRIMARY market (result_cta / guide_main_cta) rotates across
    Etsy · Gumroad · Whop · Payhip · itch.io — ~1/5 of pages each;
  - marketplace link totals are balanced (no Payhip pile-up);
  - every marketplace anchor still carries the 5-part UTM (utm_source=korakit_calc);
  - the featured kit / market / price pairs on the lead CTA are the verified ones;
  - launch bar has one link per market + "all launch deals" + free starters (7 links).

Run: LD_LIBRARY_PATH=... python3 tools/test_rebalance_pseo_markets.py
"""
import os
import re
import sys
from collections import Counter
from urllib.parse import urlsplit, parse_qs

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
os.chdir(ROOT)

SETS = [('states', 0), ('states-airbnb', 2), ('states-mortgage', 4), ('states-renovation', 1)]
ORDER = ['etsy', 'gumroad', 'whop', 'payhip', 'itch']
BASES = {'etsy': 'korakitlab.etsy.com', 'gumroad': 'poloist28.gumroad.com', 'whop': 'whop.com',
         'payhip': 'payhip.com', 'itch': 'itch.io'}
KIT_PRICE = {'etsy': {'56': '$3.87', '42': '$8.72', '55': '$3.57', '58': '$9.52'},
             'gumroad': {'56': '$3.87', '42': '$10.90', '55': '$11.90', '58': '$11.90'},
             'whop': {'56': '$12.90', '42': '$10.90', '55': '$11.90', '58': '$11.90'},
             'payhip': {'56': '$3.90', '42': '$3.27', '55': '$2.90', '58': '$3.57'},
             'itch': {'42': '$3.27'}}
UTM5 = ('utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term')

fails = []


def check(ok, name, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + (' — ' + str(detail) if detail else ''))
    if not ok:
        fails.append(name)


def market_of(url):
    h = urlsplit(url).netloc.lower()
    for k, b in BASES.items():
        if b in h:
            return k
    return None


def main():
    tot = Counter()
    prim = Counter()
    n_pages = 0
    bad_utm = []
    bad_price = []
    bad_bar = []
    max_payhip = 0

    for d, off in SETS:
        files = [f for f in sorted(os.listdir(d)) if f.endswith('.html') and f != 'index.html']
        for i, fn in enumerate(files + ['index.html']):
            path = os.path.join(d, fn)
            s = open(path, encoding='utf-8').read()
            n_pages += 1
            idx = 0 if fn == 'index.html' else i
            exp_primary = ORDER[(idx + off) % 5]
            kit_m = re.search(r'<div class="rc-k">N&deg;(\w+)', s) or re.search(r'N&deg;(\d+)', s)
            kit = kit_m.group(1)

            # lead CTA: rc-btn on state pages, guide main btn (utm_content=guide_main_cta) on hubs
            lead = re.search(r'<a class="rc-btn" href="([^"]+)"[^>]*>(.*?)</a>', s, re.S) or \
                re.search(r'<a [^>]*href="([^"]*utm_content=guide_main_cta[^"]*)"[^>]*>(.*?)</a>', s, re.S)
            mk = market_of(lead.group(1).replace('&amp;', '&')) if lead else None
            prim[mk] += 1
            if mk != exp_primary:
                fails.append('rotation %s (got %s, want %s)' % (path, mk, exp_primary))

            # price on the lead CTA matches the verified live price
            if mk in KIT_PRICE and kit in KIT_PRICE[mk]:
                want = KIT_PRICE[mk][kit]
                label = re.sub(r'<[^>]+>', '', lead.group(2))
                if want not in label:
                    bad_price.append((path, mk, kit, want, label[:80]))

            # UTM on every marketplace anchor
            for m in re.finditer(r'<a\b[^>]*href="(https?://[^"]+)"', s):
                u = m.group(1).replace('&amp;', '&')
                if market_of(u):
                    q = parse_qs(urlsplit(u).query)
                    if not all(k in q for k in UTM5) or q['utm_source'][0] != 'korakit_calc':
                        bad_utm.append((path, u[:90]))
                    tot[market_of(u)] += 1

            # launch bar composition: 1 link per market + 2 internal links
            bar = re.search(r'<div id="launch-special-bar"[^>]*>.*?</div>', s, re.S)
            bar = bar.group(0) if bar else ''
            anchors = re.findall(r'<a\b[^>]*href="([^"]+)"', bar)
            bar_mk = Counter(market_of(a.replace('&amp;', '&')) for a in anchors if market_of(a.replace('&amp;', '&')))
            if len(anchors) != 7 or set(bar_mk) != set(ORDER) or any(v != 1 for v in bar_mk.values()):
                bad_bar.append((path, len(anchors), dict(bar_mk)))
            # first bar link is the page's primary market
            first_mk = market_of(anchors[0].replace('&amp;', '&')) if anchors else None
            if first_mk != exp_primary:
                fails.append('bar lead %s (got %s, want %s)' % (path, first_mk, exp_primary))

            pcount = sum(1 for m in re.finditer(r'href="(https?://[^"]+)"', s)
                         if 'payhip.com' in urlsplit(m.group(1).replace('&amp;', '&')).netloc)
            max_payhip = max(max_payhip, pcount)

    check(n_pages == 208, '208 pages (204 state + 4 hubs) checked', n_pages)
    check(all(v >= 38 for v in prim.values()) and len(prim) == 5,
          'primary CTA rotation ~1/5 each market', dict(prim))
    total = sum(tot.values())
    spread = max(tot.values()) - min(tot.values())
    check(spread / total < 0.10,
          'marketplace link totals balanced (<10% spread)', '%d links · %s' % (total, dict(tot)))
    check(max_payhip <= 12, 'no page carries more than 12 Payhip links', 'max %d' % max_payhip)
    check(not bad_utm, 'all marketplace anchors keep 5-part UTM · utm_source=korakit_calc', bad_utm[:2])
    check(not bad_price, 'lead CTA price = verified live price per kit/market', bad_price[:3])
    check(not bad_bar, 'launch bar = 5 market links (1 each) + all-deals + free starters', bad_bar[:2])

    rot = [f for f in fails if f.startswith('rotation')]
    barlead = [f for f in fails if f.startswith('bar lead')]
    check(not rot, 'primary market == rotation index (state idx + set offset) mod 5', rot[:3])
    check(not barlead, 'launch bar lead link == primary market', barlead[:3])

    print('\n%s' % ('ALL PASS' if not fails else 'FAILURES: %d' % len(fails)))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
