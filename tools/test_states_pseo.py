#!/usr/bin/env python3
"""KoraKit Lab 50개 주 + DC pSEO 'LLC vs S-Corp' 계산기 51페이지 검증 (Playwright headless).

실행:
  python3 tools/test_states_pseo.py

검증:
  - states/{slug}-llc-vs-scorp-tax-calculator.html 51개 + states/index.html 허브 존재,
    제목·H1·메타 설명 51개 고유, 플레이스홀더 잔존 0, JSON-LD 파싱
  - 랜덤 10개 주(seed 20261220) + 핵심 5개 주(CA·IL·DC·NY·TX) — 데스크톱 1440 / 모바일 390:
      콘솔·pageerror 0, canonical·title·meta, WebApplication + FAQPage(7) + BreadcrumbList,
      stateRate / entityRate / adminCost / state select 기본값 = 주별 데이터,
      기본값 결과(절세·총세·손익분기) JS↔Python 대조,
      $100k/$150k/$180k/$250k 표 4행 JS↔Python 대조,
      #stateBox 주별 주의사항 6항목, FAQ 7문항(주 이름 포함),
      #resCta + 하단 .cta-main (../assets/previews/kit-56-v3.webp 640x480) + 세일 배지 + 신뢰 배지 4종,
      내부 상대링크 무결성, 가로 넘침 0, 입력↔결과 패널 겹침 없음,
      계산기 core() JS↔Python 4케이스 대조, 프리셋 왕복, 입력 변경(급여 0 경고 등)
  - states/index.html 허브: 51행 표·51개 주 링크, ItemList 51, FAQ, CTA, 모바일 넘침 0
  - llc-vs-scorp-tax-savings-calculator.html: 기본값 $8,489 유지, states/index.html 링크 3+,
    'Browse All 50 US State Calculators' 문구, 콘솔 에러 0
  - kits.html: states/index.html 링크, #free-tools 링크 21개 유지, 카드 59개 유지, 콘솔 에러 0
  - 기존 무료 계산기 21종: 콘솔 에러 0 (스위트 깨짐 없음)
  - sitemap.xml: 루트 계산기 21 + 주별 51 + 허브 1 = 73개 이상(총 76개 URL)
  - 스크린샷 저장 (screenshots/states_*.png) — git add 하지 않음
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

# Chromium shared libraries bundled in the sandbox (libnspr4/libnss3 and friends)
for _p in ("/workspace/work/.pwlibs/root/usr/lib/x86_64-linux-gnu",
           "/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu"):
    if os.path.isdir(_p):
        _cur = os.environ.get("LD_LIBRARY_PATH", "")
        if _p not in _cur.split(":"):
            os.environ["LD_LIBRARY_PATH"] = _p + ((":" + _cur) if _cur else "")

sys.path.insert(0, HERE)
import state_data as D          # noqa: E402
import state_calc as C          # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

SITE = "https://lewis4800.github.io/feedgrid-mvp"
SALE_LABEL = "Launch Sale: 20% Off on Etsy (Dec 20\u201327)"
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


def state_path(sd):
    return "states/%s-llc-vs-scorp-tax-calculator.html" % sd["slug"]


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
    for sd in D.STATES:
        p = os.path.join(ROOT, state_path(sd))
        if not os.path.exists(p):
            problems.append("missing " + p)
            continue
        s = open(p, encoding="utf-8").read()
        if "@@" in s or "%s" in s or "%%" in s:
            problems.append(sd["abbr"] + " placeholder")
        m = re.search(r"<title>(.*?)</title>", s, re.S)
        titles.add(m.group(1).strip() if m else "")
        m = re.search(r"<h1>(.*?)</h1>", s, re.S)
        h1s.add(m.group(1).strip() if m else "")
        m = re.search(r'<meta name="description" content="(.*?)"', s, re.S)
        descs.add(m.group(1).strip() if m else "")
        for needle in ('id="stateBox"', 'id="resCta"', "../assets/previews/kit-56-v3.webp",
                       'href="./index.html"', "../llc-vs-scorp-tax-savings-calculator.html",
                       "../kits.html#kit-56-bookkeeping", 'id="tierTable"', 'id="tier100"',
                       'id="tier150"', 'id="tier180"', 'id="tier250"',
                       '<link rel="canonical" href="%s"' % SD_URL(sd)):
            if needle not in s:
                problems.append(sd["abbr"] + " missing " + needle[:40])
        lds = re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', s, re.S)
        types = []
        for t in lds:
            try:
                types.append(json.loads(t).get("@type"))
            except Exception as e:
                problems.append(sd["abbr"] + " jsonld " + str(e)[:30])
        if sorted(types) != ["BreadcrumbList", "FAQPage", "WebApplication"]:
            problems.append(sd["abbr"] + " ld types " + str(types))
    log(len(problems) == 0, "정적: 51개 주 페이지 존재·플레이스홀더 0·필수 요소·JSON-LD 3종", str(problems[:5]))
    log(len(titles) == 51 and len(h1s) == 51 and len(descs) == 51,
        "정적: 제목·H1·메타 설명 51개 전부 고유", "%d/%d/%d" % (len(titles), len(h1s), len(descs)))
    # uniqueness of the visible state box text (caution box is state-specific, not shared)
    boxes = set()
    for sd in D.STATES:
        s = open(os.path.join(ROOT, state_path(sd)), encoding="utf-8").read()
        m = re.search(r'<section class="state-box" id="stateBox".*?</section>', s, re.S)
        boxes.add(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(0))).strip() if m else "")
    log(len(boxes) == 51, "정적: 주별 S-Corp 주의사항 박스 51개 전부 고유", str(len(boxes)))
    hub = os.path.join(ROOT, "states", "index.html")
    log(os.path.exists(hub), "정적: states/index.html 허브 존재", "")
    s = open(hub, encoding="utf-8").read()
    lds = re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', s, re.S)
    types = []
    for t in lds:
        try:
            types.append(json.loads(t).get("@type"))
        except Exception as e:
            types.append("ERR " + str(e)[:30])
    log(sorted(types) == ["BreadcrumbList", "CollectionPage", "FAQPage", "ItemList"], "정적: 허브 JSON-LD 4종", str(types))
    # sitemap
    sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
    locs = re.findall(r"<loc>(.*?)</loc>", sm)
    root_calcs = [u for u in locs if u.endswith("-calculator.html") and "/states/" not in u and "/states-mortgage/" not in u and "/states-airbnb/" not in u and "/states-renovation/" not in u]
    state_urls = [u for u in locs if "/states/" in u and u.endswith("-calculator.html")]
    hub_urls = [u for u in locs if u.endswith("/states/index.html")]
    log(len(root_calcs) == 25 and len(state_urls) == 51 and len(hub_urls) == 1 and len(locs) >= 239,
        "sitemap.xml: 루트 25 + 주별 51 + 허브 1 = 239 URL", "%d / %d / %d / total %d" % (len(root_calcs), len(state_urls), len(hub_urls), len(locs)))
    missing_urls = [u for u in state_urls + hub_urls if not os.path.exists(os.path.join(ROOT, u.replace(SITE + "/", "")))]
    log(len(missing_urls) == 0, "sitemap.xml: 52개 신규 URL 모두 로컬 파일 존재", str(missing_urls[:3]))


def SD_URL(sd):
    return "%s/states/%s-llc-vs-scorp-tax-calculator.html" % (SITE, sd["slug"])


# ------------------------------------------------------------------ page checks
def check_state_page(page, base, sd, mobile=False):
    tag = "%s%s" % (sd["abbr"], "-mobile" if mobile else "")
    d = C.state_defaults(sd)
    r = C.calculate(d)
    tiers = C.tier_rows(sd)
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
            try { const o = JSON.parse(s.textContent); return {t: o['@type'], n: o['@type']==='FAQPage' ? (o.mainEntity||[]).length : (o['@type']==='ItemList' ? (o.itemListElement||[]).length : 0)}; }
            catch(e) { return {t:'ERR', n:0}; }
        });
        return {canon, desc, title: document.title, ld};
    }""")
    types = sorted(x["t"] for x in cont["ld"])
    faq_n = max([x["n"] for x in cont["ld"] if x["t"] == "FAQPage"] or [0])
    ok_meta = (cont["canon"] == SD_URL(sd) and len(cont["desc"]) > 90 and sd["name"] in cont["title"]
               and "LLC vs S-Corp" in cont["title"] and types == ["BreadcrumbList", "FAQPage", "WebApplication"] and faq_n == 7)
    log(ok_meta, "%s: canonical·title·meta·JSON-LD(WebApplication+FAQPage 7+Breadcrumb)" % tag, "%s | faq %d" % (types, faq_n))

    # ---- desktop-only: inputs, numbers, tables, CTA
    if not mobile:
        inp = page.evaluate("""() => ({
            profit: document.getElementById('profit').value,
            salary: document.getElementById('salary').value,
            stateRate: document.getElementById('stateRate').value,
            entityRate: document.getElementById('entityRate').value,
            adminCost: document.getElementById('adminCost').value,
            stateVal: document.getElementById('state').value,
            stateOpts: document.querySelectorAll('#state option').length
        })""")
        rate_s = ("%.2f" % sd["rate"]).rstrip("0").rstrip(".") if sd["rate"] else "0"
        ent_s = ("%.2f" % sd["entity_rate"]).rstrip("0").rstrip(".") if sd["entity_rate"] else "0"
        ok_def = (inp["profit"] == "180000" and inp["salary"] == "70000"
                  and close(float(inp["stateRate"]), float(rate_s), 1e-6)
                  and close(float(inp["entityRate"]), float(ent_s), 1e-6)
                  and int(float(inp["adminCost"])) == 2500 + sd["min_fee"]
                  and inp["stateVal"] == sd["abbr"])
        log(ok_def, "%s: 기본 입력값 (stateRate %s%% · entity %s%% · admin $%d · state %s)" % (
            tag, rate_s, ent_s, 2500 + sd["min_fee"], sd["abbr"]), json.dumps(inp))

        got = page.evaluate("""() => ({
            saveBig: document.getElementById('saveBig').textContent.trim(),
            saveBigCls: document.getElementById('saveBig').className,
            saveLab: document.getElementById('saveLab').textContent,
            rsSole: document.getElementById('rsSole').textContent.trim(),
            rsScorp: document.getElementById('rsScorp').textContent.trim(),
            rsBe: document.getElementById('rsBe').textContent.trim(),
            cTotal0: document.getElementById('cTotal0').textContent.trim(),
            cTotal1: document.getElementById('cTotal1').textContent.trim(),
            cEntity1: document.getElementById('cEntity1').textContent.trim(),
            cSave: document.getElementById('cSave').textContent.trim(),
            lScorpEntity: document.getElementById('lScorpEntity').textContent.trim(),
            lScorpTotal: document.getElementById('lScorpTotal').textContent.trim(),
            warnHidden: document.getElementById('warn').hidden,
            warn: document.getElementById('warn').textContent.trim()
        })""")
        exp_pos = r["savings"] >= 0
        be_txt = C.money0(r["breakEven"]) if r["breakEven"] is not None else "\u2014"
        ok_res = (got["saveBig"] == C.money0(abs(r["savings"]))
                  and got["saveBigCls"] == ("bignum " + ("pos" if exp_pos else "neg"))
                  and got["rsSole"] == C.money0(r["total1"]) and got["rsScorp"] == C.money0(r["total2"])
                  and got["rsBe"] == be_txt
                  and got["cTotal0"] == C.money0(r["total1"]) and got["cTotal1"] == C.money0(r["total2"])
                  and got["cEntity1"] == C.money0(r["entityTax"]) and got["cSave"] == C.signed_money0(r["savings"])
                  and got["lScorpEntity"] == C.money0(r["entityTax"]) and got["lScorpTotal"] == C.money0(r["total2"])
                  and ("sole prop " + C.money0(r["total1"]) + " (" + C.pct1(r["rate1"]) + ") vs S-Corp " + C.money0(r["total2"]) + " (" + C.pct1(r["rate2"]) + ")") in got["saveLab"]
                  and got["warnHidden"] is True)
        log(ok_res, "%s: 기본값 결과 — 절세 %s · sole %s / S-Corp %s · 손익분기 %s" % (
            tag, C.signed_money0(r["savings"]), C.money0(r["total1"]), C.money0(r["total2"]), be_txt),
            "%s | %s | warn=%r" % (got["saveBig"], got["saveLab"][:90], got["warn"][:40]))

        # tier table ($100k/$150k/$180k/$250k)
        tier_ok = True
        tier_detail = []
        for t in tiers:
            el_id = "#tier%d" % (t["profit"] // 1000)
            txt = norm(page.inner_text(el_id))
            exp = " ".join([C.money0(t["profit"]), C.money0(t["salary"]), C.money0(t["state1"]), C.money0(t["total1"]),
                            C.money0(t["state2"] + t["entityTax"]), C.money0(t["total2"]), C.signed_money0(t["savings"])])
            if txt != exp:
                tier_ok = False
                tier_detail.append("%s != %s" % (txt, exp))
        log(tier_ok and page.locator("#tierTable tbody tr").count() == 4,
            "%s: $100k/$150k/$180k/$250k 비교표 4행 JS↔Python 일치" % tag, "; ".join(tier_detail)[:160])

        # state box
        sb = norm(page.inner_text("#stateBox"))
        sb_ok = (page.locator("#stateBox .sb-item").count() == 6 and sd["name"] in sb
                 and sd["min_fee_label"] in sb
                 and (sd["entity_label"] in sb)
                 and (("+$" if r["savings"] >= 0 else "−$") in sb or ("-$" in sb) or C.signed_money0(r["savings"]) in sb))
        log(sb_ok, "%s: #stateBox 주별 주의사항 6항목 (주 이름·수수료·엔티티세·절세)" % tag, sb[:110])

        # FAQ
        faq_cnt = page.locator("details.qa").count()
        first_q = norm(page.locator("details.qa summary").first.inner_text())
        faq_ok = faq_cnt == 7 and (sd["name"] in first_q) and ("entity" in first_q.lower() or "tax" in first_q.lower())
        log(faq_ok, "%s: 주별 FAQ 7문항 (첫 질문: %s)" % (tag, first_q[:60]), str(faq_cnt))

        # CTA: #resCta + bottom cta-main with kit-56 image + sale label + trust badges
        # 2026-12-22: CTA preview images are loading="lazy" — scroll the CTA block into view first.
        page.locator('section.cta-grid').scroll_into_view_if_needed()
        page.wait_for_timeout(350)
        cta = page.evaluate("""() => {
            const rc = document.querySelector('#resCta');
            const card = document.querySelector('section.cta-grid .cta.cta-main');
            const img = card ? card.querySelector('img.cta-prev') : null;
            const flag = card ? card.querySelector('a.sale-flag') : null;
            const tr = card ? card.querySelector('.cta-trust') : null;
            const body = card ? card.querySelector('.cta-body') : null;
            const ir = img ? img.getBoundingClientRect() : null, brc = body ? body.getBoundingClientRect() : null;
            const big = document.querySelector('#saveBig');
            return {
                rcExists: !!rc,
                rcSale: rc ? (rc.querySelector('a.rc-sale')||{}).textContent : null,
                rcSaleHref: rc ? ((rc.querySelector('a.rc-sale')||{}).getAttribute('href')||'') : '',
                rcBtn: rc ? ((rc.querySelector('a.rc-btn')||{}).getAttribute('href')||'') : '',
                rcAfterBig: !!(rc && big && (big.compareDocumentPosition(rc) & Node.DOCUMENT_POSITION_FOLLOWING)),
                imgSrc: img ? img.getAttribute('src') : null, imgComplete: img ? img.complete : false,
                imgW: img ? img.naturalWidth : 0, imgH: img ? img.naturalHeight : 0,
                flag: flag ? flag.textContent.trim() : null,
                flagHref: flag ? flag.getAttribute('href') : '',
                trust: tr ? Array.from(tr.querySelectorAll('span')).map(s => s.textContent.trim()) : null,
                side: !!(ir && brc && ir.right <= brc.left + 0.5)
            };
        }""")
        exp_trust = ["Instant download", "0 formula errors verified \u00b7 3,880 live formulas",
                     "9-tab Excel & Google Sheets + 14-page PDF playbook", "New What-If Scenario Studio tab"]
        # 2026-12-22 marketplace rebalance: primary market rotates per page (Etsy/Gumroad/Whop/Payhip/itch);
        # assert the sale link, button and sale-flag agree on one market + UTM instead of a fixed Etsy URL.
        def _mk(u):
            return next((m for m in ("etsy.com", "gumroad.com", "whop.com", "payhip.com", "itch.io") if m in u), None)
        _sale_mk = _mk(cta["rcSaleHref"])
        cta_ok = (cta["rcExists"] and _sale_mk is not None and _sale_mk == _mk(cta["rcBtn"]) == _mk(cta["flagHref"])
                  and "utm_source=korakit_calc" in cta["rcSaleHref"] and "utm_source=korakit_calc" in cta["rcBtn"]
                  and norm(cta["rcSale"]).endswith("\u2192")
                  and norm(cta["rcSale"]).rstrip(" \u2192").strip() == norm(cta["flag"])
                  and cta["rcAfterBig"]
                  and cta["imgSrc"] == "../assets/previews/kit-56-v3.webp" and cta["imgComplete"] and cta["imgW"] == 640 and cta["imgH"] == 480
                  and cta["trust"] == exp_trust and cta["side"])
        log(cta_ok, "%s: #resCta + 하단 2열 .cta-main (../assets/previews/kit-56-v3.webp 640x480) + 세일·신뢰 배지" % tag,
            "%s | %s | %s" % (cta["imgSrc"], cta["imgW"], (cta["trust"] or [""])[0]))

        # internal links integrity
        hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
        bad = []
        for h in hrefs:
            if h.startswith("#") or h.startswith("http") or h.startswith("mailto:"):
                continue
            target = h.split("#")[0]
            if not target:
                continue
            fp = os.path.normpath(os.path.join(ROOT, "states", target))
            if not os.path.exists(fp):
                bad.append(h)
        need = ["./index.html", "../llc-vs-scorp-tax-savings-calculator.html", "../kits.html",
                "../kits.html#kit-56-bookkeeping", "../small-business-quarterly-tax-calculator.html"]
        missing_need = [n for n in need if n not in hrefs]
        log(len(bad) == 0 and len(missing_need) == 0,
            "%s: 내부 링크 무결성 · 허브/전국 계산기/키트 링크 포함" % tag, "bad %s missing %s" % (bad[:3], missing_need))

        # JS vs Python: 4 core cases
        cases = [
            d,
            {"profit": 250000, "salary": 100000, "stateRate": min(0.2, d["stateRate"] + 0.01),
             "entityRate": min(0.2, d["entityRate"] + 0.005), "adminCost": d["adminCost"] + 400,
             "filing": "single", "otherIncome": 0, "dcMode": sd["dc_mode"]},
            {"profit": 0, "salary": 0, "stateRate": d["stateRate"], "entityRate": d["entityRate"],
             "adminCost": d["adminCost"], "filing": "single", "otherIncome": 0, "dcMode": sd["dc_mode"]},
            {"profit": 90000, "salary": 45000, "stateRate": d["stateRate"], "entityRate": d["entityRate"],
             "adminCost": d["adminCost"], "filing": "mfj", "otherIncome": 30000, "dcMode": sd["dc_mode"]},
        ]
        fields = ["se", "halfSe", "qbi1", "taxable1", "fed1", "state1", "total1", "payroll", "erHalf", "k1",
                  "entityBase", "entityTax", "qbi2", "taxable2", "fed2", "state2", "total2", "savings"]
        all_ok = True
        detail = []
        for i, c in enumerate(cases):
            js = page.evaluate("(inp) => window.KoraKitScorp.calculateScorpCompare(inp)", c)
            ref = C.calculate(c)
            badf = [f for f in fields if not close(js[f], ref[f], 0.011)]
            if ref["breakEven"] is None:
                be_ok = js.get("breakEven") is None
            else:
                be_ok = close(js.get("breakEven"), ref["breakEven"], 0.05)
            if badf or not be_ok:
                all_ok = False
                detail.append("case%d %s be=%s/%s" % (i + 1, badf, js.get("breakEven"), ref["breakEven"]))
        log(all_ok, "%s: core() JS↔Python 4케이스 (기본·수정·0·MFJ+기타소득) 일치" % tag, "; ".join(detail)[:140])

        # preset round-trip + input change
        page.click(".presets button[data-preset='agency']")
        page.wait_for_timeout(150)
        ag = C.calculate(C.state_defaults(sd, profit=300000, salary=100000))
        ag1 = page.inner_text("#saveBig")
        page.fill("#salary", "0")
        page.wait_for_timeout(150)
        warn_zero = page.inner_text("#warn")
        page.click(".presets button[data-preset='consultant']")
        page.wait_for_timeout(150)
        back = page.inner_text("#saveBig")
        log(ag1 == C.money0(abs(ag["savings"])) and "Reasonable salary is $0" in warn_zero
            and back == C.money0(abs(r["savings"])) and page.input_value("#salary") == "70000",
            "%s: 프리셋 agency %s · 급여 0 경고 · consultant 복귀 %s" % (tag, ag1, back),
            warn_zero[:80])

        # test entity rate toggle (set to 0 → entity tax 0)
        page.fill("#entityRate", "0")
        page.wait_for_timeout(150)
        d2 = dict(d, entityRate=0.0)
        r2 = C.calculate(d2)
        ent_off = page.inner_text("#cEntity1") == "$0" and page.inner_text("#saveBig") == C.money0(abs(r2["savings"]))
        log(ent_off, "%s: 엔티티세율 0 입력 → entity tax $0 · 절세 %s" % (tag, C.money0(abs(r2["savings"]))),
            page.inner_text("#saveBig"))
        page.click(".presets button[data-preset='consultant']")
        page.wait_for_timeout(120)
        if sd["entity_rate"] > 0:
            page.fill("#entityRate", ent_s if ent_s else "0")
            page.wait_for_timeout(120)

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

    # mobile overflow
    if mobile:
        sw = page.evaluate("document.documentElement.scrollWidth")
        iw = page.evaluate("window.innerWidth")
        log(sw <= iw, "%s: 모바일 390 가로 넘침 없음" % tag, "%s <= %s" % (sw, iw))


def check_hub(page, base):
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "states/index.html", wait_until="networkidle")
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
    exp_links = set("./%s-llc-vs-scorp-tax-calculator.html" % sd["slug"] for sd in D.STATES)
    types = sorted(x["t"] for x in info["lds"])
    faq_n = max([x["n"] for x in info["lds"] if x["t"] == "FAQPage"] or [0])
    item_n = max([x["n"] for x in info["lds"] if x["t"] == "ItemList"] or [0])
    log(info["n"] == 51 and set(info["links"]) == exp_links,
        "hub: 51개 주 행 · 51개 주 페이지 링크", "%d rows, %d links" % (info["n"], len(set(info["links"]))))
    log(info["canon"] == SITE + "/states/index.html" and "LLC vs S-Corp" in info["title"] and "All 50 States" in info["title"]
        and types == ["BreadcrumbList", "CollectionPage", "FAQPage", "ItemList"] and faq_n >= 5 and item_n == 51,
        "hub: canonical·title·JSON-LD(CollectionPage+ItemList 51+FAQPage)", "%s faq=%d item=%d" % (types, faq_n, item_n))
    log(info["img"] == "../assets/previews/kit-56-v3.webp" and info["imgW"] == 640,
        "hub: N°56 kit-56-v3.webp 프리뷰(640px) 로드", "%s %s" % (info["img"], info["imgW"]))
    for needle in ("California 1.5%", "Illinois 1.5%", "DC 8.25%", "no individual income tax", "No income tax"):
        if needle not in info["hubText"]:
            log(False, "hub: 문구 %s 누락" % needle, "")
    log(all(n in info["hubText"] for n in ("California 1.5%", "Illinois 1.5%", "DC 8.25%")),
        "hub: 엔티티세 3개 주 (CA 1.5% · IL 1.5% · DC 8.25%) 표기", "")
    hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href') || '')")
    bad = []
    for h in hrefs:
        if h.startswith("#") or h.startswith("http") or h.startswith("mailto:"):
            continue
        target = h.split("#")[0]
        if target and not os.path.exists(os.path.normpath(os.path.join(ROOT, "states", target))):
            bad.append(h)
    need = ["../llc-vs-scorp-tax-savings-calculator.html", "../kits.html", "../kits.html#kit-56-bookkeeping"]
    log(len(bad) == 0 and all(n in hrefs for n in need), "hub: 내부 링크 무결성 · 전국 계산기·키트 링크", "%s" % bad[:3])
    sw = page.evaluate("document.documentElement.scrollWidth"); iw = page.evaluate("window.innerWidth")
    log(sw <= iw, "hub: 데스크톱 1440 가로 넘침 없음", "%s <= %s" % (sw, iw))
    page.screenshot(path=os.path.join(SHOTS, "states_hub_desktop.png"), full_page=False)
    page.close()


