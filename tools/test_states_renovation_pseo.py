#!/usr/bin/env python3
"""KoraKit Lab 50개 주 + DC pSEO '주택 리모델링 비용·ROI' 계산기 51페이지 검증 (Playwright headless).

실행:
  python3 tools/test_states_renovation_pseo.py

검증:
  - states-renovation/{slug}-home-renovation-cost-calculator.html 51개 + index.html 허브 존재,
    제목·H1·메타 설명 51개 고유, 플레이스홀더 잔존 0, JSON-LD 3종(WebApplication + FAQPage 6 + BreadcrumbList),
    주별 Renovation Cost, Tax & Permit Notes 박스·FAQ 51개 고유, 4프로젝트 표(#projectTable) 4행, #lTax 원장 행
  - 랜덤 10개 주(seed 20261220) + 핵심 6개(CA·TX·FL·NY·HI·DC) — 데스크톱 1440 / 모바일 390:
      콘솔·pageerror 0, canonical·title·meta, 주별 기본값(예산·입찰 3개·집값·리모델링 세율·자재 비중·afterValue),
      기본값 결과(ROI·all-in·예산차·부가가치·세금) JS↔Python 대조,
      4프로젝트 표 4행 JS↔Python 대조, #stateBox 5항목+2노트, FAQ 6문항,
      #resCta + 하단 2열 CTA(../assets/previews/kit-58.webp 640x480 · 세일·신뢰 배지 · grid 2열),
      내부 상대링크 무결성, 가로 넘침 0, 입력↔결과 패널 겹침 없음,
      calculateRenovation() JS↔Python 4케이스, 프리셋 4종 왕복, 입력 변경,
  - states-renovation/index.html 허브: 51행 표·51개 주 링크, ItemList 51, FAQ 6, CTA, 모바일 넘침 0
  - home-renovation-roi-bid-calculator.html: 기본값 12.4% · $66,700 유지, states-renovation/index.html 링크 3+,
    'Browse All 50 State Home Renovation Cost Calculators' 문구, 콘솔 에러 0
  - kits.html: states-renovation/index.html 링크, #free-tools 링크 21개 유지, 카드 59개 유지, 콘솔 에러 0
  - 기존 무료 계산기 21종: 콘솔 에러 0 (스위트 깨짐 없음)
  - sitemap.xml: 루트 21 + states 52 + states-mortgage 52 + states-airbnb 52 + states-renovation 52 = 232개 URL, 중복 0
  - 스크린샷 저장 (screenshots/reno_*.png) — git add 하지 않음
"""
import functools
import http.server
import json
import os
import random
import re
import socketserver
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SHOTS = os.path.join(ROOT, "screenshots")
os.makedirs(SHOTS, exist_ok=True)

for _p in ("/workspace/work/.pwlibs/root/usr/lib/x86_64-linux-gnu",
           "/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu"):
    if os.path.isdir(_p):
        _cur = os.environ.get("LD_LIBRARY_PATH", "")
        if _p not in _cur.split(":"):
            os.environ["LD_LIBRARY_PATH"] = _p + ((":" + _cur) if _cur else "")

sys.path.insert(0, HERE)
import state_reno_data as D        # noqa: E402
import reno_calc as C              # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

SITE = "https://lewis4800.github.io/feedgrid-mvp"
HUB_URL = SITE + "/states-renovation/index.html"
SALE_LABEL = "Launch Sale: 20% Off on Etsy (Dec 20\u201327)"
ETSY = "etsy.com/listing/4644142674"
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

results = []


def log(ok, name, detail=""):
    results.append((ok, name, detail))
    print(("PASS " if ok else "FAIL ") + name + (" \u2014 " + detail if detail else ""))


def norm(t):
    return " ".join((t or "").replace("\u00a0", " ").split())


def close(a, b, tol=0.011):
    try:
        return abs(float(a) - float(b)) <= tol
    except Exception:
        return False


def pct_txt(v):
    return "%g" % v


def state_path(sd):
    return "states-renovation/%s-home-renovation-cost-calculator.html" % sd["slug"]


def state_url(sd):
    return "%s/states-renovation/%s-home-renovation-cost-calculator.html" % (SITE, sd["slug"])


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


