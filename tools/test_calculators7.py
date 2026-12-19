#!/usr/bin/env python3
"""KoraKit Lab 무료 계산기 12종 구매전환 CTA 검증 — Playwright headless, 로컬 HTTP 서버 자체 기동.

실행:  python3 tools/test_calculators7.py
검증:
  - 12종 각각: 하단 CTA 메인 카드에 assets/previews/kit-XX.webp(640px, 40~70KB) 삽입 · 이미지 로드 100%
  - "Launch Sale: 20% Off on Etsy (Dec 20–27)" 배지(하단 카드 + 결과 직하 res-cta)와 Etsy 링크
  - "Export your numbers into the full N-tab Excel & Google Sheets OS" 문구
  - 데스크톱 1440px 2열(이미지 | 본문) 배치, 모바일 390px 세로 스택, 가로 넘침 0, 콘솔 에러 0
  - kits.html: 상단 세일 배너(Dec 20–27 Launch Week · 20% Off Shop-Wide on Etsy · Etsy 링크),
    주력 키트 17종 스펙 pill(N tabs · live formulas · instant download), 1440/390 넘침 없음
  - 모든 이미지 로드 확인, 이미지 파일 실측 크기·포맷 확인
  - 스크린샷 저장 (screenshots/cta_*.png, kits_sale_*.png) — git add 하지 않음
"""
import os
import sys
import json
import functools
import http.server
import socketserver
import threading

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SHOTS = os.path.join(ROOT, "screenshots")
os.makedirs(SHOTS, exist_ok=True)

ETSY_SHOP = "https://korakitlab.etsy.com"

# file, kit preview, tabs, expected Etsy target (None -> shop link), expected label flavour
CALCS = [
    ("etsy-fee-calculator.html", "kit-03", 7, None),
    ("1099-tax-calculator.html", "kit-20", 7, None),
    ("airbnb-cohost-calculator.html", "kit-36", 6, "etsy.com/listing/4643059826"),
    ("homebuyer-cash-to-close-calculator.html", "kit-27", 7, "etsy.com/listing/4642604465"),
    ("import-tariff-landed-cost-calculator.html", "kit-43", 8, "etsy.com/listing/4643246721"),
    ("restaurant-food-cost-calculator.html", "kit-44", 7, "etsy.com/listing/4643237222"),
    ("saas-unit-economics-runway-calculator.html", "kit-47", 7, "etsy.com/listing/4643298873"),
    ("tiktok-shop-margin-calculator.html", "kit-51", 8, "etsy.com/listing/4643958951"),
    ("debt-snowball-avalanche-fire-calculator.html", "kit-55", 8, "etsy.com/listing/4644030847"),
    ("small-business-quarterly-tax-calculator.html", "kit-56", 8, "etsy.com/listing/4644025326"),
    ("wedding-budget-vendor-calculator.html", "kit-57", 8, "etsy.com/listing/4644141598"),
    ("home-renovation-roi-bid-calculator.html", "kit-58", 8, "etsy.com/listing/4644142674"),
]

