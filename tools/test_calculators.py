#!/usr/bin/env python3
"""KoraKit Lab 무료 계산기 2종 로컬 검증 (Playwright headless, 로컬 HTTP 서버 자체 기동).

실행:  python3 tools/test_calculators.py
검증:
  - 두 페이지 콘솔 에러 0
  - 데스크톱 1440px · 모바일 390px 가로 넘침 없음(scrollWidth <= innerWidth)
  - 계산 함수를 JS에서 직접 호출해 파이썬 독립 계산과 대조 (Etsy 5케이스, 1099 5케이스)
  - UI 입력 변경 → 화면 숫자 갱신
  - 스크린샷 저장 (screenshots/calc_*.png)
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
    """Excel/JS과 같은 반올림(원 단위 2자리)."""
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


# ---------------------------------------------------------------- python references
def etsy_ref(item, ship, cogs, tax=0.0, proc=0.03, fixed=0.25, listfee=0.20, offsite=0.0):
    order = item + ship
    listing = listfee
    trans = 0.065 * (item + ship)
    processing = proc * (item + ship + tax) + fixed
    off = min(offsite * (item + ship), 100) if offsite > 0 else 0.0
    fees = listing + trans + processing + off
    net = order - fees - cogs
    eff = fees / order if order > 0 else 0.0
    return dict(fees=r2(fees), net=r2(net), eff=eff, off=r2(off), trans=r2(trans), proc=r2(processing))


def etsy_solve_ref(item_inputs, m):
    """이분탐색 대신 해석해(Offsite 캡 미적용 구간)로 독립 계산."""
    ship = item_inputs["ship"]; cogs = item_inputs["cogs"]; tax = item_inputs.get("tax", 0)
    proc = item_inputs.get("proc", 0.03); fixed = item_inputs.get("fixed", 0.25)
    listfee = item_inputs.get("listfee", 0.20); offsite = item_inputs.get("offsite", 0.0)
    k = 0.065 + proc + offsite
    F = listfee + fixed + proc * tax
    denom = 1 - k - m
    if denom <= 0:
        return None
    return (F + cogs - (1 - k) * ship) / denom


def tax_income_ref(taxable, kinds):
    b = BRACKETS[kinds]
    t = 0.0
    for i, lo in enumerate(b["th"]):
        hi = b["th"][i + 1] if i + 1 < len(b["th"]) else float("inf")
        if taxable > lo:
            t += (min(taxable, hi) - lo) * b["rate"][i]
    return t


BRACKETS = {
    "single": dict(std=16100, th=[0, 12400, 50400, 105700, 201775, 256225, 640600],
                   rate=[0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37]),
    "mfs": dict(std=16100, th=[0, 12400, 50400, 105700, 201775, 256225, 640600],
                rate=[0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37]),
    "mfj": dict(std=32200, th=[0, 24800, 100800, 211400, 403550, 512450, 768700],
                rate=[0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37]),
    "hoh": dict(std=24150, th=[0, 17700, 67450, 105700, 201750, 256200, 640600],
                rate=[0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37]),
}


def tax_ref(filing, profit, prior_tax, prior_agi, other=0.0, withheld=0.0):
    br = BRACKETS[filing]
    se = 0.0
    if profit >= 400:
        base = profit * 0.9235
        se = base * 0.153 - 0.124 * max(0, base - 184500) + 0.009 * max(0, base - 200000)
        se = r2(max(0, se))
    half = r2(se / 2)
    agi = profit + other - half
    std = br["std"]
    qbi = r2(0.2 * min(max(0, profit - half), max(0, agi - std)))
    taxable = max(0, agi - std - qbi)
    fed = r2(tax_income_ref(taxable, filing))
    projected = r2(fed + se)
    thr = 75000 if filing == "mfs" else 150000
    mult = 1.1 if prior_agi > thr else 1.0
    ninety = r2(0.9 * projected)
    prior_target = r2(prior_tax * mult)
    required = min(ninety, prior_target)
    still = max(0, required - withheld)
    return dict(se=se, half=half, agi=r2(agi), qbi=qbi, taxable=r2(taxable), fed=fed, projected=projected,
                ninety=ninety, prior_target=prior_target, required=required, per_quarter=still / 4)


# ---------------------------------------------------------------- server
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
    results.append((ok, name))
    print(("PASS " if ok else "FAIL ") + name + (" — " + detail if detail else ""))


def close(a, b, tol=0.02):
    return abs(a - b) <= tol


def main():
    srv, port = start_server()
    base = f"http://127.0.0.1:{port}/"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))

            # ============ ETSY ============
            page.goto(base + "etsy-fee-calculator.html", wait_until="networkidle")
            page.wait_for_timeout(500)
            log(len(errors) == 0, "etsy: 콘솔 에러 0", str(errors[:2]))

            # default display: 40 / 5 / 8 → net 32.28, eff 10.5%
            net_txt = page.inner_text("#netBig")
            eff_txt = page.inner_text("#effPct")
            log(net_txt == "$32.28", "etsy: 기본값 순이익 표시", net_txt)
            log(eff_txt == "10.5%", "etsy: 기본값 실효수수료 표시", eff_txt)

            cases = [
                dict(item=40, ship=5, cogs=8),                                     # card example
                dict(item=40, ship=5, cogs=8, offsite=0.15),                          # + offsite
                dict(item=4.99, ship=0, cogs=0),                                      # cheap digital
                dict(item=1000, ship=0, cogs=10, offsite=0.15),                       # cap $100
                dict(item=24.99, ship=0, cogs=0, tax=1.75),                           # tax in processing
            ]
            for i, c in enumerate(cases):
                inp = dict(item=c["item"], ship=c["ship"], cogs=c["cogs"], tax=c.get("tax", 0.0),
                           procRate=c.get("proc", 0.03), procFixed=c.get("fixed", 0.25),
                           listFee=c.get("listfee", 0.20), offsiteRate=c.get("offsite", 0.0))
                js = page.evaluate("(i) => window.KoraKitEtsy.calculateEtsy(i)", inp)
                ref = etsy_ref(c["item"], c["ship"], c["cogs"], c.get("tax", 0.0),
                               c.get("proc", 0.03), c.get("fixed", 0.25), c.get("listfee", 0.20), c.get("offsite", 0.0))
                ok = (close(js["fees"], ref["fees"]) and close(js["net"], ref["net"])
                      and close(js["effFee"], ref["eff"]) and close(js["offsite"], ref["off"]))
                log(ok, f"etsy: 계산 대조 케이스 {i + 1}",
                    f"js net {js['net']:.4f} fees {js['fees']:.4f} eff {js['effFee']*100:.2f}% | ref net {ref['net']} fees {ref['fees']} eff {ref['eff']*100:.2f}%")

            # cap check: offsite must be exactly 100 on the $1000 case
            js_cap = page.evaluate("""() => window.KoraKitEtsy.calculateEtsy({item:1000, ship:0, cogs:10, tax:0,
                procRate:0.03, procFixed:0.25, listFee:0.20, offsiteRate:0.15})""")
            log(close(js_cap["offsite"], 100.0) and js_cap["offsiteCapped"] is True, "etsy: Offsite Ads $100 캡", f"{js_cap['offsite']}")

            # solve price: default inputs (item 40, ship 5, cogs 8, margin 30%) vs analytic
            solved = page.evaluate("""() => window.KoraKitEtsy.solvePrice({item:40, ship:5, cogs:8, tax:0,
                procRate:0.03, procFixed:0.25, listFee:0.20, offsiteRate:0}, 0.30)""")
            ref_solved = etsy_solve_ref(dict(ship=5, cogs=8), 0.30)
            log(close(solved, ref_solved, 0.01), "etsy: 권장 판매가 해석해 대조",
                f"js {solved:.4f} vs ref {ref_solved:.4f}")
            # 확인: 그 가격에서 실제 순이익률 30%인지
            chk = page.evaluate("""(p) => { const r = window.KoraKitEtsy.calculateEtsy({item:p, ship:5, cogs:8, tax:0,
                procRate:0.03, procFixed:0.25, listFee:0.20, offsiteRate:0}); return r.net / p; }""", solved)
            log(close(chk, 0.30, 0.005), "etsy: 권장가에서 순이익률 30% 검산", f"{chk*100:.2f}%")
            # Offsite Ads 켜진 상태에서도 권장가 → 순이익률 30%
            solved2 = page.evaluate("""() => window.KoraKitEtsy.solvePrice({item:40, ship:5, cogs:8, tax:0,
                procRate:0.03, procFixed:0.25, listFee:0.20, offsiteRate:0.15}, 0.30)""")
            chk2 = page.evaluate("""(p) => { const r = window.KoraKitEtsy.calculateEtsy({item:p, ship:5, cogs:8, tax:0,
                procRate:0.03, procFixed:0.25, listFee:0.20, offsiteRate:0.15}); return r.net / p; }""", solved2)
            log(close(chk2, 0.30, 0.005), "etsy: Offsite Ads 켠 권장가 검산", f"P=${solved2:.2f} · net margin {chk2*100:.2f}%")

            # unreachable margin returns null (margin 95% with 9.5%+ fee)
            nullv = page.evaluate("""() => window.KoraKitEtsy.solvePrice({item:40, ship:0, cogs:0, tax:0,
                procRate:0.03, procFixed:0.25, listFee:0.20, offsiteRate:0.15}, 0.95)""")
            log(nullv is None, "etsy: 도달 불가 마진 → null", str(nullv))

            # UI interaction: choose Offsite 15% → net becomes 25.53
            page.select_option("#offsite", "0.15")
            page.wait_for_timeout(150)
            net_off = page.inner_text("#netBig")
            log(net_off == "$25.53", "etsy: Offsite 15% 선택 → 표시 갱신", net_off)
            page.select_option("#offsite", "0")
            page.wait_for_timeout(150)

            # preset: Digital $12.99
            page.click(".presets button[data-preset='12.99']")
            page.wait_for_timeout(150)
            eff_1299 = page.inner_text("#effPct")
            log(eff_1299 == "13.0%", "etsy: 프리셋 $12.99 → 실효 13.0%", eff_1299)
            # preset back to 45
            page.click(".presets button[data-preset='45']")
            page.wait_for_timeout(150)
            log(page.inner_text("#netBig") == "$32.28", "etsy: 프리셋 45 → 기본 복귀", page.inner_text("#netBig"))

            page.screenshot(path=os.path.join(SHOTS, "calc_etsy_desktop.png"), full_page=True)

            # mobile 390
            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + "etsy-fee-calculator.html", wait_until="networkidle")
            mp.wait_for_timeout(300)
            sw = mp.evaluate("document.documentElement.scrollWidth")
            iw = mp.evaluate("window.innerWidth")
            log(sw <= iw, "etsy: 모바일 390px 가로 넘침 없음", f"scrollWidth {sw} / innerWidth {iw}")
            log(len(merr) == 0, "etsy: 모바일 콘솔 에러 0", str(merr[:2]))
            mp.screenshot(path=os.path.join(SHOTS, "calc_etsy_mobile.png"), full_page=True)

            # ============ 1099 ============
            errors.clear()
            page.goto(base + "1099-tax-calculator.html", wait_until="networkidle")
            page.wait_for_timeout(500)
            log(len(errors) == 0, "1099: 콘솔 에러 0", str(errors[:2]))
            log(page.inner_text("#reqBig") == "$12,000", "1099: 기본값 안전항구 표시", page.inner_text("#reqBig"))
            log(page.inner_text("#quarterAmt") == "$3,000", "1099: 분기액 표시", page.inner_text("#quarterAmt"))

            tcases = [
                dict(filing="single", profit=80000, priorTax=12000, priorAgi=95000),                       # 100% prior
                dict(filing="single", profit=80000, priorTax=20000, priorAgi=200000),                      # 110% rule
                dict(filing="mfs", profit=80000, priorTax=12000, priorAgi=100000),                         # MFS threshold 75k → 110%
                dict(filing="mfj", profit=150000, priorTax=30000, priorAgi=160000, other=40000),           # mfj brackets
                dict(filing="hoh", profit=200000, priorTax=40000, priorAgi=210000, other=0),               # SS cap + addl medicare
                dict(filing="single", profit=300, priorTax=500, priorAgi=50000),                            # < $400 no SE tax
                dict(filing="single", profit=80000, priorTax=12000, priorAgi=95000, withheld=5000),        # withholding
            ]
            for i, c in enumerate(tcases):
                inp = dict(filing=c["filing"], profit=c["profit"], priorTax=c["priorTax"], priorAgi=c["priorAgi"],
                           other=c.get("other", 0.0), withheld=c.get("withheld", 0.0))
                js = page.evaluate("(i) => window.KoraKitTax.calculate1099(i)", inp)
                ref = tax_ref(c["filing"], c["profit"], c["priorTax"], c["priorAgi"], c.get("other", 0.0), c.get("withheld", 0.0))
                ok = (close(js["se"], ref["se"]) and close(js["fedIncome"], ref["fed"], 0.03)
                      and close(js["projectedTax"], ref["projected"], 0.03)
                      and close(js["ninety"], ref["ninety"], 0.03)
                      and close(js["priorTarget"], ref["prior_target"], 0.03)
                      and close(js["required"], ref["required"], 0.03)
                      and close(js["perQuarter"], ref["per_quarter"], 0.02))
                log(ok, f"1099: 계산 대조 케이스 {i + 1}",
                    f"js se {js['se']:.2f} fed {js['fedIncome']:.2f} proj {js['projectedTax']:.2f} req {js['required']:.2f} q {js['perQuarter']:.2f} | "
                    f"ref se {ref['se']:.2f} fed {ref['fed']:.2f} proj {ref['projected']:.2f} req {ref['required']:.2f} q {ref['per_quarter']:.2f}")

            # UI: change prior AGI to 200000 → prior target becomes 110%
            page.fill("#priorAgi", "200000")
            page.wait_for_timeout(150)
            lab = page.inner_text("#priorTargetSub")
            log("110%" in lab, "1099: AGI > $150k → 110% 표시", lab)
            # UI: withheld covers everything (advanced details must be open)
            page.click("details.adv summary")
            page.fill("#withheld", "20000")
            page.wait_for_timeout(150)
            log(page.inner_text("#quarterAmt") == "$0", "1099: 원천징수로 충당되면 분기 $0", page.inner_text("#quarterAmt"))
            w_txt = page.inner_text("#warn")
            log("already covers" in w_txt, "1099: 충당 메시지", w_txt[:80])
            # UI: low profit → under $1,000 message
            page.fill("#withheld", "0")
            page.fill("#priorAgi", "95000")
            page.fill("#priorTax", "12000")
            page.fill("#profit", "300")
            page.wait_for_timeout(150)
            log("under $1,000" in page.inner_text("#warn"), "1099: $1,000 예외 메시지", page.inner_text("#warn")[:90])

            # schedule rows count
            rows = page.evaluate("document.querySelectorAll('#schedBody tr').length")
            log(rows == 4, "1099: 분기 일정 4행", str(rows))

            # reset to default via preset 80
            page.click(".presets button[data-preset='80']")
            page.wait_for_timeout(150)
            page.screenshot(path=os.path.join(SHOTS, "calc_1099_desktop.png"), full_page=True)

            mp2 = mob.new_page()
            merr2 = []
            mp2.on("console", lambda m: merr2.append(m.text) if m.type == "error" else None)
            mp2.on("pageerror", lambda e: merr2.append(str(e)))
            mp2.goto(base + "1099-tax-calculator.html", wait_until="networkidle")
            mp2.wait_for_timeout(300)
            sw2 = mp2.evaluate("document.documentElement.scrollWidth")
            iw2 = mp2.evaluate("window.innerWidth")
            log(sw2 <= iw2, "1099: 모바일 390px 가로 넘침 없음", f"scrollWidth {sw2} / innerWidth {iw2}")
            log(len(merr2) == 0, "1099: 모바일 콘솔 에러 0", str(merr2[:2]))
            mp2.screenshot(path=os.path.join(SHOTS, "calc_1099_mobile.png"), full_page=True)

            browser.close()
    finally:
        srv.shutdown()

    passed = sum(1 for ok, _ in results if ok)
    print(f"\n{passed}/{len(results)} passed")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
