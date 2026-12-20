#!/usr/bin/env python3
"""KoraKit Lab 무료 계산기 18·19호 검증 — Playwright headless, 로컬 HTTP 서버 자체 기동.

실행:  python3 tools/test_calculators11.py
검증:
  - etsy-vs-shopify-profit-margin-calculator.html (18호, N°43) 콘솔 에러 0, 계산 로직 9케이스 JS↔Python 대조
  - 401k-roth-ira-fire-retirement-calculator.html (19호, N°55) 콘솔 에러 0, 계산 로직 9케이스 JS↔Python 대조
  - 18호 기본값: Shopify Basic $302/mo 우세 · Etsy $1,166 vs Shopify $1,467 · 수수료 $5.63(15.2%) vs $1.37(5.0%)
    · 손익분기 10 orders (9.2) · 비교표/원장/callout/주문·가격·Offsite 사다리/프리셋 4종
  - 19호 기본값: FIRE number $1,750,000 · 60세 $1,988,312 (+$238,312) · 401k $1,381,527 + Roth $606,785
    · Coast number $394,998 (45.6%) · Coast FIRE age 53 · FIRE age 59 (2047) · 세전 $6,628 / 세후 $5,937
    · 연도별 22행 표(2027~2048) · 사다리 4종 / 프리셋 4종 / 경고 엣지
  - 결과 큰 숫자 직하 CTA (N°43 — Etsy 20% Off $12.90→$10.32 · Ko-fi bf3f6613f7 · Payhip lOoC2 · kits.html#kit-43;
    N°55 — Etsy 20% Off $11.90→$9.52 · Ko-fi 3afc6f9dbb · Payhip bHxUR · kits.html#kit-55-finance)
  - 신뢰 배지 4종(What-If Scenario Studio 포함), 공식 출처/기준일(20 December 2026), JSON-LD WebApplication + FAQPage(7)
  - 2026-12-27 23:59 KST 이후 세일 배지·할인가 자동 제거 · 신뢰 배지 유지
  - sitemap.xml 21종, kits.html 무료 계산기 카드 21개 + Twenty-one working calculators + kit-20/43/55/56 calc-link,
    index.html 링크, 21종 푸터 교차링크
  - 스크린샷 저장 (screenshots/calc_etsy_shopify_*.png, calc_fire_*.png, kits_19_free_tools.png) — git add 하지 않음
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
NEW18 = "etsy-vs-shopify-profit-margin-calculator.html"
NEW19 = "401k-roth-ira-fire-retirement-calculator.html"
NEW20 = "freelance-hourly-rate-retainer-calculator.html"
NEW21 = "ecommerce-roas-break-even-calculator.html"

CALCS19 = ["etsy-fee-calculator.html", "1099-tax-calculator.html", "airbnb-cohost-calculator.html",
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
def r2(v):
    return math.floor(v * 100 + 0.5 + 1e-9) / 100.0


def money0(v):
    neg = v < 0
    n = int(math.floor(abs(v) + 0.5))
    return ("\u2212$" if neg else "$") + f"{n:,}"


def signed_money0(v):
    if abs(v) < 0.005:
        return "$0"
    n = int(math.floor(abs(v) + 0.5))
    return ("+" if v > 0 else "\u2212") + "$" + f"{n:,}"


def pct1(v):
    return f"{v * 100:.1f}%"


# ------------------------------------------------------------------ 18호 reference: Etsy vs Shopify
SHOPIFY_PLAN = 39.0


def etsy_shopify_ref(inp):
    price = max(0.0, float(inp.get("price", 0)))
    ship_charged = max(0.0, float(inp.get("shipCharged", 0)))
    cogs = max(0.0, float(inp.get("cogs", 0)))
    ship_cost = max(0.0, float(inp.get("shipCost", 0)))
    orders = max(0.0, float(inp.get("orders", 0)))
    ads = max(0.0, float(inp.get("ads", 0)))
    offsite_share = min(100.0, max(0.0, float(inp.get("offsiteShare", 0)))) / 100.0
    offsite_rate = min(1.0, max(0.0, float(inp.get("offsiteRate", 0.15))))

    order = price + ship_charged
    variable = cogs + ship_cost
    listing = 0.20
    transaction = 0.065 * order
    etsy_proc = 0.03 * order + 0.25
    offsite_raw = offsite_share * offsite_rate * order
    offsite = min(100.0, offsite_raw)
    etsy_fees = listing + transaction + etsy_proc + offsite
    etsy_profit = order - variable - etsy_fees
    etsy_fees_monthly = etsy_fees * orders
    etsy_net = etsy_profit * orders - ads

    shop_proc = 0.029 * order + 0.30
    shop_fees = shop_proc
    shop_profit = order - variable - shop_fees
    shop_fees_monthly = shop_fees * orders + SHOPIFY_PLAN
    shop_net = shop_profit * orders - SHOPIFY_PLAN - ads

    saving = etsy_fees - shop_fees
    break_even = int(math.ceil(SHOPIFY_PLAN / saving - 1e-9)) if saving > 1e-7 else None
    advantage = shop_net - etsy_net
    revenue_monthly = order * orders

    return dict(
        order=r2(order), variable=r2(variable), listing=r2(listing), transaction=r2(transaction),
        etsyProcessing=r2(etsy_proc), offsiteRaw=r2(offsite_raw), offsite=r2(offsite),
        offsiteCapped=(offsite_raw > 100 + 1e-9), etsyFees=r2(etsy_fees), etsyProfit=r2(etsy_profit),
        etsyFeesMonthly=r2(etsy_fees_monthly), etsyNet=r2(etsy_net),
        shopProcessing=r2(shop_proc), shopFees=r2(shop_fees), shopProfit=r2(shop_profit),
        shopFeesMonthly=r2(shop_fees_monthly), shopNet=r2(shop_net),
        savingPerOrder=r2(saving), breakEvenOrders=break_even,
        advantage=r2(advantage), shopifyWins=(advantage >= 0), revenueMonthly=r2(revenue_monthly),
        etsyEffective=(etsy_fees / order if order > 0 else 0.0),
        shopEffective=(shop_fees_monthly / revenue_monthly if revenue_monthly > 0 else 0.0),
        etsyMargin=(etsy_net / revenue_monthly if revenue_monthly > 0 else 0.0),
        shopMargin=(shop_net / revenue_monthly if revenue_monthly > 0 else 0.0),
    )


SHOP_DEFAULT = dict(price=32, shipCharged=5, cogs=9.5, shipCost=5.8, orders=80, ads=120, offsiteShare=30, offsiteRate=0.15)

SHOP_CASES = [
    SHOP_DEFAULT,
    dict(price=15, shipCharged=0, cogs=4, shipCost=4.5, orders=300, ads=200, offsiteShare=0, offsiteRate=0.15),
    dict(price=85, shipCharged=8, cogs=24, shipCost=9.5, orders=22, ads=150, offsiteShare=35, offsiteRate=0.15),
    dict(price=9.5, shipCharged=2.5, cogs=2.2, shipCost=3.1, orders=220, ads=80, offsiteShare=25, offsiteRate=0.12),
    dict(price=120, shipCharged=0, cogs=45, shipCost=0, orders=15, ads=50, offsiteShare=100, offsiteRate=0.15),
    dict(price=900, shipCharged=50, cogs=300, shipCost=40, orders=8, ads=400, offsiteShare=100, offsiteRate=0.15),
    dict(price=0, shipCharged=0, cogs=4, shipCost=4.5, orders=50, ads=50, offsiteShare=25, offsiteRate=0.15),
    dict(price=32, shipCharged=5, cogs=9.5, shipCost=5.8, orders=0, ads=120, offsiteShare=30, offsiteRate=0.15),
    dict(price=45, shipCharged=5, cogs=12, shipCost=6, orders=500, ads=1000, offsiteShare=10, offsiteRate=0.12),
]

SHOP_PRESETS = {
    "handmade": SHOP_DEFAULT,
    "sticker": dict(price=9.5, shipCharged=2.5, cogs=2.2, shipCost=3.1, orders=220, ads=80, offsiteShare=25, offsiteRate=0.15),
    "jewelry": dict(price=85, shipCharged=8, cogs=24, shipCost=9.5, orders=22, ads=150, offsiteShare=35, offsiteRate=0.15),
    "digital": dict(price=18, shipCharged=0, cogs=0.5, shipCost=0.1, orders=300, ads=200, offsiteShare=20, offsiteRate=0.15),
}


# ------------------------------------------------------------------ 19호 reference: 401(k), Roth IRA & FIRE
LIMIT_401K = 24500.0
CATCHUP_50_401K = 8000.0
CATCHUP_60_63_401K = 11250.0
LIMIT_IRA = 7500.0
CATCHUP_50_IRA = 1100.0


def limit401(age):
    lim = LIMIT_401K
    if age >= 50:
        lim += CATCHUP_60_63_401K if 60 <= age <= 63 else CATCHUP_50_401K
    return lim


def roth_limit(age):
    return LIMIT_IRA + (CATCHUP_50_IRA if age >= 50 else 0.0)


def fire_ref(inp):
    age = int(round(float(inp.get("age", 0))))
    retire_age = int(round(float(inp.get("retireAge", 0))))
    years = retire_age - age
    assets = max(0.0, float(inp.get("assets", 0)))
    salary = max(0.0, float(inp.get("salary", 0)))
    defer_pct = min(100.0, max(0.0, float(inp.get("deferPct", 0))))
    match_pct = min(100.0, max(0.0, float(inp.get("matchPct", 0))))
    roth = max(0.0, float(inp.get("roth", 0)))
    rate = min(20.0, max(0.0, float(inp.get("rate", 0))))
    spend = max(0.0, float(inp.get("spend", 0)))
    swr = min(20.0, max(0.0, float(inp.get("swr", 4)))) / 100.0
    tax = min(60.0, max(0.0, float(inp.get("withdrawTax", 0)))) / 100.0
    pre_share = min(100.0, max(0.0, float(inp.get("preTaxShare", 70)))) / 100.0
    r = rate / 100.0

    fire_number = spend / swr if swr > 0 else 0.0
    valid = years > 0 and age >= 18 and retire_age <= 100 and swr > 0
    out = dict(age=age, retireAge=retire_age, years=max(0, years), fireNumber=r2(fire_number), valid=valid)
    if not valid:
        start_pre = assets * pre_share
        out.update(projected=0.0, balPre=r2(start_pre), balRoth=r2(assets - start_pre), surplus=r2(-fire_number),
                   rows=[], totalContrib=0.0, empAnnual=0.0, employerAnnual=0.0, rothAnnual=0.0,
                   cappedDefer=False, cappedRoth=False, coastToday=r2(fire_number), coastProgress=0.0,
                   coastReached=False, coastAge=None, fireAge=None,
                   preTaxMonthly=0.0, afterTaxMonthly=0.0, needMonthly=r2(spend / 12),
                   afterGap=r2(-spend / 12), preShareNow=pre_share)
        return out

    bal_pre = assets * pre_share
    bal_roth = assets - bal_pre
    rows = []
    total_contrib = 0.0
    capped_defer = False
    capped_roth = False
    first_emp = first_employer = first_roth = 0.0
    for k in range(1, years + 1):
        a = age + k
        emp_raw = salary * defer_pct / 100.0
        lim = limit401(a)
        emp = min(emp_raw, lim)
        if emp_raw > lim + 0.005:
            capped_defer = True
        employer = salary * match_pct / 100.0
        rl = roth_limit(a)
        rc = min(roth, rl)
        if roth > rl + 0.005:
            capped_roth = True
        if k == 1:
            first_emp, first_employer, first_roth = emp, employer, rc
        growth = (bal_pre + bal_roth) * r
        bal_pre = bal_pre * (1 + r) + emp + employer
        bal_roth = bal_roth * (1 + r) + rc
        contrib = emp + employer + rc
        total_contrib += contrib
        rows.append(dict(k=k, age=a, year=2026 + k, pre=bal_pre, roth=bal_roth, total=bal_pre + bal_roth,
                         contrib=contrib, growth=growth))

    projected = bal_pre + bal_roth
    surplus = projected - fire_number

    fire_age = None
    for row in rows:
        if row["total"] >= fire_number - 0.005:
            fire_age = row["age"]
            break
    if fire_age is None and projected >= fire_number - 0.005:
        fire_age = retire_age
    if fire_age is None:
        tot = projected
        for t in range(1, 101 - retire_age):
            tot = tot * (1 + r)
            if tot >= fire_number - 0.005:
                fire_age = retire_age + t
                break

    coast_today = fire_number / ((1 + r) ** years) if years > 0 else fire_number
    coast_reached = fire_number > 0 and assets >= coast_today - 0.005
    coast_age = age if coast_reached else None
    if not coast_reached:
        for row in rows:
            need = fire_number / ((1 + r) ** (years - row["k"]))
            if row["total"] >= need - 0.005:
                coast_age = row["age"]
                break

    gross = projected * swr
    pre_monthly = gross / 12.0
    pre_share_now = bal_pre / projected if projected > 0 else 0.0
    after_annual = gross * ((1 - pre_share_now) + pre_share_now * (1 - tax))
    after_monthly = after_annual / 12.0
    need_monthly = spend / 12.0

    out.update(
        projected=r2(projected), balPre=r2(bal_pre), balRoth=r2(bal_roth), surplus=r2(surplus), rows=rows,
        totalContrib=r2(total_contrib), empAnnual=r2(first_emp), employerAnnual=r2(first_employer),
        rothAnnual=r2(first_roth), cappedDefer=capped_defer, cappedRoth=capped_roth,
        coastToday=r2(coast_today), coastProgress=(assets / coast_today if coast_today > 0 else 0.0),
        coastReached=coast_reached, coastAge=coast_age, fireAge=fire_age,
        preTaxMonthly=r2(pre_monthly), afterTaxMonthly=r2(after_monthly), needMonthly=r2(need_monthly),
        afterGap=r2(after_monthly - need_monthly), preShareNow=pre_share_now,
    )
    return out


FIRE_DEFAULT = dict(age=38, retireAge=60, assets=180000, salary=120000, deferPct=10, matchPct=4, roth=7500,
                    rate=7, spend=70000, swr=4, withdrawTax=15, preTaxShare=70)

FIRE_PRESETS = {
    "typical": FIRE_DEFAULT,
    "late": dict(age=45, retireAge=65, assets=95000, salary=95000, deferPct=8, matchPct=3, roth=7500, rate=7,
                 spend=60000, swr=4, withdrawTax=15, preTaxShare=65),
    "fatfire": dict(age=34, retireAge=55, assets=250000, salary=210000, deferPct=15, matchPct=5, roth=7500, rate=7,
                    spend=110000, swr=4, withdrawTax=18, preTaxShare=70),
    "lean": dict(age=30, retireAge=50, assets=60000, salary=75000, deferPct=15, matchPct=4, roth=7500, rate=7,
                 spend=42000, swr=4, withdrawTax=12, preTaxShare=60),
}

FIRE_CASES = [
    FIRE_DEFAULT,
    FIRE_PRESETS["late"],
    FIRE_PRESETS["fatfire"],
    FIRE_PRESETS["lean"],
    dict(age=22, retireAge=67, assets=15000, salary=55000, deferPct=6, matchPct=3, roth=4000, rate=6.5,
         spend=48000, swr=3.75, withdrawTax=10, preTaxShare=50),
    dict(age=52, retireAge=65, assets=450000, salary=180000, deferPct=20, matchPct=6, roth=8500, rate=5.5,
         spend=90000, swr=4, withdrawTax=22, preTaxShare=85),
    dict(age=60, retireAge=64, assets=800000, salary=200000, deferPct=20, matchPct=5, roth=9000, rate=7,
         spend=120000, swr=4, withdrawTax=20, preTaxShare=90),
    dict(age=30, retireAge=50, assets=60000, salary=75000, deferPct=25, matchPct=4, roth=7500, rate=10,
         spend=30000, swr=5, withdrawTax=5, preTaxShare=0),
    dict(age=45, retireAge=46, assets=0, salary=100000, deferPct=10, matchPct=0, roth=0, rate=0,
         spend=40000, swr=4, withdrawTax=15, preTaxShare=100),
    dict(age=55, retireAge=55, assets=100000, salary=90000, deferPct=10, matchPct=4, roth=7000, rate=7,
         spend=60000, swr=4, withdrawTax=15, preTaxShare=70),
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

            # ============================================================ 18호 — Etsy vs Shopify
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + NEW18, wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "shop: 콘솔 에러 0", str(errors[:2]))
            check_jsonld(page, "etsy-vs-shopify-profit-margin-calculator", "Etsy vs Shopify")

            s0 = etsy_shopify_ref(SHOP_DEFAULT)
            log(page.inner_text("#saveBig") == money0(abs(s0["advantage"])) == "$302",
                "shop: 기본값 Shopify Basic 월 우세 $302", page.inner_text("#saveBig"))
            log(page.inner_text("#saveLab") == "Shopify Basic keeps $302 more a month than Etsy \u00b7 Etsy $1,166 vs Shopify $1,467 \u00b7 80 orders/mo after $120 of ads",
                "shop: 기본 라벨 (Etsy $1,166 vs Shopify $1,467)", page.inner_text("#saveLab"))
            log(page.inner_text("#rsEtsy") == "$1,166"
                and page.inner_text("#rsEtsySub") == "fees $5.63/order (15.2%) \u00b7 $450.40/mo \u00b7 39.4% net margin"
                and page.inner_text("#rsShopify") == "$1,467"
                and page.inner_text("#rsShopifySub") == "plan $39 + $1.37/order fees \u00b7 5.0% effective \u00b7 49.6% net margin"
                and page.inner_text("#rsBe") == "10 orders"
                and page.inner_text("#rsBeSub") == "Shopify Basic wins from 10 orders a month (threshold 9.2) \u00b7 $39 plan \u00f7 $4.26 saved per order",
                "shop: stat Etsy $1,166 \u00b7 Shopify $1,467 \u00b7 손익분기 10 orders (9.2)",
                " | ".join([page.inner_text("#rsEtsy"), page.inner_text("#rsShopify"), page.inner_text("#rsBe")]))
            log(page.inner_text("#cmpRevenue0") == "$37.00" and page.inner_text("#cmpRevenue1") == "$37.00"
                and page.inner_text("#cmpVar0") == "\u2212$15.30" and page.inner_text("#cmpVar1") == "\u2212$15.30"
                and page.inner_text("#cList0") == "\u2212$0.20" and page.inner_text("#cTrans0") == "\u2212$2.41"
                and page.inner_text("#cProc0") == "\u2212$1.36" and page.inner_text("#cProc1") == "\u2212$1.37"
                and page.inner_text("#cOffsite0") == "\u2212$1.67"
                and page.inner_text("#cFees0") == "$5.63" and page.inner_text("#cFees1") == "$1.37"
                and page.inner_text("#cRate0") == "15.2%" and page.inner_text("#cRate1") == "5.0%"
                and page.inner_text("#cProfit0") == "$16.07" and page.inner_text("#cProfit1") == "$20.33"
                and page.inner_text("#cRev0") == "$2,960.00" and page.inner_text("#cRev1") == "$2,960.00"
                and page.inner_text("#cMfees0") == "$450.40" and page.inner_text("#cMfees1") == "$148.84"
                and page.inner_text("#cAds0") == "\u2212$120.00" and page.inner_text("#cAds1") == "\u2212$120.00"
                and page.inner_text("#cNet0") == "$1,166" and page.inner_text("#cNet1") == "$1,467"
                and page.inner_text("#cMargin0") == "39.4%" and page.inner_text("#cMargin1") == "49.6%"
                and page.inner_text("#cAdv") == "+$302",
                "shop: 비교표 15행 (수수료 $5.63 \u2192 $1.37 \u00b7 이익 $16.07 vs $20.33 \u00b7 +$302)",
                " | ".join([page.inner_text("#cFees0"), page.inner_text("#cFees1"), page.inner_text("#cProfit0"), page.inner_text("#cProfit1"), page.inner_text("#cAdv")]))
            log(page.inner_text("#lEtsyRevenue") == "$37.00" and page.inner_text("#lEtsyListing") == "\u2212$0.20"
                and page.inner_text("#lEtsyTrans") == "\u2212$2.41" and page.inner_text("#lEtsyProc") == "\u2212$1.36"
                and page.inner_text("#lEtsyOffsite") == "\u2212$1.67" and page.inner_text("#lEtsyShip") == "\u2212$5.80"
                and page.inner_text("#lEtsyCogs") == "\u2212$9.50" and page.inner_text("#lEtsyProfit") == "$16.07"
                and page.inner_text("#lEtsyProfitSub") == "15.2% of revenue went to Etsy fees"
                and page.inner_text("#lEtsyNet") == "$1,166"
                and page.inner_text("#lEtsyNetSub") == "80 orders \u00d7 $16.07 \u2212 $120 ads \u00b7 39.4% net margin",
                "shop: Etsy 원장 9행 ($37 \u2192 $5.63 수수료 \u2192 $16.07/order \u2192 $1,166)",
                " | ".join([page.inner_text("#lEtsyOffsite"), page.inner_text("#lEtsyProfit"), page.inner_text("#lEtsyNet")]))
            log(page.inner_text("#lShopRevenue") == "$37.00" and page.inner_text("#lShopProc") == "\u2212$1.37"
                and page.inner_text("#lShopShip") == "\u2212$5.80" and page.inner_text("#lShopCogs") == "\u2212$9.50"
                and page.inner_text("#lShopProfit") == "$20.33"
                and page.inner_text("#lShopProfitSub") == "5.0% effective fee rate after the plan"
                and page.inner_text("#lShopPlan") == "\u2212$39.00"
                and page.inner_text("#lShopPlanSub") == "$39/mo Basic \u00f7 80 orders = $0.49 an order"
                and page.inner_text("#lShopNet") == "$1,467"
                and page.inner_text("#lShopNetSub") == "80 orders \u00d7 $20.33 \u2212 $39 plan \u2212 $120 ads \u00b7 49.6% net margin",
                "shop: Shopify 원장 7행 ($37 \u2192 $1.37 \u2192 $20.33/order \u2212 $39 plan \u2192 $1,467)",
                " | ".join([page.inner_text("#lShopProc"), page.inner_text("#lShopProfit"), page.inner_text("#lShopPlan"), page.inner_text("#lShopNet")]))
            log(page.inner_text("#coBeBig") == "10 orders/mo"
                and "above 9.2 orders a month" in page.inner_text("#coBeSub")
                and "$39 plan \u00f7 $4.26 saved per order" in page.inner_text("#coBeSub")
                and "at 80 orders Shopify keeps $302 more" in page.inner_text("#coBeSub")
                and page.inner_text("#coGapBig") == "$4.26"
                and page.inner_text("#coGapSub") == "Etsy $5.63 vs Shopify $1.37 per order \u00b7 $0.20 listing + $2.41 transaction (6.5%) + $1.36 processing (3% + $0.25) + $1.67 Offsite Ads (30% \u00d7 15%)",
                "shop: callout 손익분기 10 orders/mo \u00b7 주문당 격차 $4.26",
                page.inner_text("#coBeSub")[:140])
            log(page.evaluate("document.getElementById('warn').hidden") is True and page.inner_text("#warn") == "",
                "shop: 기본 경고 없음", page.inner_text("#warn")[:80])
            src_txt = page.inner_text("#sources")
            log("Sources & last checked: 20 December 2026" in src_txt and "6.5%" in src_txt and "3% + $0.25" in src_txt
                and "$100" in src_txt and "Shopify Payments" in src_txt and "2.9% + $0.30" in src_txt
                and "$39" in src_txt and "Offsite Ads" in src_txt,
                "shop: 공식 출처/기준일 2026-12-20 표기 (Etsy 6.5% \u00b7 3% + $0.25 \u00b7 Offsite Ads \u00b7 Shopify 2.9% + $0.30 \u00b7 $39)",
                src_txt[:140])
            log(page.locator("#orderBody tr").count() == 8 and page.locator("#orderBody tr.here").count() == 1
                and page.inner_text("#orderBody tr.here").startswith("80 orders")
                and "+$302" in page.inner_text("#orderBody tr.here")
                and page.inner_text("#orderBody tr:first-child").startswith("5 orders")
                and "\u2212$40" in page.inner_text("#orderBody tr:first-child")
                and "\u2212$57" in page.inner_text("#orderBody tr:first-child")
                and "\u2212$18" in page.inner_text("#orderBody tr:first-child")
                and "$10,005" in page.inner_text("#orderBody tr:last-child"),
                "shop: 주문 사다리 8행 (5\u2192500) \u00b7 80 하이라이트 \u00b7 5 orders \u2212$18",
                page.inner_text("#orderBody tr.here").replace("\n", " | "))
            log(page.locator("#priceBody tr").count() == 7 and page.locator("#priceBody tr.here").count() == 1
                and page.inner_text("#priceBody tr.here").startswith("$32.00")
                and page.inner_text("#priceBody tr.here").split("\t")[-1] == "10"
                and page.inner_text("#priceBody tr:first-child").startswith("$15.00")
                and page.inner_text("#priceBody tr:first-child").split("\t")[-1] == "17"
                and page.inner_text("#priceBody tr:last-child").startswith("$75.00")
                and page.inner_text("#priceBody tr:last-child").split("\t")[-1] == "5",
                "shop: 가격 사다리 7행 ($15\u2192$75) \u00b7 $32 하이라이트 \u00b7 손익분기 17\u21925",
                page.inner_text("#priceBody tr.here").replace("\n", " | "))
            log(page.locator("#offsiteBody tr").count() == 7 and page.locator("#offsiteBody tr.here").count() == 1
                and page.inner_text("#offsiteBody tr.here").startswith("30%")
                and "+$302" in page.inner_text("#offsiteBody tr.here")
                and page.inner_text("#offsiteBody tr:first-child").startswith("0%")
                and page.inner_text("#offsiteBody tr:first-child").split("\t")[2] == "$1,299"
                and page.inner_text("#offsiteBody tr:last-child").startswith("100%")
                and page.inner_text("#offsiteBody tr:last-child").split("\t")[2] == "$855",
                "shop: Offsite Ads 사다리 7행 (0\u2192100%) \u00b7 30% 하이라이트 \u00b7 0% $1,299",
                page.inner_text("#offsiteBody tr.here").replace("\n", " | "))
            check_cta_common(page, "shop", "kit-43", 9, "1,140", "14-page PDF playbook", "12.90", "10.32",
                             "etsy.com/listing/4643246721", "ko-fi.com/s/bf3f6613f7", "payhip.com/b/lOoC2",
                             "kits.html#kit-43")
            cta_after = page.evaluate("""() => {
                const r = document.querySelector('#result');
                const c = document.querySelector('#resCta');
                const big = document.querySelector('#saveBig');
                return !!(r && c && r.contains(c) && (big.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING));
            }""")
            log(cta_after, "shop: CTA가 결과 big number 직하에 위치", "")

            hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            missing = [h for h in hrefs if h.startswith("./") and h.endswith(".html") and "#" not in h
                       and not os.path.exists(os.path.join(ROOT, h[2:]))]
            log(len(missing) == 0, "shop: 내부 링크 무결성", str(missing))
            log(any("kits.html#kit-55-finance" in h for h in hrefs)
                and any("401k-roth-ira-fire-retirement-calculator.html" in h for h in hrefs)
                and any("etsy.com/listing/4644030847" in h for h in hrefs)
                and any("payhip.com/b/bHxUR" in h for h in hrefs)
                and any("ko-fi.com/s/3afc6f9dbb" in h for h in hrefs),
                "shop: N\u00b055 \ud06c\ub85c\uc2a4 CTA \uce74\ub4dc + 19\ud638 \uacc4\uc0b0\uae30 \ub9c1\ud06c", "")
            log("KORAKIT LAB \u00b7 FREE TOOL \u00b7 N\u00b043 \u00b7 2026" in norm(page.inner_text(".meta-row")),
                "shop: meta-row N\u00b043 \u00b7 All 55 kits", norm(page.inner_text(".meta-row"))[:80])
            body_txt = page.inner_text("body")
            log("Fifteen working calculators" not in body_txt and len(page.query_selector_all("img")) >= 1,
                "shop: 본문에 미완성 숫자/\ud50c\ub808\uc774\uc2a4\ud640\ub354 \uc5c6\uc74c", "")

            # JS vs Python — 9 cases
            for i, c in enumerate(SHOP_CASES):
                js = page.evaluate("(i) => window.KoraKitEtsyShopify.calculate(i)", c)
                ref = etsy_shopify_ref(c)
                ok = (close(js["order"], ref["order"], 0.011) and close(js["variable"], ref["variable"], 0.011)
                      and close(js["listing"], ref["listing"], 0.011) and close(js["transaction"], ref["transaction"], 0.011)
                      and close(js["etsyProcessing"], ref["etsyProcessing"], 0.011)
                      and close(js["offsiteRaw"], ref["offsiteRaw"], 0.011) and close(js["offsite"], ref["offsite"], 0.011)
                      and bool(js["offsiteCapped"]) == ref["offsiteCapped"]
                      and close(js["etsyFees"], ref["etsyFees"], 0.011) and close(js["etsyProfit"], ref["etsyProfit"], 0.011)
                      and close(js["etsyFeesMonthly"], ref["etsyFeesMonthly"], 0.011) and close(js["etsyNet"], ref["etsyNet"], 0.011)
                      and close(js["shopProcessing"], ref["shopProcessing"], 0.011) and close(js["shopFees"], ref["shopFees"], 0.011)
                      and close(js["shopProfit"], ref["shopProfit"], 0.011) and close(js["shopFeesMonthly"], ref["shopFeesMonthly"], 0.011)
                      and close(js["shopNet"], ref["shopNet"], 0.011)
                      and close(js["savingPerOrder"], ref["savingPerOrder"], 0.011)
                      and js["breakEvenOrders"] == ref["breakEvenOrders"]
                      and close(js["advantage"], ref["advantage"], 0.011) and bool(js["shopifyWins"]) == ref["shopifyWins"]
                      and close(js["etsyEffective"], ref["etsyEffective"], 1e-9)
                      and close(js["shopEffective"], ref["shopEffective"], 1e-9)
                      and close(js["etsyMargin"], ref["etsyMargin"], 1e-9)
                      and close(js["shopMargin"], ref["shopMargin"], 1e-9)
                      and close(js["revenueMonthly"], ref["revenueMonthly"], 0.011))
                log(ok, f"shop: 계산 대조 케이스 {i + 1} (price ${c['price']} \u00b7 ship ${c['shipCharged']} \u00b7 {c['orders']} orders \u00b7 offsite {c['offsiteShare']}%)",
                    f"js adv {js['advantage']} be {js['breakEvenOrders']} vs ref {ref['advantage']} {ref['breakEvenOrders']}")

            # UI: orders 5 → Etsy wins
            page.fill("#orders", "5")
            page.wait_for_timeout(160)
            r5 = etsy_shopify_ref(dict(SHOP_DEFAULT, orders=5))
            log(page.inner_text("#saveBig") == "$18" and page.inner_text("#saveBig").startswith("$")
                and page.evaluate("document.getElementById('saveBig').className") == "bignum neg"
                and page.inner_text("#saveLab").startswith("Etsy keeps $18 more a month than Shopify")
                and page.inner_text("#cAdv") == "\u2212$18"
                and page.evaluate("document.getElementById('cAdv').className") == "r neg"
                and "Etsy keeps $18 more" in page.inner_text("#warn")
                and "Shopify wins from 10 orders a month" in page.inner_text("#warn"),
                "shop: 5 orders \u2192 Etsy $18 우세 (빨강 \u00b7 반전 라벨 \u00b7 경고)",
                page.inner_text("#saveLab"))
            page.fill("#orders", "80")
            page.wait_for_timeout(120)
            # UI: offsite rate select 12% then 0%
            page.select_option("#offsiteRate", "0.12")
            page.wait_for_timeout(160)
            r12 = etsy_shopify_ref(dict(SHOP_DEFAULT, offsiteRate=0.12))
            log(page.inner_text("#saveBig") == money0(abs(r12["advantage"])) == "$275"
                and page.inner_text("#rsEtsy") == money0(r12["etsyNet"]) == "$1,192"
                and page.inner_text("#cFees0") == "$5.30",
                "shop: Offsite Ads rate 12% \u2192 수수료 $5.30 \u00b7 우세 $275",
                " | ".join([page.inner_text("#saveBig"), page.inner_text("#rsEtsy"), page.inner_text("#cFees0")]))
            page.select_option("#offsiteRate", "0")
            page.wait_for_timeout(160)
            r0 = etsy_shopify_ref(dict(SHOP_DEFAULT, offsiteRate=0))
            log(page.inner_text("#saveBig") == "$168"
                and page.inner_text("#rsEtsy") == "$1,299" and page.inner_text("#rsBe") == "16 orders",
                "shop: Offsite Ads rate 0% \u2192 우세 $168 \u00b7 Etsy $1,299 \u00b7 손익분기 16",
                " | ".join([page.inner_text("#saveBig"), page.inner_text("#rsEtsy"), page.inner_text("#rsBe")]))
            page.select_option("#offsiteRate", "0.15")
            page.wait_for_timeout(120)
            # UI: cap edge → price 900, ship 50, offsiteShare 100
            page.fill("#price", "900")
            page.fill("#shipCharged", "50")
            page.fill("#offsiteShare", "100")
            page.wait_for_timeout(180)
            rcap = etsy_shopify_ref(dict(SHOP_DEFAULT, price=900, shipCharged=50, offsiteShare=100))
            log(page.inner_text("#saveBig") == money0(abs(rcap["advantage"])) == "$12,989"
                and page.inner_text("#cOffsite0") == "\u2212$100.00"
                and page.inner_text("#rsBe") == "1 order"
                and "capped at $100" in page.inner_text("#warn")
                and "$142.50" in page.inner_text("#warn"),
                "shop: $900 + $50 \u00b7 Offsite 100% \u2192 $100 상한 \u00b7 우세 $12,989 \u00b7 경고",
                page.inner_text("#warn")[:120])
            page.click(".presets button[data-preset='handmade']")
            page.wait_for_timeout(150)
            # UI: ads 5000 → both negative warning
            page.fill("#ads", "5000")
            page.wait_for_timeout(160)
            rads = etsy_shopify_ref(dict(SHOP_DEFAULT, ads=5000))
            log(page.inner_text("#rsEtsy") == "\u2212$3,714" and page.inner_text("#rsShopify") == "\u2212$3,413"
                and "After $5,000 of monthly ads" in page.inner_text("#warn")
                and "Etsy nets \u2212$3,714 and Shopify \u2212$3,413" in page.inner_text("#warn"),
                "shop: 광고비 $5,000 \u2192 Etsy \u2212$3,714 \u00b7 Shopify \u2212$3,413 \u00b7 경고",
                " | ".join([page.inner_text("#rsEtsy"), page.inner_text("#rsShopify")]))
            page.click(".presets button[data-preset='handmade']")
            page.wait_for_timeout(150)
            # UI: price/ship 0 → invalid warning
            page.fill("#price", "0")
            page.fill("#shipCharged", "0")
            page.wait_for_timeout(160)
            log(page.inner_text("#saveLab") == "enter an item price to compare Etsy and Shopify"
                and "Enter an item price" in page.inner_text("#warn")
                and page.inner_text("#cRate0") == "\u2014",
                "shop: 가격\u00b7배송 0 \u2192 입력 경고 \u00b7 실효수수료 \u2014", page.inner_text("#saveLab"))
            page.click(".presets button[data-preset='handmade']")
            page.wait_for_timeout(150)
            # UI: orders 0
            page.fill("#orders", "0")
            page.wait_for_timeout(160)
            log("Enter monthly orders" in page.inner_text("#warn")
                and page.inner_text("#rsShopifySub").startswith("plan $39 + $1.37/order fees \u00b7 \u2014 effective")
                and page.inner_text("#rsShopify") == "\u2212$159",
                "shop: 주문 0 \u2192 경고 \u00b7 Shopify \u2212$159 \u00b7 실효율 \u2014",
                page.inner_text("#warn")[:110])
            page.click(".presets button[data-preset='handmade']")
            page.wait_for_timeout(150)
            # presets
            for pname, exp_adv, exp_net, exp_be in [("sticker", "$267", "$945", "29 orders"),
                                                      ("jewelry", "$207", "$847", "4 orders"),
                                                      ("digital", "$524", "$4,210", "21 orders"),
                                                      ("handmade", "$302", "$1,166", "10 orders")]:
                page.click(f".presets button[data-preset='{pname}']")
                page.wait_for_timeout(160)
                rp = etsy_shopify_ref(SHOP_PRESETS[pname])
                log(page.inner_text("#saveBig") == exp_adv and page.inner_text("#rsEtsy") == exp_net
                    and page.inner_text("#rsBe") == exp_be
                    and page.inner_text("#saveBig") == money0(abs(rp["advantage"])),
                    f"shop: 프리셋 {pname} \u2192 우세 {exp_adv} \u00b7 Etsy {exp_net} \u00b7 손익분기 {exp_be}",
                    " | ".join([page.inner_text("#saveBig"), page.inner_text("#rsEtsy"), page.inner_text("#rsBe")]))
            log(page.evaluate("document.getElementById('warn').hidden") is True,
                "shop: 프리셋 handmade 복귀 \u2192 경고 없음", "")

            no_overlap(page, "shop")
            page.screenshot(path=os.path.join(SHOTS, "calc_etsy_shopify_desktop.png"), full_page=True)
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "shop: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.close()

            # mobile 390
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + NEW18, wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "shop: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "shop: 모바일 콘솔 에러 0", str(merr[:2]))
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
                "shop: 모바일 세로 스택 \u00b7 배지\u00b7가격\u00b7신뢰배지 화면 폭 안",
                json.dumps({k: round(v) for k, v in mi.items()}))
            no_overlap(mp, "shop-mobile")
            mp.screenshot(path=os.path.join(SHOTS, "calc_etsy_shopify_mobile.png"), full_page=True)
            mp.close()

            # ============================================================ 19호 — 401(k), Roth IRA & FIRE
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + NEW19, wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "fire: 콘솔 에러 0", str(errors[:2]))
            check_jsonld(page, "401k-roth-ira-fire-retirement-calculator", "401(k)")

            f0 = fire_ref(FIRE_DEFAULT)
            log(page.inner_text("#saveBig") == "+$238,312" and page.inner_text("#saveBig") == signed_money0(f0["surplus"]),
                "fire: 기본값 +$238,312 (FIRE number 대비)", page.inner_text("#saveBig"))
            log(page.inner_text("#saveLab") == "projected $1,988,312 at 60 vs a $1,750,000 FIRE number \u00b7 $238,312 ahead \u00b7 FIRE at age 59 (2047)",
                "fire: 기본 라벨 ($1,988,312 at 60 \u00b7 FIRE age 59 (2047))", page.inner_text("#saveLab"))
            log(page.inner_text("#rsFire") == "$1,750,000"
                and page.inner_text("#rsFireSub") == "25\u00d7 $70,000 a year at a 4% withdrawal rate"
                and page.inner_text("#rsProj") == "$1,988,312"
                and page.inner_text("#rsProjSub") == "401(k) $1,381,527 + Roth IRA $606,785 \u00b7 $534,600 contributed"
                and page.inner_text("#rsCoast") == "Not yet"
                and page.inner_text("#rsCoastSub") == "coast number $394,998 today vs $180,000 (45.6%) \u00b7 Coast FIRE at age 53 (2041)",
                "fire: stat FIRE $1,750,000 \u00b7 60세 $1,988,312 \u00b7 Coast $394,998 (45.6%) \u00b7 age 53",
                " | ".join([page.inner_text("#rsFire"), page.inner_text("#rsProj"), page.inner_text("#rsCoast"), page.inner_text("#rsCoastSub")]))
            log(page.inner_text("#cFire") == "$1,750,000" and page.inner_text("#cSpend") == "$70,000"
                and page.inner_text("#cYears") == "22 years (age 38 \u2192 60)"
                and page.inner_text("#cContribYr") == "$24,300"
                and page.inner_text("#cPre") == "$1,381,527" and page.inner_text("#cRoth") == "$606,785"
                and page.inner_text("#cProjected") == "$1,988,312"
                and page.inner_text("#cSurplus") == "+$238,312"
                and page.inner_text("#cPreMonthly") == "$6,628" and page.inner_text("#cAfterMonthly") == "$5,937"
                and page.inner_text("#cNeedMonthly") == "$5,833" and page.inner_text("#cAfterGap") == "+$104"
                and page.inner_text("#cCoast") == "$394,998" and page.inner_text("#cCoastPct") == "45.6%"
                and page.inner_text("#cFireAge") == "59 (2047)",
                "fire: 스냅샷 15행 (연 $24,300 \u00b7 세전 $6,628 \u00b7 세후 $5,937 \u00b7 목표 $5,833 \u00b7 +$104)",
                " | ".join([page.inner_text("#cContribYr"), page.inner_text("#cPreMonthly"), page.inner_text("#cAfterMonthly"), page.inner_text("#cAfterGap")]))
            log(page.inner_text("#lPreStart") == "$126,000" and page.inner_text("#lPreStartSub") == "70% of $180,000 in pre-tax accounts"
                and page.inner_text("#lPreAnnual") == "$12,000/yr"
                and page.inner_text("#lPreAnnualSub") == "10% of $120,000 \u00b7 2026 limit $24,500"
                and page.inner_text("#lMatchAnnual") == "$4,800/yr" and page.inner_text("#lMatchSub") == "4% of $120,000"
                and page.inner_text("#lPreEnd") == "$1,381,527" and page.inner_text("#lPreShare") == "69.5%"
                and page.inner_text("#lRothStart") == "$54,000" and page.inner_text("#lRothAnnual") == "$7,500/yr"
                and page.inner_text("#lRothAnnualSub") == "2026 IRA limit $7,500 \u00b7 $8,600 at 50+"
                and page.inner_text("#lRothEnd") == "$606,785" and page.inner_text("#lRothShare") == "30.5%",
                "fire: 401(k) 원장 5행 + Roth 원장 4행 ($126,000 \u00b7 $12,000 + $4,800 \u00b7 $7,500 \u2192 $1,381,527 + $606,785)",
                " | ".join([page.inner_text("#lPreStart"), page.inner_text("#lPreAnnual"), page.inner_text("#lMatchAnnual"), page.inner_text("#lPreEnd"), page.inner_text("#lRothEnd")]))
            log(page.inner_text("#coCoastBig") == "$394,998"
                and "you have $180,000 (45.6%)" in page.inner_text("#coCoastSub")
                and "Coast FIRE at age 53 (2041)" in page.inner_text("#coCoastSub")
                and page.inner_text("#coMonthlyBig") == "$5,937"
                and page.inner_text("#coMonthlySub") == "after 15% tax on the pre-tax share \u00b7 $6,628 pre-tax at 4% vs $5,833 spending goal \u00b7 +$104/mo",
                "fire: callout Coast $394,998 \u00b7 세후 월 $5,937 (+$104/mo)",
                page.inner_text("#coCoastSub")[:140])
            log(page.evaluate("document.getElementById('warn').hidden") is True and page.inner_text("#warn") == "",
                "fire: 기본 경고 없음", page.inner_text("#warn")[:80])
            src_txt = page.inner_text("#sources")
            log("Sources & last checked: 20 December 2026" in src_txt and "Notice 2025-67" in src_txt
                and "$24,500" in src_txt and "$7,500" in src_txt and "$8,000" in src_txt
                and "$11,250" in src_txt and "Bengen" in src_txt and "Trinity" in src_txt,
                "fire: 공식 출처/기준일 2026-12-20 (Notice 2025-67 \u00b7 $24,500 \u00b7 $7,500 \u00b7 $8,000 \u00b7 $11,250 \u00b7 Bengen \u00b7 Trinity)",
                src_txt[:140])
            log(page.locator("#yearBody tr").count() == 22
                and norm(page.inner_text("#yearBody tr:first-child")) == "39 2027 $151,620 $65,280 $216,900 $24,300 $12,600"
                and norm(page.inner_text("#yearBody tr:last-child")) == "60 2048 $1,381,527 $606,785 $1,988,312 $24,300 $128,487",
                "fire: 연도별 성장 표 22행 (39/2027 \u2192 60/2048)",
                page.inner_text("#yearBody tr:last-child").replace("\n", " | "))
            log(page.locator("#retireBody tr").count() == 7 and page.locator("#retireBody tr.here").count() == 1
                and page.inner_text("#retireBody tr.here").startswith("60 years old")
                and "+$238,312" in page.inner_text("#retireBody tr.here")
                and page.inner_text("#retireBody tr:first-child").startswith("55 years old")
                and "\u2212$431,996" in page.inner_text("#retireBody tr:first-child")
                and "$4,247,050" in page.inner_text("#retireBody tr:last-child"),
                "fire: 은퇴 나이 사다리 7행 (55\u219270) \u00b7 60 하이라이트 \u00b7 55세 \u2212$431,996",
                page.inner_text("#retireBody tr.here").replace("\n", " | "))
            log(page.locator("#deferBody tr").count() == 7 and page.locator("#deferBody tr.here").count() == 1
                and page.inner_text("#deferBody tr.here").startswith("10%")
                and "$12,000" in page.inner_text("#deferBody tr.here")
                and page.inner_text("#deferBody tr:last-child").startswith("25%")
                and "$24,500 (cap)" in page.inner_text("#deferBody tr:last-child")
                and page.inner_text("#deferBody tr:first-child").startswith("5%")
                and "\u2212$55,723" in page.inner_text("#deferBody tr:first-child"),
                "fire: 납입률 사다리 7행 (5\u219225%) \u00b7 10% 하이라이트 \u00b7 25% $24,500 cap",
                page.inner_text("#deferBody tr:last-child").replace("\n", " | "))
            log(page.locator("#returnBody tr").count() == 7 and page.locator("#returnBody tr.here").count() == 1
                and page.inner_text("#returnBody tr.here").startswith("7%")
                and "$394,998" in page.inner_text("#returnBody tr.here")
                and page.inner_text("#returnBody tr:first-child").startswith("4%")
                and "$1,258,811" in page.inner_text("#returnBody tr:first-child")
                and "$738,422" in page.inner_text("#returnBody tr:first-child"),
                "fire: 수익률 사다리 7행 (4\u219210%) \u00b7 7% 하이라이트 \u00b7 4% \u2212$491,189 \u00b7 Coast $738,422",
                page.inner_text("#returnBody tr:first-child").replace("\n", " | "))
            log(page.locator("#spendBody tr").count() == 7 and page.locator("#spendBody tr.here").count() == 1
                and page.inner_text("#spendBody tr.here").startswith("$70,000")
                and "$1,750,000" in page.inner_text("#spendBody tr.here")
                and page.inner_text("#spendBody tr:first-child").startswith("$45,000")
                and "+$863,312" in page.inner_text("#spendBody tr:first-child")
                and "$3,000,000" in page.inner_text("#spendBody tr:last-child")
                and "\u2212$1,011,688" in page.inner_text("#spendBody tr:last-child"),
                "fire: 생활비 사다리 7행 ($45k\u2192$120k) \u00b7 $70,000 하이라이트",
                page.inner_text("#spendBody tr.here").replace("\n", " | "))
            check_cta_common(page, "fire", "kit-55", 9, "5,631", "14-page PDF playbook", "11.90", "9.52",
                             "etsy.com/listing/4644030847", "ko-fi.com/s/3afc6f9dbb", "payhip.com/b/bHxUR",
                             "kits.html#kit-55-finance")
            cta_after = page.evaluate("""() => {
                const r = document.querySelector('#result');
                const c = document.querySelector('#resCta');
                const big = document.querySelector('#saveBig');
                return !!(r && c && r.contains(c) && (big.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING));
            }""")
            log(cta_after, "fire: CTA가 결과 big number 직하에 위치", "")

            hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            missing = [h for h in hrefs if h.startswith("./") and h.endswith(".html") and "#" not in h
                       and not os.path.exists(os.path.join(ROOT, h[2:]))]
            log(len(missing) == 0, "fire: 내부 링크 무결성", str(missing))
            log(any("kits.html#kit-43" in h for h in hrefs)
                and any("etsy-vs-shopify-profit-margin-calculator.html" in h for h in hrefs)
                and any("etsy.com/listing/4643246721" in h for h in hrefs)
                and any("payhip.com/b/lOoC2" in h for h in hrefs)
                and any("ko-fi.com/s/bf3f6613f7" in h for h in hrefs),
                "fire: N\u00b043 \ud06c\ub85c\uc2a4 CTA \uce74\ub4dc + 18\ud638 \uacc4\uc0b0\uae30 \ub9c1\ud06c", "")
            log("KORAKIT LAB \u00b7 FREE TOOL \u00b7 N\u00b055 \u00b7 2026" in norm(page.inner_text(".meta-row")),
                "fire: meta-row N\u00b055 \u00b7 All 55 kits", norm(page.inner_text(".meta-row"))[:80])
            body_txt = page.inner_text("body")
            log("Fifteen working calculators" not in body_txt and len(page.query_selector_all("img")) >= 1,
                "fire: 본문에 미완성 숫자/\ud50c\ub808\uc774\uc2a4\ud640\ub354 \uc5c6\uc74c", "")

            # JS vs Python — 10 cases (incl. invalid retirement age)
            for i, c in enumerate(FIRE_CASES):
                js = page.evaluate("(i) => window.KoraKitFire.calculate(i)", c)
                ref = fire_ref(c)
                ok = (int(js["years"]) == ref["years"] and bool(js["valid"]) == ref["valid"]
                      and close(js["fireNumber"], ref["fireNumber"], 0.011)
                      and close(js["projected"], ref["projected"], 0.011)
                      and close(js["balPre"], ref["balPre"], 0.011) and close(js["balRoth"], ref["balRoth"], 0.011)
                      and close(js["surplus"], ref["surplus"], 0.011)
                      and close(js["totalContrib"], ref["totalContrib"], 0.011)
                      and close(js["empAnnual"], ref["empAnnual"], 0.011)
                      and close(js["employerAnnual"], ref["employerAnnual"], 0.011)
                      and close(js["rothAnnual"], ref["rothAnnual"], 0.011)
                      and bool(js["cappedDefer"]) == ref["cappedDefer"] and bool(js["cappedRoth"]) == ref["cappedRoth"]
                      and close(js["coastToday"], ref["coastToday"], 0.011)
                      and close(js["coastProgress"], ref["coastProgress"], 1e-9)
                      and bool(js["coastReached"]) == ref["coastReached"] and js["coastAge"] == ref["coastAge"]
                      and js["fireAge"] == ref["fireAge"]
                      and close(js["preTaxMonthly"], ref["preTaxMonthly"], 0.011)
                      and close(js["afterTaxMonthly"], ref["afterTaxMonthly"], 0.011)
                      and close(js["needMonthly"], ref["needMonthly"], 0.011)
                      and close(js["afterGap"], ref["afterGap"], 0.011))
                log(ok, f"fire: 계산 대조 케이스 {i + 1} (age {c['age']}\u2192{c['retireAge']} \u00b7 assets ${c['assets']:,} \u00b7 salary ${c['salary']:,} \u00b7 {c['rate']}%)",
                    f"js proj {js['projected']} surplus {js['surplus']} coastAge {js['coastAge']} fireAge {js['fireAge']} vs ref {ref['projected']} {ref['surplus']} {ref['coastAge']} {ref['fireAge']}")

            # UI: deferPct 25 → capped
            page.fill("#deferPct", "25")
            page.wait_for_timeout(160)
            fdp = fire_ref(dict(FIRE_DEFAULT, deferPct=25))
            log(page.inner_text("#saveBig") == "+$937,693" and page.inner_text("#rsProj") == "$2,687,693"
                and page.inner_text("#cContribYr") == "$36,800"
                and "capped at the 2026 IRS limit" in page.inner_text("#warn")
                and "$30,000" in page.inner_text("#warn"),
                "fire: 401(k) 25% \u2192 $24,500 상한 \u00b7 $2,687,693 \u00b7 경고",
                page.inner_text("#warn")[:140])
            page.fill("#deferPct", "10")
            page.wait_for_timeout(120)
            # UI: roth 9000 → capped
            page.fill("#roth", "9000")
            page.wait_for_timeout(160)
            fro = fire_ref(dict(FIRE_DEFAULT, roth=9000))
            log(page.inner_text("#lRothAnnual") == "$7,500/yr" and page.inner_text("#rsProj") == money0(fro["projected"])
                and page.inner_text("#rsProj") == "$2,005,674"
                and "Roth IRA contribution was capped at the 2026 IRA limit of $7,500" in page.inner_text("#warn"),
                "fire: Roth $9,000 \u2192 $7,500 상한 (50+ $8,600) \u00b7 $2,005,674 \u00b7 경고",
                " | ".join([page.inner_text("#lRothAnnual"), page.inner_text("#rsProj")]))
            page.fill("#roth", "7500")
            page.wait_for_timeout(120)
            # UI: salary 160000 → Roth phase-out warning
            page.fill("#salary", "160000")
            page.wait_for_timeout(160)
            fsal = fire_ref(dict(FIRE_DEFAULT, salary=160000))
            log(page.inner_text("#saveBig") == signed_money0(fsal["surplus"])
                and "Roth IRA income phase-out (2026) starts at $153,000 MAGI" in page.inner_text("#warn"),
                "fire: 연봉 $160,000 \u2192 Roth IRA 소득 제한 경고 \u00b7 절세/초과액 갱신",
                page.inner_text("#saveBig") + " | " + page.inner_text("#warn")[:110])
            page.fill("#salary", "120000")
            page.wait_for_timeout(120)
            # UI: salary 0 → warning
            page.fill("#salary", "0")
            page.wait_for_timeout(160)
            log("Enter an annual salary" in page.inner_text("#warn")
                and page.inner_text("#lPreAnnual") == "$0/yr" and page.inner_text("#lMatchAnnual") == "$0/yr",
                "fire: 연봉 0 \u2192 경고 \u00b7 납입\u00b7매칭 $0", page.inner_text("#warn")[:110])
            page.fill("#salary", "120000")
            page.wait_for_timeout(120)
            # UI: retireAge = age → invalid
            page.fill("#retireAge", "38")
            page.wait_for_timeout(160)
            log(page.inner_text("#saveLab") == "set a retirement age above your current age to project your FIRE number"
                and "Target retirement age must be greater than your current age" in page.inner_text("#warn")
                and page.locator("#yearBody tr").count() == 0,
                "fire: 은퇴 나이 = 현재 나이 \u2192 무효 \u00b7 경고 \u00b7 표 0행", page.inner_text("#saveLab"))
            page.fill("#retireAge", "60")
            page.wait_for_timeout(120)
            # UI: swr 0 → invalid
            page.fill("#swr", "0")
            page.wait_for_timeout(160)
            log("Enter a withdrawal rate above 0%" in page.inner_text("#warn"),
                "fire: 인출률 0% \u2192 경고", page.inner_text("#warn")[:110])
            page.fill("#swr", "4")
            page.wait_for_timeout(120)
            # UI: spend 0 → no FIRE number
            page.fill("#spend", "0")
            page.wait_for_timeout(160)
            log(page.inner_text("#rsFire") == "$0"
                and "enter annual retirement spending to get a Coast FIRE number" in page.inner_text("#rsCoastSub")
                and "Enter your annual retirement spending to get a FIRE number" in page.inner_text("#warn"),
                "fire: 생활비 0 \u2192 FIRE number $0 \u00b7 경고", page.inner_text("#rsCoastSub"))
            page.fill("#spend", "70000")
            page.wait_for_timeout(120)
            # UI: advance tax 25
            page.click("details.adv summary")
            page.wait_for_timeout(120)
            log(page.evaluate("document.querySelector('details.adv').open") is True,
                "fire: 세금\u00b7pre-tax 비중 고급 입력 펼침", "")
            page.fill("#withdrawTax", "25")
            page.wait_for_timeout(160)
            ftax = fire_ref(dict(FIRE_DEFAULT, withdrawTax=25))
            log(page.inner_text("#coMonthlyBig") == money0(ftax["afterTaxMonthly"]) == "$5,476"
                and page.inner_text("#cAfterGap") == signed_money0(ftax["afterGap"]) == "\u2212$357"
                and "after 25% tax on the pre-tax share" in page.inner_text("#coMonthlySub"),
                "fire: 인출세 25% \u2192 세후 $5,476 \u00b7 \u2212$357/mo",
                " | ".join([page.inner_text("#coMonthlyBig"), page.inner_text("#cAfterGap")]))
            page.fill("#withdrawTax", "15")
            page.wait_for_timeout(120)
            page.fill("#preTaxShare", "100")
            page.wait_for_timeout(160)
            fpt = fire_ref(dict(FIRE_DEFAULT, preTaxShare=100))
            log(page.inner_text("#lPreStart") == "$180,000" and page.inner_text("#lRothStart") == "$0"
                and page.inner_text("#rsProj") == money0(fpt["projected"])
                and page.inner_text("#cAfterMonthly") == money0(fpt["afterTaxMonthly"]),
                "fire: pre-tax 비중 100% \u2192 초기 Roth $0 \u00b7 세후 갱신",
                " | ".join([page.inner_text("#lPreStart"), page.inner_text("#rsProj"), page.inner_text("#cAfterMonthly")]))
            page.click(".presets button[data-preset='typical']")
            page.wait_for_timeout(160)
            log(page.input_value("#preTaxShare") == "70" and page.input_value("#withdrawTax") == "15"
                and page.inner_text("#saveBig") == "+$238,312"
                and page.evaluate("document.getElementById('warn').hidden") is True,
                "fire: 프리셋 typical 복귀 \u2192 $238,312 \u00b7 경고 없음", page.inner_text("#saveBig"))
            # presets
            for pname, exp_cls, exp_fire_age in [("late", "bignum neg", "70 (2051)"),
                                                   ("fatfire", "bignum pos", "55 (2047)"),
                                                   ("lean", "bignum pos", "50 (2046)")]:
                page.click(f".presets button[data-preset='{pname}']")
                page.wait_for_timeout(180)
                fp = fire_ref(FIRE_PRESETS[pname])
                exp_big = signed_money0(fp["surplus"])
                log(page.inner_text("#saveBig") == exp_big
                    and page.evaluate("document.getElementById('saveBig').className") == exp_cls
                    and page.inner_text("#cFireAge") == exp_fire_age,
                    f"fire: 프리셋 {pname} \u2192 {exp_big} ({exp_cls.split()[-1]}) \u00b7 FIRE age {exp_fire_age}",
                    " | ".join([page.inner_text("#saveBig"), page.inner_text("#cFireAge"), page.inner_text("#rsCoast")]))
                if pname == "late":
                    log("short of the $1,500,000 FIRE number" in page.inner_text("#warn")
                        and "Coast FIRE is not reached before age 65" in page.inner_text("#warn")
                        and page.inner_text("#rsCoastSub") == "coast number $387,629 today vs $95,000 (24.5%) \u00b7 not reached before age 65",
                        "fire: late 프리셋 \u2192 $396,511 부족 \u00b7 Coast 미달 경고",
                        page.inner_text("#rsCoastSub"))
                if pname == "fatfire":
                    log("capped at the 2026 IRS limit" in page.inner_text("#warn")
                        and "below your $9,167 spending goal" in page.inner_text("#warn")
                        and "Roth IRA income phase-out" in page.inner_text("#warn"),
                        "fire: fatfire 프리셋 \u2192 401(k) cap \u00b7 세후 부족 \u00b7 Roth 제한 경고",
                        page.inner_text("#warn")[:150])
            page.click(".presets button[data-preset='typical']")
            page.wait_for_timeout(180)
            log(page.input_value("#age") == "38" and page.inner_text("#saveBig") == "+$238,312"
                and page.evaluate("document.getElementById('warn').hidden") is True,
                "fire: 프리셋 typical 복귀 \u2192 +$238,312 \u00b7 경고 없음", page.inner_text("#saveBig"))

            no_overlap(page, "fire")
            page.screenshot(path=os.path.join(SHOTS, "calc_fire_desktop.png"), full_page=True)
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "fire: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.close()

            # mobile 390
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + NEW19, wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "fire: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "fire: 모바일 콘솔 에러 0", str(merr[:2]))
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
                "fire: 모바일 세로 스택 \u00b7 배지\u00b7가격\u00b7신뢰배지 화면 폭 안",
                json.dumps({k: round(v) for k, v in mi.items()}))
            no_overlap(mp, "fire-mobile")
            mp.screenshot(path=os.path.join(SHOTS, "calc_fire_mobile.png"), full_page=True)
            mp.close()

            # ===================================================== expiry: after 2026-12-27 23:59 KST
            exp_ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            exp_ctx.add_init_script(SALE_END_JS)
            ep = exp_ctx.new_page()
            for nm in (NEW18, NEW19, NEW20, NEW21):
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
                "kits.html: 히어로 stats 55 kits \u00b7 3 extensions \u00b7 58 products \u00b7 19 calculators", str(k["stats"]))
            log(len(k["freeHrefs"]) == 21 and any(NEW18 in h for h in k["freeHrefs"]) and any(NEW19 in h for h in k["freeHrefs"]) and any(NEW20 in h for h in k["freeHrefs"]) and any(NEW21 in h for h in k["freeHrefs"]),
                "kits.html: 무료 계산기 카드 21개 (18\u00b721\ud638 \ud3ec\ud568)", str(len(k["freeHrefs"])))
            log("Twenty-one working calculators" in k["ft"] and "Nineteen working" not in k["ft"],
                "kits.html: Twenty-one working calculators 문구", "")
            log(len(k["c43"]) == 3 and k["c43"][0] == "./import-tariff-landed-cost-calculator.html"
                and k["c43"][1] == "./" + NEW18 and k["c43"][2] == "./" + NEW21 and k["p43"].strip() == "$12.90",
                "kits.html: kit-43 카드 calc-link 3개 (\uc218\uc785 \uacc4\uc0b0\uae30 + 18\ud638 + 21\ud638) \u00b7 $12.90", str(k["c43"]))
            log(len(k["c20"]) == 2 and k["c20"][0] == "./1099-tax-calculator.html"
                and k["c20"][1] == "./" + NEW20,
                "kits.html: kit-20 카드 calc-link 2개 (1099 \uacc4\uc0b0\uae30 + 20\ud638)", str(k["c20"]))
            log(len(k["c55"]) == 3 and k["c55"][0] == "./debt-snowball-avalanche-fire-calculator.html"
                and k["c55"][1] == "./mortgage-extra-payment-payoff-calculator.html"
                and k["c55"][2] == "./" + NEW19 and k["p55"].strip() == "$11.90",
                "kits.html: kit-55 카드 calc-link 3개 (9\ud638 + 16\ud638 + 19\ud638) \u00b7 $11.90", str(k["c55"]))
            log(len(k["c56"]) == 2 and k["c56"][0] == "./small-business-quarterly-tax-calculator.html"
                and k["c56"][1] == "./llc-vs-scorp-tax-savings-calculator.html" and k["p56"].strip() == "$12.90",
                "kits.html: kit-56 카드 calc-link 2개 (10\ud638 + 17\ud638) \u00b7 $12.90", str(k["c56"]))
            log(k["cards"] == 59 and k["count"].startswith("59"), "kits.html: 카드 59개 \u00b7 count 59", f"{k['cards']} / {k['count']}")
            body_txt = page.inner_text("body")
            stale = [s for s in ("17 Free Calculators", "17 free calculators", "Seventeen working calculators", "17 free interactive calculators",
                                 "15 Free Calculators", "15 free calculators", "Fifteen working calculators", "14 Free Calculators",
                                 "Fourteen working calculators") if s in body_txt]
            log(len(stale) == 0, "kits.html: 구버전 14\u00b715\u00b717\uc885 \ubb38\uad6c \uc794\uc874 0", str(stale))
            log(len(kerr) == 0, "kits.html: 데스크톱 콘솔 에러 0", str(kerr[:2]))
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "kits.html: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.screenshot(path=os.path.join(SHOTS, "kits_19_free_tools.png"), full_page=False)
            page.locator("#free-tools").screenshot(path=os.path.join(SHOTS, "kits_free_tools_19.png"))
            page.close()

            # sitemap
            page = ctx.new_page()
            page.goto(base + "sitemap.xml", wait_until="domcontentloaded")
            body = page.inner_text("body")
            log(NEW18 in body and NEW19 in body and NEW20 in body and NEW21 in body, "sitemap.xml: 18\u00b721\ud638 URL \ud3ec\ud568", "")
            _locs = page.evaluate("Array.from(document.querySelectorAll('loc')).map(l => l.textContent)")
            _root_calcs = len([u for u in _locs if u.endswith('-calculator.html') and '/states/' not in u and '/states-mortgage/' not in u and '/states-airbnb/' not in u and '/states-renovation/' not in u])
            log(_root_calcs == 21, "sitemap.xml: 루트 계산기 21종 URL (주별 51개는 /states/)", str(_root_calcs))
            page.close()

            # index.html
            page = ctx.new_page()
            page.goto(base + "index.html", wait_until="domcontentloaded")
            idx_hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(any(NEW18 in h for h in idx_hrefs) and any(NEW19 in h for h in idx_hrefs) and any(NEW20 in h for h in idx_hrefs) and any(NEW21 in h for h in idx_hrefs),
                "index.html: 18\u00b721\ud638 무료 계산기 한글 링크", "")
            page.close()

            # footers of all 19 calculators
            page = ctx.new_page()
            for name in CALCS19:
                page.goto(base + name, wait_until="domcontentloaded")
                hrefs = page.evaluate("Array.from(document.querySelectorAll('footer a')).map(a => a.getAttribute('href'))")
                calc_links = [h for h in hrefs if h and h.endswith("-calculator.html")]
                has_new = any(NEW18 in h for h in hrefs) and any(NEW19 in h for h in hrefs) and any(NEW20 in h for h in hrefs) and any(NEW21 in h for h in hrefs)
                log(has_new and len(calc_links) >= 20, f"교차링크: {name} 푸터에 18\u00b721\ud638 \ud3ec\ud568 {len(calc_links)}\uc885", str(len(calc_links)))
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
