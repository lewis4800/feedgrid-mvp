#!/usr/bin/env python3
"""KoraKit Lab 무료 계산기 9·10호 검증 — Playwright headless, 로컬 HTTP 서버 자체 기동.

실행:  python3 tools/test_calculators5.py
검증:
  - debt-snowball-avalanche-fire-calculator.html (9호) 콘솔 에러 0
  - small-business-quarterly-tax-calculator.html (10호) 콘솔 에러 0
  - 데스크톱 1440px · 모바일 390px 가로 넘침 없음(scrollWidth <= innerWidth)
  - 계산 함수를 JS에서 직접 호출해 파이썬 독립 계산과 대조 (9호 7케이스 · 10호 8케이스)
  - 기본값 표시, 프리셋 4종, UI 입력 변경 → 화면 숫자 갱신
  - 결과 큰 숫자 직하 CTA (N°55 / N°56 — ko-fi.com/korakitlab + kits.html#kit-*), 교차링크(푸터 10종) 확인
  - sitemap.xml 10종, kits.html 무료 계산기 카드 10개 + kit-55-finance / kit-56-bookkeeping 카드
  - 스크린샷 저장 (screenshots/calc_debt_*.png, calc_qtax_*.png) — git add 하지 않음
"""
import os
import sys
import threading
import functools
import http.server
import socketserver
from decimal import Decimal, ROUND_HALF_UP

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SHOTS = os.path.join(ROOT, "screenshots")
os.makedirs(SHOTS, exist_ok=True)


def r2(x):
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def money2(v):
    neg = v < 0
    return ("\u2212$" if neg else "$") + f"{r2(abs(v) + 1e-9):,.2f}"


def money0(v):
    neg = v < 0
    return ("\u2212$" if neg else "$") + f"{round(abs(v)):,}"


def pct1(v):
    return f"{v * 100:.1f}%"


# ---------------------------------------------------------------- debt + FIRE reference
def simulate(debts, extra, order_type):
    if not debts:
        return dict(months=None, interest=0.0, totalPaid=0.0, cleared=[], order=[])
    n = len(debts)
    bal = [d["balance"] for d in debts]
    minp = [d["minPay"] for d in debts]
    apr = [d["aprPct"] / 100.0 for d in debts]
    budget = sum(minp) + extra
    if order_type == "avalanche":
        order = sorted(range(n), key=lambda i: (-apr[i], bal[i]))
    else:
        order = sorted(range(n), key=lambda i: (bal[i], -apr[i]))
    cleared = [0] * n
    cum = 0.0
    paid = 0.0
    months = None
    for m in range(1, 1201):
        active = [bal[i] > 0.005 for i in range(n)]
        if not any(active):
            break
        surplus = max(0.0, budget - sum(minp[i] for i in range(n) if active[i]))
        first = next(i for i in order if active[i])
        mi = 0.0
        for i in range(n):
            if bal[i] > 0.005:
                it = r2(bal[i] * apr[i] / 12.0)
                pay = r2(min(bal[i] + it, minp[i] + (surplus if i == first else 0.0)))
                e = r2(bal[i] + it - pay)
                bal[i] = 0.0 if e < 0 else e
                mi += it
                paid += pay
                if bal[i] <= 0.005 and cleared[i] == 0:
                    cleared[i] = m
        cum += mi
        if all(b <= 0.005 for b in bal):
            months = m
            break
    return dict(months=months, interest=r2(cum), totalPaid=r2(paid), cleared=cleared, order=order)