# ------------------------------------------------------------------ static checks
def static_checks():
    titles, h1s, descs = set(), set(), set()
    problems = []
    boxes = set()
    faq_sigs = set()
    for sd in D.STATES:
        p = os.path.join(ROOT, state_path(sd))
        if not os.path.exists(p):
            problems.append("missing " + p)
            continue
        s = open(p, encoding="utf-8").read()
        for tok in ("{{", "%(", "%%", "__PRICE__", "__RENT__", "__TYPICAL__", "__PRESETS__", "__SALESMODE__", "__STATE__", "__TITLE__"):
            if tok in s:
                problems.append(sd["abbr"] + " leftover token " + tok)
        mleft = re.search(r"\{(index|labor|mat|home|minor|major|bath|full|recoup|sales|allin|budget|roi|division)\}", s)
        if mleft:
            problems.append(sd["abbr"] + " leftover placeholder " + mleft.group(0))
        m = re.search(r"<title>(.*?)</title>", s, re.S)
        titles.add(m.group(1).strip() if m else "")
        m = re.search(r"<h1>(.*?)</h1>", s, re.S)
        h1s.add(m.group(1).strip() if m else "")
        m = re.search(r'<meta name="description" content="(.*?)"', s, re.S)
        descs.add(m.group(1).strip() if m else "")
        for needle in ('id="stateBox"', 'id="resCta"', "../assets/previews/kit-58.webp",
                       'href="./index.html"', "../home-renovation-roi-bid-calculator.html",
                       "../kits.html#kit-58-renovation", "../states/index.html", "../states-mortgage/index.html",
                       "../states-airbnb/index.html",
                       'id="projectSec"', 'id="projectTable"', 'id="project0"', 'id="project1"',
                       'id="project2"', 'id="project3"', 'id="salesTaxPct"', 'id="materialsSharePct"', 'id="lTax"',
                       'id="budget"', 'id="area"', 'id="scope"', 'id="contingency"', 'id="bidA"', 'id="bidB"', 'id="bidC"',
                       'id="homeValue"', 'id="afterValue"', 'id="faq"', 'class="cta-grid two-up"',
                       'id="bidLadderBody"', 'id="roomBody"', 'id="contBody"', 'id="gainBody"',
                       '<link rel="canonical" href="%s"' % state_url(sd)):
            if needle not in s:
                problems.append(sd["abbr"] + " missing " + needle[:44])
        if "<h1>" in s and sd["name"] not in re.search(r"<h1>(.*?)</h1>", s, re.S).group(1):
            problems.append(sd["abbr"] + " h1 lacks state name")
        if sd["name"] not in (m2.group(1) if (m2 := re.search(r"<title>(.*?)</title>", s, re.S)) else ""):
            problems.append(sd["abbr"] + " title lacks state name")
        lds = re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', s, re.S)
        types = []
        faq_n = 0
        for t in lds:
            try:
                o = json.loads(t)
                types.append(o.get("@type"))
                if o.get("@type") == "FAQPage":
                    faq_n = len(o.get("mainEntity", []))
            except Exception as e:
                problems.append(sd["abbr"] + " jsonld " + str(e)[:30])
        if sorted(types) != ["BreadcrumbList", "FAQPage", "WebApplication"] or faq_n != 6:
            problems.append(sd["abbr"] + " ld %s faq %d" % (types, faq_n))
        if s.count('<details class="qa">') != 6:
            problems.append(sd["abbr"] + " details.qa != 6")
        m = re.search(r'<section class="state-box" id="stateBox".*?</section>', s, re.S)
        boxes.add(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(0))).strip() if m else "")
        m = re.search(r'<section class="faq" id="faq">.*?</section>', s, re.S)
        faq_sigs.add(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(0))).strip() if m else "")
    log(len(problems) == 0, "정적: 51개 주 페이지 존재·플레이스홀더 0·필수 요소·JSON-LD 3종(FAQ 6)", str(problems[:5]))
    log(len(titles) == 51 and len(h1s) == 51 and len(descs) == 51,
        "정적: 제목·H1·메타 설명 51개 전부 고유", "%d/%d/%d" % (len(titles), len(h1s), len(descs)))
    log(len(boxes) == 51, "정적: 주별 Renovation Cost, Tax & Permit Notes 박스 51개 전부 고유", str(len(boxes)))
    log(len(faq_sigs) == 51, "정적: 주별 FAQ 51개 전부 고유", str(len(faq_sigs)))

    hub = os.path.join(ROOT, "states-renovation", "index.html")
    log(os.path.exists(hub), "정적: states-renovation/index.html 허브 존재", "")
    s = open(hub, encoding="utf-8").read()
    lds = re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', s, re.S)
    types = []
    for t in lds:
        try:
            types.append(json.loads(t).get("@type"))
        except Exception as e:
            types.append("ERR " + str(e)[:30])
    log(sorted(types) == ["BreadcrumbList", "CollectionPage", "FAQPage", "ItemList"], "정적: 허브 JSON-LD 4종", str(types))

    sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
    locs = re.findall(r"<loc>(.*?)</loc>", sm)
    root_calcs = [u for u in locs if u.endswith("-calculator.html") and "/states/" not in u and "/states-mortgage/" not in u
                  and "/states-airbnb/" not in u and "/states-renovation/" not in u]
    state_urls = [u for u in locs if "/states/" in u and u.endswith("-calculator.html")]
    sm_urls = [u for u in locs if "/states-mortgage/" in u and u.endswith("-calculator.html")]
    sa_urls = [u for u in locs if "/states-airbnb/" in u and u.endswith("-calculator.html")]
    sr_urls = [u for u in locs if "/states-renovation/" in u and u.endswith("-calculator.html")]
    hubs = [u for u in locs if u.endswith("/states/index.html")]
    sm_hub = [u for u in locs if u.endswith("/states-mortgage/index.html")]
    sa_hub = [u for u in locs if u.endswith("/states-airbnb/index.html")]
    sr_hub = [u for u in locs if u.endswith("/states-renovation/index.html")]
    log(len(locs) == 235 and len(set(locs)) == 235, "sitemap.xml: 총 235개 URL · 중복 0", "total %d unique %d" % (len(locs), len(set(locs))))
    log(len(root_calcs) == 23 and len(state_urls) == 51 and len(hubs) == 1 and len(sm_urls) == 51 and len(sm_hub) == 1
        and len(sa_urls) == 51 and len(sa_hub) == 1 and len(sr_urls) == 51 and len(sr_hub) == 1,
        "sitemap.xml: 루트 23 + states 51+허브 + mortgage 51+허브 + airbnb 51+허브 + renovation 51+허브 = 235",
        "%d / %d / %d / %d / %d / %d / %d / %d / %d" % (len(root_calcs), len(state_urls), len(hubs), len(sm_urls), len(sm_hub),
                                                          len(sa_urls), len(sa_hub), len(sr_urls), len(sr_hub)))
    missing = [u for u in sr_urls + sr_hub if not os.path.exists(os.path.join(ROOT, u.replace(SITE + "/", "")))]
    log(len(missing) == 0, "sitemap.xml: states-renovation 52개 URL 모두 로컬 파일 존재", str(missing[:3]))


