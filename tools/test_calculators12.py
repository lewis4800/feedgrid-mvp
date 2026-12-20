#!/usr/bin/env python3
"""KoraKit Lab 무료 계산기 20·21호 검증 — Playwright headless, 로컬 HTTP 서버 자체 기동.

실행:  python3 tools/test_calculators12.py
검증:
  - freelance-hourly-rate-retainer-calculator.html (20호, N°20) 콘솔 에러 0, 계산 로직 10케이스 JS↔Python 대조
  - ecommerce-roas-break-even-calculator.html (21호, N°43) 콘솔 에러 0, 계산 로직 10케이스 JS↔Python 대조
  - 20호 기본값: 최소 시급 $113.14 · 목표 시급 $130.11 · 가동률 62.5% · 연 매출 필요 $135,771 · 1,200 billable hours
    · 리테이너 3단계 $1,301.14 / $2,472.17 / $4,684.11 · 사다리 3종(가동률·소득목표·유급휴가) + 리테이너 표 / 프리셋 4종 / 경고 엣지
  - 21호 기본값: 공헌이익 $29.60 (49.3%) · 손익분기 ROAS 2.03× · 최대 CPA $29.60 · 목표 15% ROAS 2.91× (max CPA $20.60)
    · 현재 2.5× → +$5.60/주문 (9.3%) · 사다리 4종(목표마진·반품률·COGS·ROAS) / 프리셋 4종 / 경고 엣지
  - 결과 큰 숫자 직하 CTA (20호 — N°20 Etsy 20% Off $22.00→$17.60 · Ko-fi 132833fcdc · kits.html#kit-20, Payhip 없음;
    21호 — N°43 Etsy 20% Off $12.90→$10.32 · Ko-fi bf3f6613f7 · Payhip lOoC2 · kits.html#kit-43)
  - 신뢰 배지 4종, 공식 출처/기준일(20 December 2026), JSON-LD WebApplication + FAQPage(7)
  - 2026-12-27 23:59 KST 이후 세일 배지·할인가 자동 제거 · 신뢰 배지 유지
  - sitemap.xml 21종, kits.html 무료 계산기 카드 21개 + Twenty-one working calculators + kit-20/43 calc-link,
    index.html 링크, 21종 푸터 교차링크
  - 스크린샷 저장 (screenshots/calc_freelance_*.png, calc_roas_*.png, kits_21_free_tools.png) — git add 하지 않음
"""
import os
import sys
import json
import math
import threading
import functools
import http.server
import socketserver

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SHOTS = os.path.join(ROOT, "screenshots")
os.makedirs(SHOTS, exist_ok=True)

SALE_LABEL = "Launch Sale: 20% Off on Etsy (Dec 20\u201327)"
SALE_END_JS = "Date.now = () => Date.parse('2026-12-28T00:00:05+09:00');"
NEW20 = "freelance-hourly-rate-retainer-calculator.html"
NEW21 = "ecommerce-roas-break-even-calculator.html"

CALCS21 = ["etsy-fee-calculator.html", "1099-tax-calculator.html", "airbnb-cohost-calculator.html",
           "homebuyer-cash-to-close-calculator.html", "import-tariff-landed-cost-calculator.html",
           "restaurant-food-cost-calculator.html", "saas-unit-economics-runway-calculator.html",
           "tiktok-shop-margin-calculator.html", "debt-snowball-avalanche-fire-calculator.html",
           "small-business-quarterly-tax-calculator.html", "wedding-budget-vendor-calculator.html",
           "home-renovation-roi-bid-calculator.html", "airbnb-str-tax-depreciation-calculator.html",
           "youtube-rpm-creator-profit-calculator.html", "gc-construction-job-cost-retainage-calculator.html",
           "mortgage-extra-payment-payoff-calculator.html", "llc-vs-scorp-tax-savings-calculator.html",
           "etsy-vs-shopify-profit-margin-calculator.html", "401k-roth-ira-fire-retirement-calculator.html",
           "freelance-hourly-rate-retainer-calculator.html", "ecommerce-roas-break-even-calculator.html"]


# ------------------------------------------------------------------ formatting (JS parity)
def rh(x):
    return math.floor(x + 0.5 + 1e-9)


def r2(v):
    return rh(v * 100 + 1e-9) / 100.0


def r4(v):
    return rh(v * 10000 + 1e-9) / 10000.0


def money0(v):
    neg = v < 0
    n = int(math.floor(abs(v) + 0.5))
    return ("\u2212$" if neg else "$") + f"{n:,}"


def money2(v):
    neg = v < 0
    s = f"{r2(abs(v) + 1e-9):,.2f}"
    return ("\u2212$" if neg else "$") + s


def signed_money2(v):
    if abs(v) < 0.005:
        return "$0.00"
    s = f"{r2(abs(v) + 1e-9):,.2f}"
    return ("+" if v > 0 else "\u2212") + "$" + s


def signed_money0(v):
    if abs(v) < 0.005:
        return "$0"
    n = int(math.floor(abs(v) + 0.5))
    return ("+" if v > 0 else "\u2212") + "$" + f"{n:,}"


def pct1(v):
    return f"{v * 100:.1f}%"


def roas2(v):
    return f"{r2(v):.2f}\u00d7"


# ------------------------------------------------------------------ 20호 reference: freelance rate
TIERS = [("Starter", 10, 0), ("Growth", 20, 5), ("Partner", 40, 10)]


def freelance_ref(inp):
    net = max(0.0, float(inp.get("netTarget", 0)))
    tax_rate = min(95.0, max(0.0, float(inp.get("taxRate", 0))))
    tax = tax_rate / 100.0
    bh = min(60.0, max(0.0, float(inp.get("billableHrs", 0))))
    leave = min(52.0, max(0.0, float(inp.get("leaveWeeks", 0))))
    fixed = max(0.0, float(inp.get("fixedCost", 0)))
    total = min(80.0, max(0.0, float(inp.get("totalHrs", 0))))
    buf = min(100.0, max(0.0, float(inp.get("bufferPct", 0)))) / 100.0

    pre_tax = net / (1 - tax) if tax < 1 else 0.0
    annual_fixed = fixed * 12
    revenue = pre_tax + annual_fixed
    weeks = 52 - leave
    hours_year = bh * weeks
    util = bh / total if total > 0 else 0.0
    valid = hours_year > 0 and net > 0 and tax < 1
    min_rate = revenue / hours_year if valid else 0.0
    target_rate = min_rate * (1 + buf) if valid else 0.0
    target_revenue = target_rate * hours_year if valid else 0.0
    buffer_money = target_revenue - revenue if valid else 0.0
    monthly = revenue / 12 if valid else 0.0
    takehome_hr = net / hours_year if valid else 0.0
    tiers = []
    for name, h, disc in TIERS:
        lst = h * target_rate if valid else 0.0
        price = lst * (1 - disc / 100.0)
        tiers.append(dict(name=name, hours=h, discount=disc, list=r2(lst), price=r2(price),
                          eff=r2(price / h), aboveMin=(valid and price / h >= min_rate - 0.005)))
    return dict(netTarget=r2(net), taxRate=tax_rate, billableHrs=bh, leaveWeeks=leave, fixedCost=r2(fixed),
                totalHrs=total, bufferPct=min(100.0, max(0.0, float(inp.get("bufferPct", 0)))),
                preTax=r2(pre_tax), annualFixed=r2(annual_fixed), revenue=r2(revenue), weeks=weeks,
                hoursYear=r2(hours_year), util=util, valid=valid, minRate=r2(min_rate),
                targetRate=r2(target_rate), targetRevenue=r2(target_revenue), bufferMoney=r2(buffer_money),
                monthly=r2(monthly), takehomeHr=r2(takehome_hr), tiers=tiers)


FREELANCE_DEFAULT = dict(netTarget=90000, taxRate=30, billableHrs=25, leaveWeeks=4, fixedCost=600, totalHrs=40, bufferPct=15)

FREELANCE_PRESETS = {
    "consultant": FREELANCE_DEFAULT,
    "designer": dict(netTarget=75000, taxRate=28, billableHrs=22, leaveWeeks=5, fixedCost=450, totalHrs=40, bufferPct=15),
    "developer": dict(netTarget=150000, taxRate=35, billableHrs=30, leaveWeeks=4, fixedCost=900, totalHrs=40, bufferPct=15),
    "parttime": dict(netTarget=45000, taxRate=22, billableHrs=15, leaveWeeks=6, fixedCost=250, totalHrs=25, bufferPct=15),
}

FREELANCE_CASES = [
    FREELANCE_DEFAULT,
    FREELANCE_PRESETS["designer"],
    FREELANCE_PRESETS["developer"],
    FREELANCE_PRESETS["parttime"],
    dict(netTarget=120000, taxRate=0, billableHrs=20, leaveWeeks=0, fixedCost=0, totalHrs=35, bufferPct=0),
    dict(netTarget=60000, taxRate=45, billableHrs=10, leaveWeeks=8, fixedCost=1200, totalHrs=30, bufferPct=25),
    dict(netTarget=200000, taxRate=25, billableHrs=30, leaveWeeks=2, fixedCost=1500, totalHrs=45, bufferPct=20),
    dict(netTarget=30000, taxRate=15, billableHrs=12.5, leaveWeeks=6.5, fixedCost=300, totalHrs=25, bufferPct=10),
    dict(netTarget=90000, taxRate=30, billableHrs=45, leaveWeeks=4, fixedCost=600, totalHrs=40, bufferPct=15),
    dict(netTarget=0, taxRate=30, billableHrs=25, leaveWeeks=4, fixedCost=600, totalHrs=40, bufferPct=15),
]


