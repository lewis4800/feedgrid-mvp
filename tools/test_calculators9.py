#!/usr/bin/env python3
"""KoraKit Lab 무료 계산기 15호 검증 — Playwright headless, 로컬 HTTP 서버 자체 기동.

실행:  python3 tools/test_calculators9.py
검증:
  - gc-construction-job-cost-retainage-calculator.html (15호, N°48) 콘솔 에러 0, 계산 로직 9케이스 JS↔Python 대조
  - 데스크톱 1440px · 모바일 390px 가로 넘침 없음, 폼/결과 겹침 없음
  - 기본값 표시(현재 기성 청구액 $32,422 · 유보금 $21,657 · 수령액 $194,917 · 순마진 27.4%),
    프리셋 4종, UI 입력 변경 → 화면 숫자 갱신, 경고 문구, step-down / 유보금 해제 / paid 초과 / 손실 엣지
  - 결과 큰 숫자 직하 CTA (N°48 — Etsy 20% Off $13.90→$11.12 · Ko-fi · Payhip · kits.html#kit-48)
  - 신뢰 배지 4종(What-If Scenario Studio 포함), 공식 출처/기준일(20 December 2026), JSON-LD WebApplication + FAQPage
  - 2026-12-27 23:59 KST 이후 세일 배지·할인가 자동 제거 · 신뢰 배지 유지
  - sitemap.xml 15종, kits.html 무료 계산기 카드 15개 + Fifteen working calculators + kit-48 calc-link,
    index.html 링크, 15종 푸터 교차링크, 인접 계산기 추천 링크
  - 스크린샷 저장 (screenshots/calc_gc_jobcost_*.png, kits_15_free_tools.png) — git add 하지 않음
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
NEW = "gc-construction-job-cost-retainage-calculator.html"

CALCS15 = ["etsy-fee-calculator.html", "1099-tax-calculator.html", "airbnb-cohost-calculator.html",
           "homebuyer-cash-to-close-calculator.html", "import-tariff-landed-cost-calculator.html",
           "restaurant-food-cost-calculator.html", "saas-unit-economics-runway-calculator.html",
           "tiktok-shop-margin-calculator.html", "debt-snowball-avalanche-fire-calculator.html",
           "small-business-quarterly-tax-calculator.html", "wedding-budget-vendor-calculator.html",
           "home-renovation-roi-bid-calculator.html", "airbnb-str-tax-depreciation-calculator.html",
           "youtube-rpm-creator-profit-calculator.html",
           "gc-construction-job-cost-retainage-calculator.html",
           "mortgage-extra-payment-payoff-calculator.html",
           "llc-vs-scorp-tax-savings-calculator.html",
           "etsy-vs-shopify-profit-margin-calculator.html", "401k-roth-ira-fire-retirement-calculator.html",
           "freelance-hourly-rate-retainer-calculator.html", "ecommerce-roas-break-even-calculator.html"]


# ------------------------------------------------------------------ formatting (JS parity)
def r2(v):
    return math.floor(v * 100 + 0.5 + 1e-9) / 100.0


def money0(v):
    neg = v < 0
    n = int(math.floor(abs(v) + 0.5))
    return ("\u2212$" if neg else "$") + f"{n:,}"


def money2(v):
    neg = v < 0
    return ("\u2212$" if neg else "$") + f"{r2(abs(v) + 1e-9):,.2f}"


def signed_money0(v):
    if abs(v) < 0.005:
        return "$0"
    n = int(math.floor(abs(v) + 0.5))
    return ("+" if v > 0 else "\u2212") + "$" + f"{n:,}"


def signed_money2(v):
    if abs(v) < 0.005:
        return "$0.00"
    return ("+" if v > 0 else "\u2212") + money2(abs(v))


def pct1(v):
    return f"{v * 100:.1f}%"


def pct2(v):
    return f"{v * 100:.2f}%"


def pctW(w):
    x = round(w * 10) / 10.0
    s = f"{x:.1f}"
    return (s[:-2] if s.endswith(".0") else s) + "%"


def be_text(v):
    if v is None or not math.isfinite(v):
        return "\u2014"
    return pct1(v)


# ------------------------------------------------------------------ 15호 reference
def gc_ref(inp):
    contract = max(0.0, float(inp.get("contract", 0)))
    change_orders = max(0.0, float(inp.get("changeOrders", 0)))
    revised = contract + change_orders
    progress_pct = min(100.0, max(0.0, float(inp.get("progressPct", 0))))
    p = progress_pct / 100.0
    rate_pct = min(100.0, max(0.0, float(inp.get("retainagePct", 0))))
    rate = rate_pct / 100.0
    paid = max(0.0, float(inp.get("paidToDate", 0)))
    released_in = max(0.0, float(inp.get("retainageReleased", 0)))
    step = bool(inp.get("stepDown", False))
    material = max(0.0, float(inp.get("material", 0)))
    labor = max(0.0, float(inp.get("labor", 0)))
    subcontract = max(0.0, float(inp.get("subcontract", 0)))
    other = max(0.0, float(inp.get("otherCost", 0)))
    total_cost = material + labor + subcontract + other
    earned_raw = revised * p

    def withheld_at(pp, stepdown):
        if stepdown:
            first = min(pp, 0.5)
            second = max(0.0, pp - 0.5)
            return revised * (rate * first + (rate / 2.0) * second)
        return revised * pp * rate

    def scenario(stepdown):
        w_raw = withheld_at(p, stepdown)
        rel_raw = min(released_in, w_raw)
        held_raw = w_raw - rel_raw
        net_raw = earned_raw - held_raw
        draw_raw = net_raw - paid
        draw_due_raw = max(0.0, draw_raw)
        cash_raw = paid + draw_due_raw
        full_blend = rate * 0.75 if stepdown else rate
        cash_be = (total_cost / (revised * (1 - full_blend))) if (revised > 0 and (1 - full_blend) > 1e-12) else None
        return dict(withheldRaw=w_raw, releasedRaw=rel_raw, heldRaw=held_raw, netRaw=net_raw,
                    drawRaw=draw_raw, drawDueRaw=draw_due_raw, cashRaw=cash_raw,
                    fullBlend=full_blend, cashBreakEven=cash_be,
                    withheld=r2(w_raw), released=r2(rel_raw), held=r2(held_raw), net=r2(net_raw),
                    draw=r2(draw_due_raw), cash=r2(cash_raw),
                    rateOnBilled=(w_raw / earned_raw if earned_raw > 0 else 0.0))

    cur = scenario(step)
    flat = scenario(False)
    st = scenario(True)
    gp_raw = revised - total_cost
    margin_raw = (gp_raw / revised) if revised > 0 else 0.0
    break_even = (total_cost / revised) if revised > 0 else None
    return dict(contract=r2(contract), changeOrders=r2(change_orders), revised=r2(revised),
                progressPct=progress_pct, progress=p, ratePct=rate_pct, rate=rate, stepDown=step,
                paid=r2(paid), releasedIn=r2(released_in),
                releasedCapped=released_in > cur["withheldRaw"] + 1e-9,
                material=r2(material), labor=r2(labor), subcontract=r2(subcontract), otherCost=r2(other),
                totalCost=r2(total_cost), earned=r2(earned_raw),
                withheld=cur["withheld"], released=cur["released"], held=cur["held"], net=cur["net"],
                drawRaw=r2(cur["drawRaw"]), draw=cur["draw"], cash=cur["cash"],
                rateOnBilled=cur["rateOnBilled"], gp=r2(gp_raw), margin=margin_raw,
                breakEven=break_even, cashBreakEven=cur["cashBreakEven"],
                fullBlend=cur["fullBlend"], flat=flat, step=st)


GC_CASES = [
    dict(contract=312500, changeOrders=36814, progressPct=62, retainagePct=10, paidToDate=162495,
         material=94610, labor=57910, subcontract=88760, otherCost=12166, retainageReleased=0, stepDown=False),
    dict(contract=312500, changeOrders=36814, progressPct=62, retainagePct=10, paidToDate=162495,
         material=94610, labor=57910, subcontract=88760, otherCost=12166, retainageReleased=0, stepDown=True),
    dict(contract=250000, changeOrders=0, progressPct=40, retainagePct=5, paidToDate=90000,
         material=80000, labor=45000, subcontract=50000, otherCost=5000, retainageReleased=0, stepDown=False),
    dict(contract=1200000, changeOrders=145000, progressPct=85.5, retainagePct=10, paidToDate=900000,
         material=420000, labor=280000, subcontract=310000, otherCost=60000, retainageReleased=25000, stepDown=True),
    dict(contract=480000, changeOrders=22000, progressPct=100, retainagePct=10, paidToDate=430000,
         material=180000, labor=110000, subcontract=120000, otherCost=15000, retainageReleased=50200, stepDown=False),
    dict(contract=300000, changeOrders=15000, progressPct=20, retainagePct=0, paidToDate=80000,
         material=210000, labor=90000, subcontract=60000, otherCost=0, retainageReleased=0, stepDown=False),
    dict(contract=750000, changeOrders=50000, progressPct=55, retainagePct=12.5, paidToDate=350000,
         material=420000, labor=160000, subcontract=180000, otherCost=20000, retainageReleased=10000, stepDown=True),
    dict(contract=200000, changeOrders=10000, progressPct=30, retainagePct=10, paidToDate=150000,
         material=90000, labor=60000, subcontract=50000, otherCost=10000, retainageReleased=0, stepDown=False),
    dict(contract=600000, changeOrders=80000, progressPct=72, retainagePct=20, paidToDate=300000,
         material=380000, labor=140000, subcontract=120000, otherCost=40000, retainageReleased=60000, stepDown=False),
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


def check_cta_common(page, label, kit, tabs, formula_label, pdf_label, base_price, sale_price, etsy_id, kofi, payhip, hub_anchor):
    exp_price = f"Etsy 20% Off Launch Sale (Dec 20\u201327): ${base_price} \u2192 ${sale_price}"
    exp_trust = ["Instant download",
                 "0 formula errors verified \u00b7 " + formula_label + " live formulas",
                 f"{tabs}-tab Excel & Google Sheets + {pdf_label}",
                 "New What-If Scenario Studio tab"]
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
            f"{label}: 하단 카드 신뢰 배지 4종 (v2 What-If Studio 포함)", str(info["trust"]))
        exp_txt = f"Export your numbers into the full {tabs}-tab Excel & Google Sheets OS"
        log(norm(info["exp"]) == exp_txt, f"{label}: Export 문구 ({tabs}-tab)", norm(info["exp"]))
        side = info["imgR"] <= info["bodyL"] + 0.5 and abs(info["imgT"] - info["bodyT"]) < 220
        log(side, f"{label}: 데스크톱 1440px 2열 배치 (이미지 | 본문)",
            f"imgR={info['imgR']:.0f} bodyL={info['bodyL']:.0f} cardW={info['cardW']:.0f}")
        log(info["cardW"] > 900, f"{label}: 메인 CTA 카드 전체 폭 사용", f"{info['cardW']:.0f}px")
        log(kofi in (info["btnHref"] or ""), f"{label}: 메인 CTA 버튼 Ko-fi 링크", str(info["btnHref"]))
        log(payhip in info["alt"] and etsy_id in info["alt"] and hub_anchor in info["alt"],
            f"{label}: 메인 카드 alt-links (Payhip \u00b7 Etsy \u00b7 hub anchor)", "")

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
    log(bool(rc) and payhip in rc["more"] and etsy_id in rc["more"] and hub_anchor in rc["more"],
        f"{label}: 결과 직하 rc-more (hub anchor \u00b7 Payhip \u00b7 Etsy)", "")


def main():
    srv, port = start_server()
    base = f"http://127.0.0.1:{port}/"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)

            # ============================================================ 15호 — GC job cost
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + NEW, wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "gc: 콘솔 에러 0", str(errors[:2]))
            check_jsonld(page, "gc-construction-job-cost-retainage-calculator", "GC Job Cost")

            r0 = gc_ref(GC_CASES[0])
            log(page.inner_text("#drawBig") == money0(r0["draw"]) == "$32,422",
                "gc: 기본값 현재 기성 청구액 $32,422", page.inner_text("#drawBig"))
            log(page.inner_text("#drawLab") == "current draw due \u00b7 62% billed \u00b7 $216,575 earned \u2212 $21,657 retainage \u2212 $162,495 paid",
                "gc: 기본 라벨 (62% billed \u00b7 earned \u2212 retainage \u2212 paid)", page.inner_text("#drawLab"))
            log(page.inner_text("#rsHeld") == "$21,657" and page.inner_text("#rsCash") == "$194,917"
                and page.inner_text("#rsMargin") == "27.4%",
                "gc: stat 유보금 $21,657 \u00b7 수령액 $194,917 \u00b7 순마진 27.4%",
                " | ".join([page.inner_text("#rsHeld"), page.inner_text("#rsCash"), page.inner_text("#rsMargin")]))
            log(page.inner_text("#rsHeldSub") == "10% of $216,575 earned \u00b7 released $0"
                and page.inner_text("#rsCashSub") == "$162,495 paid + $32,422 this draw \u00b7 55.8% of revised contract"
                and page.inner_text("#rsMarginSub") == "GP $95,868 on $349,314 revised \u00b7 cost $253,446",
                "gc: stat 보조 문구 (유보금 \u00b7 수령액 \u00b7 마진)",
                " | ".join([page.inner_text("#rsHeldSub"), page.inner_text("#rsCashSub"), page.inner_text("#rsMarginSub")]))
            log(page.inner_text("#cmpProg") == "62%" and page.inner_text("#cmpFlatRate") == "10.00%"
                and page.inner_text("#cmpStepRate") == "9.03%"
                and page.inner_text("#cmpFlatWithheld") == "$21,657.47" and page.inner_text("#cmpStepWithheld") == "$19,561.58"
                and page.inner_text("#cmpFlatHeld") == "$21,657.47" and page.inner_text("#cmpStepHeld") == "$19,561.58"
                and page.inner_text("#cmpFlatNet") == "$194,917.21" and page.inner_text("#cmpStepNet") == "$197,013.10"
                and page.inner_text("#cmpFlatDraw") == "$32,422.21" and page.inner_text("#cmpStepDraw") == "$34,518.10"
                and page.inner_text("#cmpFlatCash") == "$194,917.21" and page.inner_text("#cmpStepCash") == "$197,013.10"
                and page.inner_text("#cmpFlatBe") == "80.6%" and page.inner_text("#cmpStepBe") == "78.4%"
                and page.inner_text("#cmpStepGain") == "+$2,096",
                "gc: 비교표 9행 (flat 10% vs step-down 10%\u21925%)",
                " | ".join([page.inner_text("#cmpFlatWithheld"), page.inner_text("#cmpStepWithheld"), page.inner_text("#cmpStepGain")]))
            log(page.inner_text("#lContract") == "$312,500" and page.inner_text("#lCo") == "+$36,814"
                and page.inner_text("#lRevised") == "$349,314" and page.inner_text("#lEarned") == "$216,574.68"
                and page.inner_text("#lWithheld") == "$21,657.47" and page.inner_text("#lReleased") == "$0.00"
                and page.inner_text("#lHeld") == "$21,657.47" and page.inner_text("#lNet") == "$194,917.21"
                and page.inner_text("#lPaid") == "\u2212$162,495.00" and page.inner_text("#lDraw") == "$32,422.21"
                and page.inner_text("#lCash") == "$194,917.21" and page.inner_text("#lCost") == "$253,446"
                and page.inner_text("#lGp") == "$95,868" and page.inner_text("#lBe") == "72.6%"
                and page.inner_text("#lBeCash") == "80.6%",
                "gc: 원장 15행 (계약\u2192개정\u2192기성\u2192유보금\u2192청구\u2192원가\u2192마진\u2192손익분기)",
                " | ".join([page.inner_text("#lRevised"), page.inner_text("#lEarned"), page.inner_text("#lDraw"), page.inner_text("#lBe")]))
            log(page.inner_text("#lCostSub") == "material $94,610 + labor $57,910 + subcontract $88,760 + equipment $12,166"
                and page.inner_text("#lGpSub") == "27.44% of the revised contract"
                and page.inner_text("#lWithheldSub") == "10% of billings to date"
                and page.inner_text("#lBeCashSub") == "job cost \u00f7 (revised contract \u00d7 (1 \u2212 10% retainage))",
                "gc: 원장 보조 문구 (원가 구성 \u00b7 마진% \u00b7 유보금% \u00b7 현금 손익분기 공식)",
                " | ".join([page.inner_text("#lCostSub"), page.inner_text("#lGpSub"), page.inner_text("#lBeCashSub")]))
            log(page.inner_text("#coBeBig") == "72.6%"
                and page.inner_text("#coBeSub") == "earned billings cover $253,446 of job cost at 72.6% complete \u00b7 10.6 points beyond today's 62%"
                and page.inner_text("#coBeCashBig") == "80.6%"
                and page.inner_text("#coBeCashSub") == "with 10% retainage, cash received covers $253,446 of cost at 80.6% complete \u00b7 18.6 points beyond today's 62%",
                "gc: callout 손익분기 72.6% \u00b7 현금 손익분기 80.6%",
                page.inner_text("#coBeSub") + " | " + page.inner_text("#coBeCashSub"))
            log(page.evaluate("document.getElementById('warn').hidden") is True and page.inner_text("#warn") == "",
                "gc: 기본 경고 없음", page.inner_text("#warn")[:80])
            src_txt = page.inner_text("#sources")
            log("Sources & last checked: 20 December 2026" in src_txt and "G702" in src_txt and "G703" in src_txt
                and "A201" in src_txt and "52.232-5" in src_txt and "460" in src_txt and "Publication 538" in src_txt,
                "gc: 공식 출처/기준일 2026-12-20 표기 (AIA G702/G703 \u00b7 A201 \u00b7 G901\u2013G904 \u00b7 FAR 52.232-5 \u00b7 IRC 460)", src_txt[:140])
            log(page.locator("#progressBody tr").count() == 5 and page.locator("#progressBody tr.here").count() == 1
                and page.inner_text("#progressBody tr.here").startswith("62% complete")
                and "$216,575" in page.inner_text("#progressBody tr.here")
                and "$32,422" in page.inner_text("#progressBody tr.here"),
                "gc: 기성 진척률 사다리 5행 \u00b7 현재 62% 하이라이트",
                page.inner_text("#progressBody tr.here").replace("\n", " | ")[:120])
            log(page.locator("#retainageBody tr").count() == 5 and page.locator("#retainageBody tr.here").count() == 1
                and page.inner_text("#retainageBody tr.here").startswith("10% retainage")
                and "80.6%" in page.inner_text("#retainageBody tr.here"),
                "gc: 유보금율 사다리 5행 (0/5/10/15/20%) \u00b7 10% 하이라이트",
                page.inner_text("#retainageBody tr.here").replace("\n", " | ")[:120])
            log(page.locator("#costBody tr").count() == 6 and page.locator("#costBody tr.here").count() == 1
                and page.inner_text("#costBody tr.here").startswith("0% cost")
                and "+$95,868" in page.inner_text("#costBody tr.here")
                and "72.6%" in page.inner_text("#costBody tr.here")
                and "+15% cost" in page.inner_text("#costBody tr:last-child")
                and "16.6%" in page.inner_text("#costBody tr:last-child"),
                "gc: 원가 오버런 사다리 6행 \u00b7 0% 하이라이트 \u00b7 +15% 16.6%",
                page.inner_text("#costBody tr:last-child").replace("\n", " | ")[:120])
            check_cta_common(page, "gc", "kit-48", 9, "1,750", "14-page PDF playbook", "13.90", "11.12",
                             "etsy.com/listing/4643290794", "ko-fi.com/s/a1d7dd7cbc", "payhip.com/b/XP4eo", "kits.html#kit-48")
            cta_after = page.evaluate("""() => {
                const r = document.querySelector('#result');
                const c = document.querySelector('#resCta');
                const big = document.querySelector('#drawBig');
                return !!(r && c && r.contains(c) && (big.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING));
            }""")
            log(cta_after, "gc: CTA가 결과 big number 직하에 위치", "")

            hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            missing = [h for h in hrefs if h.startswith("./") and h.endswith(".html") and "#" not in h
                       and not os.path.exists(os.path.join(ROOT, h[2:]))]
            log(len(missing) == 0, "gc: 내부 링크 무결성", str(missing))
            log(any("kits.html#kit-58-renovation" in h for h in hrefs)
                and any("home-renovation-roi-bid-calculator.html" in h for h in hrefs)
                and any("etsy.com/listing/4644142674" in h for h in hrefs)
                and any("payhip.com/b/GnwaR" in h for h in hrefs)
                and any("ko-fi.com/s/f93cff4a3a" in h for h in hrefs),
                "gc: N\u00b058 크로스 CTA 카드 (anchor \u00b7 리노베이션 계산기 \u00b7 Etsy \u00b7 Payhip \u00b7 Ko-fi)", "")
            all_txt = page.inner_text("body")
            log("Fifteen working calculators" not in all_txt and len(page.query_selector_all("img")) >= 1,
                "gc: 본문에 미완성 숫자/플레이스홀더 없음", "")

            # JS vs Python — 9 cases
            for i, c in enumerate(GC_CASES):
                js = page.evaluate("(i) => window.KoraKitGcJobCost.calculateGcJobCost(i)", c)
                ref = gc_ref(c)
                ok = (close(js["revised"], ref["revised"]) and close(js["totalCost"], ref["totalCost"])
                      and close(js["earned"], ref["earned"]) and close(js["withheld"], ref["withheld"])
                      and close(js["released"], ref["released"]) and close(js["held"], ref["held"])
                      and close(js["net"], ref["net"]) and close(js["drawRaw"], ref["drawRaw"])
                      and close(js["draw"], ref["draw"]) and close(js["cash"], ref["cash"])
                      and close(js["gp"], ref["gp"]) and close(js["margin"], ref["margin"], 1e-9)
                      and close(js["rateOnBilled"], ref["rateOnBilled"], 1e-9))
                if ref["breakEven"] is None:
                    ok = ok and js["breakEven"] is None
                else:
                    ok = ok and close(js["breakEven"], ref["breakEven"], 1e-9)
                if ref["cashBreakEven"] is None:
                    ok = ok and js["cashBreakEven"] is None
                else:
                    ok = ok and close(js["cashBreakEven"], ref["cashBreakEven"], 1e-9)
                for side in ("flat", "step"):
                    for k in ("withheld", "released", "held", "net", "draw", "cash", "rateOnBilled"):
                        ok = ok and close(js[side][k], ref[side][k], 1e-9 if k == "rateOnBilled" else 0.011)
                log(ok, f"gc: 계산 대조 케이스 {i + 1} (progress {c['progressPct']}% \u00b7 retainage {c['retainagePct']}% \u00b7 step {c['stepDown']} \u00b7 paid ${c['paidToDate']:,})",
                    f"js draw {js['draw']} held {js['held']} margin {js['margin']:.5f} cbe {js['cashBreakEven']} vs ref {ref['draw']} {ref['held']} {ref['margin']:.5f} {ref['cashBreakEven']}")

            # UI: change progress %
            page.fill("#progressPct", "80")
            page.wait_for_timeout(150)
            c80 = gc_ref(dict(GC_CASES[0], progressPct=80))
            log(page.inner_text("#drawBig") == money0(c80["draw"]) and page.inner_text("#rsHeld") == money0(c80["held"])
                and page.inner_text("#rsCash") == money0(c80["cash"]),
                "gc: 진척률 80% \u2192 청구액\u00b7유보금\u00b7수령액 갱신",
                " | ".join([page.inner_text("#drawBig"), page.inner_text("#rsHeld"), page.inner_text("#rsCash")]))
            page.fill("#progressPct", "62")
            page.wait_for_timeout(120)
            # UI: retainage 0% → cash BE = revenue BE
            page.fill("#retainagePct", "0")
            page.wait_for_timeout(150)
            log(page.inner_text("#rsHeld") == "$0" and page.inner_text("#cmpFlatBe") == "72.6%"
                and page.inner_text("#coBeCashBig") == "72.6%",
                "gc: 유보금 0% \u2192 cash break-even = revenue break-even 72.6%",
                page.inner_text("#rsHeld") + " | " + page.inner_text("#coBeCashBig"))
            page.fill("#retainagePct", "10")
            page.wait_for_timeout(120)
            # UI: step-down select
            page.click("details.adv summary")
            page.wait_for_timeout(120)
            log(page.evaluate("document.querySelector('details.adv').open") is True,
                "gc: Retainage step-down 고급 입력 펼침", "")
            page.select_option("#stepDown", "yes")
            page.wait_for_timeout(150)
            r_step = gc_ref(GC_CASES[1])
            log(page.inner_text("#drawBig") == money0(r_step["draw"]) == "$34,518"
                and page.inner_text("#rsHeld") == "$19,562"
                and page.inner_text("#rsHeldSub").startswith("9.03% blended of $216,575 earned")
                and "Step-down is on: retainage drops to 5% after 50% complete" in page.inner_text("#warn")
                and page.inner_text("#lWithheldSub") == "9.03% blended of billings to date",
                "gc: step-down ON \u2192 청구액 $34,518 \u00b7 유보금 9.03% blended \u00b7 경고",
                page.inner_text("#drawBig") + " | " + page.inner_text("#rsHeldSub") + " | " + page.inner_text("#warn")[:100])
            # UI: retainage released > withheld → capped
            page.fill("#retainageReleased", "50000")
            page.wait_for_timeout(150)
            log(page.inner_text("#rsHeld") == "$0" and "Retainage released was capped at the amount withheld" in page.inner_text("#warn")
                and page.inner_text("#lReleased") == "$19,561.58",
                "gc: 유보금 해제 과다 입력 \u2192 withheld 한도로 cap \u00b7 경고",
                page.inner_text("#lReleased") + " | " + page.inner_text("#warn")[:90])
            page.fill("#retainageReleased", "0")
            page.select_option("#stepDown", "no")
            page.wait_for_timeout(120)
            # UI: paid to date above earned → no draw due
            page.fill("#paidToDate", "500000")
            page.wait_for_timeout(150)
            log(page.inner_text("#drawBig") == "$0" and page.inner_text("#drawBig") and "no draw due" in page.inner_text("#drawLab")
                and "Paid to date ($500,000)" in page.inner_text("#warn")
                and page.evaluate("document.getElementById('drawBig').className") == "bignum neg"
                and page.inner_text("#lDraw") == "$0.00",
                "gc: 기지급액 > 기성 \u2192 현재 청구액 $0 \u00b7 'no draw due' 경고",
                page.inner_text("#drawBig") + " | " + page.inner_text("#drawLab")[:100])
            page.fill("#paidToDate", "162495")
            page.wait_for_timeout(120)
            # UI: retainage 100% → cash BE null
            page.fill("#retainagePct", "100")
            page.wait_for_timeout(150)
            log(page.inner_text("#coBeCashBig") == "\u2014" and page.inner_text("#cmpFlatBe") == "\u2014"
                and "no cash is paid while 100% is retained" in page.inner_text("#coBeCashSub"),
                "gc: 유보금 100% \u2192 cash break-even \u2014 \u00b7 문구",
                page.inner_text("#coBeCashBig") + " | " + page.inner_text("#coBeCashSub")[:90])
            page.fill("#retainagePct", "10")
            page.wait_for_timeout(120)
            # UI: progress 100 with retainage held → warning
            page.fill("#progressPct", "100")
            page.wait_for_timeout(150)
            log("100% billed with $34,931 retainage still held" in page.inner_text("#warn"),
                "gc: 100% billed \u00b7 유보금 잔존 \u2192 해제 경고", page.inner_text("#warn")[:110])
            page.fill("#progressPct", "62")
            page.wait_for_timeout(120)

            # preset buttons
            page.click(".presets button[data-preset='overrun']")
            page.wait_for_timeout(150)
            r_ov = gc_ref(dict(GC_CASES[0], material=130000, labor=80000, subcontract=120000, otherCost=30000))
            log(page.input_value("#material") == "130000" and page.inner_text("#rsMargin") == "-3.1%"
                and page.inner_text("#lGp") == "\u2212$10,686"
                and "Job cost is $10,686 over the revised contract" in page.inner_text("#warn")
                and "Even at 100% billed, cash received" in page.inner_text("#warn")
                and page.inner_text("#lBe") == "103.1%",
                "gc: 프리셋 'Cost overrun \u00b7 loss' \u2192 마진 -3.1% \u00b7 손실 경고 \u00b7 BE 103.1%",
                page.inner_text("#rsMargin") + " | " + page.inner_text("#warn")[:120])
            page.click(".presets button[data-preset='final']")
            page.wait_for_timeout(150)
            r_fin = gc_ref(dict(GC_CASES[0], progressPct=100, paidToDate=300000, retainageReleased=34931.4))
            log(page.input_value("#progressPct") == "100" and page.inner_text("#drawBig") == "$49,314"
                and page.inner_text("#rsHeld") == "$0" and page.inner_text("#rsCash") == "$349,314"
                and page.evaluate("document.getElementById('warn').hidden") is True,
                "gc: 프리셋 '100% billed \u00b7 retainage released' \u2192 청구액 $49,314 \u00b7 유보금 $0 \u00b7 경고 없음",
                page.inner_text("#drawBig") + " | " + page.inner_text("#rsCash"))
            page.click(".presets button[data-preset='stepdown']")
            page.wait_for_timeout(150)
            log(page.input_value("#stepDown") == "yes" and page.inner_text("#drawBig") == "$34,518",
                "gc: 프리셋 'Step-down retainage' \u2192 $34,518", page.inner_text("#drawBig"))
            page.click(".presets button[data-preset='bellview']")
            page.wait_for_timeout(150)
            log(page.input_value("#contract") == "312500" and page.inner_text("#drawBig") == "$32,422"
                and page.input_value("#stepDown") == "no" and page.evaluate("document.getElementById('warn').hidden") is True,
                "gc: 프리셋 'Bellview whole-home' 복귀 \u2192 $32,422", page.inner_text("#drawBig"))
            # edge: contract 0 and cost 0
            page.fill("#contract", "0")
            page.fill("#changeOrders", "0")
            page.wait_for_timeout(150)
            log(page.inner_text("#drawBig") == "$0" and "Enter a contract value" in page.inner_text("#warn")
                and page.inner_text("#lBe") == "\u2014" and page.inner_text("#coBeBig") == "\u2014",
                "gc: 계약 0 \u2192 청구 $0 \u00b7 계약 입력 경고 \u00b7 BE \u2014",
                page.inner_text("#warn")[:90])
            page.click(".presets button[data-preset='bellview']")
            page.wait_for_timeout(120)
            page.fill("#material", "0"); page.fill("#labor", "0"); page.fill("#subcontract", "0"); page.fill("#otherCost", "0")
            page.wait_for_timeout(150)
            log("Enter material, labor and subcontract cost" in page.inner_text("#warn") and page.inner_text("#rsMargin") == "100.0%",
                "gc: 원가 0 \u2192 원가 입력 경고 \u00b7 마진 100.0%", page.inner_text("#warn")[:100])
            page.click(".presets button[data-preset='bellview']")
            page.wait_for_timeout(150)

            no_overlap(page, "gc")
            page.screenshot(path=os.path.join(SHOTS, "calc_gc_jobcost_desktop.png"), full_page=True)
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "gc: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.close()

            # mobile 390
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + NEW, wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "gc: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "gc: 모바일 콘솔 에러 0", str(merr[:2]))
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
                "gc: 모바일 세로 스택 \u00b7 배지\u00b7가격\u00b7신뢰배지 화면 폭 안",
                json.dumps({k: round(v) for k, v in mi.items()}))
            no_overlap(mp, "gc-mobile")
            mp.screenshot(path=os.path.join(SHOTS, "calc_gc_jobcost_mobile.png"), full_page=True)
            mp.close()

            # ===================================================== expiry: after 2026-12-27 23:59 KST
            exp_ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            exp_ctx.add_init_script(SALE_END_JS)
            ep = exp_ctx.new_page()
            ep.goto(base + NEW, wait_until="networkidle")
            ep.wait_for_timeout(120)
            e = ep.evaluate("""() => ({
                sale: document.querySelectorAll('.sale-flag, .rc-sale, .sale-only').length,
                rt: !!document.querySelector('.rc-trust'),
                ct: !!document.querySelector('.cta-trust'),
                price: document.querySelectorAll('.rc-price, .cta-sale-price').length
            })""")
            log(e["sale"] == 0 and e["price"] == 0 and e["rt"] and e["ct"],
                f"{NEW}: 세일 종료(12-27 23:59 KST) 후 세일 배지\u00b7할인가 자동 제거 \u00b7 신뢰 배지 유지", json.dumps(e))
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
                const c48 = document.querySelector('#kit-48 .calc-link a');
                const p48 = (document.querySelector('#kit-48 .price') || {}).textContent || '';
                return { title, desc, stats, freeHrefs, ft, c48: c48 ? c48.getAttribute('href') : null, p48,
                         count: document.getElementById('count').textContent.trim(),
                         cards: document.querySelectorAll('#grid .card').length };
            }""")
            log("55 Digital Kits" in k["title"] and "3 Chrome Extensions" in k["title"] and "21 Free Calculators" in k["title"],
                "kits.html: title 55 Digital Kits + 3 Chrome Extensions + 21 Free Calculators", k["title"])
            log("58 products" in k["desc"] and "21 free" in k["desc"],
                "kits.html: meta description 58 products \u00b7 21 free calculators", k["desc"][:110])
            want_stats = ["55 digital kits", "3 chrome extensions", "58 total products", "21 free calculators"]
            log(all(any(w in st.lower() for st in k["stats"]) for w in want_stats),
                "kits.html: 히어로 stats 55 kits \u00b7 3 extensions \u00b7 58 products \u00b7 17 calculators", str(k["stats"]))
            log(len(k["freeHrefs"]) == 21 and any(NEW in h for h in k["freeHrefs"]) and any("mortgage-extra-payment-payoff-calculator.html" in h for h in k["freeHrefs"]) and any("llc-vs-scorp-tax-savings-calculator.html" in h for h in k["freeHrefs"])
                and any("freelance-hourly-rate-retainer-calculator.html" in h for h in k["freeHrefs"]) and any("ecommerce-roas-break-even-calculator.html" in h for h in k["freeHrefs"]),
                "kits.html: 무료 계산기 카드 21개 (15~21호 포함)", str(len(k["freeHrefs"])))
            log("Twenty-one working calculators" in k["ft"] and "Nineteen working" not in k["ft"],
                "kits.html: Twenty-one working calculators 문구", "")
            log(k["c48"] == "./" + NEW and k["p48"].strip() == "$13.90",
                "kits.html: kit-48 카드 calc-link + v2 가격 ($13.90)", f"{k['c48']} | {k['p48']}")
            log(k["cards"] == 59 and k["count"].startswith("59"), "kits.html: 카드 59개 \u00b7 count 59", f"{k['cards']} / {k['count']}")
            body_txt = page.inner_text("body")
            stale = [s for s in ("15 Free Calculators", "15 free calculators", "Fifteen working calculators", "15 free interactive calculators", "14 Free Calculators", "14 free calculators", "Fourteen working calculators", "14 free interactive calculators") if s in body_txt]
            log(len(stale) == 0, "kits.html: 구버전 14·15종 문구 잔존 0", str(stale))
            log(len(kerr) == 0, "kits.html: 데스크톱 콘솔 에러 0", str(kerr[:2]))
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "kits.html: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.screenshot(path=os.path.join(SHOTS, "kits_15_free_tools.png"), full_page=False)
            page.locator("#free-tools").screenshot(path=os.path.join(SHOTS, "kits_free_tools_15.png"))
            page.close()

            # sitemap
            page = ctx.new_page()
            page.goto(base + "sitemap.xml", wait_until="domcontentloaded")
            body = page.inner_text("body")
            log(NEW in body, "sitemap.xml: 15호 URL 포함", "")
            _locs = page.evaluate("Array.from(document.querySelectorAll('loc')).map(l => l.textContent)")
            _root_calcs = len([u for u in _locs if u.endswith('-calculator.html') and '/states/' not in u and '/states-mortgage/' not in u and '/states-airbnb/' not in u and '/states-renovation/' not in u])
            log(_root_calcs == 21, "sitemap.xml: 루트 계산기 21종 URL (주별 51개는 /states/)", str(_root_calcs))
            page.close()

            # index.html
            page = ctx.new_page()
            page.goto(base + "index.html", wait_until="domcontentloaded")
            idx_hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(any(NEW in h for h in idx_hrefs), "index.html: 15호 무료 계산기 한글 링크", "")
            page.close()

            # footers of all 15 calculators + adjacent inline recommendations
            page = ctx.new_page()
            for name in CALCS15:
                page.goto(base + name, wait_until="domcontentloaded")
                hrefs = page.evaluate("Array.from(document.querySelectorAll('footer a')).map(a => a.getAttribute('href'))")
                calc_links = [h for h in hrefs if h and h.endswith("-calculator.html")]
                has_new = any(NEW in h for h in hrefs)
                log(has_new and len(calc_links) >= 14, f"교차링크: {name} 푸터에 15호 포함 {len(calc_links)}종", str(len(calc_links)))
                meta_txt = page.inner_text(".meta-row") if page.query_selector(".meta-row") else ""
                log("ALL 55 KITS" in meta_txt.upper(), f"All 55 kits 표기: {name}", meta_txt.replace("\n", " ")[:80])

            page.goto(base + "home-renovation-roi-bid-calculator.html", wait_until="domcontentloaded")
            h = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(sum(1 for x in h if NEW in x) >= 2 and any("Open the GC job cost calculator" in (page.inner_text("body")) for _ in [0]),
                "인접 추천: home-renovation 계산기 \u2192 15호 무료 도구 카드 + 푸터 링크", str(sum(1 for x in h if NEW in x)))
            page.goto(base + "small-business-quarterly-tax-calculator.html", wait_until="domcontentloaded")
            h = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(sum(1 for x in h if NEW in x) >= 2,
                "인접 추천: small-business-quarterly-tax 계산기 \u2192 15호 FAQ 링크", str(sum(1 for x in h if NEW in x)))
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