# ------------------------------------------------------------------ page checks
def check_state_page(page, base, sd, mobile=False):
    tag = "%s%s" % (sd["abbr"], "-mobile" if mobile else "")
    d = C.state_defaults(sd)
    r = C.calculate_renovation(d)
    rows = C.project_rows(sd)
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + state_path(sd), wait_until="networkidle")
    page.wait_for_timeout(250)
    log(len(errors) == 0, "%s: 콘솔·pageerror 0" % tag, str(errors[:2]))

    cont = page.evaluate("""() => {
        const canon = (document.querySelector('link[rel=canonical]') || {}).href || '';
        const desc = (document.querySelector('meta[name=description]') || {}).content || '';
        const ld = Array.from(document.querySelectorAll('script[type="application/ld+json"]')).map(s => {
            try { const o = JSON.parse(s.textContent); return {t: o['@type'], n: o['@type']==='FAQPage' ? (o.mainEntity||[]).length : 0}; }
            catch(e) { return {t:'ERR', n:0}; }
        });
        return {canon, desc, title: document.title, ld};
    }""")
    types = sorted(x["t"] for x in cont["ld"])
    faq_n = max([x["n"] for x in cont["ld"] if x["t"] == "FAQPage"] or [0])
    ok_meta = (cont["canon"] == state_url(sd) and len(cont["desc"]) > 90 and sd["name"] in cont["title"]
               and "Renovation" in cont["title"] and types == ["BreadcrumbList", "FAQPage", "WebApplication"] and faq_n == 6)
    log(ok_meta, "%s: canonical·title·meta·JSON-LD(WebApplication+FAQPage 6+Breadcrumb)" % tag,
        "%s | faq %d" % (types, faq_n))

    if not mobile:
        inp = page.evaluate("""() => ({
            budget: document.getElementById('budget').value,
            area: document.getElementById('area').value,
            scope: document.getElementById('scope').value,
            contingency: document.getElementById('contingency').value,
            bidA: document.getElementById('bidA').value,
            bidB: document.getElementById('bidB').value,
            bidC: document.getElementById('bidC').value,
            homeValue: document.getElementById('homeValue').value,
            afterValue: document.getElementById('afterValue').value,
            salesTaxPct: document.getElementById('salesTaxPct').value,
            materialsSharePct: document.getElementById('materialsSharePct').value,
            projectRows: document.querySelectorAll('#projectTable tbody tr').length,
            sbItems: document.querySelectorAll('#stateBox .sb-item').length,
            sbNotes: document.querySelectorAll('#stateBox .sb-note').length,
            faqCnt: document.querySelectorAll('details.qa').length,
            ctaCards: document.querySelectorAll('section.cta-grid.two-up .cta').length
        })""")
        ok_def = (int(float(inp["budget"])) == d["budget"] and int(float(inp["area"])) == d["area"]
                  and inp["scope"] == "kitchen" and close(inp["contingency"], 15)
                  and int(float(inp["bidA"])) == d["bidA"] and int(float(inp["bidB"])) == d["bidB"] and int(float(inp["bidC"])) == d["bidC"]
                  and int(float(inp["homeValue"])) == sd["home"] and int(float(inp["afterValue"])) == d["afterValue"]
                  and close(inp["salesTaxPct"], sd["reno_tax_rate"], 1e-6) and close(inp["materialsSharePct"], 40)
                  and inp["projectRows"] == 4 and inp["sbItems"] == 5 and inp["sbNotes"] == 2
                  and inp["faqCnt"] == 6 and inp["ctaCards"] == 2)
        log(ok_def, "%s: 주별 기본 입력값 (예산 %d · 입찰 %d/%d/%d · 집값 %d · 세율 %s%% · after %d)" % (
            tag, d["budget"], d["bidA"], d["bidB"], d["bidC"], sd["home"], pct_txt(sd["reno_tax_rate"]), d["afterValue"]),
            json.dumps(inp)[:240])

        got = page.evaluate("""() => {
            const g = (id) => document.getElementById(id).textContent.trim();
            return {
                roiBig: g('roiBig'), roiLab: document.getElementById('roiLab').textContent,
                rsAllIn: g('rsAllIn'), rsAllInSub: g('rsAllInSub'), rsGap: g('rsGap'), rsGapSub: g('rsGapSub'),
                rsAdded: g('rsAdded'), rsAddedSub: g('rsAddedSub'),
                lBudget: g('lBudget'), lArea: g('lArea'), lBid: g('lBid'), lCont: g('lCont'), lAllIn: g('lAllIn'),
                lGap: g('lGap'), lHome: g('lHome'), lAfter: g('lAfter'), lAdded: g('lAdded'), lNet: g('lNet'),
                lRoi: g('lRoi'), lRecoup: g('lRecoup'), lSqft: g('lSqft'), lTax: g('lTax'), lTaxSub: g('lTaxSub'),
                cgCont: g('cgCont'), cgMax: g('cgMax'),
                warnHidden: document.getElementById('warn').hidden, warn: document.getElementById('warn').textContent.trim(),
                rc: {
                    bidName: g('rcBidName'), bid: g('rcBid'), contPct: g('rcContPct'), cont: g('rcCont'),
                    allIn: g('rcAllIn'), gap: g('rcGap'), gapWord: g('rcGapWord'), budget: g('rcBudget'),
                    sqft: g('rcSqft'), added: g('rcAdded'), roi: g('rcRoi'), recoup: g('rcRecoup')
                },
                bidRows: document.querySelectorAll('#bidBody tr').length,
                bidLadderRows: document.querySelectorAll('#bidLadderBody tr').length,
                roomRows: document.querySelectorAll('#roomBody tr').length,
                contRows: document.querySelectorAll('#contBody tr').length,
                gainRows: document.querySelectorAll('#gainBody tr').length
            };
        }""")
        exp_gapword = ("over" if r["budgetGap"] < -0.005 else ("under" if r["budgetGap"] > 0.005 else "exactly on")) if r["bids"] else "against"
        ok_res = (got["roiBig"] == C.roi_str(r["roi"])
                  and ("at Bid A \u2014 " + C.money0(r["allIn"]) + " all-in for " + C.money0(r["valueAdded"]) + " of added value \u00b7 " + C.signed_money0(r["netGain"]) + " net") in got["roiLab"]
                  and got["rsAllIn"] == C.money0(r["allIn"]) and got["rsGap"] == C.signed_money0(r["budgetGap"])
                  and got["rsAdded"] == C.money0(r["valueAdded"])
                  and got["lBudget"] == C.money0(r["budget"]) and got["lArea"] == "1,800 sq ft"
                  and got["lBid"] == C.money0(r["bestBid"]) and got["lCont"] == C.money0(r["contingencyAmt"])
                  and got["lAllIn"] == C.money0(r["allIn"]) and got["lGap"] == C.signed_money0(r["budgetGap"])
                  and got["lHome"] == C.money0(sd["home"]) and got["lAfter"] == C.money0(r["afterValue"])
                  and got["lAdded"] == C.money0(r["valueAdded"]) and got["lNet"] == C.signed_money0(r["netGain"])
                  and got["lRoi"] == C.roi_str(r["roi"]) and got["lRecoup"] == C.pct1(r["recoup"])
                  and got["lSqft"] == C.money2(r["costPerSqft"]) and got["lTax"] == C.money0(r["salesTax"])
                  and ("%" in got["lTaxSub"] or "no state sales tax" in got["lTaxSub"])
                  and got["cgCont"] == C.money0(r["contingencyAmt"]) and got["cgMax"] == C.money0(r["maxBidAllowed"])
                  and got["rc"]["bidName"] == r["bestName"] and got["rc"]["bid"] == C.money0(r["bestBid"])
                  and got["rc"]["contPct"] == C.pct_w(r["contingencyPct"]) and got["rc"]["cont"] == C.money0(r["contingencyAmt"])
                  and got["rc"]["allIn"] == C.money0(r["allIn"]) and got["rc"]["gap"] == C.money0(abs(r["budgetGap"]))
                  and got["rc"]["gapWord"] == exp_gapword and got["rc"]["budget"] == C.money0(r["budget"])
                  and got["rc"]["sqft"] == C.money2(r["costPerSqft"]) and got["rc"]["added"] == C.money0(r["valueAdded"])
                  and got["rc"]["roi"] == C.roi_str(r["roi"]) and got["rc"]["recoup"] == C.pct1(r["recoup"])
                  and got["bidRows"] == 3 and got["bidLadderRows"] == 3 and got["roomRows"] == 9
                  and got["contRows"] >= 5 and got["gainRows"] >= 5
                  and got["warnHidden"] is False and "spread" in got["warn"])
        log(ok_res, "%s: 기본값 결과 — ROI %s · all-in %s · 부가가치 %s · 세금 %s" % (
            tag, C.roi_str(r["roi"]), C.money0(r["allIn"]), C.money0(r["valueAdded"]), C.money0(r["salesTax"])),
            "%s | %s | %s | %s" % (got["roiBig"], got["lAllIn"], got["lTax"], got["lTaxSub"][:60]))

        # four-project table vs Python
        sc_ok = True
        sc_detail = []
        for i, row in enumerate(rows):
            txt = norm(page.inner_text("#project%d" % i))
            exp = norm(" ".join([row["label"], C.money0(row["us"]), C.money0(row["state"]),
                                 C.money0(row["resale"]), C.pct1(row["recoup"])]))
            if txt != exp:
                sc_ok = False
                sc_detail.append("row%d: %r != %r" % (i, txt[:90], exp[:90]))
        log(sc_ok, "%s: 4프로젝트 표 4행 JS↔Python 일치 (minor/major/bath/full)" % tag, "; ".join(sc_detail)[:220])

        # state box
        sb = norm(page.inner_text("#stateBox"))
        sb_ok = (sd["name"] in sb and pct_txt(sd["cost_idx"]) in sb and ("$" + "{:,}".format(sd["home"])) in sb
                 and (pct_txt(sd["reno_tax_rate"]) + "%") in sb and sd["src_name"] in sb
                 and "Renovation Cost, Tax & Permit Notes" in sb and pct_txt(sd["labor_idx"]) in sb and pct_txt(sd["mat_idx"]) in sb)
        log(sb_ok, "%s: #stateBox Renovation Cost, Tax & Permit Notes 5항목+2노트 (지수·집값·세율·자격증·all-in·출처)" % tag, sb[:110])

        # FAQ
        faq_cnt = page.locator("details.qa").count()
        first_q = norm(page.locator("details.qa summary").first.inner_text())
        last_q = norm(page.locator("details.qa summary").last.inner_text())
        faq_ok = faq_cnt == 6 and (sd["name"] in first_q) and (last_q == norm(sd["faq_q"]))
        log(faq_ok, "%s: 주별 FAQ 6문항 (첫 질문: %s · 주별 질문: %s)" % (tag, first_q[:44], last_q[:44]), str(faq_cnt))

        # CTA: #resCta + bottom 2-column CTA with kit-58 image + sale label + trust badges
        # 2026-12-22: CTA preview images are loading="lazy" — scroll the CTA block into view first.
        page.locator('section.cta-grid').scroll_into_view_if_needed()
        page.wait_for_timeout(350)
        cta = page.evaluate("""() => {
            const rc = document.querySelector('#resCta');
            const grid = document.querySelector('section.cta-grid.two-up');
            const card = grid ? grid.querySelector('.cta.cta-main') : null;
            const img = card ? card.querySelector('img.cta-prev') : null;
            const flag = card ? card.querySelector('a.sale-flag') : null;
            const tr = card ? card.querySelector('.cta-trust') : null;
            const big = document.querySelector('#roiBig');
            const cols = grid ? getComputedStyle(grid).gridTemplateColumns.split(' ').length : 0;
            return {
                rcExists: !!rc,
                rcSale: rc ? (rc.querySelector('a.rc-sale')||{}).textContent : null,
                rcSaleHref: rc ? ((rc.querySelector('a.rc-sale')||{}).getAttribute('href')||'') : '',
                rcBtn: rc ? ((rc.querySelector('a.rc-btn')||{}).getAttribute('href')||'') : '',
                rcAfterBig: !!(rc && big && (big.compareDocumentPosition(rc) & Node.DOCUMENT_POSITION_FOLLOWING)),
                rcHas58: rc ? rc.textContent.includes('N\\u00b058') && rc.textContent.includes('$11.90') && rc.textContent.includes('$9.52') : false,
                imgSrc: img ? img.getAttribute('src') : null, imgComplete: img ? img.complete : false,
                imgW: img ? img.naturalWidth : 0, imgH: img ? img.naturalHeight : 0,
                flag: flag ? flag.textContent.trim() : null,
                flagHref: flag ? flag.getAttribute('href') : '',
                trust: tr ? Array.from(tr.querySelectorAll('span')).map(s => s.textContent.trim()) : null,
                cards: grid ? grid.querySelectorAll('.cta').length : 0,
                cols: cols
            };
        }""")
        exp_trust = ["Instant download", "0 formula errors verified \u00b7 2,622 live formulas",
                     "9-tab Excel & Google Sheets + 14-page PDF playbook", "New What-If Scenario Studio tab"]
        # 2026-12-22 marketplace rebalance: primary market rotates per page; the sale link,
        # button and sale-flag must agree on one market + UTM instead of a fixed Etsy URL.
        def _mk(u):
            return next((m for m in ("etsy.com", "gumroad.com", "whop.com", "payhip.com", "itch.io") if m in u), None)
        _sale_mk = _mk(cta["rcSaleHref"])
        cta_ok = (cta["rcExists"] and _sale_mk is not None and _sale_mk == _mk(cta["rcBtn"]) == _mk(cta["flagHref"])
                  and "utm_source=korakit_calc" in cta["rcSaleHref"] and "utm_source=korakit_calc" in cta["rcBtn"]
                  and norm(cta["rcSale"]).endswith("\u2192")
                  and norm(cta["rcSale"]).rstrip(" \u2192").strip() == norm(cta["flag"])
                  and cta["rcAfterBig"]
                  and cta["imgSrc"] == "../assets/previews/kit-58.webp" and cta["imgComplete"] and cta["imgW"] == 640 and cta["imgH"] == 480
                  and cta["trust"] == exp_trust and cta["cards"] == 2 and cta["cols"] == 2)
        log(cta_ok, "%s: #resCta + 하단 2열 CTA (kit-58.webp 640x480 · 세일·신뢰 배지 · grid 2열)" % tag,
            "%s | %sx%s | cards %s cols %s" % (cta["imgSrc"], cta["imgW"], cta["imgH"], cta["cards"], cta["cols"]))

        # internal links integrity
        hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
        bad = []
        for h in hrefs:
            if h.startswith("#") or h.startswith("http") or h.startswith("mailto:"):
                continue
            target = h.split("#")[0]
            if not target:
                continue
            fp = os.path.normpath(os.path.join(ROOT, "states-renovation", target))
            if not os.path.exists(fp):
                bad.append(h)
        need = ["./index.html", "../home-renovation-roi-bid-calculator.html", "../kits.html",
                "../kits.html#kit-58-renovation", "../states/index.html", "../states-mortgage/index.html", "../states-airbnb/index.html"]
        missing_need = [n for n in need if n not in hrefs]
        log(len(bad) == 0 and len(missing_need) == 0,
            "%s: 내부 링크 무결성 · 허브/전국 계산기/키트/타 주허브 링크 포함" % tag, "bad %s missing %s" % (bad[:3], missing_need))

        # JS vs Python: 4 core cases
        cases = [
            dict(d),
            {"budget": d["budget"] + 15000, "area": 2200, "scope": "whole", "contingencyPct": 20,
             "bidA": round(d["bidA"] * 1.2), "bidB": round(d["bidB"] * 1.15), "bidC": round(d["bidC"] * 1.1),
             "homeValue": d["homeValue"] + 50000, "afterValue": d["afterValue"] + 90000,
             "salesTaxPct": round(sd["reno_tax_rate"] + 1.5, 3), "materialsSharePct": 55, "salesMode": sd["sales_mode"]},
            {"budget": 0, "area": 0, "scope": "kitchen", "contingencyPct": 0, "bidA": 0, "bidB": 0, "bidC": 0,
             "homeValue": 0, "afterValue": 0, "salesTaxPct": 0, "materialsSharePct": 0, "salesMode": sd["sales_mode"]},
            {"budget": 80000, "area": 1200, "scope": "outdoor", "contingencyPct": 10.5, "bidA": 75000, "bidB": 0, "bidC": 99000,
             "homeValue": 400000, "afterValue": 360000, "salesTaxPct": 8.25, "materialsSharePct": 35, "salesMode": "full"},
        ]
        scalar_fields = ["budget", "area", "contingencyPct", "homeValue", "afterValue", "bestBid", "contingencyAmt", "allIn",
                         "budgetGap", "overAmt", "maxBidAllowed", "valueAdded", "gainPct", "netGain", "roi", "recoup",
                         "costPerSqft", "bidPerSqft", "budgetPerSqft", "spread", "spreadPct", "salesTaxPct",
                         "materialsSharePct", "salesTaxBase", "salesTax"]
        all_ok = True
        detail = []
        for i, c in enumerate(cases):
            js = page.evaluate("(inp) => window.KoraKitStateReno.calculateRenovation(inp)", c)
            ref = C.calculate_renovation(c)
            badf = [f for f in scalar_fields if not close(js[f], ref[f], 0.011)]
            if js["scope"] != ref["scope"] or js["salesMode"] != ref["salesMode"]:
                badf.append("scope/salesMode")
            if bool(js["overBudget"]) != bool(ref["overBudget"]):
                badf.append("overBudget")
            if len(js["bids"]) != len(ref["bids"]) or len(js["cats"]) != len(ref["cats"]):
                badf.append("counts")
            else:
                for b, rb in zip(js["bids"], ref["bids"]):
                    for f in ("bid", "contingency", "allIn", "budgetGap", "netGain", "roi", "recoup", "perSqft", "bidPerSqft"):
                        if not close(b[f], rb[f], 0.011):
                            badf.append("bid.%s" % f)
                for cc, rc in zip(js["cats"], ref["cats"]):
                    for f in ("weight", "plan", "perSqft"):
                        if not close(cc[f], rc[f], 0.011):
                            badf.append("cat.%s" % f)
            if badf:
                all_ok = False
                detail.append("case%d %s" % (i + 1, badf[:6]))
        log(all_ok, "%s: calculateRenovation() JS↔Python 4케이스 (기본·수정·0·full+음수) 일치" % tag, "; ".join(detail)[:200])

        # presets round trip
        presets = C.state_presets(sd)
        ok_pre = True
        pre_detail = []
        for key in ("whole", "basement", "outdoor", "typical"):
            p = presets[key]
            page.click(".presets button[data-preset='%s']" % key)
            page.wait_for_timeout(120)
            pr = C.calculate_renovation(p)
            got_roi = page.inner_text("#roiBig").strip()
            got_budget = int(float(page.input_value("#budget")))
            got_area = int(float(page.input_value("#area")))
            got_scope = page.input_value("#scope")
            got_after = int(float(page.input_value("#afterValue")))
            if not (got_roi == C.roi_str(pr["roi"]) and got_budget == p["budget"] and got_area == p["area"]
                    and got_scope == p["scope"] and got_after == p["afterValue"]):
                ok_pre = False
                pre_detail.append("%s: %s/%s/%s/%s" % (key, got_roi, got_budget, got_scope, got_after))
        log(ok_pre, "%s: 프리셋 4종 왕복 (whole %s · basement %s · outdoor %s · typical 복귀 %s)" % (
            tag, C.roi_str(C.calculate_renovation(presets["whole"])["roi"]),
            C.roi_str(C.calculate_renovation(presets["basement"])["roi"]),
            C.roi_str(C.calculate_renovation(presets["outdoor"])["roi"]), C.roi_str(r["roi"])), "; ".join(pre_detail)[:200])

        # input changes
        page.fill("#bidA", "80000")
        page.fill("#contingency", "10")
        page.fill("#salesTaxPct", "8")
        page.fill("#materialsSharePct", "50")
        page.fill("#homeValue", "600000")
        page.fill("#afterValue", "700000")
        page.wait_for_timeout(150)
        dx = dict(d, bidA=80000, contingencyPct=10, salesTaxPct=8, materialsSharePct=50, homeValue=600000, afterValue=700000)
        rx = C.calculate_renovation(dx)
        ok_chg = (page.inner_text("#roiBig").strip() == C.roi_str(rx["roi"])
                  and page.inner_text("#lTax").strip() == C.money0(rx["salesTax"])
                  and page.inner_text("#lAllIn").strip() == C.money0(rx["allIn"])
                  and page.inner_text("#lSqft").strip() == C.money2(rx["costPerSqft"])
                  and page.inner_text("#lHome").strip() == "$600,000")
        log(ok_chg, "%s: 입력 변경 — 입찰 A $80,000 · 예비비 10%% · 세율 8%% · 자재 50%% · 집값 $600,000" % tag,
            "%s | %s | %s" % (page.inner_text("#roiBig").strip(), page.inner_text("#lTax").strip(), page.inner_text("#lAllIn").strip()))
        page.click(".presets button[data-preset='typical']")
        page.wait_for_timeout(150)

        sw = page.evaluate("document.documentElement.scrollWidth")
        iw = page.evaluate("window.innerWidth")
        log(sw <= iw, "%s: 데스크톱 1440 가로 넘침 없음" % tag, "%s <= %s" % (sw, iw))
        boxes = page.evaluate("""() => {
            const f = document.querySelector('#form').getBoundingClientRect();
            const r = document.querySelector('#result').getBoundingClientRect();
            return {fr: f.right, rl: r.left, fb: f.bottom, rt: r.top, fw: f.width, fh: f.height};
        }""")
        log(boxes["fw"] > 100 and boxes["fh"] > 100 and (boxes["fr"] <= boxes["rl"] + 0.5 or boxes["fb"] <= boxes["rt"] + 0.5),
            "%s: 입력 카드·결과 패널 겹침 없음" % tag, json.dumps({k: round(v) for k, v in boxes.items()}))

    if mobile:
        sw = page.evaluate("document.documentElement.scrollWidth")
        iw = page.evaluate("window.innerWidth")
        log(sw <= iw, "%s: 모바일 390 가로 넘침 없음" % tag, "%s <= %s" % (sw, iw))


