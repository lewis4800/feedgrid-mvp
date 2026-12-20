#!/usr/bin/env python3
"""KoraKit Lab 무료 계산기 11·12호 검증 — Playwright headless, 로컬 HTTP 서버 자체 기동.

실행:  python3 tools/test_calculators6.py
검증:
  - wedding-budget-vendor-calculator.html (11호) 콘솔 에러 0, 계산 로직 9케이스 JS↔Python 대조
  - home-renovation-roi-bid-calculator.html (12호) 콘솔 에러 0, 계산 로직 7케이스 JS↔Python 대조
  - 데스크톱 1440px · 모바일 390px 가로 넘침 없음(scrollWidth <= innerWidth), 폼/결과 겹침 없음
  - 기본값 표시, 프리셋 4종, UI 입력 변경 → 화면 숫자 갱신, 경고 문구
  - 결과 큰 숫자 직하 CTA (N°57 / N°58 — Etsy 실링크 + Payhip + kits.html#kit-*), 교차링크(푸터 12종)
  - sitemap.xml 12종, kits.html 무료 계산기 카드 12개 + Twelve working calculators, index.html 링크
  - JSON-LD WebApplication + FAQPage 파싱, canonical / title / meta description
  - 스크린샷 저장 (screenshots/calc_wedding_*.png, calc_renovation_*.png) — git add 하지 않음
"""
import os
import sys
import json
import math
import datetime
import threading
import functools
import http.server
import socketserver

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SHOTS = os.path.join(ROOT, "screenshots")
os.makedirs(SHOTS, exist_ok=True)

MONTHS = ["January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December"]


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


def roi_str(v):
    return ("\u2212" if v < 0 else "") + f"{abs(v) * 100:.1f}%"


# ------------------------------------------------------------------ wedding reference
REGIONS = {
    "northeast": dict(label="Northeast / Mid-Atlantic metro",
                      weights=dict(venue=.26, catering=.34, photo=.08, florals=.08, music=.05, attire=.07, stationery=.04, rings=.08)),
    "west": dict(label="West Coast metro",
                 weights=dict(venue=.24, catering=.32, photo=.10, florals=.09, music=.06, attire=.07, stationery=.03, rings=.09)),
    "midwest": dict(label="Midwest & South",
                    weights=dict(venue=.22, catering=.36, photo=.08, florals=.07, music=.05, attire=.08, stationery=.05, rings=.09)),
    "destination": dict(label="Destination wedding",
                        weights=dict(venue=.18, catering=.30, photo=.12, florals=.09, music=.06, attire=.07, stationery=.03, rings=.15)),
}
WCATS = ["venue", "catering", "photo", "florals", "music", "attire", "stationery", "rings"]


def fmt_long(d):
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"


def wedding_ref(inp):
    rkey = inp["region"] if inp.get("region") in REGIONS else "northeast"
    w = REGIONS[rkey]["weights"]
    budget = r2(max(0.0, float(inp.get("budget", 0))))
    guests = int(math.floor(max(0.0, float(inp.get("guests", 0)))))
    plate = max(0.0, float(inp.get("plate", 0)))
    service = min(100.0, max(0.0, float(inp.get("servicePct", 0)))) / 100.0
    deposit = min(100.0, max(0.0, float(inp.get("depositPct", 0)))) / 100.0
    lead = int(max(0.0, float(inp.get("leadDays", 0))))
    eff = r2(plate * (1 + service))
    svc = r2(plate * service)
    catering = r2(guests * eff)
    c_bench = r2(budget * w["catering"])
    c_var = r2(catering - c_bench)
    c_share = catering / budget if budget > 0 else 0.0
    points = (c_share - w["catering"]) * 100.0
    remaining = r2(max(0.0, budget - catering))
    shortfall = r2(max(0.0, catering - budget))
    other_w = sum(w[c] for c in WCATS if c != "catering")
    other_bench = r2(budget * other_w)
    scale = remaining / (budget * other_w) if (budget > 0 and other_w > 0) else 0.0
    cats = {}
    for c in WCATS:
        cw = w[c]
        bench = r2(budget * cw)
        plan = catering if c == "catering" else (r2(remaining * (cw / other_w)) if other_w > 0 else 0.0)
        dep = r2(plan * deposit)
        bal = r2(plan - dep)
        cats[c] = dict(weight=cw, benchmark=bench, plan=plan, variance=r2(plan - bench), deposit=dep, balance=bal)
    total_plan = catering if shortfall > 0 else r2(budget)
    total_dep = r2(total_plan * deposit)
    total_bal = r2(total_plan - total_dep)
    all_in = budget / guests if guests > 0 else 0.0
    wdate = datetime.date.fromisoformat(inp["date"]) if inp.get("date") else None
    bdate = (wdate - datetime.timedelta(days=lead)) if wdate else None
    today = datetime.date.today()
    d_wed = (wdate - today).days if wdate else None
    d_bal = (bdate - today).days if bdate else None
    max_guests = int(math.floor((budget * w["catering"]) / eff)) if eff > 0 else 0
    max_plate = r2((budget * w["catering"]) / guests / (1 + service)) if guests > 0 else 0.0
    return dict(region=rkey, budget=budget, guests=guests, effPlate=eff, svcPerGuest=svc, cateringCost=catering,
                cateringShare=c_share, cateringBenchmark=c_bench, cateringVariance=c_var, points=points,
                remaining=remaining, shortfall=shortfall, otherBenchmark=other_bench, scale=scale, cats=cats,
                totalPlan=total_plan, totalDeposit=total_dep, totalBalance=total_bal, allInPerGuest=all_in,
                balanceLabel=fmt_long(bdate) if bdate else "", daysToWedding=d_wed, daysToBalance=d_bal,
                maxGuestsAtBenchmark=max_guests, maxPlateAtBenchmark=max_plate)


def wcase(**kw):
    d = dict(budget=45000, guests=120, region="northeast", plate=145, servicePct=20, depositPct=30,
             date="2027-06-12", leadDays=30)
    d.update(kw)
    return d


WEDDING_CASES = [
    wcase(),
    wcase(budget=29000, guests=110, region="midwest", plate=85, servicePct=18, depositPct=25),
    wcase(budget=38000, guests=90, region="west", plate=135, servicePct=22, depositPct=35, leadDays=21),
    wcase(budget=39000, guests=70, region="destination", plate=115, servicePct=20, depositPct=40, leadDays=60),
    wcase(budget=15000, guests=120),  # catering exceeds budget → shortfall
    wcase(budget=0, guests=0, plate=145),  # zero state
    wcase(budget=60000, guests=80, region="northeast", plate=110, servicePct=20, depositPct=20,
          date="2027-09-18", leadDays=45),  # below benchmark
    wcase(budget=52000, guests=135, region="west", plate=128, servicePct=19.5, depositPct=33,
          date="2028-05-06", leadDays=14),  # non-integer service %
    wcase(budget=30000, guests=90, region="midwest", plate=95, servicePct=20, depositPct=30, leadDays=30),  # exactly in line?
]


