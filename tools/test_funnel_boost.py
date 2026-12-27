#!/usr/bin/env python3
"""KoraKit Lab funnel-boost verification (2026-12-22).

Checks the work done by tools/apply_funnel_boost.py:
  - every calculator / state pSEO page / state hub carries the new 70% launch bar with
    Payhip · Etsy · Gumroad · Whop, a "markets" line with itch.io · Teachers Pay Teachers ·
    Buy Me a Coffee, and 5-part UTM on every marketplace anchor;
  - kits.html: 70% sale bar, Whop store card, open-marketplace block, FAQ, sameAs, footer;
  - index.html: KoraKit footer deal line + open-market line + sameAs;
  - Playwright smoke: no console errors on samples, sale badges retire after 2026-12-27 23:59 KST.

Run:  LD_LIBRARY_PATH=... python3 tools/test_funnel_boost.py
"""
import os
import sys
import re
import json
import threading
import functools
import http.server
import socketserver
from urllib.parse import urlsplit, parse_qs
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
os.chdir(ROOT)

# Playwright's chromium needs these bundled libs (same block as the state pSEO tests).
for _p in ("/workspace/work/.pwlibs/root/usr/lib/x86_64-linux-gnu",
           "/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu"):
    if os.path.isdir(_p):
        _cur = os.environ.get("LD_LIBRARY_PATH", "")
        if _p not in _cur.split(":"):
            os.environ["LD_LIBRARY_PATH"] = _p + ((":" + _cur) if _cur else "")

MARKET_RE = re.compile(r'(payhip\.com|etsy\.com|ko-fi\.com|gumroad\.com|whop\.com|itch\.io|'
                       r'teacherspayteachers\.com|buymeacoffee\.com)')
ANCHOR_RE = re.compile(r'<a\b[^>]*\bhref="(https?://[^"]+)"')
UTM5 = ('utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term')

results = []


def log(ok, name, detail=''):
    results.append((ok, name, detail))
    print(('PASS ' if ok else 'FAIL ') + name + (' — ' + detail if detail else ''))


NEW2 = {'sports-betting-tax-calculator.html', 'adoption-tax-credit-calculator.html'}


def calc_files():
    # The 2 newest calculators (N°64/N°65) are regular-price by design (no launch-sale bar) — see test_calculators14.py.
    files = [f for f in sorted(os.listdir('.')) if f.endswith('-calculator.html') and f not in NEW2]
    for fam in ('states', 'states-mortgage', 'states-airbnb', 'states-renovation'):
        files += [fam + '/' + f for f in sorted(os.listdir(fam)) if f.endswith('.html')]
    return files


def check_utms(f, source):
    s = open(f, encoding='utf-8').read()
    anchors = ANCHOR_RE.findall(s)
    market = [u for u in anchors if MARKET_RE.search(u) and 'help.etsy.com' not in u]
    bad, srcs, missing_esc = [], Counter(), 0
    for u in market:
        if re.search(r'&(?!amp;)', u):
            missing_esc += 1
        q = parse_qs(urlsplit(u.replace('&amp;', '&')).query)
        if not all(k in q for k in UTM5):
            bad.append(u[:110])
        else:
            srcs[q['utm_source'][0]] += 1
    return len(market), bad, srcs, missing_esc


