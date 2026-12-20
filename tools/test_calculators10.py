#!/usr/bin/env python3
"""KoraKit Lab 무료 계산기 16·17호 검증 — Playwright headless, 로컬 HTTP 서버 자체 기동.

실행:  python3 tools/test_calculators10.py
검증:
  - mortgage-extra-payment-payoff-calculator.html (16호, N°55) 콘솔 에러 0, 계산 로직 9케이스 JS↔Python 대조
  - llc-vs-scorp-tax-savings-calculator.html (17호, N°56) 콘솔 에러 0, 계산 로직 9케이스 JS↔Python 대조
  - 데스크톱 1440px · 모바일 390px 가로 넘침 없음, 폼/결과 겹침 없음
  - 16호 기본값(절약 이자 $150,067 · 9 yr 4 mo · Aug 2047 · 248 payments), 비교표 9행, 원장, callout,
    월별 스케줄 248행 · 일시/연간 추가 상환 하이라이트 20행, 월/금리 사다리, 프리셋 4종, 스케줄 전환
  - 17호 기본값(절세 $8,489 · sole $54,419 30.2% vs S-Corp $45,930 25.5% · 손익분기 $110,164 · 고용세 절감 $14,723),
    비교표 11행, 원장 2개(sole/S-Corp), callout, 급여/이익/주세율 사다리, 프리셋 4종, state 선택 → 세율 자동 채움
  - 결과 큰 숫자 직하 CTA (N°55 — Etsy 20% Off $11.90→$9.52 · Ko-fi · Payhip · kits.html#kit-55-finance;
    N°56 — Etsy 20% Off $12.90→$10.32 · Ko-fi · Payhip · kits.html#kit-56-bookkeeping)
  - 신뢰 배지 4종(What-If Scenario Studio 포함), 공식 출처/기준일(20 December 2026), JSON-LD WebApplication + FAQPage(7)
  - 2026-12-27 23:59 KST 이후 세일 배지·할인가 자동 제거 · 신뢰 배지 유지
  - sitemap.xml 21종, kits.html 무료 계산기 카드 21개 + Twenty-one working calculators + kit-20/43/55/56 calc-link,
    index.html 링크, 21종 푸터 교차링크, 인접 계산기 추천 링크(9호 → 16호 카드, 10호 → 17호 카드)
  - 스크린샷 저장 (screenshots/calc_mortgage_*.png, calc_scorp_*.png, kits_17_free_tools.png) — git add 하지 않음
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
NEW16 = "mortgage-extra-payment-payoff-calculator.html"
NEW17 = "llc-vs-scorp-tax-savings-calculator.html"
NEW18 = "etsy-vs-shopify-profit-margin-calculator.html"
NEW19 = "401k-roth-ira-fire-retirement-calculator.html"
NEW20 = "freelance-hourly-rate-retainer-calculator.html"
NEW21 = "ecommerce-roas-break-even-calculator.html"

CALCS17 = ["etsy-fee-calculator.html", "1099-tax-calculator.html", "airbnb-cohost-calculator.html",
           "homebuyer-cash-to-close-calculator.html", "import-tariff-landed-cost-calculator.html",
           "restaurant-food-cost-calculator.html", "saas-unit-economics-runway-calculator.html",
           "tiktok-shop-margin-calculator.html", "debt-snowball-avalanche-fire-calculator.html",
           "small-business-quarterly-tax-calculator.html", "wedding-budget-vendor-calculator.html",
           "home-renovation-roi-bid-calculator.html", "airbnb-str-tax-depreciation-calculator.html",
           "youtube-rpm-creator-profit-calculator.html", "gc-construction-job-cost-retainage-calculator.html",
           "mortgage-extra-payment-payoff-calculator.html", "llc-vs-scorp-tax-savings-calculator.html",
           "etsy-vs-shopify-profit-margin-calculator.html", "401k-roth-ira-fire-retirement-calculator.html",
           "freelance-hourly-rate-retainer-calculator.html", "ecommerce-roas-break-even-calculator.html"]

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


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


def pct1(v):
    return f"{v * 100:.1f}%"


def span_text(m):
    if m <= 0:
        return "0 mo"
    y, mo = divmod(int(m), 12)
    if y and mo:
        return f"{y} yr {mo} mo"
    if y:
        return f"{y} yr"
    return f"{mo} mo"


def date_label(start_y, start_m, k):
    t = start_y * 12 + start_m + k
    return MONTHS[t % 12] + " " + str(t // 12)


# ------------------------------------------------------------------ 16호 reference
def amortize_ref(P, rate_pct, years, em=0.0, lump=0.0, lump_month=1, annual=0.0):
    n = max(0, int(round(years * 12)))
    P = max(0.0, float(P))
    r = max(0.0, float(rate_pct)) / 100.0 / 12.0
    out = dict(valid=(n > 0 and P > 0), n=n, payment=0.0, months=0, totalInterest=0.0, totalPaid=0.0,
               totalExtra=0.0, lumpsApplied=False, lumpIgnored=False, rows=[])
    if not out["valid"]:
        return out
    M = P / n if r == 0 else P * r / (1 - (1 + r) ** (-n))
    out["payment"] = M
    bal = P
    month = 0
    ti = tp = te = 0.0
    lm = int(round(lump_month))
    while bal > 0.005 and month < n:
        month += 1
        interest = bal * r
        sched = max(0.0, M - interest)
        extra = max(0.0, em)
        if annual > 0 and month % 12 == 0:
            extra += annual
        if lump > 0 and lm == month:
            extra += lump
            out["lumpsApplied"] = True
        principal = sched + extra
        extra_used = extra
        if principal >= bal:
            principal = bal
            extra_used = max(0.0, principal - sched)
        payment = interest + principal
        bal -= principal
        ti += interest
        tp += payment
        te += extra_used
        out["rows"].append(dict(m=month, interest=interest, principal=principal, extra=extra_used,
                                payment=payment, bal=max(0.0, bal)))
    out.update(months=month, totalInterest=ti, totalPaid=tp, totalExtra=te)
    out["lumpIgnored"] = lump > 0 and lm > month
    return out


def mortgage_ref(inp):
    loan = max(0.0, float(inp.get("loan", 0)))
    rate = min(30.0, max(0.0, float(inp.get("rate", 0))))
    term = min(50.0, max(0.0, float(inp.get("term", 0))))
    em = max(0.0, float(inp.get("extraMonthly", 0)))
    lump = max(0.0, float(inp.get("lumpSum", 0)))
    lm = int(round(min(600.0, max(1.0, float(inp.get("lumpMonth", 1))))))
    annual = max(0.0, float(inp.get("extraAnnual", 0)))
    base = amortize_ref(loan, rate, term)
    x = amortize_ref(loan, rate, term, em, lump, lm, annual)
    return dict(loan=r2(loan), rate=rate, term=term, extraMonthly=r2(em), lumpSum=r2(lump), lumpMonth=lm,
                extraAnnual=r2(annual), base=base, extra=x,
                interestSaved=r2(base["totalInterest"] - x["totalInterest"]),
                monthsSaved=base["months"] - x["months"])


MORT_DEFAULT = dict(loan=320000, rate=6.5, term=30, extraMonthly=200, lumpSum=5000, lumpMonth=12, extraAnnual=1200)

MORT_CASES = [
    MORT_DEFAULT,
    dict(MORT_DEFAULT, extraMonthly=500, lumpSum=0, extraAnnual=0),
    dict(MORT_DEFAULT, extraMonthly=0, lumpSum=0, extraAnnual=2400),
    dict(loan=250000, rate=5.5, term=20, extraMonthly=150, lumpSum=3000, lumpMonth=24, extraAnnual=600),
    dict(loan=480000, rate=7.25, term=30, extraMonthly=300, lumpSum=10000, lumpMonth=1, extraAnnual=0),
    dict(loan=180000, rate=4.0, term=15, extraMonthly=0, lumpSum=0, extraAnnual=0),
    dict(loan=320000, rate=0, term=30, extraMonthly=200, lumpSum=5000, lumpMonth=12, extraAnnual=1200),
    dict(loan=600000, rate=6.0, term=30, extraMonthly=100, lumpSum=20000, lumpMonth=36, extraAnnual=3600),
    dict(loan=95000, rate=8.75, term=10, extraMonthly=50, lumpSum=1200, lumpMonth=6, extraAnnual=500),
]


# ------------------------------------------------------------------ 17호 reference
BRACKETS = {
    "single": dict(std=16100, th=[0, 12400, 50400, 105700, 201775, 256225, 640600],
                   rt=[0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37], addl=200000),
    "mfs":    dict(std=16100, th=[0, 12400, 50400, 105700, 201775, 256225, 640600],
                   rt=[0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37], addl=200000),
    "mfj":    dict(std=32200, th=[0, 24800, 100800, 211400, 403550, 512450, 768700],
                   rt=[0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37], addl=250000),
    "hoh":    dict(std=24150, th=[0, 17700, 67450, 105700, 201750, 256200, 640600],
                   rt=[0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37], addl=200000),
}
SS_BASE = 184500


def income_tax_ref(t, br):
    if t <= 0:
        return 0.0
    tax = 0.0
    for i, lo in enumerate(br["th"]):
        hi = br["th"][i + 1] if i + 1 < len(br["th"]) else float("inf")
        if t > lo:
            tax += (min(t, hi) - lo) * br["rt"][i]
    return tax


def top_rate_ref(t, br):
    if t <= 0:
        return 0.0
    r = br["rt"][0]
    for i, lo in enumerate(br["th"]):
        if t > lo:
            r = br["rt"][i]
    return r


def scorp_core(inp):
    filing = inp.get("filing", "single")
    if filing not in BRACKETS:
        filing = "single"
    br = BRACKETS[filing]
    profit = max(0.0, float(inp.get("profit", 0)))
    salary = max(0.0, float(inp.get("salary", 0)))
    other = max(0.0, float(inp.get("otherIncome", 0)))
    admin = max(0.0, float(inp.get("adminCost", 0)))
    srate = min(1.0, max(0.0, float(inp.get("stateRate", 0))))

    se_base = profit * 0.9235
    if profit >= 400:
        ss_cap = max(0.0, SS_BASE - other)
        ss = 0.124 * min(se_base, ss_cap)
        med = 0.029 * se_base + 0.009 * max(0.0, se_base + other - br["addl"])
        se = r2(max(0.0, ss + med))
    else:
        se = 0.0
    half_se = r2(se / 2)
    agi1 = profit + other - half_se
    before1 = max(0.0, agi1 - br["std"])
    qbi_raw1 = max(0.0, profit - half_se)
    qbi1 = r2(0.2 * min(qbi_raw1, before1))
    taxable1 = max(0.0, before1 - qbi1)
    fed1 = r2(income_tax_ref(taxable1, br))
    state1 = r2(max(0.0, profit - half_se) * srate)
    total1 = r2(se + fed1 + state1)
    rate1 = total1 / profit if profit > 0 else 0.0
    after1 = r2(profit - total1)

    W = min(salary, profit)
    cap_left = max(0.0, SS_BASE - other)
    ss_w = min(W, cap_left)
    er_half = 0.062 * ss_w + 0.0145 * W
    ee_half = er_half + 0.009 * max(0.0, W + other - br["addl"])
    payroll = r2(er_half + ee_half)
    k1 = profit - W - er_half - admin
    dist = max(0.0, profit - W)
    qbi_raw2 = max(0.0, k1)
    agi2 = W + other + k1
    before2 = max(0.0, agi2 - br["std"])
    qbi2 = r2(0.2 * min(qbi_raw2, before2))
    taxable2 = max(0.0, before2 - qbi2)
    fed2 = r2(income_tax_ref(taxable2, br))
    state_base2 = max(0.0, W + k1)
    state2 = r2(state_base2 * srate)
    total2 = r2(payroll + fed2 + state2 + admin)
    rate2 = total2 / profit if profit > 0 else 0.0
    after2 = r2(profit - total2)
    savings = r2(total1 - total2)
    return dict(filing=filing, profit=r2(profit), salary=r2(salary), other=r2(other), admin=r2(admin), stateRate=srate,
                W=r2(W), dist=r2(dist), salaryCapped=(salary > profit + 0.005 and profit > 0), seApplies=(profit >= 400),
                seBase=r2(se_base), se=se, halfSe=half_se, agi1=agi1, before1=before1, qbiRaw1=qbi_raw1, qbi1=qbi1,
                taxable1=taxable1, fed1=fed1, state1=state1, total1=total1, rate1=rate1, after1=after1,
                topRate1=top_rate_ref(taxable1, br),
                payroll=payroll, erHalf=r2(er_half), eeHalf=r2(ee_half), k1=k1, qbiRaw2=qbi_raw2, agi2=agi2,
                before2=before2, qbi2=qbi2, taxable2=taxable2, fed2=fed2, stateBase2=state_base2, state2=state2,
                total2=total2, rate2=rate2, after2=after2, topRate2=top_rate_ref(taxable2, br), savings=savings)


def find_breakeven_ref(inp):
    hi = 2000000.0

    def sav(p):
        return scorp_core(dict(inp, profit=p))["savings"]

    if sav(hi) < -0.005:
        return None
    step = 500.0
    prev = 0.0
    p = 0.0
    while p <= hi:
        if sav(p) >= -0.005:
            a, b = prev, p
            for _ in range(60):
                m = (a + b) / 2
                if sav(m) >= -0.005:
                    b = m
                else:
                    a = m
            return r2(b)
        prev = p
        p += step
    return None


def scorp_ref(inp):
    r = scorp_core(inp)
    r["breakEven"] = find_breakeven_ref(inp)
    return r


SCORP_DEFAULT = dict(profit=180000, salary=70000, stateRate=0.044, adminCost=2500, filing="single", otherIncome=0)

SCORP_CASES = [
    SCORP_DEFAULT,
    dict(profit=120000, salary=60000, stateRate=0.0399, adminCost=2500, filing="single", otherIncome=0),
    dict(profit=300000, salary=100000, stateRate=0.06, adminCost=3000, filing="single", otherIncome=0),
    dict(profit=70000, salary=50000, stateRate=0.044, adminCost=2500, filing="single", otherIncome=0),
    dict(profit=250000, salary=90000, stateRate=0.093, adminCost=2500, filing="mfj", otherIncome=0),
    dict(profit=180000, salary=0, stateRate=0.0, adminCost=2500, filing="single", otherIncome=0),
    dict(profit=180000, salary=100000, stateRate=0.05, adminCost=2500, filing="hoh", otherIncome=30000),
    dict(profit=150000, salary=150000, stateRate=0.044, adminCost=2000, filing="single", otherIncome=0),
    dict(profit=95000, salary=40000, stateRate=0.0, adminCost=1500, filing="single", otherIncome=0),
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

            # ============================================================ 16호 — mortgage payoff
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + NEW16, wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "mortgage: 콘솔 에러 0", str(errors[:2]))
            check_jsonld(page, "mortgage-extra-payment-payoff-calculator", "Mortgage Extra Payment")

            m0 = mortgage_ref(MORT_DEFAULT)
            b0, x0 = m0["base"], m0["extra"]
            log(page.inner_text("#saveBig") == money0(m0["interestSaved"]) == "$150,067",
                "mortgage: 기본값 절약 이자 $150,067", page.inner_text("#saveBig"))
            log(page.inner_text("#saveLab") == "interest saved \u00b7 paid off 9 yr 4 mo earlier \u00b7 Aug 2047 instead of Dec 2056",
                "mortgage: 기본 라벨 (9 yr 4 mo earlier \u00b7 Aug 2047 instead of Dec 2056)", page.inner_text("#saveLab"))
            log(page.inner_text("#rsSave") == "$150,067"
                and page.inner_text("#rsSaveSub") == "baseline $408,142 \u2192 with extra $258,076"
                and page.inner_text("#rsTime") == "9 yr 4 mo"
                and page.inner_text("#rsTimeSub") == "248 payments (20 yr 8 mo) instead of 360 (30 yr)"
                and page.inner_text("#rsDate") == "Aug 2047"
                and page.inner_text("#rsDateSub") == "from Jan 2027 \u00b7 112 months earlier than Dec 2056",
                "mortgage: stat 절약 $150,067 \u00b7 시간 9 yr 4 mo \u00b7 날짜 Aug 2047",
                " | ".join([page.inner_text("#rsSave"), page.inner_text("#rsTime"), page.inner_text("#rsDate")]))
            log(page.inner_text("#cmpRate") == "6.5%" and page.inner_text("#cmpTerm") == "30"
                and page.inner_text("#cmpPayBase") == "$2,022.62" and page.inner_text("#cmpPayExtra") == "$2,022.62"
                and page.inner_text("#cmpEmBase") == "$0" and page.inner_text("#cmpEmExtra") == "+$200.00 / mo"
                and page.inner_text("#cmpBonusBase") == "\u2014"
                and page.inner_text("#cmpBonusExtra") == "$5,000 in mo 12 + $1,200 / yr"
                and page.inner_text("#cmpIntBase") == "$408,142.36" and page.inner_text("#cmpIntExtra") == "$258,075.58"
                and page.inner_text("#cmpPaidBase") == "$728,142.36" and page.inner_text("#cmpPaidExtra") == "$578,075.58"
                and page.inner_text("#cmpTermBase") == "360 mo \u00b7 30 yr" and page.inner_text("#cmpTermExtra") == "248 mo \u00b7 20 yr 8 mo"
                and page.inner_text("#cmpDateBase") == "Dec 2056" and page.inner_text("#cmpDateExtra") == "Aug 2047"
                and page.inner_text("#cmpExtraBase") == "$0.00" and page.inner_text("#cmpExtraExtra") == "$78,400.00"
                and page.inner_text("#cmpSaved") == "+$150,066.78",
                "mortgage: 비교표 9행 (원금 $320,000 \u00b7 6.5% \u00b7 30yr \u2192 이자 $408,142.36 \u2192 $258,075.58 \u00b7 +$150,066.78)",
                " | ".join([page.inner_text("#cmpIntBase"), page.inner_text("#cmpIntExtra"), page.inner_text("#cmpSaved")]))
            log(page.inner_text("#lLoan") == "$320,000" and page.inner_text("#lRate") == "6.5%"
                and page.inner_text("#lRateSub") == "6.50% \u00b7 30 years (360 payments)"
                and page.inner_text("#lPay") == "$2,022.62"
                and page.inner_text("#lPaySub") == "$320,000 \u00d7 0.5417% \u00f7 (1 \u2212 1.005417\u2212360)"
                and page.inner_text("#lEm") == "$200.00" and page.inner_text("#lLump") == "$5,000.00"
                and page.inner_text("#lLumpSub") == "applied in month 12 \u00b7 Dec 2027"
                and page.inner_text("#lAnnual") == "$1,200.00" and page.inner_text("#lExtraTotal") == "$78,400.00"
                and page.inner_text("#lExtraSub") == "over 248 payments"
                and page.inner_text("#lIntBase") == "$408,142.36" and page.inner_text("#lIntExtra") == "$258,075.58"
                and page.inner_text("#lSaved") == "$150,066.78"
                and page.inner_text("#lSavedSub") == "36.8% of the original interest"
                and page.inner_text("#lMonths") == "248"
                and page.inner_text("#lTermSub") == "360 \u2192 248 \u00b7 112 payments saved (9 yr 4 mo)"
                and page.inner_text("#lDate") == "Aug 2047" and page.inner_text("#lDateSub") == "Dec 2056 \u2192 Aug 2047",
                "mortgage: 원장 12행 (대출\u2192금리\u2192월납\u2192추가상환\u2192이자\u2192절약\u2192완납일)",
                " | ".join([page.inner_text("#lPay"), page.inner_text("#lExtraTotal"), page.inner_text("#lSaved"), page.inner_text("#lDate")]))
            log(page.inner_text("#coBaseInt") == "$408,142"
                and page.inner_text("#coBaseSub") == "360 payments of $2,022.62 \u00b7 30 yr \u00b7 P&I only"
                and page.inner_text("#coExtraInt") == "$258,076"
                and page.inner_text("#coExtraSub") == "248 payments \u00b7 $200/mo + $5,000 in month 12 + $1,200 every 12th month \u00b7 paid off Aug 2047",
                "mortgage: callout 원금리 $408,142 \u00b7 추가상환 이자 $258,076",
                page.inner_text("#coBaseSub") + " | " + page.inner_text("#coExtraSub"))
            log(page.evaluate("document.getElementById('warn').hidden") is True and page.inner_text("#warn") == "",
                "mortgage: 기본 경고 없음", page.inner_text("#warn")[:80])
            src_txt = page.inner_text("#sources")
            log("Sources & last checked: 20 December 2026" in src_txt and "CFPB" in src_txt
                and "prepayment penalty" in src_txt and "Publication 936" in src_txt and "$750,000" in src_txt,
                "mortgage: 공식 출처/기준일 2026-12-20 표기 (CFPB \u00b7 IRS Pub. 936 \u00b7 $750,000)", src_txt[:140])
            log(page.locator("#extraBody tr").count() == 5 and page.locator("#extraBody tr.here").count() == 1
                and page.inner_text("#extraBody tr.here").startswith("$200 / mo")
                and "Aug 2047 \u00b7 248 mo" in page.inner_text("#extraBody tr.here")
                and "112 mo" in page.inner_text("#extraBody tr.here")
                and "$150,067" in page.inner_text("#extraBody tr.here")
                and "196 mo" in page.inner_text("#extraBody tr:last-child")
                and "$210,733" in page.inner_text("#extraBody tr:last-child"),
                "mortgage: 월 추가상환 사다리 5행 \u00b7 $200 하이라이트 \u00b7 $500 \u2192 196 mo",
                page.inner_text("#extraBody tr.here").replace("\n", " | ")[:130])
            log(page.locator("#rateBody tr").count() == 5 and page.locator("#rateBody tr.here").count() == 1
                and page.inner_text("#rateBody tr.here").startswith("6.5%")
                and "$2,022.62" in page.inner_text("#rateBody tr.here")
                and "$408,142" in page.inner_text("#rateBody tr.here")
                and "$258,076" in page.inner_text("#rateBody tr.here")
                and "$150,067" in page.inner_text("#rateBody tr.here")
                and page.inner_text("#rateBody tr:first-child").startswith("5.5%")
                and "$1,816.92" in page.inner_text("#rateBody tr:first-child"),
                "mortgage: 금리 사다리 5행 (5.5\u20137.5%) \u00b7 6.5% 하이라이트",
                page.inner_text("#rateBody tr.here").replace("\n", " | ")[:130])
            log(page.locator("#schedBody tr").count() == 248
                and page.locator("#schedBody tr.hit").count() == 20
                and norm(page.inner_text("#schedBody tr:first-child")).startswith("1 Jan 2027 $2,222.62 $489.28 $1,733.33 $200.00 $319,510.72")
                and norm(page.inner_text("#schedBody tr:nth-child(12)")).startswith("12 Dec 2027 $8,422.62 $6,719.24 $1,703.38 $6,400.00 $307,750.47")
                and norm(page.inner_text("#schedBody tr:last-child")) == "248 Aug 2047 $89.01 $88.53 $0.48 \u2014 $0.00",
                "mortgage: 월별 스케줄 248행 \u00b7 hit 20행(12의 배수) \u00b7 1\u00b7 12\u00b7 248행 값",
                page.inner_text("#schedBody tr:nth-child(12)").replace("\n", " | ")[:120])
            check_cta_common(page, "mortgage", "kit-55", 9, "5,631", "14-page PDF playbook", "11.90", "9.52",
                             "etsy.com/listing/4644030847", "ko-fi.com/s/3afc6f9dbb", "payhip.com/b/bHxUR", "kits.html#kit-55-finance")
            cta_after = page.evaluate("""() => {
                const r = document.querySelector('#result');
                const c = document.querySelector('#resCta');
                const big = document.querySelector('#saveBig');
                return !!(r && c && r.contains(c) && (big.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING));
            }""")
            log(cta_after, "mortgage: CTA가 결과 big number 직하에 위치", "")

            hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            missing = [h for h in hrefs if h.startswith("./") and h.endswith(".html") and "#" not in h
                       and not os.path.exists(os.path.join(ROOT, h[2:]))]
            log(len(missing) == 0, "mortgage: 내부 링크 무결성", str(missing))
            log(any("kits.html#kit-56-bookkeeping" in h for h in hrefs)
                and any("llc-vs-scorp-tax-savings-calculator.html" in h for h in hrefs)
                and any("etsy.com/listing/4644025326" in h for h in hrefs)
                and any("payhip.com/b/R4OFL" in h for h in hrefs)
                and any("ko-fi.com/s/2f98a63a18" in h for h in hrefs),
                "mortgage: N\u00b056 크로스 CTA 카드 + 17호 계산기 링크", "")
            body_txt = page.inner_text("body")
            log("Fifteen working calculators" not in body_txt and len(page.query_selector_all("img")) >= 1,
                "mortgage: 본문에 미완성 숫자/\ud50c\ub808\uc774\uc2a4\ud640\ub354 \uc5c6\uc74c", "")

            # JS vs Python — 9 cases
            for i, c in enumerate(MORT_CASES):
                js = page.evaluate("(i) => window.KoraKitMortgagePayoff.calculateMortgage(i)", c)
                ref = mortgage_ref(c)
                ok = (close(js["rate"], ref["rate"], 1e-9) and close(js["term"], ref["term"], 1e-9)
                      and close(js["base"]["payment"], ref["base"]["payment"], 0.011)
                      and js["base"]["months"] == ref["base"]["months"]
                      and close(js["base"]["totalInterest"], ref["base"]["totalInterest"], 0.011)
                      and close(js["base"]["totalPaid"], ref["base"]["totalPaid"], 0.011)
                      and js["extra"]["months"] == ref["extra"]["months"]
                      and close(js["extra"]["payment"], ref["extra"]["payment"], 0.011)
                      and close(js["extra"]["totalInterest"], ref["extra"]["totalInterest"], 0.011)
                      and close(js["extra"]["totalPaid"], ref["extra"]["totalPaid"], 0.011)
                      and close(js["extra"]["totalExtra"], ref["extra"]["totalExtra"], 0.011)
                      and close(js["interestSaved"], ref["interestSaved"], 0.011)
                      and js["monthsSaved"] == ref["monthsSaved"]
                      and bool(js["extra"]["lumpIgnored"]) == ref["extra"]["lumpIgnored"]
                      and bool(js["extra"]["lumpsApplied"]) == ref["extra"]["lumpsApplied"])
                log(ok, f"mortgage: 계산 대조 케이스 {i + 1} (loan ${c['loan']:,} \u00b7 {c['rate']}% \u00b7 {c['term']}yr \u00b7 +${c['extraMonthly']}/mo)",
                    f"js saved {js['interestSaved']} months {js['monthsSaved']} vs ref {ref['interestSaved']} {ref['monthsSaved']}")

            # UI: change rate to 5.5
            page.fill("#rate", "5.5")
            page.wait_for_timeout(150)
            r55 = mortgage_ref(dict(MORT_DEFAULT, rate=5.5))
            log(page.inner_text("#saveBig") == money0(r55["interestSaved"]) and page.inner_text("#cmpPayBase") == money2(r55["base"]["payment"]),
                "mortgage: 금리 5.5% \u2192 절약 이자\u00b7월납 갱신",
                " | ".join([page.inner_text("#saveBig"), page.inner_text("#cmpPayBase")]))
            page.fill("#rate", "6.5")
            page.wait_for_timeout(120)
            # UI: extraMonthly 500
            page.fill("#extraMonthly", "500")
            page.wait_for_timeout(150)
            r500 = mortgage_ref(dict(MORT_DEFAULT, extraMonthly=500))
            exp500date = date_label(2027, 0, r500["extra"]["months"] - 1)
            log(page.inner_text("#saveBig") == money0(r500["interestSaved"]) and page.inner_text("#rsTime") == span_text(r500["monthsSaved"])
                and page.inner_text("#rsDate") == exp500date,
                "mortgage: 월 추가상환 $500 \u2192 절약 " + money0(r500["interestSaved"]) + " \u00b7 " + span_text(r500["monthsSaved"]) + " \u00b7 " + exp500date,
                " | ".join([page.inner_text("#saveBig"), page.inner_text("#rsTime"), page.inner_text("#rsDate")]))
            page.fill("#extraMonthly", "200")
            page.wait_for_timeout(120)
            # UI: schedule view base
            page.select_option("#schedView", "base")
            page.wait_for_timeout(150)
            log(page.locator("#schedBody tr").count() == 360 and page.locator("#schedBody tr.hit").count() == 0
                and page.inner_text("#schedNote").startswith("360 rows")
                and norm(page.inner_text("#schedBody tr:first-child")).startswith("1 Jan 2027 $2,022.62 $289.28 $1,733.33 \u2014 $319,710.72"),
                "mortgage: 스케줄 원금리 전환 \u2192 360행 \u00b7 hit 0 \u00b7 첫 행 $2,022.62",
                page.inner_text("#schedBody tr:first-child").replace("\n", " | ")[:120])
            page.select_option("#schedView", "extra")
            page.wait_for_timeout(150)
            # UI: startMonth change
            page.fill("#startMonth", "2028-03")
            page.wait_for_timeout(150)
            log(page.inner_text("#rsDate") == "Oct 2048" and page.inner_text("#cmpDateBase") == "Feb 2058",
                "mortgage: 첫 납부월 2028-03 \u2192 완납 Oct 2048 \u00b7 원금리 완납 Feb 2058",
                page.inner_text("#rsDate") + " | " + page.inner_text("#cmpDateBase"))
            page.fill("#startMonth", "2027-01")
            page.wait_for_timeout(120)
            # UI: lump month late → ignored warning
            page.fill("#lumpMonth", "300")
            page.wait_for_timeout(150)
            rl = mortgage_ref(dict(MORT_DEFAULT, lumpMonth=300))
            log(page.inner_text("#saveBig") == money0(rl["interestSaved"])
                and "falls after the loan is already paid off" in page.inner_text("#warn")
                and page.inner_text("#lLumpSub") == "applied in month 300 \u00b7 Dec 2051",
                "mortgage: 일시상환 월 300(완납 후) \u2192 미적용 경고 \u00b7 절약 $136,843",
                page.inner_text("#saveBig") + " | " + page.inner_text("#warn")[:100])
            page.fill("#lumpMonth", "12")
            page.wait_for_timeout(120)
            # UI: rate 0
            page.fill("#rate", "0")
            page.wait_for_timeout(150)
            r0 = mortgage_ref(dict(MORT_DEFAULT, rate=0))
            log(page.inner_text("#saveBig") == "$0" and page.inner_text("#rsTime") == span_text(r0["monthsSaved"])
                and "0% interest" in page.inner_text("#warn")
                and page.inner_text("#cmpPayBase") == money2(r0["base"]["payment"]),
                "mortgage: 금리 0% \u2192 이자 절약 $0 \u00b7 7 yr 10 mo \u00b7 0% 경고",
                " | ".join([page.inner_text("#saveBig"), page.inner_text("#rsTime"), page.inner_text("#warn")[:90]]))
            page.fill("#rate", "6.5")
            page.wait_for_timeout(120)
            # UI: huge lump → paid off early warning
            page.fill("#lumpSum", "500000")
            page.wait_for_timeout(150)
            log(page.inner_text("#rsTime") == "29 yr" and "more than the $320,000 loan balance" in page.inner_text("#warn")
                and page.locator("#schedBody tr").count() == 12,
                "mortgage: 일시상환 $500,000 \u2192 12개월 완납 \u00b7 초과 경고",
                " | ".join([page.inner_text("#rsTime"), page.inner_text("#warn")[:100]]))
            page.fill("#lumpSum", "5000")
            page.wait_for_timeout(120)
            # UI: loan 0 → invalid
            page.fill("#loan", "0")
            page.wait_for_timeout(150)
            log(page.inner_text("#saveBig") == "$0" and "Enter a loan amount" in page.inner_text("#warn")
                and "enter a loan amount" in page.inner_text("#saveLab")
                and page.inner_text("#rsDate") == "Jan 2027",
                "mortgage: 대출 0 \u2192 $0 \u00b7 입력 경고", page.inner_text("#warn")[:90])
            page.click(".presets button[data-preset='typical']")
            page.wait_for_timeout(150)
            log(page.input_value("#loan") == "320000" and page.inner_text("#saveBig") == "$150,067"
                and page.evaluate("document.getElementById('warn').hidden") is True,
                "mortgage: 프리셋 typical 복귀 \u2192 $150,067", page.inner_text("#saveBig"))
            page.click(".presets button[data-preset='fivehundred']")
            page.wait_for_timeout(150)
            rf = mortgage_ref(dict(MORT_DEFAULT, extraMonthly=500, lumpSum=0, extraAnnual=0))
            log(page.input_value("#extraMonthly") == "500" and page.input_value("#lumpSum") == "0"
                and page.inner_text("#saveBig") == money0(rf["interestSaved"]) and page.inner_text("#rsTime") == "12 yr",
                "mortgage: 프리셋 $500/mo \u2192 $185,552 \u00b7 12 yr", page.inner_text("#saveBig"))
            page.click(".presets button[data-preset='annual']")
            page.wait_for_timeout(150)
            ra = mortgage_ref(dict(MORT_DEFAULT, extraMonthly=0, lumpSum=0, extraAnnual=2400))
            log(page.inner_text("#saveBig") == money0(ra["interestSaved"]) and page.inner_text("#rsTime") == "6 yr 5 mo"
                and page.inner_text("#rsDate") == "Jul 2050",
                "mortgage: 프리셋 연 $2,400 \u2192 $101,552 \u00b7 6 yr 5 mo \u00b7 Jul 2050",
                " | ".join([page.inner_text("#saveBig"), page.inner_text("#rsTime"), page.inner_text("#rsDate")]))
            page.click(".presets button[data-preset='fifteen']")
            page.wait_for_timeout(150)
            log(page.input_value("#term") == "15" and page.inner_text("#saveBig") == "$0"
                and "No extra payment entered" in page.inner_text("#warn")
                and page.inner_text("#cmpIntBase") == "$181,757.84"
                and page.inner_text("#rsTime") == "0 mo",
                "mortgage: 프리셋 15년 원금리 \u2192 $0 절약 \u00b7 추가상환 없음 경고 \u00b7 이자 $181,757.84",
                " | ".join([page.inner_text("#saveBig"), page.inner_text("#warn")[:90]]))
            page.click(".presets button[data-preset='typical']")
            page.wait_for_timeout(150)

            no_overlap(page, "mortgage")
            page.screenshot(path=os.path.join(SHOTS, "calc_mortgage_desktop.png"), full_page=True)
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "mortgage: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.close()

            # mobile 390
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + NEW16, wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "mortgage: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "mortgage: 모바일 콘솔 에러 0", str(merr[:2]))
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
                "mortgage: 모바일 세로 스택 \u00b7 배지\u00b7가격\u00b7신뢰배지 화면 폭 안",
                json.dumps({k: round(v) for k, v in mi.items()}))
            no_overlap(mp, "mortgage-mobile")
            mp.screenshot(path=os.path.join(SHOTS, "calc_mortgage_mobile.png"), full_page=True)
            mp.close()

            # ============================================================ 17호 — LLC vs S-Corp
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + NEW17, wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "scorp: 콘솔 에러 0", str(errors[:2]))
            check_jsonld(page, "llc-vs-scorp-tax-savings-calculator", "LLC vs S-Corp")

            s0 = scorp_ref(SCORP_DEFAULT)
            log(page.inner_text("#saveBig") == money0(s0["savings"]) == "$8,489"
                and page.inner_text("#saveLab") == "net annual savings from an S-Corp \u00b7 after $2,500 of running costs \u00b7 sole prop $54,419 (30.2%) vs S-Corp $45,930 (25.5%)",
                "scorp: 기본값 절세 $8,489 \u00b7 30.2% \u2192 25.5%", page.inner_text("#saveBig") + " | " + page.inner_text("#saveLab"))
            log(page.inner_text("#rsSole") == "$54,419"
                and page.inner_text("#rsSoleSub") == "SE $25,433 + federal $21,625 + state $7,360 \u00b7 30.2% of profit"
                and page.inner_text("#rsScorp") == "$45,930"
                and page.inner_text("#rsScorpSub") == "payroll $10,710 + federal $25,146 + state $7,574 + costs $2,500 \u00b7 25.5%"
                and page.inner_text("#rsBe") == "$110,164"
                and page.inner_text("#rsBeSub") == "with a $70,000 salary, below this the S-Corp costs more than it saves",
                "scorp: stat sole $54,419 \u00b7 S-Corp $45,930 \u00b7 손익분기 $110,164",
                " | ".join([page.inner_text("#rsSole"), page.inner_text("#rsScorp"), page.inner_text("#rsBe")]))
            log(page.inner_text("#cmpProfit") == "$180,000"
                and page.inner_text("#cSalary0") == "$0" and page.inner_text("#cSalary1") == "$70,000"
                and page.inner_text("#cDist0") == "\u2014" and page.inner_text("#cDist1") == "$110,000"
                and page.inner_text("#cEmp0") == "$25,433" and page.inner_text("#cEmp1") == "$10,710"
                and page.inner_text("#cQbi0") == "$30,237" and page.inner_text("#cQbi1") == "$20,429"
                and page.inner_text("#cFed0") == "$21,625" and page.inner_text("#cFed1") == "$25,146"
                and page.inner_text("#cState0") == "$7,360" and page.inner_text("#cState1") == "$7,574"
                and page.inner_text("#cAdmin0") == "$0" and page.inner_text("#cAdmin1") == "$2,500"
                and page.inner_text("#cTotal0") == "$54,419" and page.inner_text("#cTotal1") == "$45,930"
                and page.inner_text("#cRate0") == "30.2%" and page.inner_text("#cRate1") == "25.5%"
                and page.inner_text("#cAfter0") == "$125,581" and page.inner_text("#cAfter1") == "$134,070"
                and page.inner_text("#cSave") == "+$8,489",
                "scorp: 비교표 11행 (급여\u2192배당\u2192SE/급여세\u2192QBI\u2192연방\u2192주\u2192비용\u2192총액\u2192실효\u2192세후\u2192절세 +$8,489)",
                " | ".join([page.inner_text("#cEmp0"), page.inner_text("#cEmp1"), page.inner_text("#cQbi0"), page.inner_text("#cQbi1"), page.inner_text("#cSave")]))
            log(page.inner_text("#lSoleProfit") == "$180,000" and page.inner_text("#lSoleBase") == "$166,230"
                and page.inner_text("#lSoleSe") == "$25,433" and page.inner_text("#lSoleHalf") == "\u2212$12,717"
                and page.inner_text("#lSoleAgi") == "$167,283" and page.inner_text("#lSoleStd") == "\u2212$16,100"
                and page.inner_text("#lSoleBefore") == "$151,183" and page.inner_text("#lSoleQbi") == "\u2212$30,237"
                and page.inner_text("#lSoleTaxable") == "$120,947" and page.inner_text("#lSoleFed") == "$21,625"
                and page.inner_text("#lSoleState") == "$7,360" and page.inner_text("#lSoleStateSub") == "4.4% \u00d7 $167,283"
                and page.inner_text("#lSoleTotal") == "$54,419" and page.inner_text("#lSoleRateSub") == "30.2% of net profit"
                and page.inner_text("#lSoleAfter") == "$125,581"
                and page.inner_text("#lSoleFedSub") == "2026 single brackets \u2014 top bracket 24%",
                "scorp: sole prop 원장 14행 (기준 92.35% \u2192 SE $25,433 \u2192 QBI $30,237 \u2192 연방 $21,625 \u2192 총 $54,419)",
                " | ".join([page.inner_text("#lSoleSe"), page.inner_text("#lSoleQbi"), page.inner_text("#lSoleTotal")]))
            log(page.inner_text("#lScorpSalary") == "$70,000" and page.inner_text("#lScorpPay") == "$10,710"
                and page.inner_text("#lScorpErHalf") == "\u2212$5,355" and page.inner_text("#lScorpAdmin") == "\u2212$2,500"
                and page.inner_text("#lScorpK1") == "$102,145" and page.inner_text("#lScorpAgi") == "$172,145"
                and page.inner_text("#lScorpBefore") == "$156,045" and page.inner_text("#lScorpQbi") == "\u2212$20,429"
                and page.inner_text("#lScorpTaxable") == "$135,616" and page.inner_text("#lScorpFed") == "$25,146"
                and page.inner_text("#lScorpState") == "$7,574" and page.inner_text("#lScorpStateSub") == "4.4% \u00d7 $172,145 (wages + K-1)"
                and page.inner_text("#lScorpTotal") == "$45,930" and page.inner_text("#lScorpRateSub") == "25.5% of net profit"
                and page.inner_text("#lScorpAfter") == "$134,070",
                "scorp: S-Corp 원장 15행 (급여 $70,000 \u2192 급여세 $10,710 \u2192 K-1 $102,145 \u2192 QBI $20,429 \u2192 총 $45,930)",
                " | ".join([page.inner_text("#lScorpPay"), page.inner_text("#lScorpK1"), page.inner_text("#lScorpQbi"), page.inner_text("#lScorpTotal")]))
            log(page.inner_text("#coBeSalary") == "$70,000" and page.inner_text("#coBeBig") == "$110,164"
                and "you are $69,836 above it" in page.inner_text("#coBeSub")
                and page.inner_text("#coEmpBig") == "$14,723"
                and page.inner_text("#coEmpSub") == "SE tax $25,433 \u2192 payroll tax $10,710 \u00b7 less QBI adds $3,521 federal + $214 state tax and $2,500 of costs \u2192 +$8,489 net",
                "scorp: callout 손익분기 $110,164 \u00b7 고용세 절감 $14,723 \u2192 순 $8,489",
                page.inner_text("#coBeSub") + " | " + page.inner_text("#coEmpSub"))
            log(page.evaluate("document.getElementById('warn').hidden") is True and page.inner_text("#warn") == "",
                "scorp: 기본 경고 없음", page.inner_text("#warn")[:80])
            src_txt = page.inner_text("#sources")
            log("Sources & last checked: 20 December 2026" in src_txt and "Schedule SE" in src_txt
                and "1120-S" in src_txt and "FS-2008-25" in src_txt and "199A" in src_txt
                and "Form 2553" in src_txt and "Form 8995" in src_txt,
                "scorp: 공식 출처/기준일 2026-12-20 표기 (Schedule SE \u00b7 1120-S \u00b7 FS-2008-25 \u00b7 199A \u00b7 2553 \u00b7 8995)",
                src_txt[:140])
            log(page.locator("#salaryBody tr").count() == 7 and page.locator("#salaryBody tr.here").count() == 1
                and page.inner_text("#salaryBody tr.here").startswith("$70,000 salary")
                and "$110,000" in page.inner_text("#salaryBody tr.here")
                and "$10,710" in page.inner_text("#salaryBody tr.here")
                and page.inner_text("#salaryBody tr:last-child").startswith("$126,000 salary")
                and "\u2212$1,756" in page.inner_text("#salaryBody tr:last-child"),
                "scorp: 급여 사다리 7행 (20\u201370% + 현재 $70,000) \u00b7 $126,000 \u2192 \u2212$1,756",
                page.inner_text("#salaryBody tr.here").replace("\n", " | ")[:120])
            log(page.locator("#profitBody tr").count() == 7 and page.locator("#profitBody tr.here").count() == 1
                and page.inner_text("#profitBody tr.here").startswith("$180,000")
                and "+$8,489" in page.inner_text("#profitBody tr.here")
                and page.inner_text("#profitBody tr:first-child").startswith("$75,000")
                and "\u2212$3,545" in page.inner_text("#profitBody tr:first-child"),
                "scorp: 이익 사다리 7행 \u00b7 $75,000 \u2192 \u2212$3,545 \u00b7 $180,000 \u2192 +$8,489",
                page.inner_text("#profitBody tr:first-child").replace("\n", " | ")[:110] + " || " + page.inner_text("#profitBody tr.here").replace("\n", " | ")[:110])
            log(page.locator("#stateBody tr").count() == 6 and page.locator("#stateBody tr.here").count() == 1
                and page.inner_text("#stateBody tr.here").startswith("4.4%")
                and page.inner_text("#stateBody tr:first-child").startswith("0%")
                and "+$8,703" in page.inner_text("#stateBody tr:first-child"),
                "scorp: 주세율 사다리 6행 (0\u20139.3%) \u00b7 0% \u2192 +$8,703 \u00b7 4.4% 하이라이트",
                page.inner_text("#stateBody tr.here").replace("\n", " | ")[:110])
            check_cta_common(page, "scorp", "kit-56", 9, "3,880", "14-page PDF playbook", "12.90", "10.32",
                             "etsy.com/listing/4644025326", "ko-fi.com/s/2f98a63a18", "payhip.com/b/R4OFL", "kits.html#kit-56-bookkeeping")
            cta_after = page.evaluate("""() => {
                const r = document.querySelector('#result');
                const c = document.querySelector('#resCta');
                const big = document.querySelector('#saveBig');
                return !!(r && c && r.contains(c) && (big.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING));
            }""")
            log(cta_after, "scorp: CTA가 결과 big number 직하에 위치", "")

            hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            missing = [h for h in hrefs if h.startswith("./") and h.endswith(".html") and "#" not in h
                       and not os.path.exists(os.path.join(ROOT, h[2:]))]
            log(len(missing) == 0, "scorp: 내부 링크 무결성", str(missing))
            log(any("kits.html#kit-55-finance" in h for h in hrefs)
                and any("mortgage-extra-payment-payoff-calculator.html" in h for h in hrefs)
                and any("etsy.com/listing/4644030847" in h for h in hrefs)
                and any("payhip.com/b/bHxUR" in h for h in hrefs)
                and any("ko-fi.com/s/3afc6f9dbb" in h for h in hrefs),
                "scorp: N\u00b055 크로스 CTA 카드 + 16\ud638 \uacc4\uc0b0\uae30 \ub9c1\ud06c", "")
            body_txt = page.inner_text("body")
            log("Fifteen working calculators" not in body_txt and len(page.query_selector_all("img")) >= 1,
                "scorp: 본문에 미완성 숫자/\ud50c\ub808\uc774\uc2a4\ud640\ub354 \uc5c6\uc74c", "")

            # JS vs Python — 9 cases
            for i, c in enumerate(SCORP_CASES):
                js = page.evaluate("(i) => window.KoraKitScorp.calculateScorpCompare(i)", c)
                ref = scorp_ref(c)
                ok = (close(js["se"], ref["se"], 0.011) and close(js["halfSe"], ref["halfSe"], 0.011)
                      and close(js["qbi1"], ref["qbi1"], 0.011) and close(js["taxable1"], ref["taxable1"], 0.011)
                      and close(js["fed1"], ref["fed1"], 0.011) and close(js["state1"], ref["state1"], 0.011)
                      and close(js["total1"], ref["total1"], 0.011) and close(js["rate1"], ref["rate1"], 1e-9)
                      and close(js["after1"], ref["after1"], 0.011)
                      and close(js["payroll"], ref["payroll"], 0.011) and close(js["erHalf"], ref["erHalf"], 0.011)
                      and close(js["k1"], ref["k1"], 0.011) and close(js["qbi2"], ref["qbi2"], 0.011)
                      and close(js["taxable2"], ref["taxable2"], 0.011) and close(js["fed2"], ref["fed2"], 0.011)
                      and close(js["state2"], ref["state2"], 0.011) and close(js["total2"], ref["total2"], 0.011)
                      and close(js["rate2"], ref["rate2"], 1e-9) and close(js["after2"], ref["after2"], 0.011)
                      and close(js["savings"], ref["savings"], 0.011)
                      and close(js["W"], ref["W"], 0.011) and close(js["dist"], ref["dist"], 0.011)
                      and bool(js["salaryCapped"]) == ref["salaryCapped"]
                      and bool(js["seApplies"]) == ref["seApplies"])
                if ref["breakEven"] is None:
                    ok = ok and js["breakEven"] is None
                else:
                    ok = ok and close(js["breakEven"], ref["breakEven"], 0.011)
                log(ok, f"scorp: 계산 대조 케이스 {i + 1} (profit ${c['profit']:,} \u00b7 salary ${c['salary']:,} \u00b7 state {c['stateRate'] * 100:.2f}% \u00b7 {c['filing']})",
                    f"js savings {js['savings']} be {js['breakEven']} vs ref {ref['savings']} {ref['breakEven']}")

            # UI: salary 100,000 → savings 3,113? (compute via ref)
            page.fill("#salary", "100000")
            page.wait_for_timeout(150)
            s100 = scorp_ref(dict(SCORP_DEFAULT, salary=100000))
            log(page.inner_text("#saveBig") == money0(s100["savings"])
                and page.inner_text("#rsScorp") == money0(s100["total2"])
                and page.inner_text("#rsBe") == money0(s100["breakEven"]),
                "scorp: 급여 $100,000 \u2192 절세\u00b7S-Corp 총액\u00b7손익분기 갱신",
                " | ".join([page.inner_text("#saveBig"), page.inner_text("#rsScorp"), page.inner_text("#rsBe")]))
            page.fill("#salary", "70000")
            page.wait_for_timeout(120)
            # UI: state select California → stateRate 9.3
            page.select_option("#state", "CA")
            page.wait_for_timeout(150)
            sca = scorp_ref(dict(SCORP_DEFAULT, stateRate=0.093))
            log(page.input_value("#stateRate") == "9.3" and page.inner_text("#saveBig") == money0(sca["savings"])
                and page.inner_text("#rsSole") == money0(sca["total1"])
                and page.inner_text("#cState0") == money0(sca["state1"]),
                "scorp: 주 California 선택 \u2192 세율 9.3% 자동 \u00b7 총액 갱신",
                " | ".join([page.input_value("#stateRate"), page.inner_text("#saveBig"), page.inner_text("#rsSole")]))
            page.select_option("#state", "none")
            page.wait_for_timeout(150)
            sn = scorp_ref(dict(SCORP_DEFAULT, stateRate=0.0))
            log(page.input_value("#stateRate") == "0" and page.inner_text("#saveBig") == money0(sn["savings"]) == "$8,703"
                and "State rate is 0%" in page.inner_text("#warn"),
                "scorp: 무주세(0%) 선택 \u2192 절세 $8,703 \u00b7 0% 경고",
                page.inner_text("#saveBig") + " | " + page.inner_text("#warn")[:90])
            page.select_option("#state", "CO")
            page.wait_for_timeout(150)
            log(page.input_value("#stateRate") == "4.4" and page.inner_text("#saveBig") == "$8,489",
                "scorp: Colorado 복귀 \u2192 4.4% \u00b7 $8,489", page.inner_text("#saveBig"))
            # UI: salary 0 warning
            page.fill("#salary", "0")
            page.wait_for_timeout(150)
            s0w = scorp_ref(dict(SCORP_DEFAULT, salary=0))
            log(page.inner_text("#saveBig") == money0(s0w["savings"]) and "Reasonable salary is $0" in page.inner_text("#warn")
                and page.inner_text("#lScorpSalary") == "$0",
                "scorp: 급여 0 \u2192 절세 $20,522 \u00b7 합리적 급여 경고",
                page.inner_text("#saveBig") + " | " + page.inner_text("#warn")[:100])
            page.fill("#salary", "70000")
            page.wait_for_timeout(120)
            # UI: salary > profit → capped
            page.fill("#salary", "300000")
            page.wait_for_timeout(150)
            sc = scorp_ref(dict(SCORP_DEFAULT, salary=300000))
            log(page.input_value("#salary") == "300000" and page.inner_text("#lScorpSalary") == "$180,000"
                and "was capped at $180,000" in page.inner_text("#warn")
                and page.inner_text("#saveBig") == money0(abs(sc["savings"]))
                and page.evaluate("document.getElementById('saveBig').className") == "bignum neg"
                and page.inner_text("#cSave") == signed_money0(sc["savings"]),
                "scorp: 급여 $300,000 > 이익 \u2192 $180,000 cap \u00b7 S-Corp 손해(빨강) \u00b7 경고",
                page.inner_text("#saveBig") + " | " + page.inner_text("#warn")[:100])
            page.fill("#salary", "70000")
            page.wait_for_timeout(120)
            # UI: low salary (25% 미만) warning
            page.fill("#salary", "30000")
            page.wait_for_timeout(150)
            log("Salary is 16.7% of net profit" in page.inner_text("#warn")
                and "reclassify low wages" in page.inner_text("#warn"),
                "scorp: 급여 16.7% \u2192 저임금 재분류 경고", page.inner_text("#warn")[:120])
            page.fill("#salary", "70000")
            page.wait_for_timeout(120)
            # UI: profit 70,000 → negative savings + warning
            page.fill("#profit", "70000")
            page.wait_for_timeout(150)
            s70 = scorp_ref(dict(SCORP_DEFAULT, profit=70000))
            log(page.inner_text("#saveBig") == money0(abs(s70["savings"])) == "$4,017"
                and page.evaluate("document.getElementById('saveBig').className") == "bignum neg"
                and page.inner_text("#cSave") == "\u2212$4,017"
                and "costs $4,017 more a year" in page.inner_text("#warn")
                and "break-even is $110,164" in page.inner_text("#warn"),
                "scorp: 이익 $70,000(급여 $70,000) \u2192 S-Corp $4,017 손해 \u00b7 음수 경고 \u00b7 손익분기 $110,164",
                page.inner_text("#saveBig") + " | " + page.inner_text("#warn")[:120])
            page.fill("#profit", "180000")
            page.wait_for_timeout(120)
            # UI: profit under 400
            page.fill("#profit", "350")
            page.wait_for_timeout(150)
            log("Net profit is under $400" in page.inner_text("#warn")
                and page.inner_text("#lSoleSe") == "$0",
                "scorp: 이익 $350 \u2192 SE 세금 $0 \u00b7 $400 미만 경고", page.inner_text("#warn")[:110])
            page.fill("#profit", "180000")
            page.wait_for_timeout(120)
            # UI: filing mfj changes everything
            page.select_option("#filing", "mfj")
            page.wait_for_timeout(150)
            smfj = scorp_ref(dict(SCORP_DEFAULT, filing="mfj"))
            log(page.inner_text("#saveBig") == money0(smfj["savings"])
                and page.inner_text("#lSoleStd") == "\u2212$32,200"
                and "married filing jointly, 2026" in page.inner_text("#lSoleStdSub"),
                "scorp: MFJ 선택 \u2192 표준공제 $32,200 \u00b7 절세 갱신", page.inner_text("#saveBig") + " | " + page.inner_text("#lSoleStdSub"))
            page.select_option("#filing", "single")
            page.wait_for_timeout(120)
            # UI: other income in details
            page.click("details.adv summary")
            page.wait_for_timeout(120)
            log(page.evaluate("document.querySelector('details.adv').open") is True,
                "scorp: 기타 소득 고급 입력 펼침", "")
            page.fill("#otherIncome", "50000")
            page.wait_for_timeout(150)
            soth = scorp_ref(dict(SCORP_DEFAULT, otherIncome=50000))
            log(page.inner_text("#saveBig") == money0(soth["savings"])
                and "Other income $50,000" in page.inner_text("#warn"),
                "scorp: 기타 소득 $50,000 \u2192 절세 $4,374 \u00b7 경고", page.inner_text("#saveBig"))
            page.fill("#otherIncome", "0")
            page.wait_for_timeout(120)
            # presets
            page.click(".presets button[data-preset='toosmall']")
            page.wait_for_timeout(150)
            st = scorp_ref(dict(profit=70000, salary=50000, stateRate=0.044, adminCost=2500, filing="single", otherIncome=0))
            log(page.input_value("#profit") == "70000" and page.input_value("#state") == "CO"
                and page.inner_text("#saveBig") == money0(abs(st["savings"])) == "$880"
                and page.evaluate("document.getElementById('saveBig').className") == "bignum neg",
                "scorp: 프리셋 Too small \u2192 \u2212$880 (빨강)", page.inner_text("#saveBig"))
            page.click(".presets button[data-preset='agency']")
            page.wait_for_timeout(150)
            sag = scorp_ref(dict(profit=300000, salary=100000, stateRate=0.06, adminCost=3000, filing="single", otherIncome=0))
            log(page.input_value("#state") == "NY" and page.input_value("#stateRate") == "6"
                and page.inner_text("#saveBig") == money0(sag["savings"]) == "$6,308"
                and page.inner_text("#rsBe") == money0(sag["breakEven"]),
                "scorp: 프리셋 Agency ($300k \u00b7 $100k \u00b7 NY 6%) \u2192 $6,308 \u00b7 손익분기 $159,007",
                " | ".join([page.inner_text("#saveBig"), page.inner_text("#rsBe")]))
            page.click(".presets button[data-preset='smaller']")
            page.wait_for_timeout(150)
            ssm = scorp_ref(dict(profit=120000, salary=60000, stateRate=0.0399, adminCost=2500, filing="single", otherIncome=0))
            log(page.input_value("#state") == "NC" and page.input_value("#stateRate") == "3.99"
                and page.inner_text("#saveBig") == money0(ssm["savings"]) == "$3,044",
                "scorp: 프리셋 $120k/$60k/NC 3.99% \u2192 $3,044", page.inner_text("#saveBig"))
            page.click(".presets button[data-preset='consultant']")
            page.wait_for_timeout(150)
            log(page.input_value("#profit") == "180000" and page.inner_text("#saveBig") == "$8,489"
                and page.evaluate("document.getElementById('warn').hidden") is True,
                "scorp: 프리셋 Consultant 복귀 \u2192 $8,489 \u00b7 경고 없음", page.inner_text("#saveBig"))

            no_overlap(page, "scorp")
            page.screenshot(path=os.path.join(SHOTS, "calc_scorp_desktop.png"), full_page=True)
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "scorp: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.close()

            # mobile 390
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + NEW17, wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "scorp: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "scorp: 모바일 콘솔 에러 0", str(merr[:2]))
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
                "scorp: 모바일 세로 스택 \u00b7 배지\u00b7가격\u00b7신뢰배지 화면 폭 안",
                json.dumps({k: round(v) for k, v in mi.items()}))
            no_overlap(mp, "scorp-mobile")
            mp.screenshot(path=os.path.join(SHOTS, "calc_scorp_mobile.png"), full_page=True)
            mp.close()

            # ===================================================== expiry: after 2026-12-27 23:59 KST
            exp_ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            exp_ctx.add_init_script(SALE_END_JS)
            ep = exp_ctx.new_page()
            for nm in (NEW16, NEW17, NEW18, NEW19, NEW20, NEW21):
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
                return { title, desc, stats, freeHrefs, ft,
                         c55: Array.from(c55).map(a => a.getAttribute('href')),
                         c56: Array.from(c56).map(a => a.getAttribute('href')),
                         c43: Array.from(c43).map(a => a.getAttribute('href')),
                         c20: Array.from(c20).map(a => a.getAttribute('href')),
                         p55, p56,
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
            log(len(k["freeHrefs"]) == 21 and any(NEW16 in h for h in k["freeHrefs"]) and any(NEW17 in h for h in k["freeHrefs"]) and any(NEW18 in h for h in k["freeHrefs"]) and any(NEW19 in h for h in k["freeHrefs"]) and any(NEW20 in h for h in k["freeHrefs"]) and any(NEW21 in h for h in k["freeHrefs"]),
                "kits.html: 무료 계산기 카드 21개 (16\u00b721\ud638 \ud3ec\ud568)", str(len(k["freeHrefs"])))
            log("Twenty-one working calculators" in k["ft"] and "Nineteen working" not in k["ft"],
                "kits.html: Twenty-one working calculators 문구", "")
            log(len(k["c55"]) == 3 and k["c55"][0] == "./debt-snowball-avalanche-fire-calculator.html"
                and k["c55"][1] == "./" + NEW16 and k["c55"][2] == "./" + NEW19 and k["p55"].strip() == "$11.90",
                "kits.html: kit-55 카드 calc-link 3개 (9호 + 16호 + 19호) \u00b7 $11.90", str(k["c55"]))
            log(len(k["c43"]) == 3 and k["c43"][0] == "./import-tariff-landed-cost-calculator.html"
                and k["c43"][1] == "./" + NEW18 and k["c43"][2] == "./" + NEW21,
                "kits.html: kit-43 카드 calc-link 3개 (수입 계산기 + 18호 + 21호)", str(k["c43"]))
            log(len(k["c20"]) == 2 and k["c20"][0] == "./1099-tax-calculator.html"
                and k["c20"][1] == "./" + NEW20,
                "kits.html: kit-20 카드 calc-link 2개 (1099 계산기 + 20호)", str(k["c20"]))
            log(len(k["c56"]) == 2 and k["c56"][0] == "./small-business-quarterly-tax-calculator.html"
                and k["c56"][1] == "./" + NEW17 and k["p56"].strip() == "$12.90",
                "kits.html: kit-56 카드 calc-link 2개 (10호 + 17호) \u00b7 $12.90", str(k["c56"]))
            log(k["cards"] == 59 and k["count"].startswith("59"), "kits.html: 카드 59개 \u00b7 count 59", f"{k['cards']} / {k['count']}")
            body_txt = page.inner_text("body")
            stale = [s for s in ("15 Free Calculators", "15 free calculators", "Fifteen working calculators", "15 free interactive calculators",
                                 "14 Free Calculators", "Fourteen working calculators") if s in body_txt]
            log(len(stale) == 0, "kits.html: 구버전 14\u00b715\uc885 \ubb38\uad6c \uc794\uc874 0", str(stale))
            log(len(kerr) == 0, "kits.html: 데스크톱 콘솔 에러 0", str(kerr[:2]))
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "kits.html: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.screenshot(path=os.path.join(SHOTS, "kits_17_free_tools.png"), full_page=False)
            page.locator("#free-tools").screenshot(path=os.path.join(SHOTS, "kits_free_tools_17.png"))
            page.close()

            # sitemap
            page = ctx.new_page()
            page.goto(base + "sitemap.xml", wait_until="domcontentloaded")
            body = page.inner_text("body")
            log(NEW16 in body and NEW17 in body, "sitemap.xml: 16\u00b717\ud638 URL \ud3ec\ud568", "")
            _locs = page.evaluate("Array.from(document.querySelectorAll('loc')).map(l => l.textContent)")
            _root_calcs = len([u for u in _locs if u.endswith('-calculator.html') and '/states/' not in u and '/states-mortgage/' not in u and '/states-airbnb/' not in u and '/states-renovation/' not in u])
            log(_root_calcs == 21, "sitemap.xml: 루트 계산기 21종 URL (주별 51개는 /states/)", str(_root_calcs))
            page.close()

            # index.html
            page = ctx.new_page()
            page.goto(base + "index.html", wait_until="domcontentloaded")
            idx_hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(any(NEW16 in h for h in idx_hrefs) and any(NEW17 in h for h in idx_hrefs) and any(NEW18 in h for h in idx_hrefs) and any(NEW19 in h for h in idx_hrefs) and any(NEW20 in h for h in idx_hrefs) and any(NEW21 in h for h in idx_hrefs),
                "index.html: 16\u00b721\ud638 무료 계산기 한글 링크", "")
            page.close()

            # footers of all 17 calculators + adjacent inline recommendations
            page = ctx.new_page()
            for name in CALCS17:
                page.goto(base + name, wait_until="domcontentloaded")
                hrefs = page.evaluate("Array.from(document.querySelectorAll('footer a')).map(a => a.getAttribute('href'))")
                calc_links = [h for h in hrefs if h and h.endswith("-calculator.html")]
                has_new = any(NEW16 in h for h in hrefs) and any(NEW17 in h for h in hrefs) and any(NEW18 in h for h in hrefs) and any(NEW19 in h for h in hrefs) and any(NEW20 in h for h in hrefs) and any(NEW21 in h for h in hrefs)
                log(has_new and len(calc_links) >= 20, f"교차링크: {name} 푸터에 16\u00b721\ud638 \ud3ec\ud568 {len(calc_links)}\uc885", str(len(calc_links)))
                meta_txt = page.inner_text(".meta-row") if page.query_selector(".meta-row") else ""
                log("ALL 55 KITS" in meta_txt.upper(), f"All 55 kits 표기: {name}", meta_txt.replace("\n", " ")[:80])

            page.goto(base + "debt-snowball-avalanche-fire-calculator.html", wait_until="domcontentloaded")
            h = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(sum(1 for x in h if NEW16 in x) >= 2 and "Open the mortgage payoff calculator" in page.inner_text("body"),
                "인접 추천: debt-snowball 계산기 \u2192 16\ud638 무료 도구 카드 + 푸터 링크", str(sum(1 for x in h if NEW16 in x)))
            page.goto(base + "small-business-quarterly-tax-calculator.html", wait_until="domcontentloaded")
            h = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(sum(1 for x in h if NEW17 in x) >= 2 and "Open the LLC vs S-Corp calculator" in page.inner_text("body"),
                "인접 추천: small-business-quarterly-tax 계산기 \u2192 17\ud638 무료 도구 카드 + 푸터 링크", str(sum(1 for x in h if NEW17 in x)))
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