def check_hub(page, base):
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "states-renovation/index.html", wait_until="networkidle")
    page.wait_for_timeout(250)
    log(len(errors) == 0, "hub: 콘솔·pageerror 0", str(errors[:2]))
    page.locator('section.cta-grid').scroll_into_view_if_needed()
    page.wait_for_timeout(350)
    info = page.evaluate("""() => {
        const rows = Array.from(document.querySelectorAll('#hubTable tbody tr'));
        const links = Array.from(document.querySelectorAll('#hubTable a')).map(a => a.getAttribute('href'));
        const lds = Array.from(document.querySelectorAll('script[type="application/ld+json"]')).map(s => {
            try { const o = JSON.parse(s.textContent); return {t: o['@type'], n: o['@type']==='ItemList' ? (o.itemListElement||[]).length : (o['@type']==='CollectionPage' && o.hasPart ? o.hasPart.numberOfItems : (o['@type']==='FAQPage' ? (o.mainEntity||[]).length : 0))}; }
            catch(e) { return {t:'ERR', n:0}; }
        });
        const img = document.querySelector('section.cta-grid .cta-main img.cta-prev');
        return {n: rows.length, links, lds, title: document.title,
                canon: (document.querySelector('link[rel=canonical]')||{}).href||'',
                img: img ? img.getAttribute('src') : null, imgW: img ? img.naturalWidth : 0,
                hubText: document.body.innerText};
    }""")
    exp_links = set("./%s-home-renovation-cost-calculator.html" % sd["slug"] for sd in D.STATES)
    types = sorted(x["t"] for x in info["lds"])
    faq_n = max([x["n"] for x in info["lds"] if x["t"] == "FAQPage"] or [0])
    item_n = max([x["n"] for x in info["lds"] if x["t"] == "ItemList"] or [0])
    log(info["n"] == 51 and set(info["links"]) == exp_links,
        "hub: 51개 주 행 · 51개 주 페이지 링크", "%d rows, %d links" % (info["n"], len(set(info["links"]))))
    log(info["canon"] == HUB_URL and "Home Renovation Cost" in info["title"]
        and types == ["BreadcrumbList", "CollectionPage", "FAQPage", "ItemList"] and faq_n == 6 and item_n == 51,
        "hub: canonical·title·JSON-LD(CollectionPage+ItemList 51+FAQPage 6)", "%s faq=%d item=%d" % (types, faq_n, item_n))
    log(info["img"] == "../assets/previews/kit-58.webp" and info["imgW"] == 640,
        "hub: N°58 kit-58.webp 프리뷰(640px) 로드", "%s %s" % (info["img"], info["imgW"]))
    need_txt = ("District of Columbia", "1.151", "1.287", "129.1%", "four", "N\u00b058", "RSMeans")
    log(all(t in info["hubText"] for t in need_txt), "hub: 핵심 문구 (DC · CA 1.151 · NY 1.287 · 129.1% · N°58 · RSMeans)",
        str([t for t in need_txt if t not in info["hubText"]]))
    hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
    bad = []
    for h in hrefs:
        if h.startswith("#") or h.startswith("http") or h.startswith("mailto:"):
            continue
        target = h.split("#")[0]
        if target and not os.path.exists(os.path.normpath(os.path.join(ROOT, "states-renovation", target))):
            bad.append(h)
    need = ["../home-renovation-roi-bid-calculator.html", "../kits.html", "../kits.html#kit-58-renovation",
            "../states/index.html", "../states-mortgage/index.html", "../states-airbnb/index.html"]
    log(len(bad) == 0 and all(n in hrefs for n in need), "hub: 내부 링크 무결성 · 전국 계산기·키트·타 허브 링크", "%s" % bad[:3])
    sw = page.evaluate("document.documentElement.scrollWidth")
    iw = page.evaluate("window.innerWidth")
    log(sw <= iw, "hub: 데스크톱 1440 가로 넘침 없음", "%s <= %s" % (sw, iw))
    page.screenshot(path=os.path.join(SHOTS, "reno_hub_desktop.png"), full_page=False)
    page.close()


