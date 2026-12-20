#!/usr/bin/env python3
"""KoraKit Lab 무료 계산기 3종 추가분 로컬 검증 (Playwright headless, 로컬 HTTP 서버 자체 기동).

실행:  python3 tools/test_calculators3.py
검증:
  - import-tariff-landed-cost-calculator.html / restaurant-food-cost-calculator.html /
    saas-unit-economics-runway-calculator.html 콘솔 에러 0
  - 데스크톱 1440px · 모바일 390px 가로 넘침 없음(scrollWidth <= innerWidth)
  - 계산 함수를 JS에서 직접 호출해 파이썬 독립 계산과 대조 (Import 5케이스, Restaurant 5케이스, SaaS 5케이스)
  - 기본값 표시, 프리셋, UI 입력 변경 → 화면 숫자 갱신
  - 결과 직하 CTA(키트 Ko-fi + Etsy 링크), 교차링크(푸터 7종) 확인
  - 스크린샷 저장 (screenshots/calc_import_*.png 등) — git add 하지 않음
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

CUFT_PER_CBM = 0.0283168


def r2(x):
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def money(v):
    neg = v < 0
    a = r2(abs(v) + 1e-9)
    s = f"{a:,.2f}"
    return ("−$" if neg else "$") + s


# ---------------------------------------------------------------- python references
def import_ref(fob, units, ctnqty, mode, mfn, s301, addon, cbm, ocean, kg, air, insrate,
               mpfrate, hmfrate, broker, draysea, drayair, intake, prep,
               price, referral, fba, ad, ret, retcost, months, storage_rate, target):
    duty_rate = mfn + s301 + addon
    freight = cbm * ocean if mode == "sea" else kg * air
    insurance = (fob + freight) * insrate
    duty = fob * duty_rate
    mpf = fob * mpfrate
    hmf = fob * hmfrate if mode == "sea" else 0.0
    brokerage = broker / units
    drayage = (draysea if mode == "sea" else drayair) / units
    intake_u = intake / ctnqty
    landed = fob + freight + insurance + duty + mpf + hmf + brokerage + drayage + intake_u + prep
    storage = (cbm / CUFT_PER_CBM) * storage_rate * months
    denom = (1 - ret) * (1 - referral)
    variable = denom * price
    fixed = fba + landed + ad + storage + ret * retcost
    net = variable - fixed
    margin = net / price if price > 0 else 0.0
    be = fixed / denom if denom > 0 else None
    tp = fixed / (denom - target) if denom > target else None
    acos = (variable - fba - landed - storage - ret * retcost - target * price) / price if price > 0 else 0.0
    return dict(dutyRate=duty_rate, landed=landed, duty=duty, net=net, margin=margin,
                breakEven=be, targetPrice=tp, maxAcos=acos,
                factor=landed / fob if fob > 0 else 0.0)


def plate_ref(price, packcost, packsize, yieldpct, portion, other, target, units, totalunits, items, avgcm):
    ap = packcost / packsize
    ep = ap / yieldpct
    cost = ep * portion + other
    fcp = cost / price if price > 0 else 0.0
    cm = price - cost
    mix = units / totalunits
    pi = mix * items
    popular = pi >= 0.70
    high = cm >= avgcm
    cls = "STAR" if popular and high else ("PLOWHORSE" if popular else ("PUZZLE" if high else "DOG"))
    return dict(apPerGram=ap, epPerGram=ep, plateCost=cost, foodCostPct=fcp, cm=cm,
                priceAtTarget=cost / target, costAtPrice=price * target,
                mix=mix, popIndex=pi, cls=cls)


def saas_ref(mrr, customers, gm, churn, expansion, cac, cash, opex, hires, growth):
    arpa = mrr / customers
    gp = arpa * gm
    lifetime = 1 / churn if churn > 0 else None
    ltv = arpa * gm / churn if churn > 0 else None
    ltv_cac = ltv / cac if (ltv is not None and cac > 0) else None
    payback = cac / gp if gp > 0 else None
    nrr = 1 - churn + expansion
    gross_profit = mrr * gm
    net_burn = opex + hires - gross_profit
    runway = cash / net_burn if net_burn > 0 else None
    be = (opex + hires) / gm if gm > 0 else None
    op_margin = (-net_burn / mrr) if mrr > 0 else 0.0
    rule40 = growth + op_margin * 100
    return dict(arpa=arpa, gpPerCustomer=gp, lifetime=lifetime, ltv=ltv, ltvCac=ltv_cac,
                payback=payback, nrr=nrr, grossProfit=gross_profit, netBurn=net_burn,
                runway=runway, beMrr=be, opMargin=op_margin, rule40=rule40)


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
    results.append((ok, name, detail))
    print(("PASS " if ok else "FAIL ") + name + (" — " + detail if detail else ""))


def close(a, b, tol=0.02):
    try:
        return abs(float(a) - float(b)) <= tol
    except Exception:
        return False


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

            # ============================================================ IMPORT
            page.goto(base + "import-tariff-landed-cost-calculator.html", wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "import: 콘솔 에러 0", str(errors[:2]))

            mug = dict(fob=3.20, units=1200, ctnqty=36, mode="sea", mfn=0.07, s301=0.25, addon=0.10,
                       cbm=0.00185, ocean=118.0, kg=0.38, air=5.40, insrate=0.006, mpfrate=0.003464,
                       hmfrate=0.00125, broker=165.0, draysea=340.0, drayair=95.0, intake=1.25, prep=0.14,
                       price=24.99, referral=0.15, fba=5.46, ad=2.40, ret=0.04, retcost=5.20, months=2.4,
                       storage_rate=0.87, target=0.15)
            r0 = import_ref(**mug)
            log(page.inner_text("#landedBig") == money(r0["landed"]), "import: 기본값 landed 표시",
                page.inner_text("#landedBig") + " vs " + money(r0["landed"]))
            log(page.inner_text("#rsNet") == money(r0["net"]), "import: 기본값 순이익 표시",
                page.inner_text("#rsNet") + " vs " + money(r0["net"]))
            log(page.inner_text("#landedBig") == "$5.39", "import: 샘플 mug landed $5.39", page.inner_text("#landedBig"))
            log(page.inner_text("#rsNet") == "$6.79", "import: 샘플 mug 순이익 $6.79", page.inner_text("#rsNet"))

            imp_cases = [
                dict(mug),
                dict(mug, fob=2.10, units=2000, ctnqty=100, mfn=0.02, cbm=0.00055, prep=0.15,
                     price=19.99, fba=4.75, ad=1.90, ret=0.05, months=2.8),
                dict(mug, mode="air", fob=6.40, units=700, ctnqty=24, mfn=0.035, s301=0.075, cbm=0.00410,
                     kg=0.62, prep=0.22, price=49.99, fba=6.85, ad=4.60, ret=0.06, months=2.2),
                dict(mug, fob=3.90, units=1500, ctnqty=60, mfn=0.176, s301=0.075, cbm=0.00130, prep=0.14,
                     price=24.99, fba=5.00, ad=2.90, ret=0.07, months=2.0),
                dict(mug, fob=12.0, units=50, ctnqty=1, mfn=0.10, s301=0.30, addon=0.05, cbm=0.03,
                     ocean=210.0, price=120.0, fba=9.0, ad=8.0, ret=0.12, months=4.0, target=0.20),
            ]
            for i, c in enumerate(imp_cases):
                inp = dict(fob=c["fob"], units=c["units"], ctnQty=c["ctnqty"], mode=c["mode"],
                           mfn=c["mfn"], s301=c["s301"], addon=c["addon"],
                           cbm=c["cbm"], oceanRate=c["ocean"], kg=c["kg"], airRate=c["air"],
                           insRate=c["insrate"], mpfRate=c["mpfrate"], hmfRate=c["hmfrate"],
                           brokerage=c["broker"], drayageSea=c["draysea"], drayageAir=c["drayair"],
                           intakePerCarton=c["intake"], storageRate=c["storage_rate"], prep=c["prep"],
                           price=c["price"], referralRate=c["referral"], fbaFee=c["fba"], adSpend=c["ad"],
                           returnRate=c["ret"], returnCost=c["retcost"], monthsStored=c["months"],
                           targetMargin=c["target"])
                js = page.evaluate("(i) => window.KoraKitImport.calculateImport(i)", inp)
                ref = import_ref(**c)
                ok = (close(js["landed"], ref["landed"]) and close(js["duty"], ref["duty"])
                      and close(js["net"], ref["net"]) and close(js["margin"], ref["margin"], 1e-6)
                      and close(js["breakEven"], ref["breakEven"]) and close(js["targetPrice"], ref["targetPrice"])
                      and close(js["maxAcos"], ref["maxAcos"], 1e-6) and close(js["factor"], ref["factor"], 1e-6))
                log(ok, f"import: 계산 대조 케이스 {i + 1} ({c['mode']})",
                    f"js landed {js['landed']:.2f} net {js['net']:.2f} vs ref {ref['landed']:.2f} {ref['net']:.2f}")

            # UI change: raise the 301 rate to 35 → net profit drops
            net_before = page.inner_text("#rsNet")
            page.fill("#s301", "35")
            page.wait_for_timeout(120)
            after = page.inner_text("#rsNet")
            ref2 = import_ref(**{**mug, "s301": 0.35})
            log(after == money(ref2["net"]) and after != net_before, "import: Section 301 35% → 순이익 갱신",
                f"{net_before} → {after}")
            page.fill("#s301", "25")
            page.wait_for_timeout(100)

            # UI change: mode air → landed changes
            landed_sea = page.inner_text("#landedBig")
            page.select_option("#mode", "air")
            page.wait_for_timeout(120)
            air_ref = import_ref(**{**mug, "mode": "air"})
            log(page.inner_text("#landedBig") == money(air_ref["landed"]), "import: 모드 air → landed 갱신",
                f"{landed_sea} → {page.inner_text('#landedBig')}")
            page.select_option("#mode", "sea")
            page.wait_for_timeout(100)
            log(page.inner_text("#landedBig") == money(r0["landed"]), "import: 모드 sea 복귀", page.inner_text("#landedBig"))

            # preset lantern (air)
            page.click(".presets button[data-preset='lantern']")
            page.wait_for_timeout(150)
            lan = dict(mug, mode="air", fob=6.40, units=700, ctnqty=24, mfn=0.035, s301=0.075, cbm=0.00410,
                       kg=0.62, prep=0.22, price=49.99, fba=6.85, ad=4.60, ret=0.06, months=2.2)
            rl = import_ref(**lan)
            log(page.inner_text("#landedBig") == money(rl["landed"]), "import: 프리셋 lantern → landed",
                page.inner_text("#landedBig") + " vs " + money(rl["landed"]))
            page.click(".presets button[data-preset='mug']")
            page.wait_for_timeout(150)
            log(page.inner_text("#landedBig") == "$5.39", "import: 프리셋 mug 복귀", page.inner_text("#landedBig"))

            # shock table rows
            rows = page.evaluate("document.querySelectorAll('#shockBody tr').length")
            log(rows == 4, "import: 관세 충격표 4행", str(rows))
            here_rows = page.evaluate("document.querySelectorAll('#shockBody tr.here').length")
            log(here_rows == 1, "import: 충격표 현재 행 표시", str(here_rows))

            hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.href)")
            log(any("bf3f6613f7" in h for h in hrefs), "import: Ko-fi N°43 CTA 링크", "")
            log(any("4643246721" in h for h in hrefs), "import: Etsy N°43 링크", "")
            log(any("import-tariff-landed-cost-calculator.html" in h for h in hrefs), "import: 푸터 자체 교차링크", "")
            rc_links = page.evaluate("Array.from(document.querySelectorAll('#resCta a')).map(a => a.href)")
            log(len(rc_links) == 3 and any("ko-fi.com/s/bf3f6613f7" in h for h in rc_links)
                and any("etsy.com/listing/4643246721" in h for h in rc_links),
                "import: 결과 직하 CTA (세일 배지 + Ko-fi + Etsy) 3개", str(rc_links))
            cta_after_result = page.evaluate("""() => {
                const r = document.querySelector('#result');
                const c = document.querySelector('#resCta');
                return !!(r && c && r.contains(c) && c.compareDocumentPosition(document.querySelector('#stack')) & Node.DOCUMENT_POSITION_FOLLOWING);
            }""")
            log(cta_after_result, "import: CTA가 결과 big number 직하에 위치", "")
            page.screenshot(path=os.path.join(SHOTS, "calc_import_desktop.png"), full_page=True)

            # desktop overflow
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "import: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")

            # mobile 390
            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + "import-tariff-landed-cost-calculator.html", wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "import: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "import: 모바일 콘솔 에러 0", str(merr[:2]))
            mp.screenshot(path=os.path.join(SHOTS, "calc_import_mobile.png"), full_page=True)
            mob.close()

            # ============================================================ RESTAURANT
            errors.clear()
            page.goto(base + "restaurant-food-cost-calculator.html", wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "restaurant: 콘솔 에러 0", str(errors[:2]))

            hum = dict(price=10.00, packcost=11.34, packsize=1000, yieldpct=0.75, portion=250, other=0.0,
                       target=0.30, units=120, totalunits=3530, items=12, avgcm=9.44)
            h0 = plate_ref(**hum)
            log(page.inner_text("#foodBig") == f"{h0['foodCostPct'] * 100:.1f}%", "restaurant: 기본값 food cost % 표시",
                page.inner_text("#foodBig") + " vs " + f"{h0['foodCostPct'] * 100:.1f}%")
            log(page.inner_text("#foodBig") == "37.8%", "restaurant: 샘플 hummus 37.8%", page.inner_text("#foodBig"))
            log(page.inner_text("#rsCost") == "$3.78", "restaurant: 샘플 plate cost $3.78", page.inner_text("#rsCost"))
            log(page.inner_text("#mClass") == "DOG", "restaurant: 샘플 quadrant DOG", page.inner_text("#mClass"))

            rest_cases = [
                dict(hum),
                dict(hum, price=15.0, packcost=16.28, yieldpct=0.80, portion=200, units=470),
                dict(hum, price=12.0, packcost=10.83, yieldpct=0.75, portion=250, units=410),
                dict(hum, price=15.0, packcost=15.03, yieldpct=0.60, portion=200, units=130),
                dict(hum, price=18.0, packcost=30.0, packsize=2500, yieldpct=0.65, portion=180, other=0.85,
                     target=0.28, units=300, totalunits=4000, items=20, avgcm=11.0),
            ]
            for i, c in enumerate(rest_cases):
                inp = dict(price=c["price"], packCost=c["packcost"], packSize=c["packsize"],
                           yieldPct=c["yieldpct"], portion=c["portion"], other=c["other"],
                           target=c["target"], units=c["units"], totalUnits=c["totalunits"],
                           items=c["items"], avgCm=c["avgcm"], fixed=29580, varPct=0.4277,
                           openDays=26, avgDaily=2195)
                js = page.evaluate("(i) => window.KoraKitRestaurant.calculatePlate(i)", inp)
                ref = plate_ref(**c)
                ok = (close(js["apPerGram"], ref["apPerGram"], 1e-9) and close(js["epPerGram"], ref["epPerGram"], 1e-9)
                      and close(js["plateCost"], ref["plateCost"]) and close(js["foodCostPct"], ref["foodCostPct"], 1e-6)
                      and close(js["cm"], ref["cm"]) and close(js["priceAtTarget"], ref["priceAtTarget"])
                      and close(js["popIndex"], ref["popIndex"], 1e-6) and js["cls"] == ref["cls"])
                log(ok, f"restaurant: 계산 대조 케이스 {i + 1} ({ref['cls']})",
                    f"js cost {js['plateCost']:.2f} fcp {js['foodCostPct']*100:.1f}% {js['cls']} vs ref {ref['plateCost']:.2f} {ref['foodCostPct']*100:.1f}% {ref['cls']}")

            # UI change: portion 250 → 300
            page.fill("#portion", "300")
            page.wait_for_timeout(120)
            h300 = plate_ref(**{**hum, "portion": 300})
            log(page.inner_text("#foodBig") == f"{h300['foodCostPct'] * 100:.1f}%", "restaurant: portion 300g → food cost % 갱신",
                page.inner_text("#foodBig"))
            page.fill("#portion", "250")
            page.wait_for_timeout(100)
            log(page.inner_text("#foodBig") == "37.8%", "restaurant: portion 250g 복귀", page.inner_text("#foodBig"))

            # UI change: yield 50% → cost doubles per gram
            page.fill("#yield", "50")
            page.wait_for_timeout(120)
            h50 = plate_ref(**{**hum, "yieldpct": 0.5})
            log(page.inner_text("#foodBig") == f"{h50['foodCostPct'] * 100:.1f}%", "restaurant: yield 50% → food cost % 갱신",
                page.inner_text("#foodBig"))
            page.fill("#yield", "75")
            page.wait_for_timeout(100)

            # presets: burger → STAR, avotoast → PLOWHORSE, salmon → PUZZLE
            page.click(".presets button[data-preset='burger']")
            page.wait_for_timeout(150)
            log(page.inner_text("#mClass") == "STAR", "restaurant: 프리셋 burger → STAR", page.inner_text("#mClass"))
            page.click(".presets button[data-preset='avotoast']")
            page.wait_for_timeout(150)
            log(page.inner_text("#mClass") == "PLOWHORSE", "restaurant: 프리셋 avotoast → PLOWHORSE", page.inner_text("#mClass"))
            page.click(".presets button[data-preset='salmon']")
            page.wait_for_timeout(150)
            log(page.inner_text("#mClass") == "PUZZLE", "restaurant: 프리셋 salmon → PUZZLE", page.inner_text("#mClass"))
            page.click(".presets button[data-preset='hummus']")
            page.wait_for_timeout(150)
            log(page.inner_text("#mClass") == "DOG", "restaurant: 프리셋 hummus 복귀 → DOG", page.inner_text("#mClass"))

            rows = page.evaluate("document.querySelectorAll('#priceBody tr').length")
            log(rows == 5, "restaurant: 가격 사다리 5행", str(rows))
            # daily break-even: 29580 / (1 - 0.4277) / 26 = 1987.6
            log(page.inner_text("#dailyBe") == "$1,988", "restaurant: 일일 손익분기 $1,988", page.inner_text("#dailyBe"))

            hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.href)")
            log(any("5c50e6c3ac" in h for h in hrefs), "restaurant: Ko-fi N°44 CTA 링크", "")
            log(any("4643237222" in h for h in hrefs), "restaurant: Etsy N°44 링크", "")
            rc_links = page.evaluate("Array.from(document.querySelectorAll('#resCta a')).map(a => a.href)")
            log(len(rc_links) == 3 and any("ko-fi.com/s/5c50e6c3ac" in h for h in rc_links)
                and any("etsy.com/listing/4643237222" in h for h in rc_links),
                "restaurant: 결과 직하 CTA (세일 배지 + Ko-fi + Etsy) 3개", str(rc_links))
            page.screenshot(path=os.path.join(SHOTS, "calc_restaurant_desktop.png"), full_page=True)

            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "restaurant: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")

            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + "restaurant-food-cost-calculator.html", wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "restaurant: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "restaurant: 모바일 콘솔 에러 0", str(merr[:2]))
            mp.screenshot(path=os.path.join(SHOTS, "calc_restaurant_mobile.png"), full_page=True)
            mob.close()

            # ============================================================ SAAS
            errors.clear()
            page.goto(base + "saas-unit-economics-runway-calculator.html", wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "saas: 콘솔 에러 0", str(errors[:2]))

            fern = dict(mrr=38814.0, customers=519, gm=0.858, churn=0.0186, expansion=0.0180, cac=381.0,
                        cash=319800.0, opex=47700.0, hires=0.0, growth=234.0)
            s0 = saas_ref(**fern)
            log(page.inner_text("#runBig") == f"{s0['runway']:.1f}", "saas: 기본값 runway 표시",
                page.inner_text("#runBig") + " vs " + f"{s0['runway']:.1f}")
            log(page.inner_text("#runBig") == "22.2", "saas: 샘플 runway 22.2개월", page.inner_text("#runBig"))
            log(page.inner_text("#rsBurn") == "$14,398", "saas: 샘플 net burn $14,398", page.inner_text("#rsBurn"))
            log(page.inner_text("#rsLtvCac") == "9.1×", "saas: 샘플 LTV:CAC 9.1×", page.inner_text("#rsLtvCac"))

            saas_cases = [
                dict(fern),
                dict(fern, mrr=20000.0, customers=250, gm=0.80, churn=0.025, expansion=0.010, cac=400.0,
                     cash=250000.0, opex=30000.0, hires=0.0, growth=120.0),
                dict(fern, mrr=120000.0, customers=1500, gm=0.82, churn=0.012, expansion=0.015, cac=600.0,
                     cash=900000.0, opex=110000.0, hires=0.0, growth=80.0),
                dict(fern, hires=19000.0),
                dict(fern, mrr=15000.0, customers=300, gm=0.75, churn=0.04, expansion=0.005, cac=900.0,
                     cash=100000.0, opex=25000.0, hires=5200.0, growth=30.0),
            ]
            for i, c in enumerate(saas_cases):
                inp = dict(mrr=c["mrr"], customers=c["customers"], grossMargin=c["gm"], churn=c["churn"],
                           expansion=c["expansion"], cac=c["cac"], cash=c["cash"], opex=c["opex"],
                           hires=c["hires"], growth=c["growth"])
                js = page.evaluate("(i) => window.KoraKitSaas.calculateSaas(i)", inp)
                ref = saas_ref(**c)
                ok = (close(js["arpa"], ref["arpa"]) and close(js["gpPerCustomer"], ref["gpPerCustomer"])
                      and close(js["ltv"], ref["ltv"]) and close(js["ltvCac"], ref["ltvCac"])
                      and close(js["payback"], ref["payback"]) and close(js["nrr"], ref["nrr"], 1e-9)
                      and close(js["grossProfit"], ref["grossProfit"]) and close(js["netBurn"], ref["netBurn"])
                      and (js["runway"] is None and ref["runway"] is None or close(js["runway"], ref["runway"]))
                      and close(js["beMrr"], ref["beMrr"]) and close(js["rule40"], ref["rule40"]))
                log(ok, f"saas: 계산 대조 케이스 {i + 1}",
                    f"js runway {js['runway']} net burn {js['netBurn']:.2f} ltvCac {js['ltvCac']:.2f} vs ref {ref['runway']} {ref['netBurn']:.2f} {ref['ltvCac']:.2f}")

            # UI change: hires 19,000 → runway drops
            page.fill("#hires", "19000")
            page.wait_for_timeout(120)
            sr = saas_ref(**{**fern, "hires": 19000.0})
            log(page.inner_text("#runBig") == f"{sr['runway']:.1f}", "saas: 신규 채용 $19,000 → runway 갱신",
                page.inner_text("#runBig") + " vs " + f"{sr['runway']:.1f}")
            log(page.inner_text("#hireRun") == f"{sr['runway']:.1f} mo", "saas: 채용 후 runway 표시",
                page.inner_text("#hireRun"))
            page.fill("#hires", "0")
            page.wait_for_timeout(120)
            log(page.inner_text("#runBig") == "22.2", "saas: 채용 0 복귀", page.inner_text("#runBig"))

            # UI change: churn 1.86 → 3.0 → LTV:CAC changes
            page.fill("#churn", "3")
            page.wait_for_timeout(120)
            sc = saas_ref(**{**fern, "churn": 0.03})
            log(page.inner_text("#rsLtvCac") == f"{sc['ltvCac']:.1f}×", "saas: churn 3% → LTV:CAC 갱신",
                page.inner_text("#rsLtvCac") + " vs " + f"{sc['ltvCac']:.1f}×")
            page.fill("#churn", "1.86")
            page.wait_for_timeout(100)

            # preset hire2 → 9.6 mo
            page.click(".presets button[data-preset='hire2']")
            page.wait_for_timeout(150)
            s2 = saas_ref(**{**fern, "hires": 19000.0})
            log(page.inner_text("#runBig") == f"{s2['runway']:.1f}", "saas: 프리셋 hire2 → runway",
                page.inner_text("#runBig"))
            page.click(".presets button[data-preset='fernway']")
            page.wait_for_timeout(150)
            log(page.inner_text("#runBig") == "22.2", "saas: 프리셋 fernway 복귀", page.inner_text("#runBig"))

            # negative burn → runway infinite (cash-flow positive)
            page.fill("#opex", "20000")
            page.wait_for_timeout(120)
            log(page.inner_text("#runBig") == "∞", "saas: 흑자(순소진<0) → runway ∞", page.inner_text("#runBig"))
            page.fill("#opex", "47700")
            page.wait_for_timeout(100)
            log(page.inner_text("#runBig") == "22.2", "saas: opex 복귀", page.inner_text("#runBig"))

            rows = page.evaluate("document.querySelectorAll('#hireBody tr').length")
            log(rows >= 4, "saas: 채용 사다리 4행 이상", str(rows))

            hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.href)")
            log(any("bf5fada453" in h for h in hrefs), "saas: Ko-fi N°47 CTA 링크", "")
            log(any("4643298873" in h for h in hrefs), "saas: Etsy N°47 링크", "")
            rc_links = page.evaluate("Array.from(document.querySelectorAll('#resCta a')).map(a => a.href)")
            log(len(rc_links) == 3 and any("ko-fi.com/s/bf5fada453" in h for h in rc_links)
                and any("etsy.com/listing/4643298873" in h for h in rc_links),
                "saas: 결과 직하 CTA (세일 배지 + Ko-fi + Etsy) 3개", str(rc_links))
            page.screenshot(path=os.path.join(SHOTS, "calc_saas_desktop.png"), full_page=True)

            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "saas: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")

            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + "saas-unit-economics-runway-calculator.html", wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "saas: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "saas: 모바일 콘솔 에러 0", str(merr[:2]))
            mp.screenshot(path=os.path.join(SHOTS, "calc_saas_mobile.png"), full_page=True)
            mob.close()

            # ============================================================ cross-links / sitemap
            for name in ["etsy-fee-calculator.html", "1099-tax-calculator.html",
                         "airbnb-cohost-calculator.html", "homebuyer-cash-to-close-calculator.html"]:
                page.goto(base + name, wait_until="domcontentloaded")
                hrefs = page.evaluate("Array.from(document.querySelectorAll('footer a')).map(a => a.getAttribute('href'))")
                ok = all(any(new in h for h in hrefs) for new in
                         ["import-tariff-landed-cost-calculator.html", "restaurant-food-cost-calculator.html",
                          "saas-unit-economics-runway-calculator.html"])
                log(ok, f"교차링크: {name} 푸터에 신규 3종 링크", str(hrefs[-6:]))

            page.goto(base + "sitemap.xml", wait_until="domcontentloaded")
            body = page.inner_text("body")
            ok = all(u in body for u in ["import-tariff-landed-cost-calculator.html",
                                         "restaurant-food-cost-calculator.html",
                                         "saas-unit-economics-runway-calculator.html"])
            log(ok, "sitemap.xml: 신규 3종 URL 포함", "")
            page.goto(base + "kits.html", wait_until="domcontentloaded")
            hrefs = page.evaluate("Array.from(document.querySelectorAll('#free-tools a')).map(a => a.getAttribute('href'))")
            log(len(hrefs) == 17 and all(any(new in h for h in hrefs) for new in
                ["import-tariff-landed-cost-calculator.html", "restaurant-food-cost-calculator.html",
                 "saas-unit-economics-runway-calculator.html"]),
                "kits.html: 무료 계산기 카드 14개", str(len(hrefs)))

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
