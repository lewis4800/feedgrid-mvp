#!/usr/bin/env python3
"""KoraKit Lab 무료 계산기 13·14호 검증 — Playwright headless, 로컬 HTTP 서버 자체 기동.

실행:  python3 tools/test_calculators8.py
검증:
  - airbnb-str-tax-depreciation-calculator.html (13호, N°42) 콘솔 에러 0, 계산 로직 9케이스 JS↔Python 대조
  - youtube-rpm-creator-profit-calculator.html (14호, N°45) 콘솔 에러 0, 계산 로직 9케이스 JS↔Python 대조
  - 데스크톱 1440px · 모바일 390px 가로 넘침 없음, 폼/결과 겹침 없음
  - 기본값 표시, 프리셋 4종, UI 입력 변경 → 화면 숫자 갱신, 경고 문구, land/building % 동기화
  - 결과 큰 숫자 직하 CTA (N°42 / N°45 — Etsy 20% Off $10.90→$8.72, $9.90→$7.92 · Ko-fi · Payhip · kits.html#kit-*)
  - 신뢰 배지 4종(What-If Scenario Studio 포함), 공식 출처/기준일(20 December 2026), JSON-LD WebApplication + FAQPage
  - 2026-12-27 23:59 KST 이후 세일 배지·할인가 자동 제거 · 신뢰 배지 유지
  - sitemap.xml 14종, kits.html 무료 계산기 카드 14개 + Fourteen working calculators + kit-42/kit-45 calc-link,
    index.html 링크, 14종 푸터 교차링크, 인접 계산기 추천 링크
  - 스크린샷 저장 (screenshots/calc_strtax_*.png, calc_youtube_rpm_*.png) — git add 하지 않음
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

MACRS = {
    5: [0.20, 0.32, 0.192, 0.1152, 0.1152, 0.0576],
    7: [0.1429, 0.2449, 0.1749, 0.1249, 0.0893, 0.0892, 0.0893, 0.0446],
    15: [0.05, 0.095, 0.0855, 0.077, 0.0693, 0.0623, 0.059, 0.059, 0.0591, 0.059, 0.0591, 0.059, 0.0591, 0.059, 0.0591, 0.0295],
}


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


def count0(v):
    if v is None or not math.isfinite(v):
        return "\u2014"
    return f"{int(math.floor(v + 0.5)):,}"


def pct1(v):
    return f"{v * 100:.1f}%"


def pctW(w):
    x = round(w * 10) / 10.0
    s = f"{x:.1f}"
    return (s[:-2] if s.endswith(".0") else s) + "%"


def pct2(v):
    return f"{v * 100:.2f}%"


def pct3(v):
    return f"{v * 100:.3f}%"


# ------------------------------------------------------------------ 13호 reference
def sl27_schedule(basis, month):
    if not basis > 0:
        return []
    f = (12.5 - month) / 12.0
    life = 27.5
    arr = [basis * (f / life)]
    rem = life - f
    while rem > 1e-9:
        take = min(1.0, rem)
        arr.append(basis * (take / life))
        rem -= take
    return arr


def macrs_schedule(cost, life, bonus_rate):
    tr = MACRS[life]
    bonus = cost * bonus_rate
    rest = cost - bonus
    arr = [rest * x for x in tr]
    arr[0] += bonus
    return arr


def add_sched(a, b):
    n = max(len(a), len(b))
    return [(a[i] if i < len(a) else 0.0) + (b[i] if i < len(b) else 0.0) for i in range(n)]


def sched_at(arr, i):
    return arr[i] if i < len(arr) else 0.0


def str_ref(inp):
    price = max(0.0, float(inp.get("price", 0)))
    landPct = min(100.0, max(0.0, float(inp.get("landPct", 0))))
    buildingPct = 100.0 - landPct
    basis = price * buildingPct / 100.0
    land = price - basis
    rent = max(0.0, float(inp.get("rent", 0)))
    opex = max(0.0, float(inp.get("opex", 0)))
    share = min(100.0, max(0.0, float(inp.get("rentalSharePct", 0)))) / 100.0
    rate = min(100.0, max(0.0, float(inp.get("marginalRatePct", 0)))) / 100.0
    month = min(12, max(1, int(round(float(inp.get("month", 1))))))
    s5 = max(0.0, float(inp.get("s5Pct", 0)))
    s7 = max(0.0, float(inp.get("s7Pct", 0)))
    s15 = max(0.0, float(inp.get("s15Pct", 0)))
    tot = s5 + s7 + s15
    rescaled = tot > 100
    if rescaled:
        b5, b7, b15 = basis * s5 / tot, basis * s7 / tot, basis * s15 / tot
        b27 = 0.0
    else:
        b5, b7, b15 = basis * s5 / 100.0, basis * s7 / 100.0, basis * s15 / 100.0
        b27 = basis * (1 - tot / 100.0)
    bonus_rate = min(100.0, max(0.0, float(inp.get("bonusPct", 0)))) / 100.0
    std27 = sl27_schedule(basis, month)
    cs27 = sl27_schedule(b27, month)
    cs = add_sched(add_sched(cs27, macrs_schedule(b5, 5, bonus_rate)),
                   add_sched(macrs_schedule(b7, 7, bonus_rate), macrs_schedule(b15, 15, bonus_rate)))
    nonpassive = bool(inp.get("materialParticipation", True))

    def y1(sched):
        dep_raw = sched[0] if sched else 0.0
        dep_rental_raw = dep_raw * share
        opex_rental_raw = opex * share
        taxable_raw = rent - opex_rental_raw - dep_rental_raw
        if nonpassive:
            tax_effect_raw = taxable_raw * rate
            saving_raw = -tax_effect_raw
            suspended_raw = 0.0
        else:
            if taxable_raw < 0:
                tax_effect_raw = 0.0
                saving_raw = 0.0
                suspended_raw = -taxable_raw
            else:
                tax_effect_raw = taxable_raw * rate
                saving_raw = -tax_effect_raw
                suspended_raw = 0.0
        cash_raw = rent - opex_rental_raw
        after_raw = cash_raw - tax_effect_raw
        return dict(depRaw=dep_raw, savingRaw=saving_raw, taxEffectRaw=tax_effect_raw,
                    dep=r2(dep_raw), depRental=r2(dep_rental_raw), opexRental=r2(opex_rental_raw),
                    taxable=r2(taxable_raw), taxEffect=r2(tax_effect_raw), saving=r2(saving_raw),
                    suspended=r2(suspended_raw), cashBeforeTax=r2(cash_raw), afterTaxCash=r2(after_raw))

    std = y1(std27)
    cs1 = y1(cs)
    tax_swing = r2(cs1["savingRaw"] - std["savingRaw"])
    years = []
    cum_std = cum_cs = cum_diff = cum_ben = 0.0
    for y in range(5):
        sd = sched_at(std27, y)
        cd = sched_at(cs, y)
        diff = cd - sd
        ben = diff * share * rate if nonpassive else 0.0
        cum_std += sd
        cum_cs += cd
        cum_diff += diff
        cum_ben += ben
        years.append(dict(year=y + 1, std=r2(sd), cs=r2(cd), diff=r2(diff), benefit=r2(ben),
                          cumStd=r2(cum_std), cumCs=r2(cum_cs), cumDiff=r2(cum_diff), cumBenefit=r2(cum_ben)))
    bonus_amt = r2((b5 + b7 + b15) * bonus_rate)
    b27_dep = r2(cs27[0] if cs27 else 0.0)
    first_year_rate = ((12.5 - month) / 12.0) / 27.5
    return dict(price=r2(price), landPct=landPct, buildingPct=buildingPct, landValue=r2(land), buildingBasis=r2(basis),
                b27=r2(b27), b5=r2(b5), b7=r2(b7), b15=r2(b15), totalSharePct=tot, rescaled=rescaled,
                bonusPct=bonus_rate * 100, bonusAmt=bonus_amt, b27Dep=b27_dep, firstYearRate=first_year_rate,
                rent=r2(rent), opex=r2(opex), rentalShare=share, rate=rate, materialParticipation=nonpassive,
                std=std, cs=cs1, taxSwing=tax_swing, years=years, bonusEligible=r2(b5 + b7 + b15))


# ------------------------------------------------------------------ 14호 reference
def creator_ref(inp):
    views = max(0.0, float(inp.get("views", 0)))
    rpm = max(0.0, float(inp.get("rpm", 0)))
    deals = max(0.0, float(inp.get("deals", 0)))
    fee = max(0.0, float(inp.get("fee", 0)))
    editor = max(0.0, float(inp.get("editor", 0)))
    tools = max(0.0, float(inp.get("tools", 0)))
    other = max(0.0, float(inp.get("other", 0)))
    tax_rate = min(100.0, max(0.0, float(inp.get("taxRatePct", 0)))) / 100.0
    view_k = views / 1000.0
    ads_raw = view_k * rpm
    sponsor_raw = deals * fee
    revenue_raw = ads_raw + sponsor_raw
    costs_raw = editor + tools + other
    profit_raw = revenue_raw - costs_raw
    margin = profit_raw / revenue_raw if revenue_raw > 0 else 0.0
    tax_raw = profit_raw * tax_rate if profit_raw > 0 else 0.0
    take_raw = profit_raw - tax_raw
    per1k = profit_raw / view_k if view_k > 0 else 0.0
    per_view = rpm / 1000.0
    be = max(0.0, costs_raw - sponsor_raw) / per_view if per_view > 0 else None
    be_no = costs_raw / per_view if per_view > 0 else None
    share = sponsor_raw / revenue_raw if revenue_raw > 0 else 0.0
    return dict(views=views, rpm=rpm, deals=deals, fee=fee, editor=editor, tools=tools, other=other, taxRate=tax_rate,
                adsenseRaw=ads_raw, sponsorRaw=sponsor_raw, revenueRaw=revenue_raw, costsRaw=costs_raw,
                profitRaw=profit_raw, takeRaw=take_raw, adsense=r2(ads_raw), sponsor=r2(sponsor_raw),
                revenue=r2(revenue_raw), costs=r2(costs_raw), profit=r2(profit_raw), margin=margin,
                tax=r2(tax_raw), take=r2(take_raw), share=share, per1k=r2(per1k),
                annualRevenue=r2(revenue_raw * 12), annualProfit=r2(profit_raw * 12), annualTax=r2(tax_raw * 12),
                annualTake=r2(take_raw * 12), breakEvenViews=be, breakEvenViewsNoSponsor=be_no,
                rpmBreakEven=(costs_raw - sponsor_raw) / view_k if view_k > 0 else None,
                worthPerRpm=r2(view_k), isLoss=profit_raw < 0)


# ------------------------------------------------------------------ cases
STR_CASES = [
    dict(price=612000, landPct=22.5, rent=72540, opex=50330.45, rentalSharePct=92.16, marginalRatePct=28.5,
         month=4, s5Pct=9.5, s7Pct=1.6, s15Pct=14.9, bonusPct=100, materialParticipation=True),
    dict(price=612000, landPct=22.5, rent=72540, opex=50330.45, rentalSharePct=92.16, marginalRatePct=28.5,
         month=4, s5Pct=0, s7Pct=0, s15Pct=0, bonusPct=100, materialParticipation=True),
    dict(price=612000, landPct=22.5, rent=72540, opex=50330.45, rentalSharePct=92.16, marginalRatePct=28.5,
         month=4, s5Pct=9.5, s7Pct=1.6, s15Pct=14.9, bonusPct=0, materialParticipation=True),
    dict(price=425000, landPct=15, rent=58000, opex=31000, rentalSharePct=100, marginalRatePct=24,
         month=6, s5Pct=6, s7Pct=1, s15Pct=2, bonusPct=100, materialParticipation=True),
    dict(price=612000, landPct=22.5, rent=72540, opex=50330.45, rentalSharePct=92.16, marginalRatePct=28.5,
         month=4, s5Pct=9.5, s7Pct=1.6, s15Pct=14.9, bonusPct=100, materialParticipation=False),
    dict(price=890000, landPct=20, rent=110000, opex=40000, rentalSharePct=100, marginalRatePct=35,
         month=12, s5Pct=12, s7Pct=2, s15Pct=8, bonusPct=40, materialParticipation=True),
    dict(price=500000, landPct=10, rent=60000, opex=25000, rentalSharePct=100, marginalRatePct=30,
         month=1, s5Pct=60, s7Pct=20, s15Pct=30, bonusPct=100, materialParticipation=True),
    dict(price=300000, landPct=100, rent=24000, opex=12000, rentalSharePct=100, marginalRatePct=22,
         month=8, s5Pct=10, s7Pct=1, s15Pct=5, bonusPct=100, materialParticipation=True),
    dict(price=480000, landPct=25, rent=36000, opex=47000, rentalSharePct=50, marginalRatePct=32,
         month=9, s5Pct=5, s7Pct=5, s15Pct=5, bonusPct=60, materialParticipation=True),
]

CREATOR_CASES = [
    dict(views=1250000, rpm=4.56, deals=1, fee=6500, editor=4200, tools=201, other=2400, taxRatePct=25),
    dict(views=1250000, rpm=4.56, deals=0, fee=6500, editor=4200, tools=201, other=2400, taxRatePct=25),
    dict(views=5000000, rpm=0.35, deals=0, fee=6500, editor=1200, tools=120, other=300, taxRatePct=25),
    dict(views=2541000, rpm=4.56, deals=2, fee=13758, editor=7500, tools=400, other=2000, taxRatePct=22),
    dict(views=800000, rpm=0, deals=2, fee=5000, editor=3000, tools=100, other=500, taxRatePct=30),
    dict(views=100000, rpm=3.2, deals=0, fee=2000, editor=300, tools=50, other=0, taxRatePct=25),
    dict(views=3000000, rpm=7.5, deals=1.5, fee=12000, editor=9000, tools=800, other=3000, taxRatePct=40),
    dict(views=0, rpm=0, deals=0, fee=0, editor=0, tools=0, other=0, taxRatePct=25),
    dict(views=2000000, rpm=2.0, deals=3, fee=4000, editor=2500, tools=300, other=700, taxRatePct=18.5),
]

CALCS14 = ["etsy-fee-calculator.html", "1099-tax-calculator.html", "airbnb-cohost-calculator.html",
           "homebuyer-cash-to-close-calculator.html", "import-tariff-landed-cost-calculator.html",
           "restaurant-food-cost-calculator.html", "saas-unit-economics-runway-calculator.html",
           "tiktok-shop-margin-calculator.html", "debt-snowball-avalanche-fire-calculator.html",
           "small-business-quarterly-tax-calculator.html", "wedding-budget-vendor-calculator.html",
           "home-renovation-roi-bid-calculator.html", "airbnb-str-tax-depreciation-calculator.html",
           "youtube-rpm-creator-profit-calculator.html", "gc-construction-job-cost-retainage-calculator.html",
           "mortgage-extra-payment-payoff-calculator.html", "llc-vs-scorp-tax-savings-calculator.html",
           "etsy-vs-shopify-profit-margin-calculator.html", "401k-roth-ira-fire-retirement-calculator.html",
           "freelance-hourly-rate-retainer-calculator.html", "ecommerce-roas-break-even-calculator.html"]

NEW1 = "airbnb-str-tax-depreciation-calculator.html"
NEW2 = "youtube-rpm-creator-profit-calculator.html"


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
    log(ok_parse and "WebApplication" in types and "FAQPage" in types and faq_n >= 6 and expected_name in app_name,
        f"{label}: JSON-LD WebApplication + FAQPage({faq_n}) 파싱", str(types))
    canon = page.evaluate("(document.querySelector('link[rel=canonical]')||{}).href || ''")
    desc = page.evaluate("(document.querySelector('meta[name=description]')||{}).content || ''")
    title = page.title()
    log(canon.endswith(label + ".html") and len(desc) > 80 and len(title) > 20,
        f"{label}: canonical · title · meta description", canon)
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
    log(ok, f"{label}: 입력 카드·결과 패널 겹침 없음", json.dumps({k: round(v) for k, v in boxes.items()}))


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
          gridColumn: getComputedStyle(card).gridColumnStart + '/' + getComputedStyle(card).gridColumnEnd,
          imgR: irc ? irc.right : 0, imgB: irc ? irc.bottom : 0, imgT: irc ? irc.top : 0,
          bodyL: brc ? brc.left : 0, bodyT: brc ? brc.top : 0,
          cardW: card.getBoundingClientRect().width
        };
    }""")
    log(info is not None, f"{label}: 하단 CTA 메인 카드(.cta-main) 존재", label)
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
            f"{label}: 메인 카드 alt-links (Payhip · Etsy · hub anchor)", "")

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
        f"{label}: 결과 직하 rc-more (hub anchor · Payhip · Etsy)", "")


