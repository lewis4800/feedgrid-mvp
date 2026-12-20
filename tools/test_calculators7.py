#!/usr/bin/env python3
"""KoraKit Lab 무료 계산기 12종 구매전환(CRO) 고도화 검증 — Playwright headless, 로컬 HTTP 서버 자체 기동.

실행:  python3 tools/test_calculators7.py
검증:
  - 12종 각각: 하단 CTA 메인 카드에 assets/previews/kit-XX.webp(640px, 40~70KB) 삽입 · 이미지 로드 100%
  - "Launch Sale: 20% Off on Etsy (Dec 20–27)" 배지(하단 카드 + 결과 직하 res-cta)와 Etsy 리스팅 링크
  - "Etsy 20% Off Launch Sale (Dec 20–27): $17.90 → $14.32" 할인 실구매가 안내 (#resCta .rc-price + .cta-main .cta-sale-price)
  - 신뢰 배지 요약: "Instant download" · "0 formula errors verified · N live formulas" · "N-tab Excel & Google Sheets + N-page PDF playbook"
  - "Export your numbers into the full N-tab Excel & Google Sheets OS" 문구
  - 데스크톱 1440px 2열(이미지 | 본문) 배치, 모바일 390px 세로 스택, 가로 넘침 0, 콘솔 에러 0
  - 2026-12-27 23:59 KST 이후: .sale-flag/.rc-sale/.sale-only 자동 제거 · 신뢰 배지 유지 (Date.now 모킹)
  - kits.html: title/meta/hero 55 Digital Kits + 3 Chrome Extensions (58 Total Products) · 12 Free Calculators,
    상단 세일 배너(Launch Sale · 20% Off on Etsy through Dec 27), Etsy 20% Off Sale 필터(칩 클릭),
    주력 키트 17종 스펙 pill(N tabs · live formulas · N-page PDF · instant download),
    키트 12종 → 무료 계산기 진입 링크(.calc-link), 스토어 active listings 최신 수치(2026-12-20)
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
SALE_END_JS = "Date.now = () => Date.parse('2026-12-28T00:00:05+09:00');"

# file, preview kit, tabs, Etsy listing substring, base price, 20% off price, formulas, PDF label
CALCS = [
    ("etsy-fee-calculator.html", "kit-03", 7, "etsy.com/listing/4642620070", "14.90", "11.92", "702", "2-page Quickstart PDF"),
    ("1099-tax-calculator.html", "kit-20", 7, "etsy.com/listing/4642611136", "22.00", "17.60", "685", "18-page PDF playbook"),
    ("airbnb-cohost-calculator.html", "kit-36", 6, "etsy.com/listing/4643059826", "24.90", "19.92", "377", "16-page PDF playbook"),
    ("homebuyer-cash-to-close-calculator.html", "kit-27", 7, "etsy.com/listing/4642604465", "22.00", "17.60", "464", "16-page PDF playbook"),
    ("import-tariff-landed-cost-calculator.html", "kit-43", 9, "etsy.com/listing/4643246721", "12.90", "10.32", "1,140", "14-page PDF playbook"),
    ("restaurant-food-cost-calculator.html", "kit-44", 8, "etsy.com/listing/4643237222", "13.90", "11.12", "1,261", "14-page PDF playbook"),
    ("saas-unit-economics-runway-calculator.html", "kit-47", 7, "etsy.com/listing/4643298873", "17.90", "14.32", "1,898", "14-page PDF playbook"),
    ("tiktok-shop-margin-calculator.html", "kit-51", 9, "etsy.com/listing/4643958951", "12.90", "10.32", "3,004", "14-page PDF playbook"),
    ("debt-snowball-avalanche-fire-calculator.html", "kit-55", 9, "etsy.com/listing/4644030847", "11.90", "9.52", "5,631", "14-page PDF playbook"),
    ("small-business-quarterly-tax-calculator.html", "kit-56", 9, "etsy.com/listing/4644025326", "12.90", "10.32", "3,880", "14-page PDF playbook"),
    ("wedding-budget-vendor-calculator.html", "kit-57", 9, "etsy.com/listing/4644141598", "7.90", "6.32", "2,896", "14-page PDF playbook"),
    ("home-renovation-roi-bid-calculator.html", "kit-58", 9, "etsy.com/listing/4644142674", "11.90", "9.52", "2,622", "14-page PDF playbook"),
    ("airbnb-str-tax-depreciation-calculator.html", "kit-42", 8, "etsy.com/listing/4643172770", "10.90", "8.72", "818", "14-page PDF playbook"),
    ("youtube-rpm-creator-profit-calculator.html", "kit-45", 9, "etsy.com/listing/4643270567", "9.90", "7.92", "1,073", "14-page PDF playbook"),
    ("gc-construction-job-cost-retainage-calculator.html", "kit-48", 9, "etsy.com/listing/4643290794", "13.90", "11.12", "1,750", "14-page PDF playbook"),
    ("mortgage-extra-payment-payoff-calculator.html", "kit-55", 9, "etsy.com/listing/4644030847", "11.90", "9.52", "5,631", "14-page PDF playbook"),
    ("llc-vs-scorp-tax-savings-calculator.html", "kit-56", 9, "etsy.com/listing/4644025326", "12.90", "10.32", "3,880", "14-page PDF playbook"),
    ("etsy-vs-shopify-profit-margin-calculator.html", "kit-43", 9, "etsy.com/listing/4643246721", "12.90", "10.32", "1,140", "14-page PDF playbook"),
    ("401k-roth-ira-fire-retirement-calculator.html", "kit-55", 9, "etsy.com/listing/4644030847", "11.90", "9.52", "5,631", "14-page PDF playbook"),
    ("freelance-hourly-rate-retainer-calculator.html", "kit-20", 7, "etsy.com/listing/4642611136", "22.00", "17.60", "685", "18-page PDF playbook"),
    ("ecommerce-roas-break-even-calculator.html", "kit-43", 9, "etsy.com/listing/4643246721", "12.90", "10.32", "1,140", "14-page PDF playbook"),
]

KIT_SPECS = {
    "kit-6": "7 tabs \u00b7 702 live formulas \u00b7 2-page PDF \u00b7 instant download",
    "kit-20": "7 tabs \u00b7 685 live formulas \u00b7 18-page PDF \u00b7 instant download",
    "kit-27": "7 tabs \u00b7 464 live formulas \u00b7 16-page PDF \u00b7 instant download",
    "kit-36": "6 tabs \u00b7 377 live formulas \u00b7 16-page PDF \u00b7 instant download",
    "kit-41": "8 tabs \u00b7 559 live formulas \u00b7 14-page PDF \u00b7 instant download",
    "kit-42": "8 tabs \u00b7 818 live formulas \u00b7 What-If Studio \u00b7 14-page PDF \u00b7 instant download",
    "kit-43": "9 tabs \u00b7 1,140 live formulas \u00b7 What-If Studio \u00b7 14-page PDF \u00b7 instant download",
    "kit-44": "8 tabs \u00b7 1,261 live formulas \u00b7 What-If Studio \u00b7 14-page PDF \u00b7 instant download",
    "kit-45": "9 tabs \u00b7 1,073 live formulas \u00b7 What-If Studio \u00b7 14-page PDF \u00b7 instant download",
    "kit-47": "7 tabs \u00b7 1,898 live formulas \u00b7 14-page PDF \u00b7 instant download",
    "kit-48": "9 tabs \u00b7 1,750 live formulas \u00b7 What-If Studio \u00b7 14-page PDF \u00b7 instant download",
    "kit-51-tiktok": "9 tabs \u00b7 3,004 live formulas \u00b7 What-If Studio \u00b7 14-page PDF \u00b7 instant download",
    "kit-52-medspa": "8 tabs \u00b7 2,452 live formulas \u00b7 14-page PDF \u00b7 instant download",
    "kit-53-vet": "8 tabs \u00b7 6,022 live formulas \u00b7 14-page PDF \u00b7 instant download",
    "kit-54-dental": "8 tabs \u00b7 6,022 live formulas \u00b7 14-page PDF \u00b7 instant download",
    "kit-55-finance": "9 tabs \u00b7 5,631 live formulas \u00b7 What-If Studio \u00b7 14-page PDF \u00b7 instant download",
    "kit-56-bookkeeping": "9 tabs \u00b7 3,880 live formulas \u00b7 What-If Studio \u00b7 14-page PDF \u00b7 instant download",
    "kit-57-wedding": "9 tabs \u00b7 2,896 live formulas \u00b7 What-If Studio \u00b7 14-page PDF \u00b7 instant download",
    "kit-58-renovation": "9 tabs \u00b7 2,622 live formulas \u00b7 What-If Studio \u00b7 14-page PDF \u00b7 instant download",
}

# v2 kit cards: price, Etsy listing, desc keywords
KIT_V2 = {
    "kit-42": ("10.90", "4643172770", "818 formulas"),
    "kit-43": ("12.90", "4643246721", "1,140 formulas"),
    "kit-44": ("13.90", "4643237222", "1,261 formulas"),
    "kit-45": ("9.90", "4643270567", "1,073 formulas"),
    "kit-48": ("13.90", "4643290794", "1,750 formulas"),
    "kit-51-tiktok": ("12.90", "4643958951", "3,004 formulas"),
    "kit-55-finance": ("11.90", "4644030847", "5,631 formulas"),
    "kit-56-bookkeeping": ("12.90", "4644025326", "3,880 formulas"),
    "kit-57-wedding": ("7.90", "4644141598", "2,896 formulas"),
    "kit-58-renovation": ("11.90", "4644142674", "2,622 formulas"),
}

KIT_CALC_LINKS = {
    "kit-6": "etsy-fee-calculator.html",
    "kit-20": "1099-tax-calculator.html",
    "kit-27": "homebuyer-cash-to-close-calculator.html",
    "kit-36": "airbnb-cohost-calculator.html",
    "kit-43": "import-tariff-landed-cost-calculator.html",
    "kit-44": "restaurant-food-cost-calculator.html",
    "kit-47": "saas-unit-economics-runway-calculator.html",
    "kit-51-tiktok": "tiktok-shop-margin-calculator.html",
    "kit-55-finance": "debt-snowball-avalanche-fire-calculator.html",
    "kit-56-bookkeeping": "small-business-quarterly-tax-calculator.html",
    "kit-57-wedding": "wedding-budget-vendor-calculator.html",
    "kit-58-renovation": "home-renovation-roi-bid-calculator.html",
    "kit-42": "airbnb-str-tax-depreciation-calculator.html",
    "kit-45": "youtube-rpm-creator-profit-calculator.html",
    "kit-48": "gc-construction-job-cost-retainage-calculator.html",
}

SALE_LABEL = "Launch Sale: 20% Off on Etsy (Dec 20\u201327)"
V2_KITS = {"kit-42", "kit-43", "kit-44", "kit-45", "kit-48", "kit-51", "kit-55", "kit-56", "kit-57", "kit-58"}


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


def expected_trust(tabs, formulas, pdf, v2=False, extra=None):
    pills = [
        "Instant download",
        "0 formula errors verified \u00b7 " + formulas + " live formulas",
        str(tabs) + "-tab Excel & Google Sheets + " + pdf,
    ]
    if v2:
        pills.append("New What-If Scenario Studio tab")
    if extra:
        pills.append(extra)
    return pills


def main():
    srv, port = start_server()
    base = f"http://127.0.0.1:{port}/"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)

            for fname, kit, tabs, etsy, base_price, sale_price, formulas, pdf in CALCS:
                exp_label = SALE_LABEL
                exp_rc_label = SALE_LABEL + " \u2192"
                exp_price = f"Etsy 20% Off Launch Sale (Dec 20\u201327): ${base_price} \u2192 ${sale_price}"
                extra_trust = "Reserve Dashboard + Quarterly 1040-ES safe harbor" if fname == "freelance-hourly-rate-retainer-calculator.html" else None
                exp_trust = expected_trust(tabs, formulas, pdf, kit in V2_KITS, extra_trust)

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
                    const sp = card.querySelector('.cta-sale-price');
                    const tr = card.querySelector('.cta-trust');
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
                      salePrice: sp ? sp.textContent.trim() : null,
                      saleOnly: sp ? sp.classList.contains('sale-only') : false,
                      trust: tr ? Array.from(tr.querySelectorAll('span')).map(s => s.textContent.trim()) : null,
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
                    log(norm(info["flag"]) == exp_label,
                        f"{kit}: 하단 카드 세일 배지 문구", norm(info["flag"]))
                    log(etsy in (info["flagHref"] or ""),
                        f"{kit}: 세일 배지 Etsy 리스팅 링크", str(info["flagHref"]))
                    log(norm(info["salePrice"]) == exp_price and info["saleOnly"],
                        f"{kit}: 하단 카드 할인 후 실구매가 안내", norm(info["salePrice"]))
                    log(info["trust"] == exp_trust and len(exp_trust) == (4 if (kit in V2_KITS or extra_trust) else 3),
                        f"{kit}: 하단 카드 신뢰 배지 {len(exp_trust)}종" + (" (v2 What-If Studio 포함)" if kit in V2_KITS else ""), str(info["trust"]))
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
                    const sp = c.querySelector('.rc-price');
                    const tr = c.querySelector('.rc-trust');
                    return { flag: a ? a.textContent.trim() : null, href: a ? a.getAttribute('href') : null,
                             first: c.firstElementChild ? c.firstElementChild.className : '',
                             hasBtn: !!btn,
                             salePrice: sp ? sp.textContent.trim() : null,
                             saleOnly: sp ? sp.classList.contains('sale-only') : false,
                             trust: tr ? Array.from(tr.querySelectorAll('span')).map(s => s.textContent.trim()) : null };
                }""")
                log(rc is not None and norm(rc["flag"]) == exp_rc_label and rc["first"].find("rc-sale") > -1
                    and rc["hasBtn"],
                    f"{kit}: 결과 직하 CTA 세일 배지 + 기존 버튼 유지", norm(rc["flag"]) if rc else "none")
                log(bool(rc) and etsy in (rc["href"] or ""),
                    f"{kit}: 결과 직하 세일 배지 Etsy 링크", str(rc["href"] if rc else None))
                log(bool(rc) and norm(rc["salePrice"]) == exp_price and rc["saleOnly"],
                    f"{kit}: 결과 직하 할인 후 실구매가 안내", norm(rc["salePrice"]) if rc else "none")
                log(bool(rc) and rc["trust"] == exp_trust,
                    f"{kit}: 결과 직하 신뢰 배지 {len(exp_trust)}종" + (" (v2 What-If Studio 포함)" if kit in V2_KITS else ""), str(rc["trust"] if rc else None))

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
                    page.locator("#resCta").screenshot(path=os.path.join(SHOTS, f"rescta_{kit}_desktop.png"))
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
                    const sp = card.querySelector('.cta-sale-price');
                    const tr = card.querySelector('.cta-trust');
                    const ir = img.getBoundingClientRect(), br = body.getBoundingClientRect(), fr = flag.getBoundingClientRect();
                    const sr = sp.getBoundingClientRect(), trc = tr.getBoundingClientRect();
                    return { imgB: ir.bottom, imgW: ir.width, bodyT: br.top, bodyL: br.left, bodyR: br.right,
                             flagR: fr.right, flagW: fr.width, priceR: sr.right, trustR: trc.right,
                             cols: getComputedStyle(card).gridTemplateColumns };
                }""")
                stacked = mi["imgB"] <= mi["bodyT"] + 0.5
                log(stacked, f"{kit}: 모바일 390px 세로 스택", f"imgB={mi['imgB']:.0f} bodyT={mi['bodyT']:.0f} cols={mi['cols']}")
                log(mi["flagR"] <= 390 and mi["bodyR"] <= 390 and mi["priceR"] <= 390 and mi["trustR"] <= 390,
                    f"{kit}: 모바일 배지·가격·신뢰배지 화면 폭 안",
                    f"flagR={mi['flagR']:.0f} priceR={mi['priceR']:.0f} trustR={mi['trustR']:.0f} bodyR={mi['bodyR']:.0f}")
                msw = mp.evaluate("document.documentElement.scrollWidth")
                miw = mp.evaluate("window.innerWidth")
                log(msw <= miw, f"{kit}: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
                log(len(merr) == 0, f"{kit}: 모바일 콘솔 에러 0", str(merr[:2]))
                if kit in ("kit-43", "kit-57"):
                    mp.locator("section.cta-grid .cta-main").screenshot(path=os.path.join(SHOTS, f"cta_{kit}_mobile.png"))
                mp.close()

            # ===================================================== expiry: after 2026-12-27 23:59 KST
            exp_ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            exp_ctx.add_init_script(SALE_END_JS)
            ep = exp_ctx.new_page()
            for fname, kit, tabs, etsy, base_price, sale_price, formulas, pdf in CALCS:
                ep.goto(base + fname, wait_until="networkidle")
                ep.wait_for_timeout(80)
                e = ep.evaluate("""() => ({
                    sale: document.querySelectorAll('.sale-flag, .rc-sale, .sale-only').length,
                    rt: !!document.querySelector('.rc-trust'),
                    ct: !!document.querySelector('.cta-trust'),
                    price: document.querySelectorAll('.rc-price, .cta-sale-price').length
                })""")
                log(e["sale"] == 0 and e["price"] == 0 and e["rt"] and e["ct"],
                    f"{kit}: 세일 종료(12-27 23:59 KST) 후 세일 배지·할인가 자동 제거 · 신뢰 배지 유지", json.dumps(e))
            ep.goto(base + "kits.html", wait_until="networkidle")
            ep.wait_for_timeout(80)
            ek = ep.evaluate("""() => ({
                bar: document.querySelectorAll('.sale-bar').length,
                saleOnly: document.querySelectorAll('.sale-only').length,
                filters: document.querySelectorAll('.chip').length,
                cards: document.querySelectorAll('#grid .card').length
            })""")
            log(ek["bar"] == 0 and ek["saleOnly"] == 0 and ek["filters"] >= 13 and ek["cards"] == 59,
                "kits.html: 세일 종료 후 상단 세일 배너 자동 제거 · 필터·카드 유지", json.dumps(ek))
            ep.screenshot(path=os.path.join(SHOTS, "kits_after_sale_desktop.png"))
            exp_ctx.close()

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
                const b = bar ? bar.getBoundingClientRect() : null;
                const h = head ? head.getBoundingClientRect() : null;
                const stats = Array.from(document.querySelectorAll('.stats .stat')).map(s => s.textContent.trim());
                const desc = document.querySelector('meta[name="description"]') ? document.querySelector('meta[name="description"]').getAttribute('content') : '';
                const chip = document.querySelector('.chip[data-f="sale"]');
                const stores = Array.from(document.querySelectorAll('#stores .store')).map(s => s.textContent.replace(/\\s+/g, ' ').trim());
                const saleLinks = Array.from(document.querySelectorAll('#grid .card')).filter(c => c.querySelector('a[href*="etsy.com"]')).length;
                return {
                  title: document.title,
                  desc,
                  barText: bar ? bar.textContent.replace(/\\s+/g, ' ').trim() : null,
                  barHref: a ? a.getAttribute('href') : null,
                  above: !!(b && h && b.top < h.top),
                  barW: b ? b.width : 0, barH: b ? b.height : 0,
                  nSpecs: specs.length, specs,
                  stats,
                  saleChip: chip ? chip.textContent.replace(/\\s+/g, ' ').trim() : null,
                  saleLinks,
                  stores,
                  freeTools: document.querySelectorAll('#free-tools a').length,
                  storeCounts: (document.getElementById('store-counts') || {}).textContent || ''
                };
            }""")

            log("55 Digital Kits" in k["title"] and "3 Chrome Extensions" in k["title"] and "21 Free Calculators" in k["title"],
                "kits.html: title 55 Digital Kits + 3 Chrome Extensions + 21 Free Calculators", k["title"])
            log("58 products" in k["desc"] and "21 free" in k["desc"],
                "kits.html: meta description 58 products · 21 free calculators", k["desc"][:110])
            want_stats = ["55 digital kits", "3 Chrome extensions", "58 total products", "21 free calculators"]
            log(all(any(w.lower() in st.lower() for st in k["stats"]) for w in want_stats),
                "kits.html: 히어로 stats 55 kits · 3 extensions · 58 products · 12 calculators", str(k["stats"]))
            bt = norm(k["barText"])
            log(k["barText"] is not None and "Launch Sale" in bt and "20% Off on Etsy through Dec 27" in bt
                and k["barHref"] == ETSY_SHOP,
                "kits.html: 상단 세일 배너 문구 + Etsy 링크", bt[:120])
            log(k["above"] and k["barH"] < 80, "kits.html: 세일 배너가 사이트 헤더 위 · 슬림 바", f"h={k['barH']:.0f} w={k['barW']:.0f}")
            log(k["nSpecs"] == len(KIT_SPECS) and len(KIT_SPECS) == 19, "kits.html: 주력 키트 스펙 pill 19개 (v2 10종 포함)", str(k["nSpecs"]))
            missing = [kid for kid, txt in KIT_SPECS.items()
                       if page.evaluate("(id) => { const el = document.querySelector('#' + id + ' .spec'); return el ? el.textContent.trim() : null; }", kid) != txt]
            log(len(missing) == 0, "kits.html: 키트별 스펙 문구 일치 (v2: N tabs · live formulas · What-If Studio · N-page PDF · instant download)", str(missing))
            v2_bad = []
            for kid, (pr, listing, kw) in KIT_V2.items():
                got = page.evaluate("""(id) => { const c = document.querySelector('#' + id); if (!c) return null;
                    return { price: (c.querySelector('.price') || {}).textContent || '',
                             btn: (c.querySelector('a.btn') || {}).textContent || '',
                             href: (c.querySelector('a.btn') || {}).getAttribute('href') || '',
                             desc: (c.querySelector('p:not(.spec):not(.calc-link)') || {}).textContent || '' }; }""", kid)
                if (not got or got["price"].strip() != "$" + pr or ("$" + pr) not in got["btn"]
                        or listing not in got["href"] or kw not in got["desc"] or "What-If" not in got["desc"]):
                    v2_bad.append((kid, got))
            log(len(v2_bad) == 0, "kits.html: v2 10종 카드 가격·구매버튼·Etsy 링크·v2 설명(수식 수·What-If Studio)", str(v2_bad)[:300])
            log(k["saleChip"] is not None and "Etsy 20% Off Sale" in k["saleChip"],
                "kits.html: Etsy 20% Off Sale 필터 칩 존재", str(k["saleChip"]))
            log(k["saleChip"] is not None and str(k["saleLinks"]) in k["saleChip"],
                "kits.html: 세일 필터 카운트 = Etsy 링크 카드 수", f"{k['saleLinks']} / {k['saleChip']}")
            # click the sale filter
            page.click('button.chip[data-f="sale"]')
            page.wait_for_timeout(150)
            vis = page.evaluate("""() => ({
                visible: Array.from(document.querySelectorAll('#grid .card')).filter(c => !c.hidden).length,
                count: document.getElementById('count').textContent.trim(),
                pressed: document.querySelector('.chip[data-f="sale"]').getAttribute('aria-pressed')
            })""")
            log(vis["visible"] == k["saleLinks"] and vis["visible"] == 25 and vis["pressed"] == "true",
                "kits.html: Etsy 20% Off Sale 필터 클릭 → Etsy 카드만 노출", json.dumps(vis))
            page.click('button.chip[data-f="all"]')
            page.wait_for_timeout(120)
            back = page.evaluate("document.getElementById('count').textContent.trim()")
            log(back == "59 of 59 products shown", "kits.html: All products 필터 복귀", back)

            # calculator cross-links on kit cards
            got_links = page.evaluate("""() => {
                const out = {};
                document.querySelectorAll('#grid .card').forEach(c => {
                    const a = c.querySelector('.calc-link a');
                    if (a) out[c.id] = a.getAttribute('href');
                });
                return out;
            }""")
            link_ok = (len(got_links) == len(KIT_CALC_LINKS)
                       and all(got_links.get(k_) == "./" + v for k_, v in KIT_CALC_LINKS.items()))
            log(link_ok, "kits.html: 키트 15종 카드에 무료 계산기 진입 링크", json.dumps(got_links))

            # store cards
            store_txt = " || ".join(k["stores"])
            log("52 active listings" in store_txt and "20% off through Dec 27" in store_txt
                and "55 active listings" in store_txt and "30 active listings" in store_txt,
                "kits.html: 스토어 카드 active listings 최신화 + Etsy 세일 표기", store_txt[:150])
            log("58 products live" in k["storeCounts"] and "Etsy 52" in k["storeCounts"],
                "kits.html: 스토어 하단 카운트 안내 (58 products live · Etsy 52)", k["storeCounts"][:120])

            # stale copy must be gone
            body_txt = page.inner_text("body")
            stale = [s for s in ("Shop-Wide", "53 Digital Kits", "52 live listings", "30 live listings", "55 live listings", "$12\u2013$29", "$12&ndash;$29", "5,575 live formulas", "3,824 live formulas", "2,840 live formulas", "2,566 live formulas", "2,948 live formulas", "1,205 live formulas", "1,084 live formulas") if s in body_txt]
            log(len(stale) == 0, "kits.html: 구버전 문구(Shop-Wide · 52 live listings 등) 잔존 0", str(stale))

            log(k["freeTools"] == 21, "kits.html: 무료 계산기 카드 21개 유지", str(k["freeTools"]))
            bad = page.evaluate("Array.from(document.images).filter(i => !i.complete || i.naturalWidth === 0).map(i => i.src)")
            log(len(bad) == 0, "kits.html: 이미지 로드 실패 0", str(bad))
            log(len(kerr) == 0, "kits.html: 데스크톱 콘솔 에러 0", str(kerr[:2]))
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "kits.html: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.screenshot(path=os.path.join(SHOTS, "kits_sale_desktop.png"))
            page.locator("#kit-43").screenshot(path=os.path.join(SHOTS, "kits_kit43_card.png"))
            page.locator("#free-tools").screenshot(path=os.path.join(SHOTS, "kits_free_tools.png"))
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
            log(barR["r"] <= 390, "kits.html: 모바일 세일 배너 화면 폭 안", json.dumps({k_: round(v) for k_, v in barR.items()}))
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