def fire_projection(annual_spend, portfolio, contribution, age, ret=0.07, infl=0.025,
                    swr=0.04, cg=0.03, target_age=50):
    fi = annual_spend / swr if swr else 0.0
    progress = portfolio / fi if fi else 0.0
    p, c = portfolio, None
    ytf = None
    for y in range(0, 81):
        cc = contribution if y == 0 else float(Decimal(str(c * (1 + cg))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        growth = float(Decimal(str((p + cc) * ret)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        end = p + cc + growth
        tgt = annual_spend * ((1 + infl) ** y) / swr
        if end >= tgt:
            ytf = y
            break
        p, c = end, cc
    n = target_age - age
    gap = None
    need_m = None
    if n > 0 and swr > 0 and annual_spend > 0:
        fi_t = annual_spend * ((1 + infl) ** n) / swr
        if abs(ret - cg) < 1e-9:
            ann = (n + 1) * ((1 + ret) ** n)
        else:
            ann = ((1 + ret) ** (n + 1) - (1 + cg) ** (n + 1)) / (ret - cg)
        need_a = (fi_t - portfolio * ((1 + ret) ** (n + 1))) / ((1 + ret) * ann)
        need_m = need_a / 12.0
        gap = need_m - contribution / 12.0
    return dict(fi=fi, progress=progress, ytf=ytf, fi_age=(age + ytf) if ytf is not None else None,
                gap=gap, need_m=need_m)


def df_ref(inp):
    debts = inp["debts"]
    extra = inp["extra"]
    total = sum(d["balance"] for d in debts)
    mint = sum(d["minPay"] for d in debts)
    blend = sum(d["balance"] * (d["aprPct"] / 100.0) for d in debts) / total if total else 0.0
    intnow = sum(r2(d["balance"] * (d["aprPct"] / 100.0) / 12.0) for d in debts)
    snow = simulate(debts, extra, "snowball")
    aval = simulate(debts, extra, "avalanche")
    minonly = simulate(debts, 0.0, "avalanche")
    if snow["months"] is not None and aval["months"] is not None:
        saved = r2(snow["interest"] - aval["interest"])
        msaved = snow["months"] - aval["months"]
    else:
        saved = None
        msaved = None
    f = fire_projection(inp["annualSpend"], inp["portfolio"], inp["contribution"], inp["age"],
                        inp["ret"], inp["inflation"], inp["swr"], inp["contribGrowth"], inp["targetAge"])
    return dict(total=total, mint=mint, budget=mint + extra, blend=blend, intnow=intnow,
                snow=snow, aval=aval, minonly=minonly, saved=saved, msaved=msaved, fire=f)


RIVERA = [
    dict(name="Chase Sapphire", balance=6420, aprPct=24.99, minPay=172),
    dict(name="Target Circle Card", balance=2960, aprPct=27.99, minPay=89),
    dict(name="Auto Loan", balance=11850, aprPct=7.24, minPay=322),
    dict(name="Student Loan", balance=16300, aprPct=5.49, minPay=198),
    dict(name="Personal Loan", balance=4750, aprPct=13.50, minPay=148),
    dict(name="Medical Payment Plan", balance=1660, aprPct=0.0, minPay=60),
]
DF_BASE = dict(age=36, annualSpend=89442, portfolio=577260, contribution=37298,
               ret=0.07, inflation=0.025, swr=0.04, contribGrowth=0.03, targetAge=50)


def dfcase(debts, extra, **kw):
    d = dict(DF_BASE)
    d.update(kw)
    d["debts"] = debts
    d["extra"] = extra
    return d


DF_CASES = [
    dfcase(RIVERA, 400),
    dfcase([dict(balance=7400, aprPct=27.99, minPay=185), dict(balance=3200, aprPct=18.99, minPay=95)], 400,
           age=34, annualSpend=60000, portfolio=120000, contribution=24000),
    dfcase([dict(balance=11850, aprPct=5.49, minPay=198), dict(balance=16300, aprPct=7.24, minPay=322),
            dict(balance=4750, aprPct=13.50, minPay=148)], 300,
           age=28, annualSpend=52000, portfolio=65000, contribution=18000),
    dfcase(RIVERA, 0),
    dfcase([dict(balance=8500, aprPct=22.99, minPay=220)], 250,
           age=30, annualSpend=48000, portfolio=85000, contribution=12000, targetAge=45),
    dfcase([dict(balance=5000, aprPct=29.99, minPay=100), dict(balance=1000, aprPct=0.0, minPay=10)], 0),
    dfcase([dict(balance=20000, aprPct=6.5, minPay=380), dict(balance=12000, aprPct=24.99, minPay=300),
            dict(balance=3000, aprPct=21.99, minPay=75)], 500,
           age=41, annualSpend=70000, portfolio=250000, contribution=30000,
           ret=0.08, inflation=0.02, swr=0.035, contribGrowth=0.02, targetAge=55),
]


# ---------------------------------------------------------------- Schedule C tax reference
BRACKETS = {
    "single": dict(std=16100, th=[0, 12400, 50400, 105700, 201775, 256225, 640600],
                   rt=[0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37]),
    "mfs": dict(std=16100, th=[0, 12400, 50400, 105700, 201775, 256225, 640600],
                rt=[0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37]),
    "mfj": dict(std=32200, th=[0, 24800, 100800, 211400, 403550, 512450, 768700],
                rt=[0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37]),
    "hoh": dict(std=24150, th=[0, 17700, 67450, 105700, 201750, 256200, 640600],
                rt=[0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37]),
}


def itax(taxable, br):
    if taxable <= 0:
        return 0.0
    tax = 0.0
    for i, lo in enumerate(br["th"]):
        hi = br["th"][i + 1] if i + 1 < len(br["th"]) else float("inf")
        if taxable > lo:
            tax += (min(taxable, hi) - lo) * br["rt"][i]
    return tax


def tax_ref(profit, state_rate=0.04, paid=0.0, filing="single", other=0.0):
    br = BRACKETS[filing]
    base = profit * 0.9235
    se = 0.0
    if profit >= 400:
        se = r2(max(0.0, base * 0.153 - 0.124 * max(0.0, base - 184500) + 0.009 * max(0.0, base - 200000)))
    half = r2(se / 2.0)
    agi = profit + other - half
    before = max(0.0, agi - br["std"])
    qbi = r2(0.2 * min(max(0.0, profit - half), before))
    taxable = max(0.0, before - qbi)
    fed = r2(itax(taxable, br))
    state = r2(max(0.0, profit - half) * state_rate)
    total = r2(se + fed + state)
    balance = max(0.0, total - paid)
    return dict(base=r2(base), se=se, halfSe=half, agi=agi, qbi=qbi, taxable=taxable, fed=fed,
                state=state, total=total, quarter=r2(balance / 4.0), monthly=r2(total / 12.0),
                balance=balance, rate=(total / profit if profit else 0.0), after=r2(profit - total))


TAX_CASES = [
    dict(profit=114243, state_rate=0.04, paid=0, filing="single", other=0),
    dict(profit=114243, state_rate=0.0, paid=0, filing="mfj", other=0),
    dict(profit=95000, state_rate=0.05, paid=12000, filing="single", other=0),
    dict(profit=45000, state_rate=0.05, paid=4000, filing="single", other=0),
    dict(profit=250000, state_rate=0.06, paid=45000, filing="single", other=0),
    dict(profit=300, state_rate=0.05, paid=0, filing="single", other=0),
    dict(profit=114243, state_rate=0.04, paid=0, filing="single", other=30000),
    dict(profit=80000, state_rate=0.05, paid=10000, filing="hoh", other=15000),
]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    handler = functools.partial(Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, port


results = []


def log(ok, name, detail=""):
    results.append((ok, name, detail))
    print(("PASS " if ok else "FAIL ") + name + (" — " + detail if detail else ""))


def close(a, b, tol=0.02):
    try:
        return abs(float(a) - float(b)) <= tol
    except Exception:
        return False


CALCS = ["etsy-fee-calculator.html", "1099-tax-calculator.html", "airbnb-cohost-calculator.html",
         "homebuyer-cash-to-close-calculator.html", "import-tariff-landed-cost-calculator.html",
         "restaurant-food-cost-calculator.html", "saas-unit-economics-runway-calculator.html",
         "tiktok-shop-margin-calculator.html", "debt-snowball-avalanche-fire-calculator.html",
         "small-business-quarterly-tax-calculator.html"]


def main():
    srv, port = start_server()
    base = f"http://127.0.0.1:{port}/"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)

            # ============================================================ 9호 — debt snowball vs avalanche + FIRE
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + "debt-snowball-avalanche-fire-calculator.html", wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "debt: 콘솔 에러 0", str(errors[:2]))

            r0 = df_ref(DF_CASES[0])
            log(page.inner_text("#saveBig") == "$945.29", "debt: 기본값 avalanche 절감 $945.29", page.inner_text("#saveBig"))
            log(page.inner_text("#rsSnowMonths") == "39 mo" and page.inner_text("#rsAvalMonths") == "38 mo",
                "debt: 샘플 39개월 vs 38개월", page.inner_text("#rsSnowMonths") + " / " + page.inner_text("#rsAvalMonths"))
            log(page.inner_text("#rsSnowSub") == "$7,244.95 interest \u00b7 $51,184.95 paid", "debt: snowball 이자 $7,244.95",
                page.inner_text("#rsSnowSub"))
            log(page.inner_text("#rsAvalSub") == "$6,299.66 interest \u00b7 $50,239.66 paid", "debt: avalanche 이자 $6,299.66",
                page.inner_text("#rsAvalSub"))
            log(page.inner_text("#rsSaved") == "$945.29", "debt: 절감액 stat", page.inner_text("#rsSaved"))
            log(page.inner_text("#lBlend") == "10.99%" and page.inner_text("#lIntNow") == "$402.25",
                "debt: 혼합 APR 10.99% · 월 이자 $402.25", page.inner_text("#lBlend") + " " + page.inner_text("#lIntNow"))
            log(page.inner_text("#lMinOnly") == "59 mo \u00b7 $13,174.51", "debt: 최소납만 59개월 · $13,174.51", page.inner_text("#lMinOnly"))
            log(page.inner_text("#cmpSnowFirst") == "Medical Payment Plan \u00b7 mo 4" and page.inner_text("#cmpAvalFirst") == "Target Circle Card \u00b7 mo 7",
                "debt: 첫 상환 대상 (snowball Medical / avalanche Target)",
                page.inner_text("#cmpSnowFirst") + " | " + page.inner_text("#cmpAvalFirst"))
            log(page.inner_text("#fiBig") == "$2,236,050", "debt: FI 넘버 $2,236,050", page.inner_text("#fiBig"))
            log(page.inner_text("#rsProgress") == "25.8%", "debt: FIRE 진행률 25.8%", page.inner_text("#rsProgress"))
            log(page.inner_text("#rsYears") == "16 yrs \u00b7 age 52", "debt: 16년 → 52세", page.inner_text("#rsYears"))
            log(page.inner_text("#rsGap") == "+$956/mo", "debt: 목표 50세 갭 +$956/mo", page.inner_text("#rsGap"))
            log(page.inner_text("#fNeed") == "$4,064", "debt: 목표 나이 월 필요액 $4,064", page.inner_text("#fNeed"))
            log(page.inner_text("#fFiAgeSub") == "year 16: $3,325,998 vs the inflated $3,319,429 target",
                "debt: FI 도달 연도 값", page.inner_text("#fFiAgeSub"))

            # JS vs Python — 7 cases
            for i, c in enumerate(DF_CASES):
                js = page.evaluate("(i) => window.KoraKitDebtFire.calculateDebtFire(i)", c)
                ref = df_ref(c)
                ok = (js["snow"]["months"] == ref["snow"]["months"] and js["aval"]["months"] == ref["aval"]["months"]
                      and ((js["saved"] is None and ref["saved"] is None) or close(js["saved"], ref["saved"]))
                      and js["monthsSaved"] == ref["msaved"]
                      and close(js["totalDebt"], ref["total"])
                      and close(js["minTotal"], ref["mint"])
                      and close(js["monthlyInterest"], ref["intnow"], 0.011)
                      and close(js["blendedApr"], ref["blend"], 1e-9)
                      and close(js["fiNumber"], ref["fire"]["fi"], 0.01)
                      and close(js["progress"], ref["fire"]["progress"], 1e-9)
                      and js["yearsToFi"] == ref["fire"]["ytf"]
                      and js["fiAge"] == ref["fire"]["fi_age"]
                      and ((js["gapMonthly"] is None and ref["fire"]["gap"] is None)
                           or close(js["gapMonthly"], ref["fire"]["gap"], 0.02)))
                if ref["snow"]["months"] is not None:
                    ok = ok and (close(js["snow"]["interest"], ref["snow"]["interest"])
                                 and close(js["aval"]["interest"], ref["aval"]["interest"])
                                 and close(js["snow"]["totalPaid"], ref["snow"]["totalPaid"])
                                 and close(js["aval"]["totalPaid"], ref["aval"]["totalPaid"]))
                log(ok, f"debt: 계산 대조 케이스 {i + 1} (snow {js['snow']['months']} / aval {js['aval']['months']})",
                    f"js snow {js['snow']['months']} {js['snow']['interest']:.2f} aval {js['aval']['months']} {js['aval']['interest']:.2f} "
                    f"fi {js['fiNumber']:.0f} ytf {js['yearsToFi']} gap {js['gapMonthly']} vs ref "
                    f"{ref['snow']['months']} {ref['snow']['interest']:.2f} {ref['aval']['months']} {ref['aval']['interest']:.2f} "
                    f"{ref['fire']['fi']:.0f} {ref['fire']['ytf']} {ref['fire']['gap']}")

            # UI change: extra 400 -> 800 -> back
            page.fill("#extra", "800")
            page.wait_for_timeout(150)
            r1 = df_ref(dfcase(RIVERA, 800))
            log(page.inner_text("#saveBig") == money2(r1["saved"]) and page.inner_text("#rsSnowMonths") == "29 mo",
                "debt: extra $800 → 절감 갱신", page.inner_text("#saveBig") + " / " + page.inner_text("#rsSnowMonths"))
            page.fill("#extra", "100")
            page.wait_for_timeout(150)
            r2c = df_ref(dfcase(RIVERA, 100))
            log(page.inner_text("#saveBig") == money2(r2c["saved"]) and page.inner_text("#rsAvalMonths") == "51 mo",
                "debt: extra $100 → 절감 갱신", page.inner_text("#saveBig") + " / " + page.inner_text("#rsAvalMonths"))
            page.fill("#extra", "400")
            page.wait_for_timeout(120)
            log(page.inner_text("#saveBig") == "$945.29", "debt: extra $400 복귀", page.inner_text("#saveBig"))

            # UI change: APR on Target 27.99 -> 1.99 makes avalanche order flip
            page.fill("#d2-apr", "1.99")
            page.wait_for_timeout(150)
            ch = []
            for i in range(6):
                ch.append(dict(name=RIVERA[i]["name"], balance=RIVERA[i]["balance"],
                               aprPct=(1.99 if i == 1 else RIVERA[i]["aprPct"]), minPay=RIVERA[i]["minPay"]))
            rc = df_ref(dfcase(ch, 400))
            log(page.inner_text("#saveBig") == money2(rc["saved"]),
                "debt: Target APR 1.99% → 절감 재계산", page.inner_text("#saveBig") + " vs " + money2(rc["saved"]))
            page.fill("#d2-apr", "27.99")
            page.wait_for_timeout(120)
            log(page.inner_text("#saveBig") == "$945.29", "debt: Target APR 27.99 복귀", page.inner_text("#saveBig"))

            # UI change: annual spending 100,000 -> FI number 2,500,000
            page.fill("#spend", "100000")
            page.wait_for_timeout(150)
            log(page.inner_text("#fiBig") == "$2,500,000" and page.inner_text("#rsProgress") == "23.1%",
                "debt: 지출 $100,000 → FI 넘버 $2,500,000 · 23.1%",
                page.inner_text("#fiBig") + " " + page.inner_text("#rsProgress"))
            page.fill("#spend", "89442")
            page.wait_for_timeout(120)
            log(page.inner_text("#fiBig") == "$2,236,050", "debt: 지출 복귀", page.inner_text("#fiBig"))

            # presets
            page.click(".presets button[data-preset='cards']")
            page.wait_for_timeout(150)
            pc = df_ref(dfcase([dict(balance=7400, aprPct=27.99, minPay=185), dict(balance=3200, aprPct=18.99, minPay=95)], 400,
                               age=34, annualSpend=60000, portfolio=120000, contribution=24000))
            log(page.inner_text("#saveBig") == money2(pc["saved"]) and pc["saved"] > 0,
                "debt: 프리셋 two cards → 절감 갱신", page.inner_text("#saveBig") + " vs " + money2(pc["saved"]))
            page.click(".presets button[data-preset='student']")
            page.wait_for_timeout(150)
            ps = df_ref(dfcase([dict(balance=11850, aprPct=5.49, minPay=198), dict(balance=16300, aprPct=7.24, minPay=322),
                                dict(balance=4750, aprPct=13.50, minPay=148)], 300,
                               age=28, annualSpend=52000, portfolio=65000, contribution=18000))
            log(page.inner_text("#saveBig") == money2(ps["saved"]) and page.inner_text("#rsSnowMonths") == "39 mo",
                "debt: 프리셋 student → 절감 갱신", page.inner_text("#saveBig") + " vs " + money2(ps["saved"]))
            page.click(".presets button[data-preset='noextra']")
            page.wait_for_timeout(150)
            log(page.inner_text("#saveBig") == "$0.00" and page.inner_text("#rsSnowMonths") == "59 mo"
                and page.inner_text("#rsAvalMonths") == "59 mo",
                "debt: 프리셋 no extra → 동률 59개월 $0.00",
                page.inner_text("#saveBig") + " " + page.inner_text("#rsSnowMonths"))
            page.click(".presets button[data-preset='rivera']")
            page.wait_for_timeout(150)
            log(page.inner_text("#saveBig") == "$945.29" and page.input_value("#extra") == "400",
                "debt: 프리셋 Rivera 복귀", page.inner_text("#saveBig"))

            # ladders
            log(page.evaluate("document.querySelectorAll('#extraBody tr').length") == 7, "debt: 추가상환 사다리 7행",
                str(page.evaluate("document.querySelectorAll('#extraBody tr').length")))
            log(page.evaluate("document.querySelectorAll('#extraBody tr.here').length") == 1, "debt: 추가상환 현재 행 표시", "")
            log(page.evaluate("document.querySelectorAll('#orderSnow tr').length") == 6, "debt: snowball 순서 6행",
                str(page.evaluate("document.querySelectorAll('#orderSnow tr').length")))
            first_snow = page.inner_text("#orderSnow tr:first-child")
            first_aval = page.inner_text("#orderAval tr:first-child")
            log("Medical Payment Plan" in first_snow and "Target Circle Card" in first_aval,
                "debt: 순서표 첫 행 = 최소잔액(Medical) / 최고금리(Target)", first_snow + " | " + first_aval)
            log(page.evaluate("document.querySelectorAll('#spendBody tr').length") == 5, "debt: 지출 사다리 5행", "")
            here_spend = page.inner_text("#spendBody tr.here")
            log("current" in here_spend and "$2,236,050" in here_spend, "debt: 지출 사다리 현재 행", here_spend)

            # minimum below interest and no extra → never pays off
            page.fill("#extra", "0")
            page.fill("#d1-min", "100")
            page.fill("#d2-min", "0")
            page.fill("#d3-min", "0")
            page.fill("#d4-min", "0")
            page.fill("#d5-min", "0")
            page.fill("#d6-min", "0")
            page.wait_for_timeout(200)
            warn_txt = page.inner_text("#warn")
            log(page.inner_text("#saveBig") == "\u2014" and "never reaches zero" in warn_txt
                and page.inner_text("#cmpSnowInt") == "\u2014",
                "debt: 최소납 < 이자(추가상환 0) → 100년 내 미상환 경고", page.inner_text("#saveBig") + " | " + warn_txt[:110])
            page.click(".presets button[data-preset='rivera']")
            page.wait_for_timeout(150)
            log(page.inner_text("#saveBig") == "$945.29" and page.inner_text("#cmpSnowInt") == "$7,244.95",
                "debt: Rivera 복귀 (금액 표시 정상)", page.inner_text("#saveBig"))

            # CTA placement and links
            rc_links = page.evaluate("Array.from(document.querySelectorAll('#resCta a')).map(a => a.getAttribute('href'))")
            log(any("ko-fi.com/s/3afc6f9dbb" in h for h in rc_links) and any("kits.html#kit-55-finance" in h for h in rc_links),
                "debt: 결과 직하 CTA (N°55 Ko-fi 실링크 + hub anchor)", str(rc_links))
            all_hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(any("kits.html#kit-55-finance" in h for h in all_hrefs) and any("kits.html#kit-56-bookkeeping" in h for h in all_hrefs)
                and any("small-business-quarterly-tax-calculator.html" in h for h in all_hrefs),
                "debt: N°55·N°56 카드 앵커 + 10호 계산기 교차링크", "")
            cta_after = page.evaluate("""() => {
                const r = document.querySelector('#result');
                const c = document.querySelector('#resCta');
                const big = document.querySelector('#saveBig');
                return !!(r && c && r.contains(c) && (big.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING));
            }""")
            log(cta_after, "debt: CTA가 결과 big number 직하에 위치", "")
            page.screenshot(path=os.path.join(SHOTS, "calc_debt_desktop.png"), full_page=True)
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "debt: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")

            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + "debt-snowball-avalanche-fire-calculator.html", wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "debt: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "debt: 모바일 콘솔 에러 0", str(merr[:2]))
            mp.screenshot(path=os.path.join(SHOTS, "calc_debt_mobile.png"), full_page=True)
            mob.close()
            page.close()

            # ============================================================ 10호 — Schedule C quarterly tax
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + "small-business-quarterly-tax-calculator.html", wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "qtax: 콘솔 에러 0", str(errors[:2]))

            t0 = tax_ref(**TAX_CASES[0])
            log(page.inner_text("#taxBig") == "$30,954", "qtax: 기본값 총 세금 $30,954", page.inner_text("#taxBig"))
            log(page.inner_text("#taxLab") == "self-employment $16,142 + federal $10,565 + state $4,247 \u00b7 27.1% of net profit",
                "qtax: 세금 구성 라벨", page.inner_text("#taxLab"))
            log(page.inner_text("#rsQuarter") == "$7,738", "qtax: 분기 $7,738", page.inner_text("#rsQuarter"))
            log(page.inner_text("#rsReserve") == "$2,579", "qtax: 월 적립 $2,579", page.inner_text("#rsReserve"))
            log(page.inner_text("#lSe") == "$16,142" and page.inner_text("#lHalf") == "\u2212$8,071",
                "qtax: SE tax $16,142 · 절반 공제 −$8,071", page.inner_text("#lSe") + " " + page.inner_text("#lHalf"))
            log(page.inner_text("#lBase") == "$105,503" and page.inner_text("#lAgi") == "$106,172",
                "qtax: SE 기준 $105,503 · AGI $106,172", page.inner_text("#lBase") + " " + page.inner_text("#lAgi"))
            log(page.inner_text("#lStd") == "\u2212$16,100" and page.inner_text("#lQbi") == "\u2212$18,014"
                and page.inner_text("#lTaxable") == "$72,058",
                "qtax: 표준공제 −$16,100 · QBI −$18,014 · 과세소득 $72,058",
                page.inner_text("#lStd") + " " + page.inner_text("#lQbi") + " " + page.inner_text("#lTaxable"))
            log(page.inner_text("#lFed") == "$10,565" and page.inner_text("#lState") == "$4,247"
                and page.inner_text("#lTotal") == "$30,954",
                "qtax: 연방 $10,565 · 주 $4,247 · 총 $30,954",
                page.inner_text("#lFed") + " " + page.inner_text("#lState") + " " + page.inner_text("#lTotal"))
            log(page.inner_text("#lAfter") == "$83,289" and page.inner_text("#rateBig") == "27.1%"
                and page.inner_text("#rateSub") == "$271 out of every $1,000 of net profit",
                "qtax: 세후 $83,289 · 적립률 27.1% · $1,000당 $271", page.inner_text("#lAfter") + " | " + page.inner_text("#rateSub"))
            sched_rows = page.evaluate("document.querySelectorAll('#schedBody tr').length")
            sched_txt = page.inner_text("#schedBody")
            log(sched_rows == 4 and sched_txt.count("$7,738") == 4 and "Jan 15, 2027" in sched_txt,
                "qtax: Q1~Q4 4행 · 각 $7,738 · Q4 마감 2027-01-15", f"{sched_rows} rows")

            # JS vs Python — 8 cases
            for i, c in enumerate(TAX_CASES):
                inp = dict(filing=c["filing"], profit=c["profit"], stateRate=c["state_rate"], paid=c["paid"], other=c["other"])
                js = page.evaluate("(i) => window.KoraKitScheduleC.calculateScheduleCTax(i)", inp)
                ref = tax_ref(**c)
                ok = (close(js["se"], ref["se"]) and close(js["halfSe"], ref["halfSe"]) and close(js["agi"], ref["agi"])
                      and close(js["qbi"], ref["qbi"]) and close(js["taxable"], ref["taxable"], 0.011)
                      and close(js["fed"], ref["fed"]) and close(js["state"], ref["state"]) and close(js["total"], ref["total"])
                      and close(js["quarter"], ref["quarter"], 0.011) and close(js["monthly"], ref["monthly"], 0.011)
                      and close(js["balance"], ref["balance"]) and close(js["after"], ref["after"])
                      and close(js["rate"], ref["rate"], 1e-6) and close(js["base"], ref["base"], 0.011))
                log(ok, f"qtax: 계산 대조 케이스 {i + 1} ({c['filing']} ${c['profit']:,})",
                    f"js se {js['se']:.2f} fed {js['fed']:.2f} state {js['state']:.2f} total {js['total']:.2f} "
                    f"q {js['quarter']:.2f} vs ref {ref['se']:.2f} {ref['fed']:.2f} {ref['state']:.2f} {ref['total']:.2f} {ref['quarter']:.2f}")

            # UI change: profit 95,000
            page.fill("#profit", "95000")
            page.wait_for_timeout(150)
            t1 = tax_ref(95000, 0.04, 0)
            log(page.inner_text("#taxBig") == money0(t1["total"]), "qtax: 순이익 $95,000 → 총액 갱신",
                page.inner_text("#taxBig") + " vs " + money0(t1["total"]))
            page.fill("#profit", "114243")
            page.wait_for_timeout(120)
            log(page.inner_text("#taxBig") == "$30,954", "qtax: 순이익 $114,243 복귀", page.inner_text("#taxBig"))

            # UI change: state rate 0
            page.fill("#stateRate", "0")
            page.wait_for_timeout(150)
            t2 = tax_ref(114243, 0.0, 0)
            log(page.inner_text("#lState") == "$0" and page.inner_text("#taxBig") == money0(t2["total"]),
                "qtax: 주 세율 0% → 주세 $0 · 총액 갱신", page.inner_text("#lState") + " " + page.inner_text("#taxBig"))
            log("State rate is 0%" in page.inner_text("#warn"), "qtax: 주 세율 0% 경고 표시", page.inner_text("#warn")[:80])
            page.fill("#stateRate", "4.0")
            page.wait_for_timeout(120)

            # UI change: paid 10,000
            page.fill("#paid", "10000")
            page.wait_for_timeout(150)
            t3 = tax_ref(114243, 0.04, 10000)
            log(page.inner_text("#rsBalance") == money0(t3["balance"]) and page.inner_text("#rsQuarter") == money0(t3["quarter"]),
                "qtax: 기납부 $10,000 → 잔액·분기 갱신",
                page.inner_text("#rsBalance") + " " + page.inner_text("#rsQuarter") + " vs " + money0(t3["balance"]) + " " + money0(t3["quarter"]))
            log("$10,000 already paid" in page.inner_text("#warn"), "qtax: 기납부 경고 문구", page.inner_text("#warn")[:80])
            page.fill("#paid", "0")
            page.wait_for_timeout(120)

            # filing status mfj
            page.select_option("#filing", "mfj")
            page.wait_for_timeout(150)
            t4 = tax_ref(114243, 0.04, 0, "mfj", 0)
            log(page.inner_text("#taxBig") == money0(t4["total"]), "qtax: MFJ → 총액 갱신",
                page.inner_text("#taxBig") + " vs " + money0(t4["total"]))
            page.select_option("#filing", "single")
            page.wait_for_timeout(120)
            log(page.inner_text("#taxBig") == "$30,954", "qtax: single 복귀", page.inner_text("#taxBig"))

            # presets
            page.click(".presets button[data-preset='freelance']")
            page.wait_for_timeout(150)
            pf = tax_ref(95000, 0.05, 12000)
            log(page.inner_text("#taxBig") == money0(pf["total"]) and page.inner_text("#rsBalance") == money0(pf["balance"])
                and page.inner_text("#rsQuarter") == money0(pf["quarter"]),
                "qtax: 프리셋 freelance → 총액·잔액·분기", page.inner_text("#taxBig") + " " + page.inner_text("#rsBalance") + " " + page.inner_text("#rsQuarter"))
            page.click(".presets button[data-preset='side']")
            page.wait_for_timeout(150)
            pside = tax_ref(45000, 0.05, 4000)
            log(page.inner_text("#taxBig") == money0(pside["total"]) and page.inner_text("#rsQuarter") == money0(pside["quarter"]),
                "qtax: 프리셋 side business", page.inner_text("#taxBig") + " " + page.inner_text("#rsQuarter"))
            page.click(".presets button[data-preset='agency']")
            page.wait_for_timeout(150)
            pag = tax_ref(250000, 0.06, 45000)
            log(page.inner_text("#taxBig") == money0(pag["total"]) and page.inner_text("#rsQuarter") == money0(pag["quarter"]),
                "qtax: 프리셋 agency $250,000 (SS 상한 반영)", page.inner_text("#taxBig") + " " + page.inner_text("#rsQuarter"))
            log("additional Medicare" in page.inner_text("#warn"), "qtax: $200,000+ 추가 메디케어 경고", page.inner_text("#warn")[:90])
            page.click(".presets button[data-preset='hearth']")
            page.wait_for_timeout(150)
            log(page.inner_text("#taxBig") == "$30,954", "qtax: 프리셋 Hearth 복귀", page.inner_text("#taxBig"))

            # ladders
            log(page.evaluate("document.querySelectorAll('#profitBody tr').length") == 7, "qtax: 순이익 사다리 7행",
                str(page.evaluate("document.querySelectorAll('#profitBody tr').length")))
            here_p = page.inner_text("#profitBody tr.here")
            log(page.evaluate("document.querySelectorAll('#profitBody tr.here').length") == 1 and "$114,243" in here_p
                and "$30,954" in here_p, "qtax: 순이익 사다리 현재 행", here_p)
            log(page.evaluate("document.querySelectorAll('#stateBody tr').length") == 5
                and page.evaluate("document.querySelectorAll('#stateBody tr.here').length") == 1,
                "qtax: 주 세율 사다리 5행 · 현재 행", str(page.evaluate("document.querySelectorAll('#stateBody tr').length")))
            here_s = page.inner_text("#stateBody tr.here")
            log("4%" in here_s and "$4,247" in here_s, "qtax: 주 세율 현재 행 4% · $4,247", here_s)

            # warnings: profit 0
            page.fill("#profit", "0")
            page.wait_for_timeout(150)
            log("Enter a Schedule C net profit" in page.inner_text("#warn"), "qtax: 순이익 0 → 경고", page.inner_text("#warn")[:80])
            page.fill("#profit", "1000")
            page.fill("#paid", "999999")
            page.wait_for_timeout(150)
            log("covers the" in page.inner_text("#warn") and page.inner_text("#rsBalance") == "$0",
                "qtax: 기납부 과다 → 잔액 $0 · 커버 경고", page.inner_text("#warn")[:90])
            page.click(".presets button[data-preset='hearth']")
            page.wait_for_timeout(150)

            # CTA placement and links
            rc_links = page.evaluate("Array.from(document.querySelectorAll('#resCta a')).map(a => a.getAttribute('href'))")
            log(any("ko-fi.com/s/2f98a63a18" in h for h in rc_links) and any("kits.html#kit-56-bookkeeping" in h for h in rc_links),
                "qtax: 결과 직하 CTA (N°56 Ko-fi 실링크 + hub anchor)", str(rc_links))
            all_hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(any("kits.html#kit-55-finance" in h for h in all_hrefs) and any("kits.html#kit-56-bookkeeping" in h for h in all_hrefs)
                and any("debt-snowball-avalanche-fire-calculator.html" in h for h in all_hrefs),
                "qtax: N°55·N°56 카드 앵커 + 9호 계산기 교차링크", "")
            cta_after = page.evaluate("""() => {
                const r = document.querySelector('#result');
                const c = document.querySelector('#resCta');
                const big = document.querySelector('#taxBig');
                return !!(r && c && r.contains(c) && (big.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING));
            }""")
            log(cta_after, "qtax: CTA가 결과 big number 직하에 위치", "")
            page.screenshot(path=os.path.join(SHOTS, "calc_qtax_desktop.png"), full_page=True)
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "qtax: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")

            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + "small-business-quarterly-tax-calculator.html", wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "qtax: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "qtax: 모바일 콘솔 에러 0", str(merr[:2]))
            mp.screenshot(path=os.path.join(SHOTS, "calc_qtax_mobile.png"), full_page=True)
            mob.close()

            # ============================================================ cross-links / sitemap / kits
            for name in CALCS:
                page.goto(base + name, wait_until="domcontentloaded")
                hrefs = page.evaluate("Array.from(document.querySelectorAll('footer a')).map(a => a.getAttribute('href'))")
                calc_links = [h for h in hrefs if h and h.endswith("-calculator.html")]
                has_new = any("debt-snowball-avalanche-fire-calculator.html" in h for h in hrefs) and \
                    any("small-business-quarterly-tax-calculator.html" in h for h in hrefs)
                log(has_new and len(calc_links) >= 9, f"교차링크: {name} 푸터에 신규 2종 링크", str(len(calc_links)))
                meta_txt = page.inner_text(".meta-row") if page.query_selector(".meta-row") else ""
                log("ALL 55 KITS" in meta_txt.upper(), f"All 55 kits 표기: {name}", meta_txt.replace("\n", " ")[:80])

            page.goto(base + "sitemap.xml", wait_until="domcontentloaded")
            body = page.inner_text("body")
            log("debt-snowball-avalanche-fire-calculator.html" in body and "small-business-quarterly-tax-calculator.html" in body,
                "sitemap.xml: 신규 2종 URL 포함", "")
            log(body.count("-calculator.html") >= 10, "sitemap.xml: 계산기 10종 URL", str(body.count("-calculator.html")))

            page.goto(base + "kits.html", wait_until="networkidle")
            page.wait_for_timeout(200)
            hrefs = page.evaluate("Array.from(document.querySelectorAll('#free-tools a')).map(a => a.getAttribute('href'))")
            log(len(hrefs) == 14 and any("debt-snowball-avalanche-fire-calculator.html" in h for h in hrefs)
                and any("small-business-quarterly-tax-calculator.html" in h for h in hrefs)
                and any("wedding-budget-vendor-calculator.html" in h for h in hrefs)
                and any("home-renovation-roi-bid-calculator.html" in h for h in hrefs),
                "kits.html: 무료 계산기 카드 14개", str(len(hrefs)))
            c55 = page.evaluate("""() => { const c = document.querySelector('#kit-55-finance');
                return c ? {price: (c.querySelector('.price')||{}).textContent, href: (c.querySelector('a.btn')||{}).getAttribute('href')} : null; }""")
            c56 = page.evaluate("""() => { const c = document.querySelector('#kit-56-bookkeeping');
                return c ? {price: (c.querySelector('.price')||{}).textContent, href: (c.querySelector('a.btn')||{}).getAttribute('href')} : null; }""")
            log(c55 is not None and c55["price"] == "$11.90" and "etsy.com/listing/4644030847" in (c55["href"] or ""),
                "kits.html: kit-55-finance 카드 $11.90 v2 (실 Etsy 링크)", str(c55))
            log(c56 is not None and c56["price"] == "$12.90" and "etsy.com/listing/4644025326" in (c56["href"] or ""),
                "kits.html: kit-56-bookkeeping 카드 $12.90 v2 (실 Etsy 링크)", str(c56))
            c57 = page.evaluate("""() => { const c = document.querySelector('#kit-57-wedding');
                return c ? {price: (c.querySelector('.price')||{}).textContent, href: (c.querySelector('a.btn')||{}).getAttribute('href')} : null; }""")
            c58 = page.evaluate("""() => { const c = document.querySelector('#kit-58-renovation');
                return c ? {price: (c.querySelector('.price')||{}).textContent, href: (c.querySelector('a.btn')||{}).getAttribute('href')} : null; }""")
            log(c57 is not None and c57["price"] == "$7.90" and "etsy.com/listing/4644141598" in (c57["href"] or ""),
                "kits.html: kit-57-wedding 카드 $7.90 v2 (실 Etsy 링크)", str(c57))
            log(c58 is not None and c58["price"] == "$11.90" and "etsy.com/listing/4644142674" in (c58["href"] or ""),
                "kits.html: kit-58-renovation 카드 $11.90 v2 (실 Etsy 링크)", str(c58))
            count_txt = page.inner_text("#count")
            ncards = page.evaluate("document.querySelectorAll('#products article.card').length")
            log(ncards == 59 and count_txt.startswith("59"), "kits.html: 카드 59개 · count 59", f"{ncards} / {count_txt}")
            jl = page.evaluate("""() => { const s = Array.from(document.querySelectorAll('script[type="application/ld+json"]')).map(x => x.textContent).join(' ');
                const m = s.match(/"numberOfItems":\\s*(\\d+)/); return m ? m[1] : null; }""")
            log(jl == "59", "kits.html: JSON-LD ItemList numberOfItems 59", str(jl))
            all_hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(any("All 55 kits" in t for t in page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.textContent)")),
                "kits.html: All 55 kits 표기", "")

            # index.html counts
            page.goto(base + "index.html", wait_until="domcontentloaded")
            idx = page.inner_text("body")
            idx_hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log("55종" in idx and any("debt-snowball-avalanche-fire-calculator.html" in h for h in idx_hrefs)
                and any("small-business-quarterly-tax-calculator.html" in h for h in idx_hrefs),
                "index.html: 55종 + 신규 계산기 링크", "")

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