def main():
    srv, port = start_server()
    base = f"http://127.0.0.1:{port}/"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)

            # ============================================================ 13호 — Airbnb STR tax
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + NEW1, wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "strtax: 콘솔 에러 0", str(errors[:2]))
            check_jsonld(page, "airbnb-str-tax-depreciation-calculator", "Airbnb STR Tax")

            r0 = str_ref(STR_CASES[0])
            log(page.inner_text("#taxSwingBig") == signed_money0(r0["taxSwing"]),
                "strtax: 기본값 year-1 tax swing +$31,556", page.inner_text("#taxSwingBig"))
            lab = page.inner_text("#taxSwingLab")
            log("Schedule E \u2212$95,826 vs +$14,896" in lab and "year-1 tax swing" in lab,
                "strtax: 기본 라벨 (Schedule E −$95,826 vs +$14,896)", lab)
            log(page.inner_text("#rsStdDep") == "$12,217" and page.inner_text("#rsCsDep") == "$132,358"
                and page.inner_text("#rsCsCash") == "$53,466",
                "strtax: stat 27.5-yr $12,217 · cost seg $132,358 · after-tax $53,466",
                " | ".join([page.inner_text("#rsStdDep"), page.inner_text("#rsCsDep"), page.inner_text("#rsCsCash")]))
            log(page.inner_text("#rsStdSub") == "Schedule E +$14,896 \u00b7 tax $4,245 due"
                and page.inner_text("#rsCsSub") == "Schedule E \u2212$95,826 \u00b7 tax saved $27,310"
                and page.inner_text("#rsCsCashSub") == "vs $21,910 without cost segregation \u00b7 +$31,556 a year",
                "strtax: stat 보조 문구 (Schedule E · tax · cash)",
                " | ".join([page.inner_text("#rsStdSub"), page.inner_text("#rsCsSub"), page.inner_text("#rsCsCashSub")]))
            log(page.inner_text("#cmpStdDep") == "$12,216.82" and page.inner_text("#cmpCsDep") == "$132,358.45"
                and page.inner_text("#cmpStdDepR") == "$11,259.02" and page.inner_text("#cmpCsDepR") == "$121,981.54"
                and page.inner_text("#cmpStdTaxable") == "+$14,896" and page.inner_text("#cmpCsTaxable") == "\u2212$95,826"
                and page.inner_text("#cmpStdTax") == "\u2212$4,245.48" and page.inner_text("#cmpCsTax") == "+$27,310.43"
                and page.inner_text("#cmpStdCash") == "$21,909.97" and page.inner_text("#cmpCsCash") == "$53,465.89",
                "strtax: 비교표 10행 (표준 vs Cost Segregation)",
                " | ".join([page.inner_text("#cmpStdDep"), page.inner_text("#cmpCsDep"), page.inner_text("#cmpCsTaxable"), page.inner_text("#cmpCsTax")]))
            log(page.inner_text("#lBasis") == "$474,300" and page.inner_text("#lLand") == "$137,700"
                and page.inner_text("#lB27") == "$350,982.00" and page.inner_text("#lAccel") == "$123,318.00"
                and page.inner_text("#lBonus") == "$123,318.00" and page.inner_text("#lShare") == "92.16%"
                and page.inner_text("#lCash") == "$26,155.46",
                "strtax: 원장 (건물 기준가 $474,300 · 재분류 $123,318 · 지분 92.16% · 세전 현금 $26,155.46)",
                " | ".join([page.inner_text("#lBasis"), page.inner_text("#lAccel"), page.inner_text("#lShare"), page.inner_text("#lCash")]))
            log(page.inner_text("#coCsDep") == "$132,358" and page.inner_text("#coCsDepSub") == "27.5-yr $9,040 + 100% bonus $123,318"
                and page.inner_text("#coStdDep") == "$12,217"
                and page.inner_text("#coStdDepSub") == "2.576% first-year rate on $474,300 (placed in service April)",
                "strtax: callout 감가상각 (CS $132,358 · 2.576% $12,217)",
                page.inner_text("#coCsDepSub") + " | " + page.inner_text("#coStdDepSub"))
            log("Rental-use share 92.16% applied" in page.inner_text("#warn")
                and "100% bonus depreciation assumes" in page.inner_text("#warn"),
                "strtax: 기본 경고 (임대 지분 92.16% · 100% 보너스 가정)", page.inner_text("#warn")[:120])
            src_txt = page.inner_text("#sources")
            log("Sources & last checked: 20 December 2026" in src_txt and "Publication 527" in src_txt
                and "Notice 2026-11" in src_txt and "280A" in src_txt and "Rev. Proc. 2025-32" in src_txt,
                "strtax: 공식 출처/기준일 2026-12-20 표기", src_txt[:130])
            log(page.locator("#shareBody tr").count() == 6 and page.locator("#shareBody tr.here").count() == 1
                and "26% reclassified" in page.inner_text("#shareBody tr.here"),
                "strtax: cost segregation 지분 사다리 6행 · 현재 26% 하이라이트",
                page.inner_text("#shareBody tr.here").replace("\n", " | ")[:120])
            log(page.locator("#yearBody tr").count() == 5 and page.locator("#yearFoot tr").count() == 1
                and "$12,217" in page.inner_text("#yearBody tr:first-child")
                and "$132,358" in page.inner_text("#yearBody tr:first-child")
                and "+$31,556" in page.inner_text("#yearBody tr:first-child")
                and "\u2212$4,484" in page.inner_text("#yearBody tr:nth-child(2)"),
                "strtax: 5년 감가상각 표 5행 + 합계 · Year1 +$31,556 / Year2 −$4,484",
                page.inner_text("#yearBody tr:first-child").replace("\n", " | "))
            log(page.locator("#bonusBody tr").count() == 4 and page.locator("#bonusBody tr.here").count() == 1
                and "100% bonus" in page.inner_text("#bonusBody tr.here"),
                "strtax: 보너스율 사다리 4행 (0/40/60/100) · 100% 하이라이트",
                page.inner_text("#bonusBody tr.here").replace("\n", " | ")[:120])
            check_cta_common(page, "strtax", "kit-42", 8, "818", "14-page PDF playbook", "10.90", "8.72",
                             "etsy.com/listing/4643172770", "ko-fi.com/s/3b7522ee9b", "payhip.com/b/0I467", "kits.html#kit-42")
            # CTA sits right under the big number
            cta_after = page.evaluate("""() => {
                const r = document.querySelector('#result');
                const c = document.querySelector('#resCta');
                const big = document.querySelector('#taxSwingBig');
                return !!(r && c && r.contains(c) && (big.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING));
            }""")
            log(cta_after, "strtax: CTA가 결과 big number 직하에 위치", "")

            # internal links integrity
            hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            missing = [h for h in hrefs if h.startswith("./") and h.endswith(".html") and "#" not in h
                       and not os.path.exists(os.path.join(ROOT, h[2:]))]
            log(len(missing) == 0, "strtax: 내부 링크 무결성", str(missing))
            log(any("kits.html#kit-45" in h for h in hrefs) and any(NEW2 in h for h in hrefs)
                and any("etsy.com/listing/4643270567" in h for h in hrefs)
                and any("payhip.com/b/9DRga" in h for h in hrefs),
                "strtax: N°45 크로스 CTA 카드 (anchor · 14호 계산기 · Etsy · Payhip)", "")
            all_txt = page.inner_text("body")
            log("4200" not in all_txt.replace(",", "") and len(page.query_selector_all("img")) >= 1,
                "strtax: 본문에 미완성 숫자/플레이스홀더 없음", "")

            # JS vs Python — 9 cases
            for i, c in enumerate(STR_CASES):
                js = page.evaluate("(i) => window.KoraKitStrTax.calculateStrTax(i)", c)
                ref = str_ref(c)
                ok = (close(js["buildingBasis"], ref["buildingBasis"]) and close(js["landValue"], ref["landValue"])
                      and close(js["b27"], ref["b27"]) and close(js["b5"], ref["b5"]) and close(js["b7"], ref["b7"])
                      and close(js["b15"], ref["b15"]) and close(js["bonusAmt"], ref["bonusAmt"])
                      and close(js["taxSwing"], ref["taxSwing"]) and close(js["bonusEligible"], ref["bonusEligible"]))
                for side in ("std", "cs"):
                    for k in ("dep", "depRental", "opexRental", "taxable", "taxEffect", "saving", "suspended",
                              "cashBeforeTax", "afterTaxCash"):
                        ok = ok and close(js[side][k], ref[side][k], 0.011)
                for y in range(5):
                    jy = js["years"][y]
                    ry = ref["years"][y]
                    for k in ("std", "cs", "diff", "benefit"):
                        ok = ok and close(jy[k], ry[k], 0.011)
                log(ok, f"strtax: 계산 대조 케이스 {i + 1} (land {c['landPct']}% · rent ${c['rent']:,} · share {c['rentalSharePct']}% · mp {c['materialParticipation']})",
                    f"js swing {js['taxSwing']} cs.taxable {js['cs']['taxable']} dep {js['cs']['dep']} vs ref {ref['taxSwing']} {ref['cs']['taxable']} {ref['cs']['dep']}")

            # UI: land/building sync
            page.fill("#landPct", "30")
            page.wait_for_timeout(150)
            log(page.input_value("#buildingPct") == "70" and page.inner_text("#lBasis") == "$428,400",
                "strtax: land 30% → building 70% 자동 동기화 · basis $428,400",
                page.input_value("#buildingPct") + " | " + page.inner_text("#lBasis"))
            page.fill("#buildingPct", "80")
            page.wait_for_timeout(150)
            log(page.input_value("#landPct") == "20" and page.inner_text("#lLandSub").startswith("20% of purchase price"),
                "strtax: building 80% → land 20% 역동기화", page.input_value("#landPct") + " | " + page.inner_text("#lLandSub"))
            # UI: preset buttons
            page.click(".presets button[data-preset='nocs']")
            page.wait_for_timeout(150)
            r_nocs = str_ref(STR_CASES[1])
            log(page.input_value("#s5Pct") == "0" and page.input_value("#s7Pct") == "0" and page.input_value("#s15Pct") == "0"
                and page.inner_text("#taxSwingBig") == "$0"
                and "no cost segregation" in page.inner_text("#taxSwingLab")
                and page.input_value("#landPct") == "22.5" and page.input_value("#buildingPct") == "77.5",
                "strtax: 프리셋 'No cost segregation' → tax swing $0 · 라벨",
                page.inner_text("#taxSwingBig") + " | " + page.inner_text("#taxSwingLab")[:80])
            log(close(page.evaluate("window.KoraKitStrTax.calculateStrTax({price:612000,landPct:22.5,rent:72540,opex:50330.45,rentalSharePct:92.16,marginalRatePct:28.5,month:4,s5Pct:0,s7Pct:0,s15Pct:0,bonusPct:100,materialParticipation:true})['taxSwing']"), 0, 0.011),
                "strtax: 프리셋 nocs의 JS taxSwing = 0", "")
            page.click(".presets button[data-preset='passive']")
            page.wait_for_timeout(150)
            r_pas = str_ref(STR_CASES[4])
            log(page.input_value("#mp") == "no" and page.input_value("#landPct") == "22.5"
                and page.inner_text("#taxSwingBig") == signed_money0(r_pas["taxSwing"])
                and "passive owner" in page.inner_text("#taxSwingLab")
                and "suspended under \u00a7469" in page.inner_text("#warn")
                and page.inner_text("#rsCsSub").endswith("loss suspended $95,826"),
                "strtax: 프리셋 'Passive owner' → 손실 유예 (Form 8582) · tax swing +$4,245",
                page.inner_text("#taxSwingBig") + " | " + page.inner_text("#rsCsSub") + " | " + page.inner_text("#warn")[:80])
            page.click(".presets button[data-preset='lake']")
            page.wait_for_timeout(150)
            lake = dict(price=612000, landPct=22.5, rent=84000, opex=46000, rentalSharePct=100, marginalRatePct=32,
                        month=7, s5Pct=18, s7Pct=2, s15Pct=8, bonusPct=100, materialParticipation=True)
            r_lake = str_ref(lake)
            log(page.input_value("#month") == "7" and page.inner_text("#taxSwingBig") == signed_money0(r_lake["taxSwing"])
                and page.inner_text("#rsCsDep") == money0(r_lake["cs"]["dep"]),
                "strtax: 프리셋 'Lake house' (월 7월 · share 100% · 5yr 18%)", page.inner_text("#taxSwingBig"))
            page.click(".presets button[data-preset='rhody']")
            page.wait_for_timeout(150)
            log(page.input_value("#price") == "612000" and page.inner_text("#taxSwingBig") == "+$31,556"
                and page.input_value("#mp") == "yes",
                "strtax: 프리셋 'Rhododendron House' 복귀 → +$31,556", page.inner_text("#taxSwingBig"))

            # UI edge: bonus 0 → regular MACRS; share >100 rescaled; building 0%
            page.click("details.adv summary")
            page.wait_for_timeout(120)
            log(page.evaluate("document.querySelector('details.adv').open") is True,
                "strtax: Cost segregation 고급 입력 펼침", "")
            page.fill("#bonusPct", "0")
            page.wait_for_timeout(150)
            b0 = dict(STR_CASES[0], bonusPct=0)
            rb0 = str_ref(b0)
            log(page.inner_text("#rsCsDep") == money0(rb0["cs"]["dep"]) and page.inner_text("#taxSwingBig") == signed_money0(rb0["taxSwing"]),
                "strtax: UI 보너스 0% → 일반 MACRS 감가상각",
                page.inner_text("#rsCsDep") + " / " + page.inner_text("#taxSwingBig"))
            page.fill("#bonusPct", "100")
            page.fill("#landPct", "100")
            page.wait_for_timeout(150)
            log(page.inner_text("#rsCsDep") == "$0" and "Land is 100%" in page.inner_text("#warn"),
                "strtax: land 100% → 감가상각 $0 경고", page.inner_text("#warn")[:80])
            page.fill("#landPct", "22.5")
            page.fill("#s5Pct", "60")
            page.fill("#s7Pct", "20")
            page.fill("#s15Pct", "30")
            page.wait_for_timeout(150)
            log("rescaled to 100%" in page.inner_text("#lAccelSub") and "rescaled to fit" in page.inner_text("#warn"),
                "strtax: 재분류 110% → 100% 로 재조정 경고", page.inner_text("#warn")[:120])
            page.click(".presets button[data-preset='rhody']")
            page.wait_for_timeout(150)
            no_overlap(page, "strtax")
            page.screenshot(path=os.path.join(SHOTS, "calc_strtax_desktop.png"), full_page=True)
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "strtax: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.close()

            # mobile 390
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + NEW1, wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "strtax: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "strtax: 모바일 콘솔 에러 0", str(merr[:2]))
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
                "strtax: 모바일 세로 스택 · 배지·가격·신뢰배지 화면 폭 안",
                json.dumps({k: round(v) for k, v in mi.items()}))
            no_overlap(mp, "strtax-mobile")
            mp.screenshot(path=os.path.join(SHOTS, "calc_strtax_mobile.png"), full_page=True)
            mp.close()

            # ============================================================ 14호 — YouTube RPM
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + NEW2, wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "youtube: 콘솔 에러 0", str(errors[:2]))
            check_jsonld(page, "youtube-rpm-creator-profit-calculator", "YouTube RPM")

            c0 = creator_ref(CREATOR_CASES[0])
            log(page.inner_text("#takeBig") == "$4,049"
                and page.inner_text("#takeLab") == "a month after tax \u00b7 $48,591 a year \u00b7 net margin 44.3%",
                "youtube: 기본값 세후 실수령 $4,049/월 · $48,591/년 · 44.3%",
                page.inner_text("#takeBig") + " | " + page.inner_text("#takeLab"))
            log(page.inner_text("#rsAdsense") == "$5,700" and page.inner_text("#rsAdsenseSub") == "1,250,000 views \u00d7 $4.56 RPM"
                and page.inner_text("#rsShare") == "53.3%" and page.inner_text("#rsShareSub") == "$6,500 of $12,200 \u00b7 1 deal / mo"
                and page.inner_text("#rsMargin") == "44.3%" and page.inner_text("#rsMarginSub") == "profit $5,399 on $12,200 revenue",
                "youtube: stat AdSense $5,700 · 스폰서 비중 53.3% · 순이익률 44.3%",
                " | ".join([page.inner_text("#rsAdsense"), page.inner_text("#rsShare"), page.inner_text("#rsMargin")]))
            log(page.inner_text("#lViews") == "1,250,000" and page.inner_text("#lRpm") == "$4.56"
                and page.inner_text("#lAdsense") == "$5,700.00" and page.inner_text("#lSponsor") == "$6,500.00"
                and page.inner_text("#lRevenue") == "$12,200.00" and page.inner_text("#lEditor") == "\u2212$4,200.00"
                and page.inner_text("#lTools") == "\u2212$201.00" and page.inner_text("#lOther") == "\u2212$2,400.00"
                and page.inner_text("#lCosts") == "\u2212$6,801.00" and page.inner_text("#lProfit") == "$5,399.00"
                and page.inner_text("#lTax") == "\u2212$1,349.75" and page.inner_text("#lTake") == "$4,049.25"
                and page.inner_text("#lPer1k") == "$4.32" and page.inner_text("#lBe") == "66,009",
                "youtube: 채널 P&L 원장 14행 (AdSense → take-home → 손익분기 66,009)",
                " | ".join([page.inner_text("#lRevenue"), page.inner_text("#lCosts"), page.inner_text("#lProfit"), page.inner_text("#lTax"), page.inner_text("#lTake"), page.inner_text("#lBe")]))
            log(page.inner_text("#lBeSub") == "ads must cover $301.00 left after sponsorships"
                and page.inner_text("#beBig") == "66,009" and page.inner_text("#beNoBig") == "1,491,447"
                and "the $301 of costs left after sponsorships" in page.inner_text("#beSub")
                and page.inner_text("#beNoSub") == "$6,801 \u00f7 $4.56 RPM if sponsorship stops"
                and page.inner_text("#rpmWorth") == "+$1,250 / mo"
                and page.inner_text("#rpmWorthSub") == "+$1.00 RPM on 1,250,000 monthly views = $15,000 a year before tax",
                "youtube: callout 손익분기 66,009 (스폰서 有) · 1,491,447 (無) · RPM +$1 = +$1,250/월",
                " | ".join([page.inner_text("#beBig"), page.inner_text("#beNoBig"), page.inner_text("#rpmWorth")]))
            log("Sponsors are 53.3% of revenue" in page.inner_text("#warn"),
                "youtube: 기본 경고 (스폰서 집중도 53.3%)", page.inner_text("#warn")[:120])
            src_txt = page.inner_text("#sources")
            log("Sources & last checked: 20 December 2026" in src_txt and "55%" in src_txt and "45%" in src_txt
                and "1 February 2027" in src_txt and "Rev. Proc. 2025-32" in src_txt,
                "youtube: 공식 출처/기준일 2026-12-20 표기 (55%/45% · 2027-02-01 Shorts 변경 포함)", src_txt[:130])
            log(page.locator("#rpmBody tr").count() == 5 and page.locator("#rpmBody tr.here").count() == 1
                and "$4.56 RPM" in page.inner_text("#rpmBody tr.here"),
                "youtube: RPM 사다리 5행 · 현재 $4.56 하이라이트",
                page.inner_text("#rpmBody tr.here").replace("\n", " | ")[:120])
            log(page.locator("#dealBody tr").count() >= 6 and page.locator("#dealBody tr.here").count() == 1
                and page.inner_text("#dealBody tr.here").startswith("1 / mo"),
                "youtube: 스폰서 사다리 6행+ · 현재 1/mo 하이라이트",
                page.inner_text("#dealBody tr.here").replace("\n", " | ")[:120])
            log(page.locator("#viewBody tr").count() == 5 and page.locator("#viewBody tr.here").count() == 1
                and page.inner_text("#viewBody tr.here").startswith("1,250,000 views"),
                "youtube: 조회수 사다리 5행 · 현재 1,250,000 하이라이트",
                page.inner_text("#viewBody tr.here").replace("\n", " | ")[:120])
            check_cta_common(page, "youtube", "kit-45", 9, "1,073", "14-page PDF playbook", "9.90", "7.92",
                             "etsy.com/listing/4643270567", "ko-fi.com/s/33d6100d78", "payhip.com/b/9DRga", "kits.html#kit-45")
            cta_after = page.evaluate("""() => {
                const r = document.querySelector('#result');
                const c = document.querySelector('#resCta');
                const big = document.querySelector('#takeBig');
                return !!(r && c && r.contains(c) && (big.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING));
            }""")
            log(cta_after, "youtube: CTA가 결과 big number 직하에 위치", "")
            hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            missing = [h for h in hrefs if h.startswith("./") and h.endswith(".html") and "#" not in h
                       and not os.path.exists(os.path.join(ROOT, h[2:]))]
            log(len(missing) == 0, "youtube: 내부 링크 무결성", str(missing))
            log(any("kits.html#kit-42" in h for h in hrefs) and any(NEW1 in h for h in hrefs)
                and any("etsy.com/listing/4643172770" in h for h in hrefs)
                and any("payhip.com/b/0I467" in h for h in hrefs),
                "youtube: N°42 크로스 CTA 카드 (anchor · 13호 계산기 · Etsy · Payhip)", "")

            # JS vs Python — 9 cases
            for i, c in enumerate(CREATOR_CASES):
                js = page.evaluate("(i) => window.KoraKitCreatorProfit.calculateCreatorProfit(i)", c)
                ref = creator_ref(c)
                ok = True
                for k in ("adsense", "sponsor", "revenue", "costs", "profit", "margin", "tax", "take", "share",
                          "per1k", "annualRevenue", "annualProfit", "annualTax", "annualTake", "worthPerRpm"):
                    ok = ok and close(js[k], ref[k], 0.011 if k not in ("margin", "share") else 1e-9)
                if ref["breakEvenViews"] is None:
                    ok = ok and js["breakEvenViews"] is None and js["breakEvenViewsNoSponsor"] is None
                else:
                    ok = ok and close(js["breakEvenViews"], ref["breakEvenViews"], 0.05)
                    ok = ok and close(js["breakEvenViewsNoSponsor"], ref["breakEvenViewsNoSponsor"], 0.05)
                ok = ok and (js["isLoss"] == ref["isLoss"])
                log(ok, f"youtube: 계산 대조 케이스 {i + 1} (views {c['views']:,} · RPM ${c['rpm']} · {c['deals']} deals · {c['taxRatePct']}% 세율)",
                    f"js take {js['take']} margin {js['margin']:.4f} be {js['breakEvenViews']} vs ref {ref['take']} {ref['margin']:.4f} {ref['breakEvenViews']}")

            # UI: change RPM and deals, presets
            page.fill("#rpm", "6.00")
            page.wait_for_timeout(150)
            c_rpm = creator_ref(dict(CREATOR_CASES[0], rpm=6.0))
            log(page.inner_text("#rsAdsense") == money0(c_rpm["adsense"]) and page.inner_text("#takeBig") == money0(c_rpm["take"])
                and page.inner_text("#beBig") == count0(c_rpm["breakEvenViews"]),
                "youtube: RPM $6.00 → AdSense·세후·손익분기 갱신",
                page.inner_text("#rsAdsense") + " | " + page.inner_text("#takeBig") + " | " + page.inner_text("#beBig"))
            page.fill("#deals", "0")
            page.wait_for_timeout(150)
            c_rpm0 = creator_ref(dict(CREATOR_CASES[0], rpm=6.0, deals=0))
            log(page.inner_text("#rsShare") == "0.0%" and page.inner_text("#takeBig") == money0(c_rpm0["take"])
                and page.inner_text("#lTax") == "\u2212$174.75"
                and page.inner_text("#beBig") == count0(c_rpm0["breakEvenViews"])
                and "No sponsorship this month" in page.inner_text("#warn")
                and "keep a second deal" not in page.inner_text("#warn"),
                "youtube: 거래 0건·RPM 6.0 → AdSense $7,500 · take-home $524 · BE 1,133,500 · 경고",
                page.inner_text("#takeBig") + " | " + page.inner_text("#beBig") + " | " + page.inner_text("#warn")[:110])
            page.fill("#rpm", "5.00")
            page.wait_for_timeout(150)
            c_loss = creator_ref(dict(CREATOR_CASES[0], rpm=5.0, deals=0))
            log(page.inner_text("#takeBig") == "\u2212$551"
                and page.evaluate("document.getElementById('takeBig').className") == "bignum neg"
                and "Loss of $551 a month" in page.inner_text("#warn")
                and "you need 1,360,200 views a month at $5.00 RPM" in page.inner_text("#warn")
                and page.inner_text("#lTax") == "$0.00"
                and page.inner_text("#rsShare") == "0.0%",
                "youtube: RPM $5.00 · 거래 0건 → 손실 −$551 · 경고 (break-even 1,360,200 views)",
                page.inner_text("#takeBig") + " | " + page.inner_text("#warn")[:150])
            page.click(".presets button[data-preset='shorts']")
            page.wait_for_timeout(150)
            c_sh = creator_ref(CREATOR_CASES[2])
            log(page.input_value("#views") == "5000000" and page.input_value("#rpm") == "0.35"
                and page.inner_text("#takeBig") == money0(c_sh["take"])
                and page.inner_text("#rsMargin") == pct1(c_sh["margin"])
                and page.inner_text("#beBig") == count0(c_sh["breakEvenViews"]),
                "youtube: 프리셋 'Shorts-heavy' (5M · $0.35 RPM) → take-home $98 · margin 7.4% · BE 4,628,571",
                page.inner_text("#takeBig") + " | " + page.inner_text("#rsMargin") + " | " + page.inner_text("#beBig"))
            page.click(".presets button[data-preset='studio']")
            page.wait_for_timeout(150)
            c_st = creator_ref(CREATOR_CASES[3])
            log(page.input_value("#deals") == "2" and page.input_value("#fee") == "13758"
                and page.inner_text("#takeBig") == money0(c_st["take"])
                and page.inner_text("#beBig") == "0"
                and "sponsorships" in page.inner_text("#beSub") and "0 views needed" in page.inner_text("#beSub")
                and "cover all" in page.inner_text("#warn"),
                "youtube: 프리셋 'Studio team' → 스폰서가 비용 전액 커버 · BE 0",
                page.inner_text("#takeBig") + " | " + page.inner_text("#beSub")[:90])
            page.click(".presets button[data-preset='adonly']")
            page.wait_for_timeout(150)
            log(page.inner_text("#takeBig") == "\u2212$1,101" and page.inner_text("#rsShare") == "0.0%"
                and page.inner_text("#beBig") == "1,491,447",
                "youtube: 프리셋 'Ad-only' → 손실 −$1,101 · BE 1,491,447", page.inner_text("#takeBig") + " | " + page.inner_text("#beBig"))
            page.click(".presets button[data-preset='mid']")
            page.wait_for_timeout(150)
            log(page.inner_text("#takeBig") == "$4,049" and page.input_value("#rpm") == "4.56",
                "youtube: 프리셋 'Mid-size channel' 복귀 → $4,049", page.inner_text("#takeBig"))
            # zero RPM edge
            page.fill("#rpm", "0")
            page.wait_for_timeout(150)
            log(page.inner_text("#beBig") == "\u2014" and "enter an RPM above $0" in page.inner_text("#beSub"),
                "youtube: RPM 0 → 손익분기 — 표시",
                page.inner_text("#beBig") + " | " + page.inner_text("#beSub")[:60])
            page.click(".presets button[data-preset='mid']")
            page.wait_for_timeout(150)
            no_overlap(page, "youtube")
            page.screenshot(path=os.path.join(SHOTS, "calc_youtube_rpm_desktop.png"), full_page=True)
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "youtube: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.close()

            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + NEW2, wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "youtube: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "youtube: 모바일 콘솔 에러 0", str(merr[:2]))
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
                "youtube: 모바일 세로 스택 · 배지·가격·신뢰배지 화면 폭 안",
                json.dumps({k: round(v) for k, v in mi.items()}))
            no_overlap(mp, "youtube-mobile")
            mp.screenshot(path=os.path.join(SHOTS, "calc_youtube_rpm_mobile.png"), full_page=True)
            mp.close()

            # ===================================================== expiry: after 2026-12-27 23:59 KST
            exp_ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            exp_ctx.add_init_script(SALE_END_JS)
            ep = exp_ctx.new_page()
            for fname in (NEW1, NEW2):
                ep.goto(base + fname, wait_until="networkidle")
                ep.wait_for_timeout(120)
                e = ep.evaluate("""() => ({
                    sale: document.querySelectorAll('.sale-flag, .rc-sale, .sale-only').length,
                    rt: !!document.querySelector('.rc-trust'),
                    ct: !!document.querySelector('.cta-trust'),
                    price: document.querySelectorAll('.rc-price, .cta-sale-price').length
                })""")
                log(e["sale"] == 0 and e["price"] == 0 and e["rt"] and e["ct"],
                    f"{fname}: 세일 종료(12-27 23:59 KST) 후 세일 배지·할인가 자동 제거 · 신뢰 배지 유지", json.dumps(e))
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
                "kits.html: 세일 종료 후 상단 세일 배너 자동 제거 · 필터·카드 59 · 무료 도구 21 유지", json.dumps(ek))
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
                const c42 = document.querySelector('#kit-42 .calc-link a');
                const c45 = document.querySelector('#kit-45 .calc-link a');
                const p42 = (document.querySelector('#kit-42 .price') || {}).textContent || '';
                const p45 = (document.querySelector('#kit-45 .price') || {}).textContent || '';
                return { title, desc, stats, freeHrefs, ft, c42: c42 ? c42.getAttribute('href') : null,
                         c45: c45 ? c45.getAttribute('href') : null, p42, p45,
                         count: document.getElementById('count').textContent.trim(),
                         cards: document.querySelectorAll('#grid .card').length,
                         statsHtml: document.querySelector('.stats').innerHTML };
            }""")
            log("55 Digital Kits" in k["title"] and "3 Chrome Extensions" in k["title"] and "21 Free Calculators" in k["title"],
                "kits.html: title 55 Digital Kits + 3 Chrome Extensions + 21 Free Calculators", k["title"])
            log("58 products" in k["desc"] and "21 free" in k["desc"],
                "kits.html: meta description 58 products · 21 free calculators", k["desc"][:110])
            want_stats = ["55 digital kits", "3 chrome extensions", "58 total products", "21 free calculators"]
            log(all(any(w in st.lower() for st in k["stats"]) for w in want_stats),
                "kits.html: 히어로 stats 55 kits · 3 extensions · 58 products · 14 calculators", str(k["stats"]))
            log(len(k["freeHrefs"]) == 21 and any(NEW1 in h for h in k["freeHrefs"]) and any(NEW2 in h for h in k["freeHrefs"]) and any("gc-construction-job-cost-retainage-calculator.html" in h for h in k["freeHrefs"])
                and any("mortgage-extra-payment-payoff-calculator.html" in h for h in k["freeHrefs"]) and any("llc-vs-scorp-tax-savings-calculator.html" in h for h in k["freeHrefs"])
                and any("freelance-hourly-rate-retainer-calculator.html" in h for h in k["freeHrefs"]) and any("ecommerce-roas-break-even-calculator.html" in h for h in k["freeHrefs"]),
                "kits.html: 무료 계산기 카드 21개 (13~21호 포함)", str(len(k["freeHrefs"])))
            log("Twenty-one working calculators" in k["ft"] and "Nineteen working" not in k["ft"],
                "kits.html: Twenty-one working calculators 문구", "")
            log(k["c42"] == "./" + NEW1 and k["c45"] == "./" + NEW2 and k["p42"].strip() == "$10.90" and k["p45"].strip() == "$9.90",
                "kits.html: kit-42 / kit-45 카드 calc-link + v2 가격 ($10.90 / $9.90)",
                f"{k['c42']} | {k['c45']} | {k['p42']} | {k['p45']}")
            log(k["cards"] == 59 and k["count"].startswith("59"), "kits.html: 카드 59개 · count 59", f"{k['cards']} / {k['count']}")
            body_txt = page.inner_text("body")
            stale = [s for s in ("12 Free Calculators", "12 free calculators", "Twelve working calculators", "12 free interactive calculators") if s in body_txt]
            log(len(stale) == 0, "kits.html: 구버전 12종 문구 잔존 0", str(stale))
            log(len(kerr) == 0, "kits.html: 데스크톱 콘솔 에러 0", str(kerr[:2]))
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "kits.html: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.screenshot(path=os.path.join(SHOTS, "kits_14_free_tools.png"), full_page=False)
            page.locator("#free-tools").screenshot(path=os.path.join(SHOTS, "kits_free_tools_14.png"))
            page.close()

            # sitemap
            page = ctx.new_page()
            page.goto(base + "sitemap.xml", wait_until="domcontentloaded")
            body = page.inner_text("body")
            log(NEW1 in body and NEW2 in body and "gc-construction-job-cost-retainage-calculator.html" in body, "sitemap.xml: 13·14·15호 URL 포함", "")
            _locs = page.evaluate("Array.from(document.querySelectorAll('loc')).map(l => l.textContent)")
            _root_calcs = len([u for u in _locs if u.endswith('-calculator.html') and '/states/' not in u and '/states-mortgage/' not in u and '/states-airbnb/' not in u and '/states-renovation/' not in u])
            log(_root_calcs == 21, "sitemap.xml: 루트 계산기 21종 URL (주별 51개는 /states/)", str(_root_calcs))
            page.close()

            # index.html
            page = ctx.new_page()
            page.goto(base + "index.html", wait_until="domcontentloaded")
            idx_hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(any(NEW1 in h for h in idx_hrefs) and any(NEW2 in h for h in idx_hrefs),
                "index.html: 13·14호 무료 계산기 한글 링크 2종 (15호는 별도 검증)", "")
            page.close()

            # footers of all 15 calculators + adjacent inline recommendations
            page = ctx.new_page()
            for name in CALCS14:
                page.goto(base + name, wait_until="domcontentloaded")
                hrefs = page.evaluate("Array.from(document.querySelectorAll('footer a')).map(a => a.getAttribute('href'))")
                calc_links = [h for h in hrefs if h and h.endswith("-calculator.html")]
                has_new = any(NEW1 in h for h in hrefs) and any(NEW2 in h for h in hrefs)
                log(has_new and len(calc_links) >= 12, f"교차링크: {name} 푸터에 13·14호 포함 {len(calc_links)}종", str(len(calc_links)))
                meta_txt = page.inner_text(".meta-row") if page.query_selector(".meta-row") else ""
                log("ALL 55 KITS" in meta_txt.upper(), f"All 55 kits 표기: {name}", meta_txt.replace("\n", " ")[:80])

            # adjacent recommendations on existing calculators
            page.goto(base + "airbnb-cohost-calculator.html", wait_until="domcontentloaded")
            h = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(any(NEW1 in x for x in h) and any("etsy.com/listing/4643059826" in x for x in h),
                "인접 추천: airbnb-cohost 계산기 → 13호 계산기 카드 + 36호 Etsy 링크", "")
            page.goto(base + "1099-tax-calculator.html", wait_until="domcontentloaded")
            h = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(sum(1 for x in h if NEW2 in x) >= 1 and any("etsy-fee-calculator.html" in x for x in h),
                "인접 추천: 1099 계산기 → 14호 YouTube 계산기 카드 추가", str(sum(1 for x in h if NEW2 in x)))
            page.goto(base + "tiktok-shop-margin-calculator.html", wait_until="domcontentloaded")
            h = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(any(NEW2 in x for x in h), "인접 추천: tiktok-shop-margin 계산기 → 14호 링크", "")
            page.goto(base + "debt-snowball-avalanche-fire-calculator.html", wait_until="domcontentloaded")
            h = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(any(NEW1 in x for x in h), "인접 추천: debt-snowball 계산기 → 13호 링크", "")
            page.goto(base + "small-business-quarterly-tax-calculator.html", wait_until="domcontentloaded")
            h = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(any(NEW2 in x for x in h), "인접 추천: small-business-quarterly-tax 계산기 → 14호 링크", "")
            page.close()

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