# ------------------------------------------------------------------ 21호 reference: ROAS break-even
def roas_ref(inp):
    aov = max(0.0, float(inp.get("aov", 0)))
    cogs = max(0.0, float(inp.get("cogs", 0)))
    ship = max(0.0, float(inp.get("shipCost", 0)))
    fee_pct = min(20.0, max(0.0, float(inp.get("feePct", 0))))
    fee_fixed = min(10.0, max(0.0, float(inp.get("feeFixed", 0))))
    ret = min(100.0, max(0.0, float(inp.get("returnRate", 0)))) / 100.0
    tm = min(90.0, max(0.0, float(inp.get("targetMargin", 0)))) / 100.0
    cur = min(50.0, max(0.0, float(inp.get("curRoas", 0))))

    sold = 1 - ret
    net_rev = aov * sold
    eff_cogs = cogs * sold
    pay = aov * fee_pct / 100.0 + fee_fixed
    cm = net_rev - eff_cogs - ship - pay
    cm_pct = cm / aov if aov > 0 else 0.0
    valid = aov > 0
    cm_pos = valid and cm > 0
    be = aov / cm if cm_pos else 0.0
    max_cpa = cm if valid else 0.0
    t_profit = aov * tm
    max_cpa_t = cm - t_profit
    has_t = valid and max_cpa_t > 0 and cm > 0
    roas_t = aov / max_cpa_t if has_t else 0.0
    ad_per = aov / cur if cur > 0 else 0.0
    profit_cur = cm - ad_per if valid else 0.0
    margin_cur = profit_cur / aov if aov > 0 else 0.0
    return dict(aov=r2(aov), cogs=r2(cogs), ship=r2(ship), feePct=fee_pct, feeFixed=r2(fee_fixed),
                returnRate=min(100.0, max(0.0, float(inp.get("returnRate", 0)))),
                targetMargin=min(90.0, max(0.0, float(inp.get("targetMargin", 0)))),
                curRoas=cur, sold=sold, netRev=r2(net_rev), effCogs=r2(eff_cogs), pay=r2(pay),
                cm=r2(cm), cmPct=cm_pct, valid=valid, cmPositive=cm_pos, beRoas=r4(be),
                maxCpa=r2(max_cpa), tProfit=r2(t_profit), maxCpaT=r2(max_cpa_t), hasRoasT=has_t,
                roasT=r4(roas_t), adPerOrder=r2(ad_per), profitCur=r2(profit_cur), marginCur=margin_cur)


ROAS_DEFAULT = dict(aov=60, cogs=18, shipCost=7, feePct=2.9, feeFixed=0.30, returnRate=8, targetMargin=15, curRoas=2.5)

ROAS_PRESETS = {
    "skincare": ROAS_DEFAULT,
    "handmade": dict(aov=32, cogs=9.5, shipCost=5.8, feePct=2.9, feeFixed=0.30, returnRate=3, targetMargin=15, curRoas=2.8),
    "apparel": dict(aov=85, cogs=30, shipCost=9, feePct=2.9, feeFixed=0.30, returnRate=22, targetMargin=15, curRoas=3.0),
    "digital": dict(aov=39, cogs=0, shipCost=0, feePct=2.9, feeFixed=0.30, returnRate=1, targetMargin=20, curRoas=3.0),
}

ROAS_CASES = [
    ROAS_DEFAULT,
    ROAS_PRESETS["handmade"],
    ROAS_PRESETS["apparel"],
    ROAS_PRESETS["digital"],
    dict(aov=120, cogs=45, shipCost=12, feePct=2.9, feeFixed=0.30, returnRate=15, targetMargin=20, curRoas=2.2),
    dict(aov=24.99, cogs=8.4, shipCost=4.95, feePct=3.5, feeFixed=0.49, returnRate=5, targetMargin=10, curRoas=1.8),
    dict(aov=60, cogs=18, shipCost=7, feePct=2.9, feeFixed=0.30, returnRate=100, targetMargin=15, curRoas=2.5),
    dict(aov=60, cogs=18, shipCost=7, feePct=0, feeFixed=0, returnRate=0, targetMargin=0, curRoas=0),
    dict(aov=60, cogs=18, shipCost=7, feePct=2.9, feeFixed=0.30, returnRate=8, targetMargin=60, curRoas=2.5),
    dict(aov=0, cogs=18, shipCost=7, feePct=2.9, feeFixed=0.30, returnRate=8, targetMargin=15, curRoas=2.5),
]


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
    print(("PASS " if ok else "FAIL ") + name + (" \u2014 " + detail if detail else ""))


def norm(t):
    return " ".join((t or "").replace("\u00a0", " ").split())


def close(a, b, tol=0.02):
    try:
        return abs(float(a) - float(b)) <= tol
    except Exception:
        return False


def check_jsonld(page, label, expected_name):
    lds = page.evaluate("Array.from(document.querySelectorAll('script[type=\"application/ld+json\"]')).map(s => s.textContent)")
    ok_parse = True
    types = []
    faq_n = 0
    app_name = ""
    for t in lds:
        try:
            obj = json.loads(t)
            types.append(obj.get("@type"))
            if obj.get("@type") == "FAQPage":
                faq_n = len(obj.get("mainEntity", []))
            if obj.get("@type") == "WebApplication":
                app_name = obj.get("name", "")
        except Exception as e:
            ok_parse = False
            types.append("PARSE_ERR:" + str(e)[:40])
    log(ok_parse and "WebApplication" in types and "FAQPage" in types and faq_n == 7 and expected_name in app_name,
        f"{label}: JSON-LD WebApplication + FAQPage({faq_n}) 파싱", str(types))
    canon = page.evaluate("(document.querySelector('link[rel=canonical]')||{}).href || ''")
    desc = page.evaluate("(document.querySelector('meta[name=description]')||{}).content || ''")
    title = page.title()
    log(canon.endswith(label + ".html") and len(desc) > 80 and len(title) > 20,
        f"{label}: canonical \u00b7 title \u00b7 meta description", canon)
    return title


def no_overlap(page, label):
    boxes = page.evaluate("""() => {
        const f = document.querySelector('#form').getBoundingClientRect();
        const r = document.querySelector('#result').getBoundingClientRect();
        return {fw: f.width, fh: f.height, fl: f.left, fr: f.right, ft: f.top, fb: f.bottom,
                rl: r.left, rr: r.right, rt: r.top, rb: r.bottom};
    }""")
    horiz = boxes["fr"] <= boxes["rl"] + 0.5 or boxes["rr"] <= boxes["fl"] + 0.5
    vert = boxes["fb"] <= boxes["rt"] + 0.5 or boxes["rb"] <= boxes["ft"] + 0.5
    ok = boxes["fw"] > 100 and boxes["fh"] > 100 and (horiz or vert)
    log(ok, f"{label}: 입력 카드\u00b7결과 패널 겹침 없음", json.dumps({k: round(v) for k, v in boxes.items()}))