# ------------------------------------------------------------------ renovation reference
SCOPES = {
    "kitchen": dict(weights=dict(kitchen=.34, baths=.22, flooring=.12, exterior=.08, sys=.07, surfaces=.06, fees=.06, fixtures=.05)),
    "whole": dict(weights=dict(kitchen=.18, baths=.14, flooring=.18, exterior=.14, sys=.12, surfaces=.09, fees=.08, fixtures=.07)),
    "basement": dict(weights=dict(kitchen=.10, baths=.12, flooring=.20, exterior=.10, sys=.16, surfaces=.10, fees=.10, fixtures=.12)),
    "outdoor": dict(weights=dict(kitchen=.04, baths=.04, flooring=.10, exterior=.40, sys=.08, surfaces=.06, fees=.10, fixtures=.18)),
    "systems": dict(weights=dict(kitchen=.02, baths=.04, flooring=.06, exterior=.22, sys=.42, surfaces=.08, fees=.10, fixtures=.06)),
}
RCATS = ["kitchen", "baths", "flooring", "exterior", "sys", "surfaces", "fees", "fixtures"]


def reno_ref(inp):
    skey = inp["scope"] if inp.get("scope") in SCOPES else "kitchen"
    w = SCOPES[skey]["weights"]
    budget = r2(max(0.0, float(inp.get("budget", 0))))
    area = max(0.0, float(inp.get("area", 0)))
    cont = min(100.0, max(0.0, float(inp.get("contingencyPct", 0)))) / 100.0
    home = r2(max(0.0, float(inp.get("homeValue", 0))))
    after = r2(max(0.0, float(inp.get("afterValue", 0))))
    names = ["Bid A", "Bid B", "Bid C"]
    inputs = [max(0.0, float(inp.get(k, 0))) for k in ("bidA", "bidB", "bidC")]
    bids = []
    for i, v in enumerate(inputs):
        if v > 0:
            b = r2(v)
            c = r2(b * cont)
            bids.append(dict(name=names[i], bid=b, contingency=c, allIn=r2(b + c)))
    min_bid, max_bid, best_idx = 0.0, 0.0, -1
    if bids:
        min_bid = max_bid = bids[0]["bid"]
        best_idx = 0
        for j in range(1, len(bids)):
            if bids[j]["bid"] < min_bid:
                min_bid = bids[j]["bid"]
                best_idx = j
            if bids[j]["bid"] > max_bid:
                max_bid = bids[j]["bid"]
    max_allowed = r2(budget / (1 + cont)) if budget > 0 else 0.0
    added = r2(after - home)
    gain_pct = added / home if home > 0 else 0.0
    for k, x in enumerate(bids):
        x["isBest"] = (k == best_idx)
        x["budgetGap"] = r2(budget - x["allIn"])
        x["netGain"] = r2(added - x["allIn"])
        x["roi"] = x["netGain"] / x["allIn"] if x["allIn"] > 0 else 0.0
        x["recoup"] = added / x["allIn"] if x["allIn"] > 0 else 0.0
        x["perSqft"] = x["allIn"] / area if area > 0 else 0.0
        x["bidPerSqft"] = x["bid"] / area if area > 0 else 0.0
    best_bid = cont_amt = all_in = gap = net = roi = recoup = cps = bps = spread = spread_pct = 0.0
    best_name = ""
    over = False
    over_amt = 0.0
    if bids:
        b = bids[best_idx]
        best_bid, best_name, cont_amt, all_in = b["bid"], b["name"], b["contingency"], b["allIn"]
        gap, over = b["budgetGap"], (budget > 0 and b["allIn"] > budget + 0.005)
        over_amt = r2(b["allIn"] - budget) if over else 0.0
        net, roi, recoup = b["netGain"], b["roi"], b["recoup"]
        cps, bps = b["perSqft"], b["bidPerSqft"]
        spread = r2(max_bid - min_bid)
        spread_pct = spread / min_bid if min_bid > 0 else 0.0
    cats = {}
    for c in RCATS:
        cw = w[c]
        plan = r2(budget * cw)
        cats[c] = dict(weight=cw, plan=plan, perSqft=plan / area if area > 0 else 0.0)
    return dict(scope=skey, budget=budget, area=area, bestName=best_name, bestBid=best_bid,
                contingencyAmt=cont_amt, allIn=all_in, budgetGap=gap, overBudget=over, overAmt=over_amt,
                maxBidAllowed=max_allowed, valueAdded=added, gainPct=gain_pct, netGain=net, roi=roi, recoup=recoup,
                costPerSqft=cps, bidPerSqft=bps, budgetPerSqft=(budget / area if area > 0 else 0.0),
                spread=spread, spreadPct=spread_pct, bids=bids, cats=cats, bidCount=len(bids))


def rcase(**kw):
    d = dict(budget=60000, area=1800, scope="kitchen", contingencyPct=15,
             bidA=58000, bidB=63500, bidC=71000, homeValue=520000, afterValue=595000)
    d.update(kw)
    return d


