#!/usr/bin/env python3
"""Verification for tools/apply_conversion_triggers_2026_12_25.py (2026-12-25).

Static checks (no browser):
  - all 23 root calculators: sale clock (2 data-sale-days spans), bundle row with
    Etsy + Whop links for Bundle A ($49) and Bundle B ($149), 5-part UTM on each;
  - the 6 bonus calculators (kit-55 x3, kit-57, kit-58, kit-42): rc-bonus + cta-bonus
    with the verified page counts and Etsy/Payhip links; the other 17 have none;
  - "this kit is in Bundle A" appears on exactly the 13 calculators whose kit is one
    of Bundle A's 26 workbooks;
  - kits.html: #bonus-pdfs strip, 4 bonus cards, clock; index.html: hero bonus lede,
    clock; llms.txt: bonus note;
  - every new marketplace anchor carries utm_source/medium/campaign/content/term.

Playwright (headless):
  - mocked clock: 12-25 -> "2 days left", 12-26 -> "1 day left", 12-27 -> "last day",
    12-28 -> rc-clock gone (.sale-only retired) while the bundle row stays;
  - 390px + 1440px: no horizontal overflow, no console error on all 23 calculators;
  - result CTA shows the bonus box only on the 6 bonus pages.

Run:  LD_LIBRARY_PATH=/workspace/work/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu \
      python3 tools/test_conversion_triggers.py
"""
import os
import re
import sys
import threading
import functools
import http.server
import socketserver
from urllib.parse import urlsplit, parse_qs

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
os.chdir(ROOT)

BUNDLE_A_KITS = {'56', '20', '40', '46', '42', '22', '62', '63', '64', '65',
                 '04', '33', '41', '44', '48', '47', '49', '50',
                 '43', '51', '59', '60', '61', '52', '53', '54'}
BONUS = {'55': (17, 12, 3, '4644030847', 'bHxUR'),
         '57': (20, 12, 6, '4644141598', 'V4C9I'),
         '58': (16, 10, 4, '4644142674', 'GnwaR'),
         '42': (15, 10, 3, '4643172770', '0I467')}
BONUS_CALCS = {'401k-roth-ira-fire-retirement-calculator.html': '55',
               'debt-snowball-avalanche-fire-calculator.html': '55',
               'mortgage-extra-payment-payoff-calculator.html': '55',
               'wedding-budget-vendor-calculator.html': '57',
               'home-renovation-roi-bid-calculator.html': '58',
               'airbnb-str-tax-depreciation-calculator.html': '42'}
UTM5 = ('utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term')
BUNDLE_IDS = ('4646692331', '4646689910')

results = []


def log(ok, name, detail=''):
    results.append((ok, name, detail))
    print(('PASS ' if ok else 'FAIL ') + name + (' — ' + str(detail) if detail else ''))


NEW2 = {'sports-betting-tax-calculator.html', 'adoption-tax-credit-calculator.html'}


def calcs():
    return sorted(f for f in os.listdir('.') if f.endswith('-calculator.html'))


def legacy_calcs():
    """The 23 launch-sale calculators (the 2 newest, N°64/N°65, are regular-price only by design)."""
    return [f for f in calcs() if f not in NEW2]


def kit_of(s):
    m = re.search(r'<div class="rc-k">.*?N&deg;(\w+)', s, re.S)
    return m.group(1) if m else None


def anchors(s):
    return re.findall(r'<a\b[^>]*\bhref="(https?://[^"]+)"', s)


def check_utm(url, source):
    q = parse_qs(urlsplit(url.replace('&amp;', '&')).query)
    return all(k in q for k in UTM5) and q['utm_source'][0] == source