def check_cta(page, label, kit, tabs, formula_label, pdf_label, fourth_badge, base_price, sale_price,
              etsy_id, kofi, payhip, hub_anchor):
    exp_price = f"Etsy 20% Off Launch Sale (Dec 20\u201327): ${base_price} \u2192 ${sale_price}"
    exp_trust = ["Instant download",
                 "0 formula errors verified \u00b7 " + formula_label + " live formulas",
                 f"{tabs}-tab Excel & Google Sheets + {pdf_label}",
                 fourth_badge]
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
        const btn = card.querySelector('a.btn');
        const alt = card.querySelector('.alt-links');
        return {
          src: img ? img.getAttribute('src') : null,
          complete: img ? img.complete : false,
          nw: img ? img.naturalWidth : 0, nh: img ? img.naturalHeight : 0,
          flag: flag ? flag.textContent.trim() : null,
          flagHref: flag ? flag.getAttribute('href') : null,
          salePrice: sp ? sp.textContent.trim() : null,
          saleOnly: sp ? sp.classList.contains('sale-only') : null,
          trust: tr ? Array.from(tr.querySelectorAll('span')).map(s => s.textContent.trim()) : null,
          exp: exp ? exp.textContent.trim() : null,
          btnHref: btn ? btn.getAttribute('href') : null,
          alt: alt ? alt.innerHTML : '',
          imgR: irc ? irc.right : 0, imgB: irc ? irc.bottom : 0, imgT: irc ? irc.top : 0,
          bodyL: brc ? brc.left : 0, bodyT: brc ? brc.top : 0,
          cardW: card.getBoundingClientRect().width
        };
    }""")
    log(info is not None, f"{label}: 하단 CTA 메인 카드(.cta-main) 존재")
    if info:
        log(info["src"] == f"assets/previews/{kit}.webp" and info["complete"]
            and info["nw"] == 640 and info["nh"] == 480,
            f"{label}: 프리뷰 이미지 로드 100% (640x480)", f"{info['src']} nw={info['nw']}nh={info['nh']}")
        log(norm(info["flag"]) == SALE_LABEL, f"{label}: 하단 카드 세일 배지 문구", norm(info["flag"]))
        log(etsy_id in (info["flagHref"] or ""), f"{label}: 세일 배지 Etsy 리스팅 링크", str(info["flagHref"]))
        log(norm(info["salePrice"]) == exp_price and info["saleOnly"],
            f"{label}: 하단 카드 할인 후 실구매가 안내", norm(info["salePrice"]))
        log(info["trust"] == exp_trust and len(exp_trust) == 4,
            f"{label}: 하단 카드 신뢰 배지 4종", str(info["trust"]))
        exp_txt = f"Export your numbers into the full {tabs}-tab Excel & Google Sheets OS"
        log(norm(info["exp"]) == exp_txt, f"{label}: Export 문구 ({tabs}-tab)", norm(info["exp"]))
        side = info["imgR"] <= info["bodyL"] + 0.5 and abs(info["imgT"] - info["bodyT"]) < 220
        log(side, f"{label}: 데스크톱 1440px 2열 배치 (이미지 | 본문)",
            f"imgR={info['imgR']:.0f} bodyL={info['bodyL']:.0f} cardW={info['cardW']:.0f}")
        log(info["cardW"] > 900, f"{label}: 메인 CTA 카드 전체 폭 사용", f"{info['cardW']:.0f}px")
        log(kofi in (info["btnHref"] or ""), f"{label}: 메인 CTA 버튼 Ko-fi 링크", str(info["btnHref"]))
        alt_ok = etsy_id in info["alt"] and hub_anchor in info["alt"] and (payhip in info["alt"] if payhip else True)
        log(alt_ok, f"{label}: 메인 카드 alt-links (Etsy \u00b7 hub anchor" + (" \u00b7 Payhip)" if payhip else ")"), "")

    rc = page.evaluate("""() => {
        const c = document.querySelector('#resCta');
        if (!c) return null;
        const a = c.querySelector('a.rc-sale');
        const btn = c.querySelector('a.rc-btn');
        const sp = c.querySelector('.rc-price');
        const tr = c.querySelector('.rc-trust');
        const more = c.querySelector('.rc-more');
        return { flag: a ? a.textContent.trim() : null, href: a ? a.getAttribute('href') : null,
                 first: c.firstElementChild ? c.firstElementChild.className : '',
                 hasBtn: !!btn, btnHref: btn ? btn.getAttribute('href') : null,
                 more: more ? more.innerHTML : '',
                 salePrice: sp ? sp.textContent.trim() : null,
                 saleOnly: sp ? sp.classList.contains('sale-only') : null,
                 trust: tr ? Array.from(tr.querySelectorAll('span')).map(s => s.textContent.trim()) : null };
    }""")
    log(rc is not None and norm(rc["flag"]) == SALE_LABEL + " \u2192" and rc["first"].find("rc-sale") > -1
        and rc["hasBtn"], f"{label}: 결과 직하 CTA 세일 배지 + 기존 버튼 유지", norm(rc["flag"]) if rc else "none")
    log(bool(rc) and etsy_id in (rc["href"] or ""), f"{label}: 결과 직하 세일 배지 Etsy 링크", str(rc["href"] if rc else None))
    log(bool(rc) and norm(rc["salePrice"]) == exp_price and rc["saleOnly"],
        f"{label}: 결과 직하 할인 후 실구매가 안내", norm(rc["salePrice"]) if rc else "none")
    log(bool(rc) and rc["trust"] == exp_trust, f"{label}: 결과 직하 신뢰 배지 4종", str(rc["trust"] if rc else None))
    log(bool(rc) and kofi in (rc["btnHref"] or ""), f"{label}: 결과 직하 버튼 Ko-fi 링크", str(rc["btnHref"] if rc else None))
    log(bool(rc) and etsy_id in rc["more"] and hub_anchor in rc["more"] and (payhip in rc["more"] if payhip else True),
        f"{label}: 결과 직하 rc-more (hub anchor \u00b7 Etsy" + (" \u00b7 Payhip)" if payhip else ")"), "")


def main():
    srv, port = start_server()
    base = f"http://127.0.0.1:{port}/"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)

            # ============================================================ 20호 — Freelance hourly rate & retainer
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + NEW20, wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "freelance: 콘솔 에러 0", str(errors[:2]))
            check_jsonld(page, "freelance-hourly-rate-retainer-calculator", "Freelance Hourly Rate")

            f0 = freelance_ref(FREELANCE_DEFAULT)
            log(page.inner_text("#saveBig") == money2(f0["minRate"]) == "$113.14",
                "freelance: 기본값 최소 시급 $113.14", page.inner_text("#saveBig"))
            log(page.inner_text("#saveLab") == "minimum hourly rate \u00b7 $135,771 a year \u00f7 1,200 billable hours (25/wk \u00d7 48 weeks) \u00b7 target $130.11/h",
                "freelance: 기본 라벨 ($135,771 \u00f7 1,200 \u00b7 target $130.11/h)", page.inner_text("#saveLab"))
            log(page.inner_text("#rsMin") == "$113.14"
                and page.inner_text("#rsMinSub") == "$135,771 revenue needed \u00f7 1,200 billable hours \u00b7 30% tax + $7,200 fixed costs"
                and page.inner_text("#rsTarget") == "$130.11"
                and page.inner_text("#rsTargetSub") == "bills $156,137 a year \u00b7 $20,366 above the revenue needed"
                and page.inner_text("#rsUtil") == "62.5%"
                and page.inner_text("#rsUtilSub") == "25 billable of 40 working hours a week \u00b7 1,200 billable hrs/yr",
                "freelance: stat 최소 $113.14 \u00b7 목표 $130.11 \u00b7 가동률 62.5%",
                " | ".join([page.inner_text("#rsMin"), page.inner_text("#rsTarget"), page.inner_text("#rsUtil")]))
            log(page.inner_text("#cNet") == "$90,000" and page.inner_text("#cTax") == "30%"
                and page.inner_text("#cPreTax") == "$128,571" and page.inner_text("#cFixed") == "$7,200"
                and page.inner_text("#cRevenue") == "$135,771" and page.inner_text("#cWeeks") == "48 weeks"
                and page.inner_text("#cHours") == "1,200" and page.inner_text("#cUtil") == "62.5%"
                and page.inner_text("#cMin") == "$113.14" and page.inner_text("#cTarget") == "$130.11"
                and page.inner_text("#cTargetRev") == "$156,137" and page.inner_text("#cBuffer") == "+$20,366"
                and page.inner_text("#cMonthly") == "$11,314" and page.inner_text("#cTakehome") == "$75.00"
                and page.inner_text("#cRet1") == "$1,301",
                "freelance: 스냅샷 15행 ($128,571 \u00b7 $7,200 \u00b7 $135,771 \u00b7 $113.14 \u00b7 $130.11 \u00b7 +$20,366)",
                " | ".join([page.inner_text("#cPreTax"), page.inner_text("#cRevenue"), page.inner_text("#cMin"), page.inner_text("#cBuffer")]))
            log(page.inner_text("#lNet") == "$90,000" and page.inner_text("#lTaxSub") == "\u00f7 (1 \u2212 30%) = pre-tax profit needed"
                and page.inner_text("#lPreTax") == "$128,571" and page.inner_text("#lFixedSub") == "$600 a month \u00d7 12"
                and page.inner_text("#lFixed") == "$7,200" and page.inner_text("#lRevenue") == "$135,771"
                and page.inner_text("#lHoursSub") == "25 hrs/wk \u00d7 48 weeks (52 \u2212 4 leave)" and page.inner_text("#lHours") == "1,200"
                and page.inner_text("#lMin") == "$113.14" and page.inner_text("#lBufSub") == "15% for scope creep and slow months"
                and page.inner_text("#lBuf") == "$16.97" and page.inner_text("#lTarget") == "$130.11",
                "freelance: 원장 8행 ($90,000 \u2192 $128,571 + $7,200 \u2192 $135,771 \u00f7 1,200 \u2192 $113.14 + $16.97 \u2192 $130.11)",
                " | ".join([page.inner_text("#lPreTax"), page.inner_text("#lRevenue"), page.inner_text("#lMin"), page.inner_text("#lBuf"), page.inner_text("#lTarget")]))
            log(page.inner_text("#lRet1") == "$1,301.14/mo" and page.inner_text("#lRet1Sub") == "target rate, 0% commitment discount"
                and page.inner_text("#lRet2") == "$2,472.17/mo" and page.inner_text("#lRet2Sub") == "5% commitment discount \u00b7 effective $123.61/h"
                and page.inner_text("#lRet3") == "$4,684.11/mo" and page.inner_text("#lRet3Sub") == "10% commitment discount \u00b7 effective $117.10/h"
                and page.inner_text("#lRetHours") == "70 hrs/mo" and page.inner_text("#lRetAbove") == "all 3 above",
                "freelance: 리테이너 원장 3단계 ($1,301.14 \u00b7 $2,472.17 \u00b7 $4,684.11) \u00b7 70 hrs/mo",
                " | ".join([page.inner_text("#lRet1"), page.inner_text("#lRet2"), page.inner_text("#lRet3")]))
            log(page.inner_text("#coTargetBig") == "$130.11"
                and page.inner_text("#coTargetSub") == "same 1,200 billable hours bill $156,137 a year \u00b7 $20,366 above the $135,771 needed"
                and page.inner_text("#coTakeBig") == "$75.00"
                and page.inner_text("#coTakeSub") == "$90,000 net target \u00f7 1,200 billable hours \u2014 the part of each $113.14 that reaches you after tax and fixed costs",
                "freelance: callout 목표 $130.11 \u00b7 시간당 실수령 $75.00", page.inner_text("#coTakeSub")[:120])
            log(page.evaluate("document.getElementById('warn').hidden") is True and page.inner_text("#warn") == "",
                "freelance: 기본 경고 없음", page.inner_text("#warn")[:80])
            src_txt = page.inner_text("#sources")
            log("Sources & last checked: 20 December 2026" in src_txt and "15.3%" in src_txt and "$184,500" in src_txt
                and "92.35%" in src_txt and "Schedule SE" in src_txt and "SSA" in src_txt and "BLS" in src_txt and "FLSA" in src_txt,
                "freelance: 공식 출처/기준일 2026-12-20 (IRS 15.3% \u00b7 $184,500 \u00b7 92.35% \u00b7 Schedule SE \u00b7 SSA \u00b7 BLS \u00b7 DOL)",
                src_txt[:140])

            log(page.locator("#utilBody tr").count() == 7 and page.locator("#utilBody tr.here").count() == 1
                and page.inner_text("#utilBody tr.here").startswith("62.5%")
                and norm(page.inner_text("#utilBody tr.here")) == "62.5% 25 1,200 $113.14 $130.11"
                and norm(page.inner_text("#utilBody tr:first-child")) == "40% 16 768 $176.79 $203.30"
                and norm(page.inner_text("#utilBody tr:last-child")) == "90% 36 1,728 $78.57 $90.36"
                and page.inner_text("#utilNote") == "62.5%",
                "freelance: 가동률 사다리 7행 (40\u219290% + 현재 62.5%) \u00b7 40% $176.79 \u00b7 90% $78.57",
                norm(page.inner_text("#utilBody tr.here")))
            log(page.locator("#netBody tr").count() == 6 and page.locator("#netBody tr.here").count() == 1
                and norm(page.inner_text("#netBody tr.here")) == "$90,000 $128,571 $135,771 $113.14 $130.11"
                and norm(page.inner_text("#netBody tr:first-child")) == "$60,000 $85,714 $92,914 $77.43 $89.04"
                and norm(page.inner_text("#netBody tr:last-child")) == "$150,000 $214,286 $221,486 $184.57 $212.26"
                and page.inner_text("#netNote") == "$90,000",
                "freelance: 소득 목표 사다리 6행 ($60k\u2192$150k) \u00b7 $90,000 하이라이트",
                norm(page.inner_text("#netBody tr.here")))
            log(page.locator("#leaveBody tr").count() == 5 and page.locator("#leaveBody tr.here").count() == 1
                and norm(page.inner_text("#leaveBody tr.here")) == "4 weeks 48 1,200 $113.14 $130.11"
                and norm(page.inner_text("#leaveBody tr:first-child")) == "0 weeks 52 1,300 $104.44 $120.11"
                and norm(page.inner_text("#leaveBody tr:last-child")) == "8 weeks 44 1,100 $123.43 $141.94"
                and page.inner_text("#leaveNote") == "4",
                "freelance: 유급휴가 사다리 5행 (0\u21928주) \u00b7 4주 하이라이트 \u00b7 8주 $123.43",
                norm(page.inner_text("#leaveBody tr.here")))
            log(page.locator("#tierBody tr").count() == 3 and page.locator("#tierBody tr.here").count() == 1
                and norm(page.inner_text("#tierBody tr.here")) == "Growth \u00b7 suggested 20 5% $2,602.29 $2,472.17 $123.61"
                and norm(page.inner_text("#tierBody tr:first-child")) == "Starter 10 0% $1,301.14 $1,301.14 $130.11"
                and norm(page.inner_text("#tierBody tr:last-child")) == "Partner 40 10% $5,204.57 $4,684.11 $117.10"
                and page.inner_text("#tierRate") == "$130.11" and page.inner_text("#tierMin") == "$113.14",
                "freelance: 리테이너 표 3행 (Starter/Growth/Partner) \u00b7 Growth suggested \u00b7 $1,301.14/$2,472.17/$4,684.11",
                norm(page.inner_text("#tierBody tr.here")))

            check_cta(page, "freelance", "kit-20", 7, "685", "18-page PDF playbook",
                      "Reserve Dashboard + Quarterly 1040-ES safe harbor",
                      "22.00", "17.60", "etsy.com/listing/4642611136", "ko-fi.com/s/132833fcdc", None, "kits.html#kit-20")
            cta_after = page.evaluate("""() => {
                const r = document.querySelector('#result');
                const c = document.querySelector('#resCta');
                const big = document.querySelector('#saveBig');
                return !!(r && c && r.contains(c) && (big.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING));
            }""")
            log(cta_after, "freelance: CTA가 결과 big number 직하에 위치", "")

            hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            missing = [h for h in hrefs if h.startswith("./") and h.endswith(".html") and "#" not in h
                       and not os.path.exists(os.path.join(ROOT, h[2:]))]
            log(len(missing) == 0, "freelance: 내부 링크 무결성", str(missing))
            n20_payhip = page.evaluate("""() => {
                const sel = '#resCta a, section.cta-grid .cta.cta-main a';
                return Array.from(document.querySelectorAll(sel)).map(a => a.getAttribute('href') || '').filter(h => h.indexOf('payhip') > -1);
            }""")
            log(len(n20_payhip) == 0,
                "freelance: N\u00b020 CTA에는 Payhip 링크 없음 (Etsy + Ko-fi + kits.html 앵커)", str(n20_payhip))
            log(any("kits.html#kit-43" in h for h in hrefs)
                and any("ecommerce-roas-break-even-calculator.html" in h for h in hrefs)
                and any("etsy.com/listing/4643246721" in h for h in hrefs)
                and any("payhip.com/b/lOoC2" in h for h in hrefs)
                and any("ko-fi.com/s/bf3f6613f7" in h for h in hrefs)
                and any("1099-tax-calculator.html" in h for h in hrefs)
                and any("kits.html#kit-20" in h for h in hrefs),
                "freelance: N\u00b043 크로스 CTA + 21호 계산기 + 1099 계산기 + kit-20 앵커 링크", "")
            log("KORAKIT LAB \u00b7 FREE TOOL \u00b7 N\u00b020 \u00b7 2026" in norm(page.inner_text(".meta-row")),
                "freelance: meta-row N\u00b020 \u00b7 All 55 kits", norm(page.inner_text(".meta-row"))[:80])

            # JS vs Python — 10 cases
            for i, c in enumerate(FREELANCE_CASES):
                js = page.evaluate("(i) => window.KoraKitFreelance.calculate(i)", c)
                ref = freelance_ref(c)
                t_ok = all(close(js["tiers"][k]["price"], ref["tiers"][k]["price"], 0.011)
                           and close(js["tiers"][k]["list"], ref["tiers"][k]["list"], 0.011)
                           and close(js["tiers"][k]["eff"], ref["tiers"][k]["eff"], 0.011)
                           and bool(js["tiers"][k]["aboveMin"]) == ref["tiers"][k]["aboveMin"] for k in range(3))
                ok = (close(js["minRate"], ref["minRate"], 0.011) and close(js["targetRate"], ref["targetRate"], 0.011)
                      and close(js["revenue"], ref["revenue"], 0.011) and close(js["preTax"], ref["preTax"], 0.011)
                      and close(js["annualFixed"], ref["annualFixed"], 0.011)
                      and close(js["weeks"], ref["weeks"], 1e-9) and close(js["hoursYear"], ref["hoursYear"], 0.011)
                      and close(js["util"], ref["util"], 1e-9)
                      and close(js["targetRevenue"], ref["targetRevenue"], 0.011)
                      and close(js["bufferMoney"], ref["bufferMoney"], 0.011)
                      and close(js["monthly"], ref["monthly"], 0.011)
                      and close(js["takehomeHr"], ref["takehomeHr"], 0.011)
                      and bool(js["valid"]) == ref["valid"] and t_ok)
                log(ok, f"freelance: 계산 대조 케이스 {i + 1} (net ${c['netTarget']:,} \u00b7 tax {c['taxRate']}% \u00b7 {c['billableHrs']}h/wk \u00b7 {c['leaveWeeks']}w leave)",
                    f"js min {js['minRate']} target {js['targetRate']} vs ref {ref['minRate']} {ref['targetRate']}")

            # UI: taxRate 60 → high-tax warning
            page.fill("#taxRate", "60")
            page.wait_for_timeout(160)
            r60 = freelance_ref(dict(FREELANCE_DEFAULT, taxRate=60))
            log(page.inner_text("#saveBig") == money2(r60["minRate"])
                and "A combined tax rate of 60% is high" in page.inner_text("#warn"),
                "freelance: 세율 60% \u2192 최소 시급 갱신 \u00b7 고세율 경고",
                page.inner_text("#saveBig") + " | " + page.inner_text("#warn")[:100])
            page.fill("#taxRate", "30")
            page.wait_for_timeout(120)

            # UI: netTarget 0 → invalid
            page.fill("#netTarget", "0")
            page.wait_for_timeout(160)
            log(page.inner_text("#saveBig") == "\u2014"
                and page.inner_text("#saveLab") == "enter an annual net income target to get a minimum hourly rate"
                and "Enter an annual net income target to get a minimum hourly rate." in page.inner_text("#warn"),
                "freelance: 소득 목표 0 \u2192 \u2014 \u00b7 경고", page.inner_text("#saveLab"))
            page.click(".presets button[data-preset='consultant']")
            page.wait_for_timeout(150)

            # UI: billableHrs 0 → invalid
            page.fill("#billableHrs", "0")
            page.wait_for_timeout(160)
            log(page.inner_text("#saveBig") == "\u2014"
                and page.inner_text("#saveLab") == "enter billable hours and leave weeks below 52 to get a minimum hourly rate"
                and "Enter billable hours above 0 to get a minimum hourly rate." in page.inner_text("#warn"),
                "freelance: 청구 시간 0 \u2192 \u2014 \u00b7 경고", page.inner_text("#saveLab"))
            page.fill("#billableHrs", "25")
            page.wait_for_timeout(120)

            # UI: leaveWeeks 52 → no billable weeks
            page.fill("#leaveWeeks", "52")
            page.wait_for_timeout(160)
            log(page.inner_text("#saveBig") == "\u2014"
                and "Paid leave of 52 weeks or more leaves no billable weeks in the year." in page.inner_text("#warn")
                and page.locator("#utilBody tr.here").count() == 1,
                "freelance: 유급휴가 52주 \u2192 \u2014 \u00b7 경고", page.inner_text("#warn")[:110])
            page.click(".presets button[data-preset='consultant']")
            page.wait_for_timeout(150)

            # UI: totalHrs 0 → utilization —
            page.fill("#totalHrs", "0")
            page.wait_for_timeout(160)
            log(page.inner_text("#rsUtil") == "\u2014"
                and "Enter total working hours per week to see utilization." in page.inner_text("#warn")
                and page.locator("#utilBody tr").count() == 6 and page.locator("#utilBody tr.here").count() == 0
                and page.inner_text("#utilNote") == "\u2014",
                "freelance: 총 근로시간 0 \u2192 가동률 \u2014 \u00b7 사다리 6행 \u00b7 경고", page.inner_text("#warn")[:100])
            page.click(".presets button[data-preset='consultant']")
            page.wait_for_timeout(150)

            # UI: billable 45 > total 40 → utilization 112.5%
            page.fill("#billableHrs", "45")
            page.wait_for_timeout(160)
            r45 = freelance_ref(dict(FREELANCE_DEFAULT, billableHrs=45))
            log(page.inner_text("#rsUtil") == "112.5%"
                and "Billable hours (45/wk) exceed total working hours (40/wk) \u2014 utilization cannot pass 100%." in page.inner_text("#warn")
                and page.locator("#utilBody tr").count() == 7
                and norm(page.inner_text("#utilBody tr.here")).startswith("112.5%"),
                "freelance: 청구 45 > 총 40 \u2192 가동률 112.5% \u00b7 경고 \u00b7 사다리 7행",
                page.inner_text("#rsUtil") + " | " + page.inner_text("#warn")[:90])
            page.click(".presets button[data-preset='consultant']")
            page.wait_for_timeout(150)

            # UI: advanced details — buffer 0%
            page.click("details.adv summary")
            page.wait_for_timeout(120)
            log(page.evaluate("document.querySelector('details.adv').open") is True,
                "freelance: 목표 시급 버퍼 고급 입력 펼침", "")
            page.fill("#bufferPct", "0")
            page.wait_for_timeout(160)
            log(page.inner_text("#rsTarget") == page.inner_text("#rsMin") == "$113.14"
                and page.inner_text("#lBuf") == "$0.00"
                and "Buffer is 0% \u2014 the target rate equals the minimum rate." in page.inner_text("#warn"),
                "freelance: 버퍼 0% \u2192 목표 시급 = 최소 시급 \u00b7 경고", page.inner_text("#warn")[:90])
            page.click(".presets button[data-preset='consultant']")
            page.wait_for_timeout(150)
            log(page.input_value("#bufferPct") == "15" and page.inner_text("#saveBig") == "$113.14"
                and page.evaluate("document.getElementById('warn').hidden") is True,
                "freelance: 프리셋 consultant 복귀 \u2192 $113.14 \u00b7 경고 없음", page.inner_text("#saveBig"))

            # presets
            for pname, exp_min, exp_target, exp_util in [("designer", "$105.96", "$121.86", "55.0%"),
                                                          ("developer", "$167.76", "$192.92", "75.0%"),
                                                          ("parttime", "$87.96", "$101.15", "60.0%")]:
                page.click(f".presets button[data-preset='{pname}']")
                page.wait_for_timeout(180)
                fp = freelance_ref(FREELANCE_PRESETS[pname])
                log(page.inner_text("#saveBig") == exp_min == money2(fp["minRate"])
                    and page.inner_text("#rsTarget") == exp_target == money2(fp["targetRate"])
                    and page.inner_text("#rsUtil") == exp_util == pct1(fp["util"]),
                    f"freelance: 프리셋 {pname} \u2192 최소 {exp_min} \u00b7 목표 {exp_target} \u00b7 가동률 {exp_util}",
                    " | ".join([page.inner_text("#saveBig"), page.inner_text("#rsTarget"), page.inner_text("#rsUtil")]))
                if pname == "developer":
                    log("Pre-tax profit of $230,769 is above the 2026 Social Security wage base of $184,500" in page.inner_text("#warn"),
                        "freelance: developer 프리셋 \u2192 2026 SS 임금상한 $184,500 경고", page.inner_text("#warn")[:150])
            page.click(".presets button[data-preset='consultant']")
            page.wait_for_timeout(180)
            log(page.input_value("#netTarget") == "90000" and page.inner_text("#saveBig") == "$113.14"
                and page.evaluate("document.getElementById('warn').hidden") is True,
                "freelance: 프리셋 consultant 복귀 \u2192 $113.14 \u00b7 경고 없음", page.inner_text("#saveBig"))

            no_overlap(page, "freelance")
            page.screenshot(path=os.path.join(SHOTS, "calc_freelance_desktop.png"), full_page=True)
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "freelance: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.close()

            # mobile 390
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + NEW20, wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "freelance: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "freelance: 모바일 콘솔 에러 0", str(merr[:2]))
            mi = mp.evaluate("""() => {
                const card = document.querySelector('section.cta-grid .cta.cta-main');
                const img = card.querySelector('img.cta-prev');
                const body = card.querySelector('.cta-body');
                const flag = card.querySelector('a.sale-flag');
                const sp = card.querySelector('.cta-sale-price');
                const tr = card.querySelector('.cta-trust');
                const ir = img.getBoundingClientRect(), br = body.getBoundingClientRect(), fr = flag.getBoundingClientRect();
                const sr = sp.getBoundingClientRect(), trc = tr.getBoundingClientRect();
                return { imgB: ir.bottom, bodyT: br.top, flagR: fr.right, priceR: sr.right, trustR: trc.right, bodyR: br.right };
            }""")
            log(mi["imgB"] <= mi["bodyT"] + 0.5 and mi["flagR"] <= 390 and mi["bodyR"] <= 390
                and mi["priceR"] <= 390 and mi["trustR"] <= 390,
                "freelance: 모바일 세로 스택 \u00b7 배지\u00b7가격\u00b7신뢰배지 화면 폭 안",
                json.dumps({k: round(v) for k, v in mi.items()}))
            no_overlap(mp, "freelance-mobile")
            mp.screenshot(path=os.path.join(SHOTS, "calc_freelance_mobile.png"), full_page=True)
            mp.close()

            # ============================================================ 21호 — Ecommerce ROAS break-even
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + NEW21, wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "roas: 콘솔 에러 0", str(errors[:2]))
            check_jsonld(page, "ecommerce-roas-break-even-calculator", "ROAS Break-Even")

            r0 = roas_ref(ROAS_DEFAULT)
            log(page.inner_text("#saveBig") == roas2(r0["beRoas"]) == "2.03\u00d7",
                "roas: 기본값 손익분기 ROAS 2.03\u00d7", page.inner_text("#saveBig"))
            log(page.inner_text("#saveLab") == "break-even ROAS \u00b7 $29.60 contribution margin on a $60 order \u00b7 max CPA $29.60 at 8% returns",
                "roas: 기본 라벨 ($29.60 \u00b7 $60 \u00b7 max CPA $29.60)", page.inner_text("#saveLab"))
            log(page.inner_text("#rsCm") == "$29.60"
                and page.inner_text("#rsCmSub") == "49.3% of the $60 order \u00b7 after returns, COGS, shipping & fees"
                and page.inner_text("#rsBe") == "2.03\u00d7"
                and page.inner_text("#rsBeSub") == "$60 \u00f7 $29.60 \u2014 every $1 of ads must return 2.03\u00d7"
                and page.inner_text("#rsCpa") == "$29.60"
                and page.inner_text("#rsCpaSub") == "break-even \u00b7 target 15% margin caps it at $20.60 (ROAS 2.91\u00d7)",
                "roas: stat 공헌이익 $29.60 (49.3%) \u00b7 ROAS 2.03\u00d7 \u00b7 max CPA $29.60",
                " | ".join([page.inner_text("#rsCm"), page.inner_text("#rsBe"), page.inner_text("#rsCpaSub")]))
            log(page.inner_text("#cAov") == "$60.00" and page.inner_text("#cCogs") == "$18.00"
                and page.inner_text("#cShip") == "$7.00" and page.inner_text("#cPay") == "$2.04"
                and page.inner_text("#cRet") == "8%" and page.inner_text("#cNetRev") == "$55.20"
                and page.inner_text("#cEffCogs") == "$16.56" and page.inner_text("#cShip2") == "$7.00"
                and page.inner_text("#cPay2") == "$2.04" and page.inner_text("#cCm") == "$29.60"
                and page.inner_text("#cCmPct") == "49.3%" and page.inner_text("#cBe") == "2.03\u00d7"
                and page.inner_text("#cCpa") == "$29.60" and page.inner_text("#cTgt") == "15%"
                and page.inner_text("#cTProfit") == "$9.00" and page.inner_text("#cMaxCpaT") == "$20.60"
                and page.inner_text("#cRoasT") == "2.91\u00d7" and page.inner_text("#cCur") == "2.5\u00d7"
                and page.inner_text("#cAdPer") == "$24.00" and page.inner_text("#cProfit") == "+$5.60"
                and page.inner_text("#cNetMargin") == "9.3%",
                "roas: 스냅샷 21행 ($55.20 \u00b7 $16.56 \u00b7 $29.60 \u00b7 2.03\u00d7 \u00b7 $20.60 \u00b7 2.91\u00d7 \u00b7 +$5.60 \u00b7 9.3%)",
                " | ".join([page.inner_text("#cNetRev"), page.inner_text("#cCm"), page.inner_text("#cBe"), page.inner_text("#cProfit")]))
            log(page.inner_text("#lAov") == "$60.00" and page.inner_text("#lReturn") == "\u2212$4.80"
                and page.inner_text("#lReturnSub") == "8% of orders refunded"
                and page.inner_text("#lNetRev") == "$55.20" and page.inner_text("#lNetRevSub") == "$60.00 \u00d7 92% kept"
                and page.inner_text("#lCogs") == "\u2212$16.56" and page.inner_text("#lCogsSub") == "8% of orders returned to stock"
                and page.inner_text("#lShip") == "\u2212$7.00" and page.inner_text("#lShipSub") == "paid on every order placed"
                and page.inner_text("#lPay") == "\u2212$2.04" and page.inner_text("#lPaySub") == "2.9% of $60 + $0.30"
                and page.inner_text("#lCm") == "$29.60" and page.inner_text("#lCmSub") == "49.3% of AOV"
                and page.inner_text("#lBe") == "2.03\u00d7 \u00b7 $29.60",
                "roas: 공헌이익 원장 8행 ($60 \u2212$4.80 = $55.20 \u2212$16.56 \u2212$7.00 \u2212$2.04 = $29.60 \u00b7 2.03\u00d7)",
                " | ".join([page.inner_text("#lNetRev"), page.inner_text("#lCm"), page.inner_text("#lBe")]))
            log(page.inner_text("#lTProfit") == "\u2212$9.00" and page.inner_text("#lTgtSub") == "15% of the $60 order"
                and page.inner_text("#lCpaT") == "$20.60" and page.inner_text("#lRoasT") == "2.91\u00d7"
                and page.inner_text("#lCur") == "2.5\u00d7" and page.inner_text("#lAdPer") == "\u2212$24.00"
                and page.inner_text("#lAdPerSub") == "$60 \u00f7 2.5"
                and page.inner_text("#lProfitCur") == "+$5.60" and page.inner_text("#lMarginCur") == "9.3%",
                "roas: 목표\u00b7현재 ROAS 원장 7행 (\u2212$9.00 \u2192 $20.60 \u2192 2.91\u00d7 \u00b7 \u2212$24.00 \u2192 +$5.60 \u00b7 9.3%)",
                " | ".join([page.inner_text("#lCpaT"), page.inner_text("#lRoasT"), page.inner_text("#lProfitCur")]))
            log(page.inner_text("#coBeBig") == "2.03\u00d7"
                and page.inner_text("#coBeSub") == "$60 order \u00f7 $29.60 contribution \u00b7 max CPA $29.60 \u2014 the most you can pay for one order"
                and page.inner_text("#coTgtBig") == "2.91\u00d7"
                and page.inner_text("#coTgtSub") == "max CPA $20.60 \u00b7 $9.00 profit reserved per order \u00b7 current 2.5\u00d7 ROAS leaves +$5.60 (9.3%)",
                "roas: callout 2.03\u00d7 \u00b7 목표 15% 2.91\u00d7 \u00b7 현재 2.5\u00d7 +$5.60 (9.3%)",
                page.inner_text("#coTgtSub")[:120])
            log(page.evaluate("document.getElementById('warn').hidden") is True and page.inner_text("#warn") == "",
                "roas: 기본 경고 없음", page.inner_text("#warn")[:80])
            src_txt = page.inner_text("#sources")
            log("Sources & last checked: 20 December 2026" in src_txt and "2.9% + $0.30" in src_txt
                and "conversion value" in src_txt and "Shopify" in src_txt and "Target ROAS" in src_txt
                and "Stripe" in src_txt and "gross margin" in src_txt.lower(),
                "roas: 공식 출처/기준일 2026-12-20 (Shopify \u00b7 Google Ads \u00b7 Stripe 2.9% + $0.30)", src_txt[:140])

            log(page.locator("#marginBody tr").count() == 5 and page.locator("#marginBody tr.here").count() == 1
                and norm(page.inner_text("#marginBody tr.here")) == "15% $9.00 $20.60 2.91\u00d7"
                and norm(page.inner_text("#marginBody tr:first-child")) == "5% $3.00 $26.60 2.26\u00d7"
                and norm(page.inner_text("#marginBody tr:last-child")) == "25% $15.00 $14.60 4.11\u00d7"
                and page.inner_text("#marginNote") == "15%",
                "roas: 목표 마진 사다리 5행 (5\u219225%) \u00b7 15% 하이라이트 \u00b7 20% 3.41\u00d7",
                norm(page.inner_text("#marginBody tr.here")))
            log(page.locator("#returnBody tr").count() == 6 and page.locator("#returnBody tr.here").count() == 1
                and norm(page.inner_text("#returnBody tr.here")) == "8% $29.60 49.3% 2.03\u00d7"
                and norm(page.inner_text("#returnBody tr:first-child")) == "0% $32.96 54.9% 1.82\u00d7"
                and norm(page.inner_text("#returnBody tr:last-child")) == "20% $24.56 40.9% 2.44\u00d7"
                and page.inner_text("#returnNote") == "8%",
                "roas: 반품률 사다리 6행 (0\u219220%) \u00b7 8% 하이라이트 \u00b7 0% 1.82\u00d7 \u00b7 20% 2.44\u00d7",
                norm(page.inner_text("#returnBody tr.here")))
            log(page.locator("#cogsBody tr").count() == 6 and page.locator("#cogsBody tr.here").count() == 1
                and norm(page.inner_text("#cogsBody tr.here")) == "$18.00 $29.60 49.3% 2.03\u00d7"
                and norm(page.inner_text("#cogsBody tr:first-child")) == "$10.00 $36.96 61.6% 1.62\u00d7"
                and norm(page.inner_text("#cogsBody tr:last-child")) == "$40.00 $9.36 15.6% 6.41\u00d7"
                and page.inner_text("#cogsNote") == "$18.00",
                "roas: COGS 사다리 6행 ($10\u2192$40) \u00b7 $18.00 하이라이트 \u00b7 $30 \u2192 3.23\u00d7",
                norm(page.inner_text("#cogsBody tr.here")))
            log(page.locator("#roasBody tr").count() == 6 and page.locator("#roasBody tr.here").count() == 1
                and norm(page.inner_text("#roasBody tr.here")) == "2.5\u00d7 $24.00 +$5.60 9.3%"
                and norm(page.inner_text("#roasBody tr:first-child")) == "1.5\u00d7 $40.00 \u2212$10.40 -17.3%"
                and norm(page.inner_text("#roasBody tr:last-child")) == "5\u00d7 $12.00 +$17.60 29.3%"
                and page.inner_text("#roasNote") == "2.5\u00d7",
                "roas: ROAS 사다리 6행 (1.5\u21925\u00d7) \u00b7 2.5\u00d7 하이라이트 \u00b7 1.5\u00d7 \u2212$10.40 \u00b7 5\u00d7 +$17.60 29.3%",
                norm(page.inner_text("#roasBody tr:last-child")))

            check_cta(page, "roas", "kit-43", 9, "1,140", "14-page PDF playbook",
                      "New What-If Scenario Studio tab",
                      "12.90", "10.32", "etsy.com/listing/4643246721", "ko-fi.com/s/bf3f6613f7",
                      "payhip.com/b/lOoC2", "kits.html#kit-43")
            cta_after = page.evaluate("""() => {
                const r = document.querySelector('#result');
                const c = document.querySelector('#resCta');
                const big = document.querySelector('#saveBig');
                return !!(r && c && r.contains(c) && (big.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING));
            }""")
            log(cta_after, "roas: CTA가 결과 big number 직하에 위치", "")

            hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            missing = [h for h in hrefs if h.startswith("./") and h.endswith(".html") and "#" not in h
                       and not os.path.exists(os.path.join(ROOT, h[2:]))]
            log(len(missing) == 0, "roas: 내부 링크 무결성", str(missing))
            log(any("kits.html#kit-51-tiktok" in h for h in hrefs)
                and any("etsy.com/listing/4643958951" in h for h in hrefs)
                and any("payhip.com/b/6ad35" in h for h in hrefs)
                and any("ko-fi.com/s/0007c1c3fe" in h for h in hrefs)
                and any("tiktok-shop-margin-calculator.html" in h for h in hrefs)
                and any("etsy-vs-shopify-profit-margin-calculator.html" in h for h in hrefs)
                and any("freelance-hourly-rate-retainer-calculator.html" in h for h in hrefs),
                "roas: N\u00b051 TikTok Shop \ud06c\ub85c\uc2a4 CTA + 18\u00b720\ud638 \uacc4\uc0b0\uae30 \ub9c1\ud06c", "")
            log("KORAKIT LAB \u00b7 FREE TOOL \u00b7 N\u00b043 \u00b7 2026" in norm(page.inner_text(".meta-row")),
                "roas: meta-row N\u00b043 \u00b7 All 55 kits", norm(page.inner_text(".meta-row"))[:80])

            # JS vs Python — 10 cases
            for i, c in enumerate(ROAS_CASES):
                js = page.evaluate("(i) => window.KoraKitRoas.calculate(i)", c)
                ref = roas_ref(c)
                ok = (close(js["cm"], ref["cm"], 0.011) and close(js["cmPct"], ref["cmPct"], 1e-9)
                      and close(js["netRev"], ref["netRev"], 0.011) and close(js["effCogs"], ref["effCogs"], 0.011)
                      and close(js["pay"], ref["pay"], 0.011) and bool(js["valid"]) == ref["valid"]
                      and bool(js["cmPositive"]) == ref["cmPositive"]
                      and close(js["beRoas"], ref["beRoas"], 0.011) and close(js["maxCpa"], ref["maxCpa"], 0.011)
                      and close(js["tProfit"], ref["tProfit"], 0.011) and close(js["maxCpaT"], ref["maxCpaT"], 0.011)
                      and bool(js["hasRoasT"]) == ref["hasRoasT"] and close(js["roasT"], ref["roasT"], 0.011)
                      and close(js["adPerOrder"], ref["adPerOrder"], 0.011)
                      and close(js["profitCur"], ref["profitCur"], 0.011)
                      and close(js["marginCur"], ref["marginCur"], 1e-9))
                log(ok, f"roas: 계산 대조 케이스 {i + 1} (AOV ${c['aov']} \u00b7 COGS ${c['cogs']} \u00b7 returns {c['returnRate']}% \u00b7 target {c['targetMargin']}% \u00b7 ROAS {c['curRoas']}\u00d7)",
                    f"js cm {js['cm']} be {js['beRoas']} roasT {js['roasT']} vs ref {ref['cm']} {ref['beRoas']} {ref['roasT']}")

            # UI: aov 0 → invalid
            page.fill("#aov", "0")
            page.wait_for_timeout(160)
            log(page.inner_text("#saveBig") == "\u2014"
                and page.inner_text("#saveLab") == "enter an average order value to find your break-even ROAS"
                and "Enter an average order value above $0 to get a break-even ROAS." in page.inner_text("#warn"),
                "roas: AOV 0 \u2192 \u2014 \u00b7 경고", page.inner_text("#saveLab"))
            page.click(".presets button[data-preset='skincare']")
            page.wait_for_timeout(150)

            # UI: advanced details open (current ROAS lives inside)
            page.click("details.adv summary")
            page.wait_for_timeout(120)
            log(page.evaluate("document.querySelector('details.adv').open") is True,
                "roas: 현재 ROAS 고급 입력 펼침", "")

            # UI: curRoas 1.5 → loss warning
            page.fill("#curRoas", "1.5")
            page.wait_for_timeout(160)
            r15 = roas_ref(dict(ROAS_DEFAULT, curRoas=1.5))
            log(page.inner_text("#cProfit") == "\u2212$10.40" == signed_money2(r15["profitCur"])
                and page.evaluate("document.getElementById('cProfit').className") == "r neg"
                and page.inner_text("#cNetMargin") == "-17.3%"
                and "At 1.5\u00d7 ROAS you spend $40.00 an order and lose $10.40 \u2014 break-even is 2.03\u00d7." in page.inner_text("#warn"),
                "roas: 현재 ROAS 1.5\u00d7 \u2192 \u2212$10.40/주문 (-17.3%) \u00b7 경고",
                " | ".join([page.inner_text("#cProfit"), page.inner_text("#cNetMargin"), page.inner_text("#warn")[:110]]))
            page.fill("#curRoas", "2.5")
            page.wait_for_timeout(120)

            # UI: curRoas 0 → no ROAS
            page.fill("#curRoas", "0")
            page.wait_for_timeout(160)
            log(page.inner_text("#cCur") == "\u2014" and page.inner_text("#cAdPer") == "\u2014"
                and page.inner_text("#cProfit") == "\u2014" and page.inner_text("#lAdPer") == "\u2014"
                and "Enter a current ROAS above 0 to see ad spend and profit per order." in page.inner_text("#warn")
                and page.locator("#roasBody tr").count() == 6 and page.locator("#roasBody tr.here").count() == 0
                and page.inner_text("#roasNote") == "\u2014",
                "roas: 현재 ROAS 0 \u2192 \u2014 \u00b7 사다리 6행 \u00b7 경고", page.inner_text("#warn")[:100])
            page.click(".presets button[data-preset='skincare']")
            page.wait_for_timeout(150)

            # UI: returnRate 100 → negative margin
            page.fill("#returnRate", "100")
            page.wait_for_timeout(160)
            rr100 = roas_ref(dict(ROAS_DEFAULT, returnRate=100))
            log(page.inner_text("#saveBig") == "\u2014"
                and page.inner_text("#saveLab") == "contribution margin is \u2212$9.04 before ads \u2014 this order loses money at any ROAS"
                and page.inner_text("#rsBe") == "\u2014"
                and page.inner_text("#rsBeSub") == "no break-even \u2014 contribution margin is \u2212$9.04"
                and page.inner_text("#coBeBig") == "\u2014"
                and "At these costs the order loses $9.04 before any ad spend" in page.inner_text("#warn")
                and "A 100% return rate is high" in page.inner_text("#warn"),
                "roas: 반품률 100% \u2192 공헌이익 \u2212$9.04 \u00b7 \u2014 \u00b7 경고",
                page.inner_text("#saveLab") + " | " + page.inner_text("#warn")[:120])
            page.click(".presets button[data-preset='skincare']")
            page.wait_for_timeout(150)

            # UI: targetMargin 60 → unreachable
            page.fill("#targetMargin", "60")
            page.wait_for_timeout(160)
            log(page.inner_text("#cRoasT") == "\u2014" and page.inner_text("#coTgtBig") == "\u2014"
                and page.inner_text("#cMaxCpaT") == "\u2212$6.40"
                and page.inner_text("#rsCpaSub") == "break-even \u00b7 target 60% margin is not reachable (max CPA at target \u2212$6.40)"
                and "A 60% net margin target leaves no room for ads" in page.inner_text("#warn"),
                "roas: 목표 마진 60% \u2192 도달 불가 \u00b7 max CPA \u2212$6.40 \u00b7 ROAS \u2014 \u00b7 경고",
                page.inner_text("#rsCpaSub"))
            page.click(".presets button[data-preset='skincare']")
            page.wait_for_timeout(150)

            # presets
            for pname, exp_cm, exp_be, exp_rt, exp_profit in [("handmade", "$14.80", "2.16\u00d7", "3.20\u00d7", "+$3.37"),
                                                                ("apparel", "$31.14", "2.73\u00d7", "4.62\u00d7", "+$2.80"),
                                                                ("digital", "$37.18", "1.05\u00d7", "1.33\u00d7", "+$24.18")]:
                page.click(f".presets button[data-preset='{pname}']")
                page.wait_for_timeout(180)
                rp = roas_ref(ROAS_PRESETS[pname])
                log(page.inner_text("#rsCm") == exp_cm == money2(rp["cm"])
                    and page.inner_text("#rsBe") == exp_be == roas2(rp["beRoas"])
                    and page.inner_text("#cRoasT") == exp_rt == roas2(rp["roasT"])
                    and page.inner_text("#cProfit") == exp_profit == signed_money2(rp["profitCur"]),
                    f"roas: 프리셋 {pname} \u2192 공헌이익 {exp_cm} \u00b7 BE {exp_be} \u00b7 목표 ROAS {exp_rt} \u00b7 \uc774\uc775 {exp_profit}",
                    " | ".join([page.inner_text("#rsCm"), page.inner_text("#rsBe"), page.inner_text("#cRoasT"), page.inner_text("#cProfit")]))
                if pname == "apparel":
                    log(page.evaluate("document.getElementById('warn').hidden") is True,
                        "roas: apparel 프리셋 (반품 22%) \u2192 25% 미만이라 경고 없음", page.inner_text("#warn")[:80])
            page.click(".presets button[data-preset='skincare']")
            page.wait_for_timeout(180)
            log(page.input_value("#aov") == "60" and page.inner_text("#saveBig") == "2.03\u00d7"
                and page.evaluate("document.getElementById('warn').hidden") is True,
                "roas: 프리셋 skincare 복귀 \u2192 2.03\u00d7 \u00b7 경고 없음", page.inner_text("#saveBig"))

            no_overlap(page, "roas")
            page.screenshot(path=os.path.join(SHOTS, "calc_roas_desktop.png"), full_page=True)
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "roas: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.close()

            # mobile 390
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + NEW21, wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "roas: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "roas: 모바일 콘솔 에러 0", str(merr[:2]))
            mi = mp.evaluate("""() => {
                const card = document.querySelector('section.cta-grid .cta.cta-main');
                const img = card.querySelector('img.cta-prev');
                const body = card.querySelector('.cta-body');
                const flag = card.querySelector('a.sale-flag');
                const sp = card.querySelector('.cta-sale-price');
                const tr = card.querySelector('.cta-trust');
                const ir = img.getBoundingClientRect(), br = body.getBoundingClientRect(), fr = flag.getBoundingClientRect();
                const sr = sp.getBoundingClientRect(), trc = tr.getBoundingClientRect();
                return { imgB: ir.bottom, bodyT: br.top, flagR: fr.right, priceR: sr.right, trustR: trc.right, bodyR: br.right };
            }""")
            log(mi["imgB"] <= mi["bodyT"] + 0.5 and mi["flagR"] <= 390 and mi["bodyR"] <= 390
                and mi["priceR"] <= 390 and mi["trustR"] <= 390,
                "roas: 모바일 세로 스택 \u00b7 배지\u00b7가격\u00b7신뢰배지 화면 폭 안",
                json.dumps({k: round(v) for k, v in mi.items()}))
            no_overlap(mp, "roas-mobile")
            mp.screenshot(path=os.path.join(SHOTS, "calc_roas_mobile.png"), full_page=True)
            mp.close()

            # ===================================================== expiry: after 2026-12-27 23:59 KST
            exp_ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            exp_ctx.add_init_script(SALE_END_JS)
            ep = exp_ctx.new_page()
            for nm in (NEW20, NEW21):
                ep.goto(base + nm, wait_until="networkidle")
                ep.wait_for_timeout(120)
                e = ep.evaluate("""() => ({
                    sale: document.querySelectorAll('.sale-flag, .rc-sale, .sale-only').length,
                    rt: !!document.querySelector('.rc-trust'),
                    ct: !!document.querySelector('.cta-trust'),
                    price: document.querySelectorAll('.rc-price, .cta-sale-price').length
                })""")
                log(e["sale"] == 0 and e["price"] == 0 and e["rt"] and e["ct"],
                    f"{nm}: 세일 종료(12-27 23:59 KST) 후 세일 배지\u00b7할인가 자동 제거 \u00b7 신뢰 배지 유지", json.dumps(e))
            ep.goto(base + "kits.html", wait_until="networkidle")
            ep.wait_for_timeout(120)
            ek = ep.evaluate("""() => ({
                bar: document.querySelectorAll('.sale-bar').length,
                saleOnly: document.querySelectorAll('.sale-only').length,
                filters: document.querySelectorAll('.chip').length,
                cards: document.querySelectorAll('#grid .card').length,
                freeTools: document.querySelectorAll('#free-tools a').length
            })""")
            log(ek["bar"] == 0 and ek["saleOnly"] == 0 and ek["filters"] >= 13 and ek["cards"] == 59 and ek["freeTools"] == 21,
                "kits.html: 세일 종료 후 상단 세일 배너 자동 제거 \u00b7 필터\u00b7카드 59 \u00b7 무료 도구 21 유지", json.dumps(ek))
            exp_ctx.close()

            # ===================================================== kits.html / sitemap / index / cross-links
            page = ctx.new_page()
            kerr = []
            page.on("console", lambda m: kerr.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: kerr.append(str(e)))
            page.goto(base + "kits.html", wait_until="networkidle")
            page.wait_for_timeout(300)
            k = page.evaluate("""() => {
                const title = document.title;
                const desc = document.querySelector('meta[name="description"]') ? document.querySelector('meta[name="description"]').getAttribute('content') : '';
                const stats = Array.from(document.querySelectorAll('.stats .stat')).map(s => s.textContent.replace(/\\s+/g, ' ').trim());
                const freeHrefs = Array.from(document.querySelectorAll('#free-tools a')).map(a => a.getAttribute('href'));
                const ft = document.getElementById('free-tools').innerText;
                const c55 = document.querySelectorAll('#kit-55-finance .calc-link a');
                const c56 = document.querySelectorAll('#kit-56-bookkeeping .calc-link a');
                const c43 = document.querySelectorAll('#kit-43 .calc-link a');
                const c20 = document.querySelectorAll('#kit-20 .calc-link a');
                const p55 = (document.querySelector('#kit-55-finance .price') || {}).textContent || '';
                const p56 = (document.querySelector('#kit-56-bookkeeping .price') || {}).textContent || '';
                const p43 = (document.querySelector('#kit-43 .price') || {}).textContent || '';
                return { title, desc, stats, freeHrefs, ft,
                         c55: Array.from(c55).map(a => a.getAttribute('href')),
                         c56: Array.from(c56).map(a => a.getAttribute('href')),
                         c43: Array.from(c43).map(a => a.getAttribute('href')),
                         c20: Array.from(c20).map(a => a.getAttribute('href')),
                         p55, p56, p43,
                         count: document.getElementById('count').textContent.trim(),
                         cards: document.querySelectorAll('#grid .card').length };
            }""")
            log("55 Digital Kits" in k["title"] and "3 Chrome Extensions" in k["title"] and "21 Free Calculators" in k["title"],
                "kits.html: title 55 Digital Kits + 3 Chrome Extensions + 21 Free Calculators", k["title"])
            log("58 products" in k["desc"] and "21 free" in k["desc"],
                "kits.html: meta description 58 products \u00b7 21 free calculators", k["desc"][:110])
            want_stats = ["55 digital kits", "3 chrome extensions", "58 total products", "21 free calculators"]
            log(all(any(w in st.lower() for st in k["stats"]) for w in want_stats),
                "kits.html: 히어로 stats 55 kits \u00b7 3 extensions \u00b7 58 products \u00b7 21 calculators", str(k["stats"]))
            log(len(k["freeHrefs"]) == 21 and any(NEW20 in h for h in k["freeHrefs"]) and any(NEW21 in h for h in k["freeHrefs"]),
                "kits.html: 무료 계산기 카드 21개 (20\u00b721호 포함)", str(len(k["freeHrefs"])))
            log("Twenty-one working calculators" in k["ft"] and "Nineteen working" not in k["ft"],
                "kits.html: Twenty-one working calculators 문구", "")
            log(len(k["c43"]) == 3 and k["c43"][0] == "./import-tariff-landed-cost-calculator.html"
                and k["c43"][1] == "./etsy-vs-shopify-profit-margin-calculator.html"
                and k["c43"][2] == "./" + NEW21 and k["p43"].strip() == "$12.90",
                "kits.html: kit-43 카드 calc-link 3개 (\uc218\uc785 + 18\ud638 + 21\ud638) \u00b7 $12.90", str(k["c43"]))
            log(len(k["c20"]) == 2 and k["c20"][0] == "./1099-tax-calculator.html"
                and k["c20"][1] == "./" + NEW20,
                "kits.html: kit-20 카드 calc-link 2개 (1099 \uacc4\uc0b0\uae30 + 20\ud638)", str(k["c20"]))
            log(len(k["c55"]) == 3 and k["c55"][0] == "./debt-snowball-avalanche-fire-calculator.html"
                and k["c55"][1] == "./mortgage-extra-payment-payoff-calculator.html"
                and k["c55"][2] == "./401k-roth-ira-fire-retirement-calculator.html" and k["p55"].strip() == "$11.90",
                "kits.html: kit-55 카드 calc-link 3개 \u00b7 $11.90", str(k["c55"]))
            log(len(k["c56"]) == 2 and k["c56"][0] == "./small-business-quarterly-tax-calculator.html"
                and k["c56"][1] == "./llc-vs-scorp-tax-savings-calculator.html" and k["p56"].strip() == "$12.90",
                "kits.html: kit-56 카드 calc-link 2개 \u00b7 $12.90", str(k["c56"]))
            log(k["cards"] == 59 and k["count"].startswith("59"), "kits.html: 카드 59개 \u00b7 count 59", f"{k['cards']} / {k['count']}")
            body_txt = page.inner_text("body")
            stale = [s for s in ("19 Free Calculators", "19 free calculators", "Nineteen working calculators", "19 free interactive calculators",
                                 "17 Free Calculators", "17 free calculators", "Seventeen working calculators",
                                 "15 Free Calculators", "15 free calculators", "Fifteen working calculators", "14 Free Calculators",
                                 "Fourteen working calculators") if s in body_txt]
            log(len(stale) == 0, "kits.html: 구버전 14\u00b715\u00b717\u00b719\uc885 \ubb38\uad6c \uc794\uc874 0", str(stale))
            log(len(kerr) == 0, "kits.html: 데스크톱 콘솔 에러 0", str(kerr[:2]))
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "kits.html: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.screenshot(path=os.path.join(SHOTS, "kits_21_free_tools.png"), full_page=False)
            page.locator("#free-tools").screenshot(path=os.path.join(SHOTS, "kits_free_tools_21.png"))
            page.close()

            # sitemap
            page = ctx.new_page()
            page.goto(base + "sitemap.xml", wait_until="domcontentloaded")
            body = page.inner_text("body")
            log(NEW20 in body and NEW21 in body, "sitemap.xml: 20\u00b721호 URL 포함", "")
            _locs = page.evaluate("Array.from(document.querySelectorAll('loc')).map(l => l.textContent)")
            _root_calcs = len([u for u in _locs if u.endswith('-calculator.html') and '/states/' not in u and '/states-mortgage/' not in u and '/states-airbnb/' not in u and '/states-renovation/' not in u])
            log(_root_calcs == 21, "sitemap.xml: 루트 계산기 21종 URL (주별 51개는 /states/)", str(_root_calcs))
            page.close()

            # index.html
            page = ctx.new_page()
            page.goto(base + "index.html", wait_until="domcontentloaded")
            idx_hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(any(NEW20 in h for h in idx_hrefs) and any(NEW21 in h for h in idx_hrefs),
                "index.html: 20\u00b721호 무료 계산기 한글 링크", "")
            page.close()

            # footers of all 21 calculators
            page = ctx.new_page()
            for name in CALCS21:
                page.goto(base + name, wait_until="domcontentloaded")
                hrefs = page.evaluate("Array.from(document.querySelectorAll('footer a')).map(a => a.getAttribute('href'))")
                calc_links = [h for h in hrefs if h and h.endswith("-calculator.html")]
                has_new = any(NEW20 in h for h in hrefs) and any(NEW21 in h for h in hrefs)
                log(has_new and len(calc_links) >= 20, f"교차링크: {name} 푸터에 20\u00b721호 포함 {len(calc_links)}\uc885", str(len(calc_links)))
                meta_txt = page.inner_text(".meta-row") if page.query_selector(".meta-row") else ""
                log("ALL 55 KITS" in meta_txt.upper(), f"All 55 kits 표기: {name}", meta_txt.replace("\n", " ")[:80])
            page.close()

            browser.close()
    finally:
        srv.shutdown()

    fails = [r for r in results if not r[0]]
    print("\n%d checks, %d passed, %d failed" % (len(results), len(results) - len(fails), len(fails)))
    if fails:
        for ok, name, detail in fails:
            print("  FAIL: " + name + (" \u2014 " + detail if detail else ""))
        sys.exit(1)


if __name__ == "__main__":
    main()