def check_base_and_kits(page, base):
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "home-renovation-roi-bid-calculator.html", wait_until="networkidle")
    page.wait_for_timeout(250)
    hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
    hub_links = [h for h in hrefs if h == "./states-renovation/index.html"]
    txt = page.locator("body").inner_text()
    log(len(errors) == 0 and page.inner_text("#roiBig").strip() == "12.4%" and page.inner_text("#lAllIn").strip() == "$66,700"
        and len(hub_links) >= 3 and "Browse All 50 State Home Renovation Cost Calculators" in txt,
        "기존 계산기(12호): 기본값 12.4%% · $66,700 유지 · states-renovation/index.html 링크 %d개 · 문구 확인" % len(hub_links),
        page.inner_text("#roiBig").strip() + " / " + page.inner_text("#lAllIn").strip())

    errors.clear()
    page.goto(base + "kits.html", wait_until="networkidle")
    page.wait_for_timeout(250)
    k = page.evaluate("""() => ({
        hub: Array.from(document.querySelectorAll('#renovation-states-hub-link a')).map(a => [a.getAttribute('href'), a.textContent.trim()]),
        oldHub: Array.from(document.querySelectorAll('#states-hub-link a')).map(a => a.getAttribute('href')),
        mortgageHub: Array.from(document.querySelectorAll('#mortgage-states-hub-link a')).map(a => a.getAttribute('href')),
        airbnbHub: Array.from(document.querySelectorAll('#airbnb-states-hub-link a')).map(a => a.getAttribute('href')),
        freeA: document.querySelectorAll('#free-tools a').length,
        cards: document.querySelectorAll('#grid .card').length
    })""")
    log(len(errors) == 0 and len(k["hub"]) == 1 and k["hub"][0][0] == "./states-renovation/index.html"
        and "Browse All 50 State Home Renovation Cost Calculators" in k["hub"][0][1]
        and k["oldHub"] == ["./states/index.html"] and k["mortgageHub"] == ["./states-mortgage/index.html"]
        and k["airbnbHub"] == ["./states-airbnb/index.html"]
        and k["freeA"] == 23 and k["cards"] == 66,
        "kits.html: states-renovation/index.html 링크 · #free-tools 23 · 카드 66 유지 · 콘솔 에러 0", json.dumps(k)[:300])