def static_checks():
    files = calcs()
    log(len(files) == 25 and len(legacy_calcs()) == 23,
        '25 root calculators present — 23 launch-sale + 2 regular-price (N°64/N°65)', len(files))
    files = legacy_calcs()
    missing = []
    bundle_bad = []
    utm_bad = []
    bonus_bad = []
    in_a = 0
    for f in files:
        s = open(f, encoding='utf-8').read()
        kit = kit_of(s)
        i = s.find('id="resCta"')
        j = s.find('<div class="stat-row"', i)
        blk = s[i:j if j > 0 else len(s)]
        if blk.count('data-sale-days') != 1:
            missing.append((f, 'clock in #resCta'))
        if 'rc-clock sale-only' not in blk:
            missing.append((f, 'rc-clock sale-only'))
        if s.count('data-sale-days') < 2:
            missing.append((f, 'top bar days-left'))
        if 'rc-bundle' not in blk:
            missing.append((f, 'rc-bundle'))
        for bid in BUNDLE_IDS:
            if bid not in blk:
                bundle_bad.append((f, bid))
        if 'whop.com/korakit-lab/ultimate-all-in-one' not in blk or 'whop.com/korakit-lab/agency-bookkeeper-accountant' not in blk:
            bundle_bad.append((f, 'whop bundle links'))
        if '$49' not in blk or '$149' not in blk:
            bundle_bad.append((f, 'price text'))
        has_a = 'this kit is in Bundle A' in blk
        want_a = kit in BUNDLE_A_KITS
        if has_a != want_a:
            bundle_bad.append((f, 'Bundle-A lead %s want %s' % (has_a, want_a)))
        in_a += 1 if has_a else 0
        # bonus
        if f in BONUS_CALCS:
            k = BONUS_CALCS[f]
            pages, ws, ck, etsy_id, ph = BONUS[k]
            if 'rc-bonus' not in blk:
                bonus_bad.append((f, 'no rc-bonus'))
            for need in ('%d-page Printable Companion Workbook' % pages,
                         '%d fill-in worksheets + %d checklists' % (ws, ck),
                         etsy_id, 'payhip.com/b/' + ph):
                if need not in blk:
                    bonus_bad.append((f, 'resCta missing ' + need))
            if 'cta-bonus' not in s or ('Bonus included: %d-page' % pages) not in s:
                bonus_bad.append((f, 'guide cta-bonus'))
        else:
            if '<p class="rc-bonus">' in blk or '<p class="cta-bonus">' in s:
                bonus_bad.append((f, 'unexpected bonus block'))
        s2 = [u for u in anchors(s) if any(x in u for x in BUNDLE_IDS) or 'korakit-lab/ultimate' in u
              or 'korakit-lab/agency-bookkeeper' in u]
        for u in s2:
            q = parse_qs(urlsplit(u.replace('&amp;', '&')).query)
            bridge = (q.get('utm_source') == ['calc_result'] and q.get('utm_medium') == ['inline_cta']
                      and q.get('utm_content', [''])[0].startswith('result_bridge')
                      and 'id="resultBridge"' in s)
            if not check_utm(u, 'korakit_calc') and not bridge:
                utm_bad.append((f, u[:90]))
        # bonus anchors only on bonus pages
        s3 = [u for u in anchors(s) if 'utm_content=result_bonus' in u or 'utm_content=guide_bonus' in u]
        if len(s3) != (4 if f in BONUS_CALCS else 0):
            bonus_bad.append((f, 'bonus anchor count %d' % len(s3)))

    log(not missing, '23/23 레거시 계산기: 판매 카운트다운 + Bundle A/B 행', missing[:3])
    log(not bundle_bad, '번들 행: Etsy·Whop $49/$149 + Bundle A 포함 문구(13종)', bundle_bad[:3])
    log(in_a == sum(1 for f in files if kit_of(open(f, encoding='utf-8').read()) in BUNDLE_A_KITS),
        '"this kit is in Bundle A" = Bundle A 26종의 계산기만 (레거시 23)', in_a)
    sale_bad = []
    for f in sorted(NEW2):
        t = open(f, encoding='utf-8').read()
        if any(x in t for x in ('data-sale-days', 'sale-only', 'rc-sale', 'rc-bundle', 'rc-clock', 'FIRST10',
                                'Launch Sale', '70% off', '70% OFF', '/FIRST10')):
            sale_bad.append(f)
        if 'rc-btn' not in t or 'resCta' not in t:
            sale_bad.append((f, 'no result CTA'))
    log(not sale_bad, '신규 계산기 2종(N°64·N°65): 세일 문구 없이 정가 CTA만', sale_bad[:2])
    log(not bonus_bad, '보너스 워크북 6계산기 (kit-55×3·57·58·42) + 나머지 17종 없음', bonus_bad[:3])
    log(not utm_bad, '신규 번들 링크 전부 UTM 5종 (korakit_calc · resultBridge는 calc_result)', utm_bad[:2])

    k = open('kits.html', encoding='utf-8').read()
    log('id="bonus-pdfs"' in k, 'kits.html: #bonus-pdfs 스트립')
    log(k.count('class="bonus-link"') == 4, 'kits.html: 보너스 카드 4장', k.count('class="bonus-link"'))
    log(all(x in k for x in ('17-page Printable', '20-page Printable', '16-page Printable', '15-page Printable')),
        'kits.html: 카드별 쪽수 4종')
    log('<span data-sale-days>' in k and 'updated 2026-12-25' in k, 'kits.html: 하루 남음 표시 + updated 12-25')
    ku = [u for u in anchors(k) if 'utm_content=bonus_strip' in u]
    log(len(ku) == 2 and all(check_utm(u, 'korakit_hub') for u in ku), 'kits.html: 보너스 스트립 마켓 링크 UTM', len(ku))

    ix = open('index.html', encoding='utf-8').read()
    log('New bonus:' in ix and 'kits.html#bonus-pdfs' in ix and 'Bundle A <b>$49</b>' in ix,
        'index.html: 히어로 보너스 + 번들 줄')
    log('<span data-sale-days>' in ix and 'updated 2026-12-25' in ix, 'index.html: 카운트다운 + updated 12-25')
    log('Printable Companion Workbook' in open('llms.txt', encoding='utf-8').read(), 'llms.txt: 보너스 워크북 명시')


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def browser_checks():
    from playwright.sync_api import sync_playwright
    srv = socketserver.TCPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=ROOT))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = 'http://127.0.0.1:%d/' % port
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            # clock text at mocked dates (KST)
            cases = [('2026-12-25T00:02:15+09:00', '2 days left'),
                     ('2026-12-26T12:00:00+09:00', '1 day left'),
                     ('2026-12-27T10:00:00+09:00', 'last day'),
                     ('2026-12-28T00:00:05+09:00', 'sale ended')]
            for iso, want in cases:
                ctx = b.new_context(viewport={'width': 1440, 'height': 1000})
                pg = ctx.new_page()
                pg.add_init_script("Date.now = () => Date.parse('%s');" % iso)
                pg.goto(base + '401k-roth-ira-fire-retirement-calculator.html', wait_until='domcontentloaded')
                pg.wait_for_timeout(250)
                bar = pg.inner_text('#launch-special-bar [data-sale-days]')
                clk = pg.locator('#resCta .rc-clock')
                if iso.startswith('2026-12-28'):
                    ok = (clk.count() == 0 and bar == 'sale ended'
                          and pg.locator('#resCta .rc-bundle').count() == 1)
                else:
                    ct = clk.inner_text() if clk.count() else ''
                    ok = want in ct and want in bar
                log(ok, '시계 %s → "%s"' % (iso[:10], want), 'bar=%r clock=%r' % (bar, pg.locator('#resCta .rc-clock').inner_text() if clk.count() else ''))
                ctx.close()

            # all 23 calculators at 390px + 1440px: no overflow, no console errors, bonus box only where expected
            for w in (390, 1440):
                ctx = b.new_context(viewport={'width': w, 'height': 900})
                pg = ctx.new_page()
                errs = []
                pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
                pg.on('pageerror', lambda e: errs.append(str(e)))
                bad = []
                for f in legacy_calcs():
                    pg.goto(base + f, wait_until='load')
                    pg.wait_for_timeout(120)
                    ov = pg.evaluate('document.documentElement.scrollWidth - window.innerWidth')
                    nb = pg.locator('#resCta .rc-bonus').count()
                    want = 1 if f in BONUS_CALCS else 0
                    ck = pg.inner_text('#resCta .rc-clock')
                    if ov > 0 or nb != want or 'days left' not in ck:
                        bad.append((f, 'ov=%s bonus=%s clock=%r' % (ov, nb, ck[:30])))
                log(not bad and not errs, '%dpx 23 레거시 계산기: 오버플로 0 · 보너스 박스 6/17 · 카운트다운 표시' % w,
                    (bad[:2], errs[:2]))
                # the 2 new regular-price calculators: no overflow, no console error, no sale element
                bad2 = []
                errs.clear()
                for f in sorted(NEW2):
                    pg.goto(base + f, wait_until='load')
                    pg.wait_for_timeout(120)
                    ov = pg.evaluate('document.documentElement.scrollWidth - window.innerWidth')
                    sale = pg.evaluate("document.querySelectorAll('[data-sale-days], .sale-only, .rc-clock, .rc-sale, .rc-bundle').length")
                    if ov > 0 or sale != 0:
                        bad2.append((f, 'ov=%s sale=%s' % (ov, sale)))
                log(not bad2 and not errs, '%dpx 신규 계산기 2종: 오버플로 0 · 세일 요소 0 · 콘솔 에러 0' % w,
                    (bad2[:2], errs[:2]))
                ctx.close()
            b.close()
    finally:
        srv.shutdown()


if __name__ == '__main__':
    static_checks()
    browser_checks()
    passed = sum(1 for ok, _, _ in results if ok)
    print('\n%d/%d checks passed' % (passed, len(results)))
    sys.exit(0 if passed == len(results) else 1)