RENO_CASES = [
    rcase(),
    rcase(budget=120000, area=2400, scope="whole", bidA=112000, bidB=124000, bidC=139500, homeValue=480000, afterValue=615000),
    rcase(budget=45000, area=900, scope="basement", contingencyPct=20, bidA=46000, bidB=43000, bidC=49000, homeValue=560000, afterValue=612000),
    rcase(budget=22000, area=1600, scope="outdoor", contingencyPct=10, bidA=21500, bidB=24000, bidC=26500, homeValue=430000, afterValue=462000),
    rcase(budget=50000, area=1200, contingencyPct=10, bidA=45000, bidB=52000, bidC=0, homeValue=400000, afterValue=445000),
    rcase(budget=30000, area=1500, scope="systems", contingencyPct=20, bidA=26000, bidB=0, bidC=0, homeValue=300000, afterValue=350000),
    rcase(budget=40000, area=0, scope="kitchen", contingencyPct=12.5, bidA=40000, bidB=40000, bidC=40000, homeValue=300000, afterValue=360000),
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


CALCS12 = ["etsy-fee-calculator.html", "1099-tax-calculator.html", "airbnb-cohost-calculator.html",
           "homebuyer-cash-to-close-calculator.html", "import-tariff-landed-cost-calculator.html",
           "restaurant-food-cost-calculator.html", "saas-unit-economics-runway-calculator.html",
           "tiktok-shop-margin-calculator.html", "debt-snowball-avalanche-fire-calculator.html",
           "small-business-quarterly-tax-calculator.html", "wedding-budget-vendor-calculator.html",
           "home-renovation-roi-bid-calculator.html",
           "airbnb-str-tax-depreciation-calculator.html", "youtube-rpm-creator-profit-calculator.html",
           "gc-construction-job-cost-retainage-calculator.html"]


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
    log(canon.endswith(label + ".html") and len(desc) > 80, f"{label}: canonical · meta description", canon)


def no_overlap(page, label):
    """form 카드와 result 패널이 겹치지 않는지 (desktop: 가로 분리 / mobile: 세로 분리)."""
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


def main():
    srv, port = start_server()
    base = f"http://127.0.0.1:{port}/"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)

            # ============================================================ 11호 — wedding budget
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + "wedding-budget-vendor-calculator.html", wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "wedding: 콘솔 에러 0", str(errors[:2]))
            check_jsonld(page, "wedding-budget-vendor-calculator", "Wedding Budget")

            w0 = wedding_ref(WEDDING_CASES[0])
            log(page.inner_text("#leftBig") == "$24,120", "wedding: 기본값 잔여 예산 $24,120", page.inner_text("#leftBig"))
            log(page.inner_text("#leftLab") == "after $20,880 catering \u2014 46.4% of your $45,000 budget",
                "wedding: 기본 라벨", page.inner_text("#leftLab"))
            log(page.inner_text("#rsGuest") == "$375" and page.inner_text("#rsCatering") == "$174",
                "wedding: 1인당 총액 $375 · 식대 $174", page.inner_text("#rsGuest") + " / " + page.inner_text("#rsCatering"))
            log(page.inner_text("#rsDeposit") == "$13,500", "wedding: 계약금 $13,500", page.inner_text("#rsDeposit"))
            log(page.inner_text("#lCatering") == "$20,880" and page.inner_text("#lBenchCatering") == "$15,300"
                and page.inner_text("#lVariance") == "+$5,580",
                "wedding: 식대 $20,880 · 벤치마크 $15,300 · 초과 +$5,580",
                " ".join([page.inner_text("#lCatering"), page.inner_text("#lBenchCatering"), page.inner_text("#lVariance")]))
            log(page.inner_text("#lLeft") == "$24,120" and page.inner_text("#lBenchOther") == "$29,700"
                and page.inner_text("#lScale") == "81.2% of benchmark",
                "wedding: 기타 7개 $24,120 / $29,700 · 81.2%",
                " ".join([page.inner_text("#lLeft"), page.inner_text("#lBenchOther"), page.inner_text("#lScale")]))
            log(page.inner_text("#lTotalPlan") == "$45,000" and page.inner_text("#lDeposit") == "$13,500"
                and page.inner_text("#lBalance") == "$31,500",
                "wedding: 총액 $45,000 · 계약금 $13,500 · 잔금 $31,500",
                " ".join([page.inner_text("#lTotalPlan"), page.inner_text("#lDeposit"), page.inner_text("#lBalance")]))
            log("May 13, 2027" in page.inner_text("#lBalSub") and "30 days before" in page.inner_text("#lBalSub"),
                "wedding: 잔금일 May 13, 2027 (30일 전)", page.inner_text("#lBalSub"))
            log(page.inner_text("#cgGuest") == "$174" and "$145 plate + $29" in page.inner_text("#cgGuestSub")
                and page.inner_text("#cgGap") == "+$5,580",
                "wedding: callout 1인당 $174 ($145 + $29) · 갭 +$5,580",
                page.inner_text("#cgGuest") + " | " + page.inner_text("#cgGuestSub"))
            sched_rows = page.evaluate("document.querySelectorAll('#schedBody tr').length")
            sched_txt = page.inner_text("#schedBody")
            log(sched_rows == 2 and "$13,500" in sched_txt and "$31,500" in sched_txt and "May 13, 2027" in sched_txt
                and "due now" in sched_txt, "wedding: 결제 일정 2행 (계약금 due now · 잔금 May 13, 2027)", sched_txt.replace("\n", " | ")[:160])
            log(page.evaluate("document.querySelectorAll('#vendorBody tr').length") == 9
                and page.evaluate("document.querySelectorAll('#vendorBody tr.here').length") == 1
                and "Catering & bar" in page.inner_text("#vendorBody tr.here")
                and "$20,880" in page.inner_text("#vendorBody tr.here"),
                "wedding: 업체 배분 8행+합계 · 식대 행 하이라이트",
                page.inner_text("#vendorBody tr.here").replace("\n", " ")[:120])
            log(page.evaluate("document.querySelectorAll('#guestBody tr').length") == 7
                and page.evaluate("document.querySelectorAll('#guestBody tr.here').length") == 1
                and page.inner_text("#guestBody tr.here").startswith("120"),
                "wedding: 하객 사다리 7행 · 현재 120", page.inner_text("#guestBody tr.here").replace("\n", " "))
            log(page.evaluate("document.querySelectorAll('#plateBody tr').length") == 6
                and page.evaluate("document.querySelectorAll('#plateBody tr.here').length") == 1
                and page.inner_text("#plateBody tr.here").startswith("$145"),
                "wedding: 1인당 식대 사다리 6행 · 현재 $145", page.inner_text("#plateBody tr.here").replace("\n", " "))
            log(page.evaluate("document.querySelectorAll('#regionBody tr').length") == 4
                and page.evaluate("document.querySelectorAll('#regionBody tr.here').length") == 1
                and "Northeast / Mid-Atlantic metro" in page.inner_text("#regionBody tr.here"),
                "wedding: 지역 가중치 4행 · 현재 Northeast", page.inner_text("#regionBody tr.here").replace("\n", " "))
            log("Catering takes 46.4% of the budget" in page.inner_text("#warn") and "12.4 points above" in page.inner_text("#warn")
                and "87 guests" in page.inner_text("#warn"),
                "wedding: 기본 경고 (벤치마크 초과 · 87명 · $106 plate)", page.inner_text("#warn")[:150])

            # JS vs Python — 9 cases
            for i, c in enumerate(WEDDING_CASES):
                js = page.evaluate("(i) => window.KoraKitWedding.calculateWedding(i)", c)
                ref = wedding_ref(c)
                ok = (close(js["effPlate"], ref["effPlate"], 0.011) and close(js["svcPerGuest"], ref["svcPerGuest"], 0.011)
                      and close(js["cateringCost"], ref["cateringCost"]) and close(js["cateringBenchmark"], ref["cateringBenchmark"])
                      and close(js["cateringVariance"], ref["cateringVariance"]) and close(js["points"], ref["points"], 0.001)
                      and close(js["remaining"], ref["remaining"]) and close(js["shortfall"], ref["shortfall"])
                      and close(js["otherBenchmark"], ref["otherBenchmark"]) and close(js["scale"], ref["scale"], 1e-6)
                      and close(js["totalPlan"], ref["totalPlan"]) and close(js["totalDeposit"], ref["totalDeposit"])
                      and close(js["totalBalance"], ref["totalBalance"]) and close(js["allInPerGuest"], ref["allInPerGuest"], 0.01)
                      and js["balanceLabel"] == ref["balanceLabel"]
                      and js["maxGuestsAtBenchmark"] == ref["maxGuestsAtBenchmark"]
                      and close(js["maxPlateAtBenchmark"], ref["maxPlateAtBenchmark"], 0.011))
                for cat in WCATS:
                    jc = next(x for x in js["cats"] if x["id"] == cat)
                    rc = ref["cats"][cat]
                    ok = ok and close(jc["benchmark"], rc["benchmark"]) and close(jc["plan"], rc["plan"])
                    ok = ok and close(jc["variance"], rc["variance"]) and close(jc["deposit"], rc["deposit"])
                    ok = ok and close(jc["balance"], rc["balance"])
                log(ok, f"wedding: 계산 대조 케이스 {i + 1} ({c['region']} ${c['budget']:,} · {c['guests']}명 · ${c['plate']} plate)",
                    f"js eff {js['effPlate']} catering {js['cateringCost']} left {js['remaining']} short {js['shortfall']} scale {js['scale']:.4f} "
                    f"dep {js['totalDeposit']} bal {js['totalBalance']} vs ref {ref['effPlate']} {ref['cateringCost']} {ref['remaining']} {ref['shortfall']} {ref['scale']:.4f} {ref['totalDeposit']} {ref['totalBalance']}")

            # UI: guest count 80
            page.fill("#guests", "80")
            page.wait_for_timeout(150)
            wg = wedding_ref(wcase(guests=80))
            log(page.inner_text("#leftBig") == money0(wg["remaining"]) and page.inner_text("#rsGuest") == money0(wg["allInPerGuest"])
                and page.inner_text("#lVariance").startswith("\u2212") and page.evaluate("document.getElementById('warn').hidden"),
                "wedding: 하객 80명 → 잔여·1인당 총액 갱신 · 벤치마크 하회(−) · 경고 없음",
                page.inner_text("#leftBig") + " / " + page.inner_text("#rsGuest") + " / " + page.inner_text("#lVariance"))
            page.fill("#guests", "120")
            page.wait_for_timeout(120)
            log(page.inner_text("#leftBig") == "$24,120", "wedding: 하객 120명 복귀", page.inner_text("#leftBig"))

            # UI: plate 175
            page.fill("#plate", "175")
            page.wait_for_timeout(150)
            wp = wedding_ref(wcase(plate=175))
            log(page.inner_text("#leftBig") == money0(wp["remaining"]) and page.inner_text("#rsCatering") == "$210",
                "wedding: plate $175 → $210/명 · 잔여 갱신", page.inner_text("#leftBig") + " / " + page.inner_text("#rsCatering"))
            page.fill("#plate", "145")
            page.wait_for_timeout(120)

            # UI: region midwest
            page.select_option("#region", "midwest")
            page.wait_for_timeout(150)
            wm = wedding_ref(wcase(region="midwest"))
            log(page.inner_text("#lBenchCatering") == "$16,200" and page.inner_text("#lScale") == pct1(wm["scale"]) + " of benchmark"
                and page.inner_text("#leftBig") == "$24,120",
                "wedding: Midwest → 벤치마크 $16,200 · 배분율 83.8%", page.inner_text("#lBenchCatering") + " / " + page.inner_text("#lScale"))
            page.select_option("#region", "northeast")
            page.wait_for_timeout(120)

            # UI: service 0
            page.fill("#service", "0")
            page.wait_for_timeout(150)
            ws = wedding_ref(wcase(servicePct=0))
            log(page.inner_text("#rsCatering") == "$145" and page.inner_text("#leftBig") == money0(ws["remaining"])
                and "Service charge & tax is 0%" in page.inner_text("#warn"),
                "wedding: 서비스·세금 0% → $145/명 · 잔여 갱신 · 경고", page.inner_text("#rsCatering") + " " + page.inner_text("#leftBig"))
            page.fill("#service", "20")
            page.wait_for_timeout(120)

            # UI: deposit 20
            page.fill("#deposit", "20")
            page.wait_for_timeout(150)
            wd = wedding_ref(wcase(depositPct=20))
            log(page.inner_text("#rsDeposit") == money0(wd["totalDeposit"]) and page.inner_text("#lBalance") == money0(wd["totalBalance"])
                and page.inner_text("#rsDeposit") == "$9,000" and page.inner_text("#lBalance") == "$36,000",
                "wedding: 계약금 20% → $9,000 · 잔금 $36,000", page.inner_text("#rsDeposit") + " / " + page.inner_text("#lBalance"))
            page.fill("#deposit", "30")
            page.wait_for_timeout(120)

            # UI: lead 45 → balance date Apr 28, 2027
            page.fill("#lead", "45")
            page.wait_for_timeout(150)
            log("April 28, 2027" in page.inner_text("#lBalSub"), "wedding: 잔금 45일 전 → April 28, 2027", page.inner_text("#lBalSub"))
            page.fill("#lead", "30")
            page.wait_for_timeout(120)

            # UI: shortfall (300 guests → 300×$174 = $52,200 > $45,000)
            page.fill("#guests", "300")
            page.wait_for_timeout(150)
            log(page.inner_text("#leftBig") == "$0" and "over your $45,000 budget" in page.inner_text("#leftLab")
                and "exceeds the" in page.inner_text("#warn"),
                "wedding: 하객 300명 → 예산 초과 $0 · 경고", page.inner_text("#leftLab")[:90] + " | " + page.inner_text("#warn")[:90])
            page.fill("#guests", "120")
            page.wait_for_timeout(120)
            log(page.inner_text("#leftBig") == "$24,120", "wedding: 하객 120명 복귀(초과 해소)", page.inner_text("#leftBig"))

            # UI: zero budget / zero guests warnings
            page.fill("#budget", "0")
            page.wait_for_timeout(150)
            log(page.inner_text("#leftBig") == "$0" and "Enter a total wedding budget" in page.inner_text("#warn"),
                "wedding: 예산 0 → 경고", page.inner_text("#warn")[:90])
            page.click(".presets button[data-preset='midatlantic']")
            page.wait_for_timeout(150)
            log(page.inner_text("#leftBig") == "$24,120" and page.input_value("#budget") == "45000",
                "wedding: 프리셋 Mid-Atlantic 복귀", page.inner_text("#leftBig"))

            # presets
            page.click(".presets button[data-preset='midwest']")
            page.wait_for_timeout(150)
            pm = wedding_ref(wcase(budget=29000, guests=110, region="midwest", plate=85, servicePct=18, depositPct=25))
            log(page.inner_text("#leftBig") == money0(pm["remaining"]) and page.input_value("#region") == "midwest",
                "wedding: 프리셋 Midwest $29,000 → 잔여 갱신", page.inner_text("#leftBig") + " vs " + money0(pm["remaining"]))
            page.click(".presets button[data-preset='destination']")
            page.wait_for_timeout(150)
            pd = wedding_ref(wcase(budget=39000, guests=70, region="destination", plate=115, servicePct=20, depositPct=40, leadDays=60))
            log(page.inner_text("#leftBig") == money0(pd["remaining"]) and page.input_value("#region") == "destination",
                "wedding: 프리셋 Destination $39,000 → 잔여 갱신", page.inner_text("#leftBig") + " vs " + money0(pd["remaining"]))
            log("April 13, 2027" in page.inner_text("#lBalSub") and "May 13, 2027" not in page.inner_text("#lBalSub"),
                "wedding: Destination 60일 전 → April 13, 2027", page.inner_text("#lBalSub"))
            page.click(".presets button[data-preset='west']")
            page.wait_for_timeout(150)
            pw = wedding_ref(wcase(budget=38000, guests=90, region="west", plate=135, servicePct=22, depositPct=35, leadDays=21))
            log(page.inner_text("#leftBig") == money0(pw["remaining"]), "wedding: 프리셋 West Coast $38,000", page.inner_text("#leftBig"))
            page.click(".presets button[data-preset='midatlantic']")
            page.wait_for_timeout(150)
            log(page.inner_text("#leftBig") == "$24,120" and page.inner_text("#rsCatering") == "$174",
                "wedding: 프리셋 Mid-Atlantic 복귀 (기본값)", page.inner_text("#leftBig"))

            # CTA placement and links
            rc_links = page.evaluate("Array.from(document.querySelectorAll('#resCta a')).map(a => a.getAttribute('href'))")
            log(any("etsy.com/listing/4644141598/wedding-budget-spreadsheet-vendor" in h for h in rc_links)
                and any("payhip.com/b/V4C9I" in h for h in rc_links)
                and any("kits.html#kit-57-wedding" in h for h in rc_links),
                "wedding: 결과 직하 CTA (N°57 Etsy + Payhip + hub anchor)", str(rc_links))
            all_hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(any("kits.html#kit-58-renovation" in h for h in all_hrefs)
                and any("home-renovation-roi-bid-calculator.html" in h for h in all_hrefs)
                and any("payhip.com/b/GnwaR" in h for h in all_hrefs)
                and any("etsy.com/listing/4644142674/home-renovation-budget-spreadsheet" in h for h in all_hrefs),
                "wedding: N°58 카드 앵커·링크 + 12호 계산기 교차링크", "")
            cta_after = page.evaluate("""() => {
                const r = document.querySelector('#result');
                const c = document.querySelector('#resCta');
                const big = document.querySelector('#leftBig');
                return !!(r && c && r.contains(c) && (big.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING));
            }""")
            log(cta_after, "wedding: CTA가 결과 big number 직하에 위치", "")
            no_overlap(page, "wedding")
            page.screenshot(path=os.path.join(SHOTS, "calc_wedding_desktop.png"), full_page=True)
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "wedding: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.close()

            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + "wedding-budget-vendor-calculator.html", wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "wedding: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "wedding: 모바일 콘솔 에러 0", str(merr[:2]))
            no_overlap(mp, "wedding-mobile")
            mp.screenshot(path=os.path.join(SHOTS, "calc_wedding_mobile.png"), full_page=True)
            mob.close()

            # ============================================================ 12호 — renovation ROI
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + "home-renovation-roi-bid-calculator.html", wait_until="networkidle")
            page.wait_for_timeout(400)
            log(len(errors) == 0, "reno: 콘솔 에러 0", str(errors[:2]))
            check_jsonld(page, "home-renovation-roi-bid-calculator", "Home Renovation")

            r0 = reno_ref(RENO_CASES[0])
            log(page.inner_text("#roiBig") == "12.4%", "reno: 기본값 ROI 12.4%", page.inner_text("#roiBig"))
            log(page.inner_text("#roiLab") == "at Bid A \u2014 $66,700 all-in for $75,000 of added value \u00b7 +$8,300 net",
                "reno: 기본 ROI 라벨", page.inner_text("#roiLab"))
            log(page.inner_text("#rsAllIn") == "$66,700" and page.inner_text("#rsGap") == "\u2212$6,700"
                and page.inner_text("#rsAdded") == "$75,000",
                "reno: all-in $66,700 · 예산 −$6,700 · 가치 $75,000",
                " ".join([page.inner_text("#rsAllIn"), page.inner_text("#rsGap"), page.inner_text("#rsAdded")]))
            log(page.inner_text("#lBid") == "$58,000" and page.inner_text("#lCont") == "$8,700"
                and page.inner_text("#lAllIn") == "$66,700" and page.inner_text("#lGap") == "\u2212$6,700",
                "reno: bid $58,000 · 예비비 $8,700 · all-in $66,700 · 갭 −$6,700",
                " ".join([page.inner_text("#lBid"), page.inner_text("#lCont"), page.inner_text("#lAllIn"), page.inner_text("#lGap")]))
            log(page.inner_text("#lHome") == "$520,000" and page.inner_text("#lAfter") == "$595,000"
                and page.inner_text("#lAdded") == "$75,000" and page.inner_text("#lNet") == "+$8,300",
                "reno: $520,000 → $595,000 · +$75,000 · net +$8,300",
                " ".join([page.inner_text("#lHome"), page.inner_text("#lAfter"), page.inner_text("#lAdded"), page.inner_text("#lNet")]))
            log(page.inner_text("#lRoi") == "12.4%" and page.inner_text("#lRecoup") == "112.4%"
                and page.inner_text("#lSqft") == "$37.06",
                "reno: ROI 12.4% · 회수 112.4% · $37.06/sq ft",
                " ".join([page.inner_text("#lRoi"), page.inner_text("#lRecoup"), page.inner_text("#lSqft")]))
            log(page.inner_text("#cgCont") == "$8,700" and page.inner_text("#cgMax") == "$52,174"
                and "$60,000 \u00f7 1.15" in page.inner_text("#cgMaxSub"),
                "reno: 예비비 $8,700 · 최대 입찰 $52,174", page.inner_text("#cgMax") + " | " + page.inner_text("#cgMaxSub"))
            bid_rows = page.evaluate("document.querySelectorAll('#bidBody tr').length")
            bid_txt = page.inner_text("#bidBody")
            log(bid_rows == 3 and "Bid A" in bid_txt and "lowest" in bid_txt and "$66,700" in bid_txt
                and "$73,025" in bid_txt and "$81,650" in bid_txt and "2.7%" in bid_txt and "\u22128.1%" in bid_txt,
                "reno: 입찰 3곳 요약 (all-in $66,700 / $73,025 / $81,650 · ROI 12.4 / 2.7 / −8.1%)",
                bid_txt.replace("\n", " | ")[:200])
            log(page.evaluate("document.querySelectorAll('#bidLadderBody tr').length") == 3
                and page.evaluate("document.querySelectorAll('#bidLadderBody tr.bestrow').length") == 1
                and "$37.06" in page.inner_text("#bidLadderBody tr.bestrow")
                and "112.4%" in page.inner_text("#bidLadderBody tr.bestrow"),
                "reno: 입찰 비교표 3행 · 최저가 행 ($37.06 · 112.4%)",
                page.inner_text("#bidLadderBody tr.bestrow").replace("\n", " ")[:140])
            log(page.evaluate("document.querySelectorAll('#roomBody tr').length") == 9
                and "Kitchen" in page.inner_text("#roomBody tr:first-child")
                and "34%" in page.inner_text("#roomBody tr:first-child")
                and "$20,400" in page.inner_text("#roomBody tr:first-child")
                and "$11.33" in page.inner_text("#roomBody tr:first-child")
                and "$33.33" in page.inner_text("#roomBody tr.total"),
                "reno: 룸별 배분 8행+합계 · 주방 $20,400 ($11.33/sq ft) · 합계 $33.33",
                page.inner_text("#roomBody tr:first-child").replace("\n", " ") + " | " + page.inner_text("#roomBody tr.total").replace("\n", " "))
            log(page.evaluate("document.querySelectorAll('#contBody tr').length") == 5
                and page.evaluate("document.querySelectorAll('#contBody tr.here').length") == 1
                and page.inner_text("#contBody tr.here").startswith("15%"),
                "reno: 예비비 사다리 5행 · 현재 15%", page.inner_text("#contBody tr.here").replace("\n", " "))
            log(page.evaluate("document.querySelectorAll('#gainBody tr').length") == 6
                and page.evaluate("document.querySelectorAll('#gainBody tr.here').length") == 1,
                "reno: 리세일 상승 사다리 6행(현재 14.4% 행 포함)",
                str(page.evaluate("document.querySelectorAll('#gainBody tr').length")) + " / " +
                page.inner_text("#gainBody tr.here").replace("\n", " "))
            warn_txt = page.inner_text("#warn")
            log("is $6,700 over your $60,000 budget" in warn_txt and "$52,174" in warn_txt
                and "22.4% above Bid A" in warn_txt and "$13,000 spread" in warn_txt,
                "reno: 기본 경고 (예산 초과 · 최대 입찰 · 입찰 편차 22.4%)", warn_txt[:200])

            # JS vs Python — 7 cases
            for i, c in enumerate(RENO_CASES):
                js = page.evaluate("(i) => window.KoraKitRenovation.calculateRenovation(i)", c)
                ref = reno_ref(c)
                ok = (js["bestName"] == ref["bestName"] and close(js["bestBid"], ref["bestBid"])
                      and close(js["contingencyAmt"], ref["contingencyAmt"]) and close(js["allIn"], ref["allIn"])
                      and close(js["budgetGap"], ref["budgetGap"]) and js["overBudget"] == ref["overBudget"]
                      and close(js["overAmt"], ref["overAmt"]) and close(js["maxBidAllowed"], ref["maxBidAllowed"], 0.011)
                      and close(js["valueAdded"], ref["valueAdded"]) and close(js["gainPct"], ref["gainPct"], 1e-6)
                      and close(js["netGain"], ref["netGain"]) and close(js["roi"], ref["roi"], 1e-6)
                      and close(js["recoup"], ref["recoup"], 1e-6) and close(js["costPerSqft"], ref["costPerSqft"], 0.005)
                      and close(js["budgetPerSqft"], ref["budgetPerSqft"], 0.005) and close(js["spread"], ref["spread"])
                      and close(js["spreadPct"], ref["spreadPct"], 1e-6)
                      and len(js["bids"]) == ref["bidCount"])
                for b in ref["bids"]:
                    jb = next(x for x in js["bids"] if x["name"] == b["name"])
                    ok = ok and jb["isBest"] == b["isBest"] and close(jb["allIn"], b["allIn"]) and close(jb["roi"], b["roi"], 1e-6)
                for cat in RCATS:
                    jc = next(x for x in js["cats"] if x["id"] == cat)
                    rc = ref["cats"][cat]
                    ok = ok and close(jc["plan"], rc["plan"]) and close(jc["perSqft"], rc["perSqft"], 0.005)
                log(ok, f"reno: 계산 대조 케이스 {i + 1} ({c['scope']} · ${c['budget']:,} · {c['contingencyPct']}%)",
                    f"js best {js['bestName']} allIn {js['allIn']} gap {js['budgetGap']} roi {js['roi']:.4f} "
                    f"maxBid {js['maxBidAllowed']} spread {js['spread']} vs ref {ref['bestName']} {ref['allIn']} {ref['budgetGap']} {ref['roi']:.4f} "
                    f"{ref['maxBidAllowed']} {ref['spread']}")

            # UI: contingency 20
            page.fill("#contingency", "20")
            page.wait_for_timeout(150)
            rc20 = reno_ref(rcase(contingencyPct=20))
            log(page.inner_text("#roiBig") == roi_str(rc20["roi"]) and page.inner_text("#cgMax") == "$50,000"
                and page.inner_text("#rsGap") == signed_money0(rc20["budgetGap"]),
                "reno: 예비비 20% → ROI 7.8% · 최대 입찰 $50,000 · 갭 −$9,600",
                page.inner_text("#roiBig") + " / " + page.inner_text("#cgMax") + " / " + page.inner_text("#rsGap"))
            page.fill("#contingency", "15")
            page.wait_for_timeout(120)
            log(page.inner_text("#roiBig") == "12.4%", "reno: 예비비 15% 복귀", page.inner_text("#roiBig"))

            # UI: bid B 50,000 → Bid B becomes the lowest
            page.fill("#bidB", "50000")
            page.wait_for_timeout(150)
            rb = reno_ref(rcase(bidB=50000))
            log(page.inner_text("#roiBig") == roi_str(rb["roi"]) and page.inner_text("#roiLab").startswith("at Bid B")
                and page.inner_text("#rsAllIn") == "$57,500" and page.inner_text("#rsGap") == "+$2,500",
                "reno: Bid B $50,000 → 최저 입찰 Bid B · all-in $57,500 · +$2,500",
                page.inner_text("#roiBig") + " / " + page.inner_text("#rsAllIn") + " / " + page.inner_text("#rsGap"))
            page.fill("#bidB", "63500")
            page.wait_for_timeout(120)
            log(page.inner_text("#roiBig") == "12.4%" and page.inner_text("#roiLab").startswith("at Bid A"),
                "reno: Bid B 복귀", page.inner_text("#roiLab")[:40])

            # UI: scope outdoor
            page.select_option("#scope", "outdoor")
            page.wait_for_timeout(150)
            log("Kitchen" in page.inner_text("#roomBody tr:first-child")
                and "4%" in page.inner_text("#roomBody tr:first-child")
                and "$2,400" in page.inner_text("#roomBody tr:first-child"),
                "reno: 범위 Exterior → 주방 4% $2,400", page.inner_text("#roomBody tr:first-child").replace("\n", " "))
            page.select_option("#scope", "kitchen")
            page.wait_for_timeout(120)

            # UI: area 2400 → $27.79/sq ft
            page.fill("#area", "2400")
            page.wait_for_timeout(150)
            log(page.inner_text("#lSqft") == "$27.79", "reno: 면적 2,400 sq ft → $27.79/sq ft", page.inner_text("#lSqft"))
            page.fill("#area", "1800")
            page.wait_for_timeout(120)

            # UI: budget 80,000 → under budget +$13,300
            page.fill("#budget", "80000")
            page.wait_for_timeout(150)
            rbud = reno_ref(rcase(budget=80000))
            log(page.inner_text("#rsGap") == "+$13,300" and page.inner_text("#cgMax") == "$69,565"
                and "leaves $13,300 under" in page.inner_text("#warn"),
                "reno: 예산 $80,000 → +$13,300 (언더) · 최대 입찰 $69,565",
                page.inner_text("#rsGap") + " / " + page.inner_text("#cgMax"))
            page.fill("#budget", "60000")
            page.wait_for_timeout(120)

            # UI: afterValue 650,000 → ROI 94.9%
            page.fill("#afterValue", "650000")
            page.wait_for_timeout(150)
            ra = reno_ref(rcase(afterValue=650000))
            log(page.inner_text("#roiBig") == roi_str(ra["roi"]) and page.inner_text("#rsAdded") == "$130,000",
                "reno: 예상가 $650,000 → 가치 $130,000 · ROI 94.9%",
                page.inner_text("#roiBig") + " / " + page.inner_text("#rsAdded"))
            page.click(".presets button[data-preset='kitchen']")
            page.wait_for_timeout(150)
            log(page.inner_text("#roiBig") == "12.4%", "reno: 프리셋 Kitchen 복귀", page.inner_text("#roiBig"))

            # presets
            page.click(".presets button[data-preset='whole']")
            page.wait_for_timeout(150)
            pw2 = reno_ref(RENO_CASES[1])
            log(page.inner_text("#roiBig") == roi_str(pw2["roi"]) and page.inner_text("#rsAllIn") == money0(pw2["allIn"])
                and page.inner_text("#rsGap") == signed_money0(pw2["budgetGap"]),
                "reno: 프리셋 Whole home → ROI · all-in · 갭",
                page.inner_text("#roiBig") + " / " + page.inner_text("#rsAllIn") + " / " + page.inner_text("#rsGap"))
            page.click(".presets button[data-preset='basement']")
            page.wait_for_timeout(150)
            pb2 = reno_ref(RENO_CASES[2])
            log(page.inner_text("#roiBig") == roi_str(pb2["roi"]) and page.inner_text("#roiLab").startswith("at Bid B")
                and page.inner_text("#rsAllIn") == "$51,600",
                "reno: 프리셋 Basement → 최저 Bid B · all-in $51,600 · ROI 0.8%",
                page.inner_text("#roiBig") + " / " + page.inner_text("#roiLab")[:30])
            page.click(".presets button[data-preset='outdoor']")
            page.wait_for_timeout(150)
            po = reno_ref(RENO_CASES[3])
            log(page.inner_text("#roiBig") == roi_str(po["roi"]) and page.inner_text("#rsAllIn") == "$23,650",
                "reno: 프리셋 Outdoor → all-in $23,650 · ROI 35.3%",
                page.inner_text("#roiBig") + " / " + page.inner_text("#rsAllIn"))
            page.click(".presets button[data-preset='kitchen']")
            page.wait_for_timeout(150)
            log(page.inner_text("#roiBig") == "12.4%" and page.input_value("#budget") == "60000",
                "reno: 프리셋 Kitchen 복귀 (기본값)", page.inner_text("#roiBig"))

            # edge: no bids
            page.fill("#bidA", "0")
            page.fill("#bidB", "0")
            page.fill("#bidC", "0")
            page.wait_for_timeout(150)
            log(page.inner_text("#roiBig") == "\u2014" and "Enter at least one contractor bid" in page.inner_text("#warn"),
                "reno: 입찰 0건 → — · 경고", page.inner_text("#roiBig") + " | " + page.inner_text("#warn")[:80])
            page.fill("#bidA", "58000")
            page.wait_for_timeout(120)
            log(page.inner_text("#roiBig") == "12.4%" and "Only one bid entered" in page.inner_text("#warn"),
                "reno: 입찰 1건 → ROI 계산 · 1건 경고", page.inner_text("#roiBig") + " | " + page.inner_text("#warn")[:90])
            page.click(".presets button[data-preset='kitchen']")
            page.wait_for_timeout(150)

            # edge: contingency 5 (below band) and value flat
            page.fill("#contingency", "5")
            page.wait_for_timeout(150)
            log("below the 10\u201320% band" in page.inner_text("#warn"), "reno: 예비비 5% → 하한 경고", page.inner_text("#warn")[:110])
            page.fill("#contingency", "25")
            page.wait_for_timeout(150)
            log("above the usual 10\u201320% band" in page.inner_text("#warn"), "reno: 예비비 25% → 상한 경고", page.inner_text("#warn")[:110])
            page.click(".presets button[data-preset='kitchen']")
            page.wait_for_timeout(150)
            page.fill("#afterValue", "520000")
            page.wait_for_timeout(150)
            log("not above today" in page.inner_text("#warn") and page.inner_text("#roiBig") == "\u2212100.0%",
                "reno: 가치 상승 0 → ROI −100% · 경고", page.inner_text("#roiBig") + " | " + page.inner_text("#warn")[:100])
            page.click(".presets button[data-preset='kitchen']")
            page.wait_for_timeout(150)

            # CTA placement and links
            rc_links = page.evaluate("Array.from(document.querySelectorAll('#resCta a')).map(a => a.getAttribute('href'))")
            log(any("etsy.com/listing/4644142674/home-renovation-budget-spreadsheet" in h for h in rc_links)
                and any("payhip.com/b/GnwaR" in h for h in rc_links)
                and any("kits.html#kit-58-renovation" in h for h in rc_links),
                "reno: 결과 직하 CTA (N°58 Etsy + Payhip + hub anchor)", str(rc_links))
            all_hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(any("kits.html#kit-57-wedding" in h for h in all_hrefs)
                and any("wedding-budget-vendor-calculator.html" in h for h in all_hrefs)
                and any("payhip.com/b/V4C9I" in h for h in all_hrefs)
                and any("etsy.com/listing/4644141598/wedding-budget-spreadsheet-vendor" in h for h in all_hrefs),
                "reno: N°57 카드 앵커·링크 + 11호 계산기 교차링크", "")
            cta_after = page.evaluate("""() => {
                const r = document.querySelector('#result');
                const c = document.querySelector('#resCta');
                const big = document.querySelector('#roiBig');
                return !!(r && c && r.contains(c) && (big.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING));
            }""")
            log(cta_after, "reno: CTA가 결과 big number 직하에 위치", "")
            no_overlap(page, "reno")
            page.screenshot(path=os.path.join(SHOTS, "calc_renovation_desktop.png"), full_page=True)
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            log(sw <= iw, "reno: 데스크톱 가로 넘침 없음", f"{sw} <= {iw}")
            page.close()

            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            mp = mob.new_page()
            merr = []
            mp.on("console", lambda m: merr.append(m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merr.append(str(e)))
            mp.goto(base + "home-renovation-roi-bid-calculator.html", wait_until="networkidle")
            mp.wait_for_timeout(300)
            msw = mp.evaluate("document.documentElement.scrollWidth")
            miw = mp.evaluate("window.innerWidth")
            log(msw <= miw, "reno: 모바일 390px 가로 넘침 없음", f"{msw} <= {miw}")
            log(len(merr) == 0, "reno: 모바일 콘솔 에러 0", str(merr[:2]))
            no_overlap(mp, "reno-mobile")
            mp.screenshot(path=os.path.join(SHOTS, "calc_renovation_mobile.png"), full_page=True)
            mob.close()

            # ============================================================ cross-links / sitemap / kits / index
            page = ctx.new_page()
            for name in CALCS12:
                page.goto(base + name, wait_until="domcontentloaded")
                hrefs = page.evaluate("Array.from(document.querySelectorAll('footer a')).map(a => a.getAttribute('href'))")
                calc_links = [h for h in hrefs if h and h.endswith("-calculator.html")]
                has_new = any("wedding-budget-vendor-calculator.html" in h for h in hrefs) and \
                    any("home-renovation-roi-bid-calculator.html" in h for h in hrefs)
                log(has_new and len(calc_links) >= 11, f"교차링크: {name} 푸터에 신규 2종 포함 12종", str(len(calc_links)))
                meta_txt = page.inner_text(".meta-row") if page.query_selector(".meta-row") else ""
                log("ALL 55 KITS" in meta_txt.upper(), f"All 55 kits 표기: {name}", meta_txt.replace("\n", " ")[:80])

            page.goto(base + "sitemap.xml", wait_until="domcontentloaded")
            body = page.inner_text("body")
            log("wedding-budget-vendor-calculator.html" in body and "home-renovation-roi-bid-calculator.html" in body,
                "sitemap.xml: 신규 2종 URL 포함", "")
            _locs = page.evaluate("Array.from(document.querySelectorAll('loc')).map(l => l.textContent)")
            _root_calcs = len([u for u in _locs if u.endswith('-calculator.html') and '/states/' not in u and '/states-mortgage/' not in u and '/states-airbnb/' not in u and '/states-renovation/' not in u])
            log(_root_calcs == 21, "sitemap.xml: 루트 계산기 21종 URL (주별 51개는 /states/)", str(_root_calcs))

            page.goto(base + "kits.html", wait_until="networkidle")
            page.wait_for_timeout(200)
            hrefs = page.evaluate("Array.from(document.querySelectorAll('#free-tools a')).map(a => a.getAttribute('href'))")
            log(len(hrefs) == 21 and any("wedding-budget-vendor-calculator.html" in h for h in hrefs)
                and any("home-renovation-roi-bid-calculator.html" in h for h in hrefs),
                "kits.html: 무료 계산기 카드 21개", str(len(hrefs)))
            ft_txt = page.inner_text("#free-tools")
            log("Twenty-one working calculators" in ft_txt, "kits.html: Twenty-one working calculators 문구", "")
            c57 = page.evaluate("""() => { const c = document.querySelector('#kit-57-wedding');
                return c ? {price: (c.querySelector('.price')||{}).textContent, href: (c.querySelector('a.btn')||{}).getAttribute('href')} : null; }""")
            c58 = page.evaluate("""() => { const c = document.querySelector('#kit-58-renovation');
                return c ? {price: (c.querySelector('.price')||{}).textContent, href: (c.querySelector('a.btn')||{}).getAttribute('href')} : null; }""")
            log(c57 is not None and c57["price"] == "$7.90" and "etsy.com/listing/4644141598" in (c57["href"] or ""),
                "kits.html: kit-57-wedding 카드 $7.90 v2 (실 Etsy 링크)", str(c57))
            log(c58 is not None and c58["price"] == "$11.90" and "etsy.com/listing/4644142674" in (c58["href"] or ""),
                "kits.html: kit-58-renovation 카드 $11.90 v2 (실 Etsy 링크)", str(c58))

            page.goto(base + "index.html", wait_until="domcontentloaded")
            idx_hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
            log(any("wedding-budget-vendor-calculator.html" in h for h in idx_hrefs)
                and any("home-renovation-roi-bid-calculator.html" in h for h in idx_hrefs),
                "index.html: 신규 계산기 2종 링크", "")

            # link integrity: every internal .html link in the two new pages exists on disk
            for name in ["wedding-budget-vendor-calculator.html", "home-renovation-roi-bid-calculator.html"]:
                page.goto(base + name, wait_until="domcontentloaded")
                hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
                missing = []
                for h in hrefs:
                    if h.startswith("./") and h.endswith(".html") and "#" not in h:
                        if not os.path.exists(os.path.join(ROOT, h[2:])):
                            missing.append(h)
                log(len(missing) == 0, f"내부 링크 무결성: {name}", str(missing))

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