def check_existing_calculators(page, base):
    bad = []
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    for name in CALCS21:
        errs.clear()
        page.goto(base + name, wait_until="domcontentloaded")
        page.wait_for_timeout(180)
        if errs:
            bad.append(name + ": " + errs[0][:60])
    log(len(bad) == 0, "기존 무료 계산기 21종 로드 · 콘솔·pageerror 0", str(bad[:3]))


def main():
    static_checks()
    srv, port = start_server()
    base = "http://127.0.0.1:%d/" % port
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)

            rnd = random.Random(20261220)
            picked = rnd.sample(D.STATES, 10)
            keys = [D.BY_ABBR[a] for a in ("CA", "TX", "FL", "NY", "HI", "DC")]
            states = list(picked) + [k for k in keys if k not in picked]
            print("random 10 states (seed 20261220): " + ", ".join(s["abbr"] for s in picked))
            print("key states added: " + ", ".join(k["abbr"] for k in keys))

            page = ctx.new_page()
            for sd in states:
                check_state_page(page, base, sd, mobile=False)
            page.close()

            # mobile 390: one random state + Texas + DC
            mpage = mob.new_page()
            mob_states = [picked[0], D.BY_ABBR["TX"], D.BY_ABBR["DC"]]
            seen = set()
            for sd in mob_states:
                if sd["abbr"] in seen:
                    continue
                seen.add(sd["abbr"])
                check_state_page(mpage, base, sd, mobile=True)
            mpage.close()

            # hub desktop + mobile
            hpage = ctx.new_page()
            check_hub(hpage, base)
            hp2 = mob.new_page()
            hp2.goto(base + "states-renovation/index.html", wait_until="networkidle")
            hp2.wait_for_timeout(200)
            sw = hp2.evaluate("document.documentElement.scrollWidth")
            iw = hp2.evaluate("window.innerWidth")
            log(sw <= iw, "hub: 모바일 390 가로 넘침 없음", "%s <= %s" % (sw, iw))
            hp2.screenshot(path=os.path.join(SHOTS, "reno_hub_mobile.png"), full_page=False)
            hp2.close()

            # base calculator + kits + existing calculators
            bpage = ctx.new_page()
            check_base_and_kits(bpage, base)
            check_existing_calculators(bpage, base)
            bpage.close()

            # screenshots for review (not committed)
            sp = ctx.new_page()
            sp.goto(base + state_path(D.BY_ABBR["CA"]), wait_until="networkidle")
            sp.wait_for_timeout(250)
            sp.screenshot(path=os.path.join(SHOTS, "reno_ca_desktop.png"), full_page=True)
            sp.close()
            sp = mob.new_page()
            sp.goto(base + state_path(D.BY_ABBR["TX"]), wait_until="networkidle")
            sp.wait_for_timeout(250)
            sp.screenshot(path=os.path.join(SHOTS, "reno_tx_mobile.png"), full_page=True)
            sp.close()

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