def check_base_and_kits(page, base):
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "llc-vs-scorp-tax-savings-calculator.html", wait_until="networkidle")
    page.wait_for_timeout(250)
    hrefs = page.evaluate("Array.from(document.querySelectorAll('a')).map(a => [a.getAttribute('href')||'', (a.textContent||'').trim()])")
    hub_links = [h for h, t in hrefs if h == "./states/index.html"]
    txt = page.locator("body").inner_text()
    log(len(errors) == 0 and page.inner_text("#saveBig") == "$8,489"
        and len(hub_links) >= 3 and "Browse All 50 US State Calculators" in txt,
        "기존 계산기(17호): 기본값 $8,489 유지 · states/index.html 링크 %d개 · 문구 확인" % len(hub_links),
        page.inner_text("#saveBig"))

    errors.clear()
    page.goto(base + "kits.html", wait_until="networkidle")
    page.wait_for_timeout(250)
    k = page.evaluate("""() => ({
        hub: Array.from(document.querySelectorAll('#states-hub-link a')).map(a => [a.getAttribute('href'), a.textContent.trim()]),
        freeA: document.querySelectorAll('#free-tools a').length,
        cards: document.querySelectorAll('#grid .card').length
    })""")
    log(len(errors) == 0 and len(k["hub"]) == 1 and k["hub"][0][0] == "./states/index.html"
        and "Browse All 50 US State Calculators" in k["hub"][0][1]
        and k["freeA"] == 23 and k["cards"] == 66,
        "kits.html: states/index.html 링크 · #free-tools 23 · 카드 66 유지 · 콘솔 에러 0", json.dumps(k))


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
            keys = [D.BY_ABBR[a] for a in ("CA", "IL", "DC", "NY", "TX")]
            states = list(picked) + [k for k in keys if k not in picked]
            print("random 10 states (seed 20261220): " + ", ".join(s["abbr"] for s in picked))
            print("key states added: " + ", ".join(k["abbr"] for k in keys))

            page = ctx.new_page()
            for sd in states:
                check_state_page(page, base, sd, mobile=False)
            page.close()

            # mobile 390: one random state + one no-tax state + one entity-tax state
            mpage = mob.new_page()
            mob_states = [picked[0], D.BY_ABBR["DC"], D.BY_ABBR["TX"]]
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
            hp2.goto(base + "states/index.html", wait_until="networkidle")
            hp2.wait_for_timeout(200)
            sw = hp2.evaluate("document.documentElement.scrollWidth"); iw = hp2.evaluate("window.innerWidth")
            log(sw <= iw, "hub: 모바일 390 가로 넘침 없음", "%s <= %s" % (sw, iw))
            hp2.screenshot(path=os.path.join(SHOTS, "states_hub_mobile.png"), full_page=False)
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
            sp.screenshot(path=os.path.join(SHOTS, "states_ca_desktop.png"), full_page=True)
            sp.close()
            sp = mob.new_page()
            sp.goto(base + state_path(D.BY_ABBR["TX"]), wait_until="networkidle")
            sp.wait_for_timeout(250)
            sp.screenshot(path=os.path.join(SHOTS, "states_tx_mobile.png"), full_page=True)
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