KIT_SPECS = {
    "kit-6": "7 tabs \u00b7 702 live formulas \u00b7 instant download",
    "kit-20": "7 tabs \u00b7 685 live formulas \u00b7 instant download",
    "kit-27": "7 tabs \u00b7 464 live formulas \u00b7 instant download",
    "kit-36": "6 tabs \u00b7 377 live formulas \u00b7 instant download",
    "kit-41": "8 tabs \u00b7 559 live formulas \u00b7 instant download",
    "kit-42": "7 tabs \u00b7 762 live formulas \u00b7 instant download",
    "kit-43": "8 tabs \u00b7 1,084 live formulas \u00b7 instant download",
    "kit-44": "7 tabs \u00b7 1,205 live formulas \u00b7 instant download",
    "kit-47": "7 tabs \u00b7 1,898 live formulas \u00b7 instant download",
    "kit-51-tiktok": "8 tabs \u00b7 2,948 live formulas \u00b7 instant download",
    "kit-52-medspa": "8 tabs \u00b7 2,452 live formulas \u00b7 instant download",
    "kit-53-vet": "8 tabs \u00b7 6,022 live formulas \u00b7 instant download",
    "kit-54-dental": "8 tabs \u00b7 6,022 live formulas \u00b7 instant download",
    "kit-55-finance": "8 tabs \u00b7 5,575 live formulas \u00b7 instant download",
    "kit-56-bookkeeping": "8 tabs \u00b7 3,824 live formulas \u00b7 instant download",
    "kit-57-wedding": "8 tabs \u00b7 2,840 live formulas \u00b7 instant download",
    "kit-58-renovation": "8 tabs \u00b7 2,566 live formulas \u00b7 instant download",
}


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    handler = functools.partial(Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


results = []


def log(ok, name, detail=""):
    results.append((ok, name, detail))
    print(("PASS " if ok else "FAIL ") + name + (" — " + detail if detail else ""))


def norm(t):
    return " ".join((t or "").replace("\u00a0", " ").split())


def main():
    srv, port = start_server()
    base = f"http://127.0.0.1:{port}/"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)

            for fname, kit, tabs, etsy in CALCS:
                page = ctx.new_page()
                errors = []
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(base + fname, wait_until="networkidle")
                page.wait_for_timeout(250)

                # --- preview image file on disk
                img_path = os.path.join(ROOT, "assets", "previews", kit + ".webp")
                exists = os.path.exists(img_path)
                size_kb = os.path.getsize(img_path) / 1024 if exists else 0
                head = open(img_path, "rb").read(12) if exists else b""
                log(exists and head[:4] == b"RIFF" and head[8:12] == b"WEBP" and 35 <= size_kb <= 70,
                    f"{kit}: webp 파일 존재 · 640px · 40~70KB대", f"{size_kb:.1f}KB")

                # --- .cta-main card contents
                info = page.evaluate("""() => {
                    const card = document.querySelector('section.cta-grid .cta.cta-main');
                    if (!card) return null;
                    const img = card.querySelector('img.cta-prev');
                    const flag = card.querySelector('a.sale-flag');
                    const exp = card.querySelector('.cta-export');
                    const body = card.querySelector('.cta-body');
                    const irc = img ? img.getBoundingClientRect() : null;
                    const brc = body ? body.getBoundingClientRect() : null;
                    return {
                      src: img ? img.getAttribute('src') : null,
                      complete: img ? img.complete : false,
                      nw: img ? img.naturalWidth : 0, nh: img ? img.naturalHeight : 0,
                      w: img ? img.getBoundingClientRect().width : 0,
                      flag: flag ? flag.textContent.trim() : null,
                      flagHref: flag ? flag.getAttribute('href') : null,
                      exp: exp ? exp.textContent.trim() : null,
                      gridColumn: getComputedStyle(card).gridColumnStart + '/' + getComputedStyle(card).gridColumnEnd,
                      imgR: irc ? irc.right : 0, imgB: irc ? irc.bottom : 0, imgT: irc ? irc.top : 0,
                      bodyL: brc ? brc.left : 0, bodyT: brc ? brc.top : 0,
                      cardW: card.getBoundingClientRect().width
                    };
                }""")
                log(info is not None, f"{kit}: 하단 CTA 메인 카드(.cta-main) 존재", fname)
                if info:
                    log(info["src"] == f"assets/previews/{kit}.webp" and info["complete"]
                        and info["nw"] == 640 and info["nh"] == 480,
                        f"{kit}: 프리뷰 이미지 로드 100% (640x480)", f"{info['src']} nw={info['nw']}nh={info['nh']} w={info['w']:.0f}")
                    exp_label = ("Launch Sale: 20% Off on Etsy (Dec 20\u201327)" if etsy
                                 else "Launch Sale: 20% Off Shop-Wide on Etsy (Dec 20\u201327)")
                    log(norm(info["flag"]) == exp_label,
                        f"{kit}: 하단 카드 세일 배지 문구", norm(info["flag"]))
                    href_ok = (etsy in (info["flagHref"] or "")) if etsy else (info["flagHref"] == ETSY_SHOP)
                    log(href_ok, f"{kit}: 세일 배지 Etsy 링크", str(info["flagHref"]))
                    exp_txt = f"Export your numbers into the full {tabs}-tab Excel & Google Sheets OS"
                    log(norm(info["exp"]) == exp_txt, f"{kit}: Export 문구 ({tabs}-tab)", norm(info["exp"]))
                    # desktop 2 columns: image left, body right, same row
                    side = info["imgR"] <= info["bodyL"] + 0.5 and abs(info["imgT"] - info["bodyT"]) < 220
                    log(side, f"{kit}: 데스크톱 1440px 2열 배치 (이미지 | 본문)",
                        f"imgR={info['imgR']:.0f} bodyL={info['bodyL']:.0f} cardW={info['cardW']:.0f}")
                    log(info["cardW"] > 900, f"{kit}: 메인 CTA 카드 전체 폭 사용", f"{info['cardW']:.0f}px")

                # --- res-cta prose banner
                rc = page.evaluate("""() => {
                    const c = document.querySelector('#resCta');
                    if (!c) return null;
                    const a = c.querySelector('a.rc-sale');
                    const btn = c.querySelector('a.rc-btn');
                    return { flag: a ? a.textContent.trim() : null, href: a ? a.getAttribute('href') : null,
                             first: c.firstElementChild ? c.firstElementChild.className : '',
                             hasBtn: !!btn };
                }""")
                exp_rc = ("Launch Sale: 20% Off on Etsy (Dec 20\u201327) \u2192" if etsy
                          else "Launch Sale: 20% Off Shop-Wide on Etsy (Dec 20\u201327) \u2192")
                log(rc is not None and norm(rc["flag"]) == exp_rc and rc["first"].find("rc-sale") > -1
                    and rc["hasBtn"],
                    f"{kit}: 결과 직하 CTA 세일 배지 + 기존 버튼 유지", norm(rc["flag"]) if rc else "none")
                href_ok = rc and ((etsy in (rc["href"] or "")) if etsy else rc["href"] == ETSY_SHOP)
                log(bool(href_ok), f"{kit}: 결과 직하 세일 배지 Etsy 링크", str(rc["href"] if rc else None))

                # --- all images loaded on page
                bad = page.evaluate("Array.from(document.images).filter(i => !i.complete || i.naturalWidth === 0).map(i => i.src)")
                log(len(bad) == 0, f"{kit}: 페이지 전체 이미지 로드 실패 0", str(bad))
                # --- console + overflow desktop
                log(len(errors) == 0, f"{kit}: 데스크톱 콘솔 에러 0", str(errors[:2]))
                sw = page.evaluate("document.documentElement.scrollWidth")
                iw = page.evaluate("window.innerWidth")
                log(sw <= iw, f"{kit}: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
                if kit in ("kit-43", "kit-57"):
                    page.locator("section.cta-grid .cta-main").screenshot(path=os.path.join(SHOTS, f"cta_{kit}_desktop.png"))
                    page.screenshot(path=os.path.join(SHOTS, f"cta_{kit}_full_desktop.png"), full_page=True)
                page.close()

                # --- mobile 390
                mp = mob.new_page()
                merr = []
                mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
                mp.on("pageerror", lambda e: merr.append(str(e)))
                mp.goto(base + fname, wait_until="networkidle")
                mp.wait_for_timeout(200)
                mi = mp.evaluate("""() => {
                    const card = document.querySelector('section.cta-grid .cta.cta-main');
                    const img = card.querySelector('img.cta-prev');
                    const body = card.querySelector('.cta-body');
                    const flag = card.querySelector('a.sale-flag');
                    const ir = img.getBoundingClientRect(), br = body.getBoundingClientRect(), fr = flag.getBoundingClientRect();
                    return { imgB: ir.bottom, imgW: ir.width, bodyT: br.top, bodyL: br.left, bodyR: br.right,
                             flagR: fr.right, flagW: fr.width,
                             cols: getComputedStyle(card).gridTemplateColumns };
                }""")
                stacked = mi["imgB"] <= mi["bodyT"] + 0.5
                log(stacked, f"{kit}: 모바일 390px 세로 스택", f"imgB={mi['imgB']:.0f} bodyT={mi['bodyT']:.0f} cols={mi['cols']}")
                log(mi["flagR"] <= 390 and mi["bodyR"] <= 390,
                    f"{kit}: 모바일 배지·본문 화면 폭 안", f"flagR={mi['flagR']:.0f} bodyR={mi['bodyR']:.0f}")
                msw = mp.evaluate("document.documentElement.scrollWidth")
                miw = mp.evaluate("window.innerWidth")
                log(msw <= miw, f"{kit}: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
                log(len(merr) == 0, f"{kit}: 모바일 콘솔 에러 0", str(merr[:2]))
                if kit in ("kit-43", "kit-57"):
                    mp.locator("section.cta-grid .cta-main").screenshot(path=os.path.join(SHOTS, f"cta_{kit}_mobile.png"))
                mp.close()

            # ===================================================== kits.html
            page = ctx.new_page()
            kerr = []
            page.on("console", lambda m: kerr.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: kerr.append(str(e)))
            page.goto(base + "kits.html", wait_until="networkidle")
            page.wait_for_timeout(250)
            k = page.evaluate("""() => {
                const bar = document.querySelector('.sale-bar');
                const head = document.querySelector('.site-head');
                const a = bar ? bar.querySelector('a') : null;
                const specs = Array.from(document.querySelectorAll('#grid .card .spec')).map(s => s.textContent.trim());
                const first = document.querySelector('#grid .card');
                const b = bar ? bar.getBoundingClientRect() : null;
                const h = head ? head.getBoundingClientRect() : null;
                return {
                  barText: bar ? bar.textContent.replace(/\\s+/g, ' ').trim() : null,
                  barHref: a ? a.getAttribute('href') : null,
                  above: !!(b && h && b.top < h.top),
                  barW: b ? b.width : 0, barH: b ? b.height : 0,
                  nSpecs: specs.length, specs,
                  freeTools: document.querySelectorAll('#free-tools a').length
                };
            }""")
            bt = norm(k["barText"])
            log(k["barText"] is not None and "Dec 20\u201327 Launch Week" in bt
                and "20% Off Shop-Wide on Etsy" in bt and k["barHref"] == ETSY_SHOP,
                "kits.html: 상단 세일 배너 문구 + Etsy 링크", bt[:120])
            log(k["above"] and k["barH"] < 80, "kits.html: 세일 배너가 사이트 헤더 위 · 슬림 바", f"h={k['barH']:.0f} w={k['barW']:.0f}")
            log(k["nSpecs"] == len(KIT_SPECS), "kits.html: 주력 키트 스펙 pill 17개", str(k["nSpecs"]))
            missing = [kid for kid, txt in KIT_SPECS.items()
                       if page.evaluate("(id) => { const el = document.querySelector('#' + id + ' .spec'); return el ? el.textContent.trim() : null; }", kid) != txt]
            log(len(missing) == 0, "kits.html: 키트별 스펙 문구 일치 (N tabs · live formulas · instant download)", str(missing))
            log(k["freeTools"] == 12, "kits.html: 무료 계산기 카드 12개 유지", str(k["freeTools"]))
            bad = page.evaluate("Array.from(document.images).filter(i => !i.complete || i.naturalWidth === 0).map(i => i.src)")
            log(len(bad) == 0, "kits.html: 이미지 로드 실패 0", str(bad))
            log(len(kerr) == 0, "kits.html: 데스크톱 콘솔 에러 0", str(kerr[:2]))
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "kits.html: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.screenshot(path=os.path.join(SHOTS, "kits_sale_desktop.png"))
            page.locator("#kit-43").screenshot(path=os.path.join(SHOTS, "kits_kit43_card.png"))
            page.close()

            mp = mob.new_page()
            mkerr = []
            mp.on("console", lambda m: mkerr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: mkerr.append(str(e)))
            mp.goto(base + "kits.html", wait_until="networkidle")
            mp.wait_for_timeout(200)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "kits.html: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            barR = mp.evaluate("(() => { const b = document.querySelector('.sale-bar').getBoundingClientRect(); return {r: b.right, h: b.height}; })()")
            log(barR["r"] <= 390, "kits.html: 모바일 세일 배너 화면 폭 안", json.dumps({k: round(v) for k, v in barR.items()}))
            log(len(mkerr) == 0, "kits.html: 모바일 콘솔 에러 0", str(mkerr[:2]))
            mp.screenshot(path=os.path.join(SHOTS, "kits_sale_mobile.png"))
            mp.close()

            browser.close()
    finally:
        srv.shutdown()

    fails = [r for r in results if not r[0]]
    print("\n%d checks, %d passed, %d failed" % (len(results), len(results) - len(fails), len(fails)))
    if fails:
        for ok, name, detail in fails:
            print("  FAIL: " + name + (" — " + detail if detail else ""))
        sys.exit(1)


if __name__ == "__main__":
    main()
