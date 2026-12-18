#!/usr/bin/env python3
"""KoraKit Lab 무료 계산기 2종 추가분 로컬 검증 (Playwright headless, 로컬 HTTP 서버 자체 기동).

실행:  python3 tools/test_calculators2.py
검증:
  - airbnb-cohost-calculator.html / homebuyer-cash-to-close-calculator.html 콘솔 에러 0
  - 데스크톱 1440px · 모바일 390px 가로 넘침 없음(scrollWidth <= innerWidth)
  - 계산 함수를 JS에서 직접 호출해 파이썬 독립 계산과 대조 (Airbnb 6케이스, Homebuyer 7케이스)
  - UI 입력 변경 → 화면 숫자 갱신, 프리셋, 손익분기 점유율, PMI 소멸 시점
  - 스크린샷 저장 (screenshots/calc_airbnb_*.png, calc_home_*.png) — git add 하지 않음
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


# ---------------------------------------------------------------- python references
def cohost_ref(rate, occ, clean, stay, abnb, cohost, base, turn, other, nights=30, minstay=1):
    n = nights * occ
    stays = n / max(stay, minstay)
    nightly = n * rate
    cleaning = stays * clean
    gross = nightly + cleaning
    abnb_fee = gross * abnb
    payout = gross - abnb_fee
    turnover = stays * turn
    net_before = payout - turnover - other
    if base == "payout":
        fee_base = payout
    elif base == "net":
        fee_base = max(0.0, net_before)
    else:
        fee_base = gross
    cohost_fee = fee_base * cohost
    owner = payout - cohost_fee - turnover - other
    return dict(nights=n, stays=stays, nightly=nightly, cleaning=cleaning, gross=gross,
                abnb_fee=abnb_fee, payout=payout, fee_base=fee_base, cohost_fee=cohost_fee,
                turnover=turnover, other=other, owner=owner,
                margin=(owner / gross if gross > 0 else 0.0),
                per_night=(owner / n if n > 0 else 0.0))


def break_even_ref(inp):
    def f(o):
        return cohost_ref(**{**inp, "occ": o})["owner"]
    if f(1.0) < 0:
        return None
    if f(0.0) >= 0:
        return 0.0
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
    return hi


def pmt(monthly_rate, nper, pv):
    if nper <= 0:
        return 0.0
    if monthly_rate == 0:
        return pv / nper
    return pv * monthly_rate / (1 - (1 + monthly_rate) ** (-nper))


def months_to_80(loan, price, monthly_rate, payment):
    target = 0.8 * price
    if loan <= target + 1e-9:
        return 0
    if not (monthly_rate > 0) or not (payment > 0):
        return None
    bal = loan
    for m in range(1, 601):
        bal = bal * (1 + monthly_rate) - payment
        if bal <= target:
            return m
    return None


def home_ref(price, down_pct, rate, term, closing_pct, tax, ins, hoa, pmi_rate,
             other=0.0, seller=0.0, lender=0.0, earnest=0.0):
    down = price * down_pct
    loan = price - down
    ltv = loan / price if price > 0 else 0.0
    rm = rate / 12.0
    nper = int(term) * 12
    pi = pmt(rm, nper, loan)
    pmi_applies = ltv > 0.80 + 1e-9 and loan > 0
    pmi = loan * pmi_rate / 12.0 if pmi_applies else 0.0
    tax_m = tax / 12.0
    ins_m = ins / 12.0
    monthly = pi + tax_m + ins_m + pmi + hoa
    closing = price * closing_pct
    cash = down + closing + other - seller - lender - earnest
    interest = pi * nper - loan
    m80 = months_to_80(loan, price, rm, pi) if pmi_applies else 0
    pmi_total = (pmi * m80) if (pmi_applies and m80 is not None) else None
    return dict(down=down, loan=loan, ltv=ltv, pi=pi, pmi=pmi, pmi_applies=pmi_applies,
                tax_m=tax_m, ins_m=ins_m, monthly=monthly, closing=closing, cash=cash,
                interest=interest, m80=m80, pmi_total=pmi_total,
                cash_pct=(cash / price if price > 0 else 0.0))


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

            # ============ AIRBNB ============
            page.goto(base + "airbnb-cohost-calculator.html", wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "airbnb: 콘솔 에러 0", str(errors[:2]))

            d0 = dict(rate=185.0, occ=0.70, clean=95.0, stay=3.0, abnb=0.155, cohost=0.20,
                      base="gross", turn=125.0, other=240.0, nights=30, minstay=1)
            r0 = cohost_ref(**d0)
            log(page.inner_text("#netBig") == "$1,820", "airbnb: 기본값 오너 순수익 표시", page.inner_text("#netBig"))
            log(page.inner_text("#grossOut") == "$4,550", "airbnb: 기본값 월 총매출 표시", page.inner_text("#grossOut"))
            log(page.inner_text("#cohostOut") == "$910", "airbnb: 기본값 코호스트 수익 표시", page.inner_text("#cohostOut"))

            cases = [
                dict(d0),
                dict(d0, base="payout"),
                dict(d0, base="net"),
                dict(rate=120.0, occ=0.80, clean=65.0, stay=2.5, abnb=0.155, cohost=0.20,
                     base="payout", turn=85.0, other=180.0, nights=30, minstay=1),
                dict(rate=320.0, occ=0.55, clean=180.0, stay=5.0, abnb=0.155, cohost=0.20,
                     base="net", turn=210.0, other=420.0, nights=30, minstay=2),
                dict(rate=150.0, occ=0.45, clean=80.0, stay=2.0, abnb=0.16, cohost=0.12,
                     base="gross", turn=110.0, other=300.0, nights=31, minstay=3),
            ]
            for i, c in enumerate(cases):
                inp = dict(rate=c["rate"], occ=c["occ"], clean=c["clean"], stayLen=c["stay"],
                           minStay=c["minstay"], nights=c["nights"], abnbRate=c["abnb"],
                           cohostRate=c["cohost"], base=c["base"], turnover=c["turn"], other=c["other"])
                js = page.evaluate("(i) => window.KoraKitAirbnb.calculateCohost(i)", inp)
                ref = cohost_ref(c["rate"], c["occ"], c["clean"], c["stay"], c["abnb"], c["cohost"],
                                 c["base"], c["turn"], c["other"], c["nights"], c["minstay"])
                ok = (close(js["gross"], ref["gross"]) and close(js["abnbFee"], ref["abnb_fee"])
                      and close(js["cohostFee"], ref["cohost_fee"]) and close(js["ownerNet"], ref["owner"])
                      and close(js["nights"], ref["nights"], 1e-6) and close(js["stays"], ref["stays"], 1e-6)
                      and close(js["perNight"], ref["per_night"]) and close(js["margin"], ref["margin"], 1e-6))
                log(ok, f"airbnb: 계산 대조 케이스 {i + 1} (base {c['base']})",
                    f"js gross {js['gross']:.2f} abnb {js['abnbFee']:.2f} cohost {js['cohostFee']:.2f} owner {js['ownerNet']:.2f} | "
                    f"ref gross {ref['gross']:.2f} abnb {ref['abnb_fee']:.2f} cohost {ref['cohost_fee']:.2f} owner {ref['owner']:.2f}")

            # break-even occupancy for default (other costs 240) and for a case that never breaks even
            be = page.evaluate("(i) => window.KoraKitAirbnb.breakEvenOccupancy(i)",
                               dict(rate=d0["rate"], occ=d0["occ"], clean=d0["clean"], stayLen=d0["stay"],
                                    minStay=d0["minstay"], nights=d0["nights"], abnbRate=d0["abnb"],
                                    cohostRate=d0["cohost"], base=d0["base"], turnover=d0["turn"], other=d0["other"]))
            be_ref = break_even_ref(d0)
            log(close(be, be_ref, 1e-4), "airbnb: 손익분기 점유율 (기본값)", f"js {be*100:.4f}% ref {be_ref*100:.4f}%")
            be_owner = cohost_ref(**{**d0, "occ": be})["owner"]
            log(abs(be_owner) < 1.0, "airbnb: 손익분기 점유율에서 오너 순수익 ≈ 0", f"{be_owner:.4f}")
            never = page.evaluate("""(i) => window.KoraKitAirbnb.breakEvenOccupancy(i)""",
                                  dict(rate=150.0, occ=0.7, clean=80.0, stayLen=2.0, minStay=1,
                                       nights=30, abnbRate=0.155, cohostRate=0.90, base="gross",
                                       turnover=125.0, other=5000.0))
            log(never is None, "airbnb: 도달 불가 손익분기 → null", str(never))

            # UI: switch co-host base → payout, owner net changes
            base_before = page.inner_text("#netBig")
            page.select_option("#base", "payout")
            page.wait_for_timeout(120)
            after_payout = page.inner_text("#netBig")
            rp = cohost_ref(**{**d0, "base": "payout"})
            log(close(int(after_payout.replace("$", "").replace(",", "")), round(rp["owner"]), 1),
                "airbnb: 코호스트 베이스 변경 → 표시 갱신", f"{base_before} → {after_payout}")
            page.select_option("#base", "gross")
            page.wait_for_timeout(120)
            log(page.inner_text("#netBig") == "$1,820", "airbnb: 베이스 gross 복귀", page.inner_text("#netBig"))

            # UI: occupancy change 70 → 55
            page.fill("#occ", "55")
            page.wait_for_timeout(120)
            r55 = cohost_ref(**{**d0, "occ": 0.55})
            shown = page.inner_text("#netBig")
            log(shown == ("$" + format(round(r55["owner"]), ",")), "airbnb: 점유율 55% 입력 → 갱신", shown)
            # ladder has 5 rows and updates
            rows = page.evaluate("document.querySelectorAll('#ladderBody tr').length")
            log(rows == 5, "airbnb: 점유율 사다리 5행", str(rows))

            # preset beach
            page.click(".presets button[data-preset='beach']")
            page.wait_for_timeout(150)
            rb = cohost_ref(rate=320.0, occ=0.55, clean=180.0, stay=5.0, abnb=0.155, cohost=0.20,
                            base="net", turn=210.0, other=420.0, nights=30, minstay=2)
            log(page.inner_text("#netBig") == ("$" + format(round(rb["owner"]), ",")),
                "airbnb: 프리셋 beach → 오너 순수익", page.inner_text("#netBig"))
            # preset back to cabin
            page.click(".presets button[data-preset='cabin']")
            page.wait_for_timeout(150)
            log(page.inner_text("#netBig") == "$1,820", "airbnb: 프리셋 cabin 복귀", page.inner_text("#netBig"))
            page.screenshot(path=os.path.join(SHOTS, "calc_airbnb_desktop.png"), full_page=True)

            # CTA links present
            hrefs = page.evaluate("Array.from(document.querySelectorAll('a.btn')).map(a => a.href)")
            log(any("5cb2f6cd04" in h for h in hrefs) and any("6804ebd806" in h for h in hrefs),
                "airbnb: CTA N°36 · N°03B 링크", str(hrefs[:4]))

            # mobile 390
            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + "airbnb-cohost-calculator.html", wait_until="networkidle")
            mp.wait_for_timeout(300)
            sw = mp.evaluate("document.documentElement.scrollWidth")
            iw = mp.evaluate("window.innerWidth")
            log(sw <= iw, "airbnb: 모바일 390px 가로 넘침 없음", f"scrollWidth {sw} / innerWidth {iw}")
            log(len(merr) == 0, "airbnb: 모바일 콘솔 에러 0", str(merr[:2]))
            mp.screenshot(path=os.path.join(SHOTS, "calc_airbnb_mobile.png"), full_page=True)

            # ============ HOMEBUYER ============
            errors.clear()
            page.goto(base + "homebuyer-cash-to-close-calculator.html", wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "home: 콘솔 에러 0", str(errors[:2]))

            h0 = dict(price=412000.0, down=0.05, rate=7.23, term=30, closing=0.03, tax=4326.0,
                      ins=2400.0, hoa=45.0, pmi=0.0053, other=0.0, seller=0.0, lender=0.0, earnest=0.0)
            hr0 = home_ref(h0["price"], h0["down"], h0["rate"] / 100, h0["term"], h0["closing"], h0["tax"],
                           h0["ins"], h0["hoa"], h0["pmi"], h0["other"], h0["seller"], h0["lender"], h0["earnest"])
            log(page.inner_text("#cashBig") == "$32,960", "home: 기본값 캐시투클로즈 표시", page.inner_text("#cashBig"))
            log(page.inner_text("#monthlyOut") == "$3,443", "home: 기본값 월 상환액 표시", page.inner_text("#monthlyOut"))
            log(page.inner_text("#loanOut") == "$391,400", "home: 기본값 대출액 표시", page.inner_text("#loanOut"))
            log(page.inner_text("#pmiOut") == "$173", "home: 기본값 PMI 표시", page.inner_text("#pmiOut"))

            hcases = [
                dict(h0),
                dict(h0, down=0.20),
                dict(price=300000.0, down=0.10, rate=6.85, term=30, closing=0.025, tax=3150.0,
                     ins=1800.0, hoa=25.0, pmi=0.0062, other=0.0, seller=0.0, lender=0.0, earnest=0.0),
                dict(h0, other=2255.0, seller=5000.0, lender=1200.0, earnest=8000.0),
                dict(price=380000.0, down=0.15, rate=6.50, term=15, closing=0.035, tax=3800.0,
                     ins=2100.0, hoa=0.0, pmi=0.0045, other=900.0, seller=3000.0, lender=0.0, earnest=5000.0),
                dict(price=250000.0, down=0.03, rate=0.0, term=30, closing=0.02, tax=2500.0,
                     ins=1500.0, hoa=0.0, pmi=0.008, other=0.0, seller=0.0, lender=0.0, earnest=0.0),
                dict(h0, price=500000.0, down=0.12, rate=7.5, term=30, closing=0.04, tax=6000.0,
                     ins=3000.0, hoa=120.0, pmi=0.0075, other=1500.0, seller=4000.0, lender=800.0, earnest=10000.0),
            ]
            for i, c in enumerate(hcases):
                inp = dict(price=c["price"], downPct=c["down"], rate=c["rate"] / 100, termYears=c["term"],
                           closingPct=c["closing"], annualTax=c["tax"], annualIns=c["ins"], hoa=c["hoa"],
                           pmiRate=c["pmi"], otherBefore=c["other"], sellerCredit=c["seller"],
                           lenderCredit=c["lender"], earnest=c["earnest"])
                js = page.evaluate("(i) => window.KoraKitHome.calculateHome(i)", inp)
                ref = home_ref(c["price"], c["down"], c["rate"] / 100, c["term"], c["closing"], c["tax"], c["ins"],
                               c["hoa"], c["pmi"], c["other"], c["seller"], c["lender"], c["earnest"])
                ok = (close(js["down"], ref["down"]) and close(js["loan"], ref["loan"])
                      and close(js["ltv"], ref["ltv"], 1e-9) and close(js["pi"], ref["pi"])
                      and close(js["pmi"], ref["pmi"]) and close(js["monthly"], ref["monthly"])
                      and close(js["closing"], ref["closing"]) and close(js["cash"], ref["cash"])
                      and close(js["totalInterest"], ref["interest"], 0.05)
                      and (js["monthsTo80"] == ref["m80"]))
                log(ok, f"home: 계산 대조 케이스 {i + 1}",
                    f"js cash {js['cash']:.2f} monthly {js['monthly']:.2f} pi {js['pi']:.2f} pmi {js['pmi']:.2f} m80 {js['monthsTo80']} | "
                    f"ref cash {ref['cash']:.2f} monthly {ref['monthly']:.2f} pi {ref['pi']:.2f} pmi {ref['pmi']:.2f} m80 {ref['m80']}")
                if i == 0:
                    log(js["pmiApplies"] is True and close(js["pmiTotal"], ref["pmi_total"], 0.05),
                        "home: 기본값 PMI 소멸 시점·총액", f"month {js['monthsTo80']} total {js['pmiTotal']:.2f}")

            # PMI boundary: 20% down → no PMI
            js20 = page.evaluate("(i) => window.KoraKitHome.calculateHome(i)", dict(
                price=412000.0, downPct=0.20, rate=0.0723, termYears=30, closingPct=0.03, annualTax=4326.0,
                annualIns=2400.0, hoa=45.0, pmiRate=0.0053, otherBefore=0.0, sellerCredit=0.0,
                lenderCredit=0.0, earnest=0.0))
            log(js20["pmiApplies"] is False and js20["pmi"] == 0, "home: 20% 다운 → PMI 0",
                f"ltv {js20['ltv']*100:.1f}% pmi {js20['pmi']}")

            # UI: preset twenty → monthly drops, no PMI callout
            page.click(".presets button[data-preset='twenty']")
            page.wait_for_timeout(150)
            log(page.inner_text("#pmiOut") == "$0", "home: 프리셋 20% 다운 → PMI $0", page.inner_text("#pmiOut"))
            log("No PMI" in page.inner_text("#pmiOff"), "home: 20% 다운 → No PMI 문구", page.inner_text("#pmiOff"))
            r20 = home_ref(h0["price"], 0.20, h0["rate"] / 100, h0["term"], h0["closing"], h0["tax"], h0["ins"],
                           h0["hoa"], h0["pmi"], h0["other"], h0["seller"], h0["lender"], h0["earnest"])
            log(page.inner_text("#cashBig") == ("$" + format(round(r20["cash"]), ",")),
                "home: 프리셋 20% 다운 → 캐시투클로즈", page.inner_text("#cashBig"))
            log(page.inner_text("#monthlyOut") == ("$" + format(round(r20["monthly"]), ",")),
                "home: 프리셋 20% 다운 → 월 상환액", page.inner_text("#monthlyOut"))

            # UI: add seller credit + earnest → cash reduces
            page.click("details.adv summary")
            page.fill("#seller", "5000")
            page.fill("#earnest", "8000")
            page.wait_for_timeout(150)
            rcred = home_ref(h0["price"], 0.20, h0["rate"] / 100, h0["term"], h0["closing"], h0["tax"], h0["ins"],
                             h0["hoa"], h0["pmi"], h0["other"], 5000.0, h0["lender"], 8000.0)
            log(page.inner_text("#cashBig") == ("$" + format(round(rcred["cash"]), ",")),
                "home: 셀러 크레딧·에스크로우 입력 → 캐시 감소", page.inner_text("#cashBig"))

            # preset back to first home
            page.click(".presets button[data-preset='first']")
            page.wait_for_timeout(150)
            log(page.inner_text("#cashBig") == "$32,960", "home: 프리셋 first 복귀", page.inner_text("#cashBig"))

            # ladder rows and update
            rows = page.evaluate("document.querySelectorAll('#ladderBody tr').length")
            log(rows == 5, "home: 다운페이 사다리 5행", str(rows))
            ladder20 = page.evaluate("document.querySelectorAll('#ladderBody tr')[3].innerText")
            log("20%" in ladder20 and "$0" in ladder20, "home: 사다리 20% 행 PMI $0", ladder20.replace("\n", " | "))

            page.screenshot(path=os.path.join(SHOTS, "calc_home_desktop.png"), full_page=True)

            hrefs = page.evaluate("Array.from(document.querySelectorAll('a.btn')).map(a => a.href)")
            log(any("08cfc73d40" in h for h in hrefs), "home: CTA N°27 링크", str(hrefs[:3]))

            # mobile 390
            mp2 = mob.new_page()
            merr2 = []
            mp2.on("console", lambda m: merr2.append(m.text) if m.type == "error" else None)
            mp2.on("pageerror", lambda e: merr2.append(str(e)))
            mp2.goto(base + "homebuyer-cash-to-close-calculator.html", wait_until="networkidle")
            mp2.wait_for_timeout(300)
            sw2 = mp2.evaluate("document.documentElement.scrollWidth")
            iw2 = mp2.evaluate("window.innerWidth")
            log(sw2 <= iw2, "home: 모바일 390px 가로 넘침 없음", f"scrollWidth {sw2} / innerWidth {iw2}")
            log(len(merr2) == 0, "home: 모바일 콘솔 에러 0", str(merr2[:2]))
            mp2.screenshot(path=os.path.join(SHOTS, "calc_home_mobile.png"), full_page=True)

            browser.close()
    finally:
        srv.shutdown()

    passed = sum(1 for ok, _ in results if ok)
    print(f"\n{passed}/{len(results)} passed")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