def static_checks():
    files = calc_files()
    log(len(files) == 231 and len(files) + len(NEW2) == 233,
        'sale-bar funnel pages = 231 (+2 regular-price calculators N°64/N°65 = 233)', str(len(files)))

    miss_bar, miss_funnel, miss_open, miss_utm, bad_campaign, raw_amp = [], [], [], [], [], []
    for f in files:
        s = open(f, encoding='utf-8').read()
        bar = re.search(r'<div id="launch-special-bar"[^>]*>.*?</div>', s, re.S)
        bar = bar.group(0) if bar else ''
        for dom in ('payhip.com', 'etsy.com', 'gumroad.com', 'whop.com'):
            if dom not in bar:
                miss_bar.append((f, dom))
        if '70% OFF' not in bar:
            miss_bar.append((f, '70% OFF text'))
        if s.count('data-funnel="markets"') < (1 if f.endswith('/index.html') else 2):
            miss_funnel.append(f)
        for dom in ('itch.io', 'teacherspayteachers.com', 'buymeacoffee.com'):
            if dom not in s:
                miss_open.append((f, dom))
        n, bad, srcs, raws = check_utms(f, 'korakit_calc')
        if bad:
            miss_utm.append((f, bad[:2]))
        extra = set(srcs) - {'korakit_calc'}
        # 2026-12-27: the result bridge (#resultBridge) under the result box carries its own
        # attribution (utm_source=calc_result · utm_medium=inline_cta · utm_content=result_bridge_*)
        if extra - {'calc_result'} or (extra and 'id="resultBridge"' not in s):
            bad_campaign.append((f, list(srcs)))
        if raws:
            raw_amp.append((f, raws))

    log(not miss_bar, '231페이지 상단바에 Payhip·Etsy·Gumroad·Whop + 70% OFF 후크', str(miss_bar[:3]))
    log(not miss_funnel, '231페이지 모두 data-funnel="markets" 2줄(결과 CTA + 가이드 CTA)', str(miss_funnel[:3]))
    log(not miss_open, '231페이지 모두 itch.io · TpT · Buy Me a Coffee 링크 포함', str(miss_open[:3]))
    log(not miss_utm, '계산기/주 페이지 외부 마켓 링크 전부 UTM 5종', str(miss_utm[:2]))
    log(not bad_campaign, '계산기/주 페이지 utm_source 전부 korakit_calc (resultBridge만 calc_result)', str(bad_campaign[:2]))
    bridge_bad = []
    for f in files:
        s = open(f, encoding='utf-8').read()
        m = re.search(r'<aside class="up-card[^"]*" id="resultBridge".*?</aside>', s, re.S)
        if not m:
            continue
        for u in ANCHOR_RE.findall(m.group(0)):
            q = parse_qs(urlsplit(u.replace('&amp;', '&')).query)
            if (q.get('utm_source') != ['calc_result'] or q.get('utm_medium') != ['inline_cta']
                    or not q.get('utm_content', [''])[0].startswith('result_bridge')):
                bridge_bad.append((f, u[:100]))
    log(not bridge_bad, 'resultBridge 링크 전부 utm_source=calc_result · utm_medium=inline_cta · utm_content=result_bridge_*', str(bridge_bad[:2]))
    log(not raw_amp, 'href 쿼리 & → &amp; 이스케이프 누락 0', str(raw_amp[:2]))

    # 70% hook on the 62/63 pages
    for f in ('w2-tips-overtime-deduction-calculator.html', 'education-freedom-tax-credit-calculator.html'):
        s = open(f, encoding='utf-8').read()
        log('code FIRST10' in s and 'Whop' in s, f'{f}: 70% FIRST10 + Whop')

    # kits.html
    k = open('kits.html', encoding='utf-8').read()
    n, bad, srcs, raws = check_utms('kits.html', 'korakit_hub')
    log(n >= 100 and not bad and raws == 0 and set(srcs) == {'korakit_hub'},
        f'kits.html: 마켓 링크 {n}개 UTM 5종 · utm_source=korakit_hub', str(dict(srcs)))
    log('70% OFF' in k and 'FIRST10' in k and 'FIRST10SALE70' in k, 'kits.html: 70% 후크 · FIRST10 · FIRST10SALE70')
    for txt in ('whop.com/korakit-lab', 'korakitlab.itch.io', 'teacherspayteachers.com/store/korakit-lab',
                'buymeacoffee.com/korakitlab', 'Also on open marketplaces', 'five checkouts'):
        log(txt in k, f'kits.html: "{txt}" 포함')
    log(k.count('class="store"') >= 8, 'kits.html: 스토어 카드 5대 마켓 + 오픈 3곳', str(k.count('class="store"')))
    log('"https://whop.com/korakit-lab/"' in k and '"https://korakitlab.itch.io/"' in k
        and '"https://www.teacherspayteachers.com/store/korakit-lab"' in k
        and '"https://buymeacoffee.com/korakitlab"' in k, 'kits.html: sameAs에 Whop·itch·TpT·BMC 추가')

    # index.html
    i = open('index.html', encoding='utf-8').read()
    n, bad, srcs, raws = check_utms('index.html', 'korakit_home')
    log(not bad and set(srcs) == {'korakit_home'}, f'index.html: 마켓 링크 {n}개 UTM 5종 · utm_source=korakit_home',
        str(dict(srcs)))
    log('foot-kit-deal' in i and '70% OFF' in i and 'whop.com/korakit-lab' in i, 'index.html: 70% Launch Sale 줄 + Whop')
    log('foot-kit-open' in i and 'teacherspayteachers.com' in i and 'buymeacoffee.com' in i,
        'index.html: 오픈 마켓 3곳 줄')
    log('"https://whop.com/korakit-lab/"' in i and '"https://korakitlab.itch.io/"' in i,
        'index.html: sameAs에 Whop·itch·TpT·BMC 추가')

    # local link sanity: every ./ or ../ href resolves to an existing file
    missing = []
    for f in files + sorted(NEW2) + ['kits.html', 'index.html']:
        base = os.path.dirname(f) or '.'
        s = open(f, encoding='utf-8').read()
        for href in re.findall(r'href="(\.{1,2}/[^"#?]+\.html)', s):
            p = os.path.normpath(os.path.join(base, href))
            if not os.path.exists(p):
                missing.append((f, href))
    log(not missing, '로컬 .html 링크 전부 존재', str(missing[:3]))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def browser_checks():
    from playwright.sync_api import sync_playwright
    srv = socketserver.TCPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=ROOT))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{port}/'
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={'width': 1440, 'height': 1000})
            samples = ['401k-roth-ira-fire-retirement-calculator.html', 'airbnb-str-tax-depreciation-calculator.html',
                       'homebuyer-cash-to-close-calculator.html', 'w2-tips-overtime-deduction-calculator.html',
                       'education-freedom-tax-credit-calculator.html', 'states/alaska-llc-vs-scorp-tax-calculator.html',
                       'states-renovation/texas-home-renovation-cost-calculator.html', 'kits.html', 'states-airbnb/index.html']
            for f in samples:
                pg = ctx.new_page()
                errs = []
                pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
                pg.on('pageerror', lambda e: errs.append(str(e)))
                pg.goto(base + f, wait_until='networkidle')
                pg.wait_for_timeout(250)
                ov = pg.evaluate('document.documentElement.scrollWidth - window.innerWidth')
                bar_ok = True
                if f.endswith('-calculator.html'):
                    bar_ok = pg.locator('#launch-special-bar a').count() >= 7
                    bar_ok = bar_ok and pg.locator('#resCta [data-funnel="markets"] a').count() >= 7
                    bar_ok = bar_ok and pg.locator('section.cta-grid .cta-main [data-funnel="markets"] a').count() >= 7
                log(len(errs) == 0 and ov <= 0 and bar_ok, f'{f}: 콘솔 에러 0 · 오버플로 0 · 마켓 링크 렌더', f'errs={errs[:1]} ov={ov}')
                pg.close()

            # sale auto-retire after 2026-12-27 23:59 KST
            end_js = "Date.now = () => Date.parse('2026-12-28T00:00:05+09:00');"
            for f in ('401k-roth-ira-fire-retirement-calculator.html',
                      'airbnb-str-tax-depreciation-calculator.html',
                      'w2-tips-overtime-deduction-calculator.html'):
                pg = ctx.new_page()
                pg.add_init_script(end_js)
                pg.goto(base + f, wait_until='domcontentloaded')
                pg.wait_for_timeout(300)
                left = pg.evaluate("document.querySelectorAll('.sale-flag, .rc-sale, .sale-only').length")
                log(left == 0, f'{f}: 12-27 23:59 KST 이후 세일 배지·할인가 자동 제거 (남은 {left})')
                pg.close()
            b.close()
    finally:
        srv.shutdown()


def main():
    static_checks()
    browser_checks()
    passed = sum(1 for ok, _, _ in results if ok)
    print(f'\n{passed}/{len(results)} checks passed')
    sys.exit(0 if passed == len(results) else 1)


if __name__ == '__main__':
    main()
