#!/usr/bin/env python3
"""Build the 51-jurisdiction (50 states + DC) LLC vs S-Corp pSEO calculator pages.

Outputs
  work/feedgrid-mvp/states/{slug}-llc-vs-scorp-tax-calculator.html   (51 files)
  work/feedgrid-mvp/states/index.html                                 (hub)
  updates sitemap.xml (51 state URLs + hub = 52 new URLs, lastmod 2026-12-20)
  patches llc-vs-scorp-tax-savings-calculator.html and kits.html with a
  "Browse All 50 US State Calculators" link to states/index.html (idempotent)

The CSS is lifted from the national calculator page so every state page is
visually identical to the base tool; the calculator JS is the same core() with
two state-page additions: a state S-Corp entity-level income tax rate
(entityRate) and DC mode (DC does not recognise the S election).

Run:  python3 tools/build_states_pseo.py
"""
import html
import json
import os
import re

import state_data as D
import state_calc as C

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SITE = "https://lewis4800.github.io/feedgrid-mvp"
SHOP = "https://korakitlab.etsy.com"
BASE_NAME = "llc-vs-scorp-tax-savings-calculator.html"
BASE_PATH = os.path.join(ROOT, BASE_NAME)
STATES_DIR = os.path.join(ROOT, "states")
LAST_MOD = "2026-12-20"

ETSY_LISTING = "https://www.etsy.com/listing/4644025326"
KO_FI = "https://ko-fi.com/s/2f98a63a18"
PAYHIP = "https://payhip.com/b/R4OFL"
SALE_LABEL = "Launch Sale: 20% Off on Etsy (Dec 20\u201327)"


def esc(s):
    return html.escape(s, quote=True)


def read_base_css():
    with open(BASE_PATH, encoding="utf-8") as f:
        base = f.read()
    m = re.search(r"<style>(.*?)</style>", base, re.S)
    if not m:
        raise SystemExit("base calculator <style> block not found")
    return m.group(1)


def state_url(sd):
    return "%s/states/%s-llc-vs-scorp-tax-calculator.html" % (SITE, sd["slug"])


def state_file(sd):
    return os.path.join(STATES_DIR, "%s-llc-vs-scorp-tax-calculator.html" % sd["slug"])


HUB_URL = SITE + "/states/index.html"


# --------------------------------------------------------------------------- extra CSS
EXTRA_CSS = r"""
  .hero-facts{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:18px}
  .hero-facts .hf{background:var(--panel);border:1px solid var(--rule);border-radius:10px;padding:11px 12px;min-width:0}
  .hero-facts .hf .k{font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:var(--faint);font-weight:700}
  .hero-facts .hf .v{font-family:var(--serif);font-size:20px;line-height:1.15;margin-top:3px;font-weight:700}
  .hero-facts .hf .s{font-size:11.5px;color:var(--muted);margin-top:3px;line-height:1.35}
  .state-box{margin-top:14px;background:var(--panel);border:1px solid var(--rule);border-radius:14px;padding:20px 22px}
  .state-box h2{font-family:var(--serif);font-size:clamp(22px,3vw,28px);margin:0 0 4px}
  .state-box .sb-sub{font-size:13px;color:var(--muted);margin:0 0 12px}
  .sb-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px}
  .sb-item{background:#FCFAF4;border:1px solid var(--rule);border-radius:10px;padding:12px 14px;min-width:0}
  .sb-item .k{font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:var(--accent);font-weight:700}
  .sb-item b{display:block;font-family:var(--serif);font-size:19px;line-height:1.2;margin:2px 0 4px}
  .sb-item p{font-size:12.5px;color:var(--muted);margin:0;line-height:1.5}
  .tier-table{width:100%;border-collapse:collapse;font-size:13px}
  .tier-table th,.tier-table td{padding:7px 8px;border-bottom:1px solid var(--rule);text-align:left}
  .tier-table th{font-size:10.5px;letter-spacing:.1em;text-transform:uppercase;color:var(--faint)}
  .tier-table td.r,.tier-table th.r{text-align:right;font-family:var(--mono);white-space:nowrap}
  .tier-table tr.here td{font-weight:700;background:rgba(59,58,122,.10)}
  .tier-table td.pos{color:var(--good);font-weight:700}
  .tier-table td.neg{color:var(--bad);font-weight:700}
  .hub-table{width:100%;border-collapse:collapse;font-size:13px;min-width:760px}
  .hub-table th,.hub-table td{padding:8px 8px;border-bottom:1px solid var(--rule);text-align:left;vertical-align:top}
  .hub-table th{font-size:10.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--faint);white-space:nowrap}
  .hub-table td.r,.hub-table th.r{text-align:right;font-family:var(--mono);white-space:nowrap}
  .hub-table tr:hover{background:rgba(59,58,122,.05)}
  .hub-table a{font-weight:700}
  .hub-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:18px}
  .hub-stats .hf{background:var(--panel);border:1px solid var(--rule);border-radius:10px;padding:11px 12px}
  .hub-stats .hf .k{font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:var(--faint);font-weight:700}
  .hub-stats .hf .v{font-family:var(--serif);font-size:24px;line-height:1.1;font-weight:700;margin-top:2px}
  .hub-stats .hf .s{font-size:11.5px;color:var(--muted);margin-top:2px;line-height:1.35}
  .tag{display:inline-block;font-size:10.5px;font-weight:700;letter-spacing:.04em;border-radius:999px;padding:2px 8px;border:1px solid var(--rule);background:#FCFAF4;white-space:nowrap}
  .tag.none{color:var(--good);border-color:#B7D8C4}
  .tag.entity{color:var(--bad);border-color:#E3B8B0}
  .state-link-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:8px;margin-top:10px}
  .state-link-grid a{display:block;background:#FCFAF4;border:1px solid var(--rule);border-radius:8px;padding:8px 10px;text-decoration:none;color:var(--ink);font-weight:600;font-size:13px}
  .state-link-grid a:hover{border-color:var(--accent2)}
  .state-link-grid a span{display:block;font-weight:400;font-size:11.5px;color:var(--muted)}
  .intro-links{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
  .intro-links a{display:inline-block;background:var(--panel);border:1px solid var(--rule);border-radius:999px;padding:6px 12px;font-size:12.5px;font-weight:700;text-decoration:none}
  .intro-links a:hover{border-color:var(--accent2)}
  @media (max-width:760px){
    .hero-facts{grid-template-columns:1fr 1fr}
    .hub-stats{grid-template-columns:1fr 1fr}
  }
  @media (max-width:430px){ .hero-facts{grid-template-columns:1fr} }
"""

# --------------------------------------------------------------------------- shared JS
STATE_JS = r"""
(function () {
  "use strict";

  var $ = function (id) { return document.getElementById(id); };

  var BRACKETS = {
    single: { std: 16100, thresholds: [0, 12400, 50400, 105700, 201775, 256225, 640600], rates: [0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37], addl: 200000 },
    mfs:    { std: 16100, thresholds: [0, 12400, 50400, 105700, 201775, 256225, 640600], rates: [0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37], addl: 200000 },
    mfj:    { std: 32200, thresholds: [0, 24800, 100800, 211400, 403550, 512450, 768700], rates: [0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37], addl: 250000 },
    hoh:    { std: 24150, thresholds: [0, 17700, 67450, 105700, 201750, 256200, 640600], rates: [0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37], addl: 200000 }
  };
  var SS_BASE = 184500;
  var QBI_THRESHOLD = { single: 201750, mfs: 201775, mfj: 403500, hoh: 201750 };
  var FILING_LABEL = { single: "single", mfj: "married filing jointly", hoh: "head of household", mfs: "married filing separately" };
  var STATE = @@STATE_JSON@@;
  var DC_MODE = !!STATE.dcMode;
  var NO_TAX_STATE = !!STATE.noTaxState;

  function num(el, fallback) {
    var v = parseFloat(el && el.value);
    return isFinite(v) ? v : fallback;
  }
  function max0(v) { return Math.max(0, isFinite(v) ? v : 0); }
  function clamp(v, lo, hi) { return Math.min(hi, Math.max(lo, v)); }
  function rh(x) { return Math.floor(x + 0.5 + 1e-9); }
  function round2(v) { return rh(v * 100) / 100; }

  function money0(v) {
    var neg = v < 0;
    var s = Math.round(Math.abs(v)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    return (neg ? "\u2212$" : "$") + s;
  }
  function signedMoney0(v) {
    if (Math.abs(v) < 0.005) return "$0";
    return (v > 0 ? "+" : "\u2212") + "$" + Math.round(Math.abs(v)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  }
  function pct1(v) { return (v * 100).toFixed(1) + "%"; }
  function pctW(w) {
    var x = Math.round(w * 10) / 10;
    var s = x.toFixed(1);
    return (s.slice(-2) === ".0" ? s.slice(0, -2) : s) + "%";
  }

  function incomeTax(taxable, br) {
    if (taxable <= 0) return 0;
    var tax = 0;
    for (var i = 0; i < br.thresholds.length; i++) {
      var lo = br.thresholds[i];
      var hi = i + 1 < br.thresholds.length ? br.thresholds[i + 1] : Infinity;
      if (taxable > lo) tax += (Math.min(taxable, hi) - lo) * br.rates[i];
    }
    return tax;
  }
  function topBracketRate(taxable, br) {
    if (taxable <= 0) return 0;
    var r = br.rates[0];
    for (var i = 0; i < br.thresholds.length; i++) {
      if (taxable > br.thresholds[i]) r = br.rates[i];
    }
    return r;
  }

  /* ---------- pure: sole prop / single-member LLC vs S-Corp (state page version) ---------- */
  function core(inp) {
    var status = BRACKETS[inp.filing] ? inp.filing : "single";
    var br = BRACKETS[status];
    var profit = max0(inp.profit);
    var salary = max0(inp.salary);
    var other = max0(inp.otherIncome);
    var admin = max0(inp.adminCost);
    var stateRate = clamp(isFinite(inp.stateRate) ? inp.stateRate : 0, 0, 1);
    var entityRate = clamp(isFinite(inp.entityRate) ? inp.entityRate : 0, 0, 1);
    var dcMode = inp.dcMode === undefined ? false : !!inp.dcMode;

    /* ---- sole prop / single-member LLC ---- */
    var seBaseRaw = profit * 0.9235;
    var se = 0;
    if (profit >= 400) {
      var ssCap = Math.max(0, SS_BASE - other);
      var ss = 0.124 * Math.min(seBaseRaw, ssCap);
      var med = 0.029 * seBaseRaw + 0.009 * Math.max(0, seBaseRaw + other - br.addl);
      se = round2(Math.max(0, ss + med));
    }
    var halfSe = round2(se / 2);
    var agi1 = profit + other - halfSe;
    var before1 = Math.max(0, agi1 - br.std);
    var qbiRaw1 = Math.max(0, profit - halfSe);
    var qbi1 = round2(0.2 * Math.min(qbiRaw1, before1));
    var taxable1 = Math.max(0, before1 - qbi1);
    var fed1 = round2(incomeTax(taxable1, br));
    var state1 = round2(Math.max(0, profit - halfSe) * stateRate);
    var total1 = round2(se + fed1 + state1);
    var rate1 = profit > 0 ? total1 / profit : 0;
    var after1 = round2(profit - total1);

    /* ---- S-Corp ---- */
    var W = Math.min(salary, profit);
    var capLeft = Math.max(0, SS_BASE - other);
    var ssW = Math.min(W, capLeft);
    var erHalfRaw = 0.062 * ssW + 0.0145 * W;
    var eeHalfRaw = erHalfRaw + 0.009 * Math.max(0, W + other - br.addl);
    var payroll = round2(erHalfRaw + eeHalfRaw);
    var k1 = profit - W - erHalfRaw - admin;
    var dist = Math.max(0, profit - W);
    var entityBase = Math.max(0, k1);
    var entityTax = round2(entityBase * entityRate);
    var qbiRaw2 = Math.max(0, k1);
    var agi2 = W + other + k1;
    var before2 = Math.max(0, agi2 - br.std);
    var qbi2 = round2(0.2 * Math.min(qbiRaw2, before2));
    var taxable2 = Math.max(0, before2 - qbi2);
    var fed2 = round2(incomeTax(taxable2, br));
    var stateBase2 = dcMode ? Math.max(0, W) : Math.max(0, W + k1);
    var state2 = round2(stateBase2 * stateRate);
    var total2 = round2(payroll + fed2 + state2 + admin + entityTax);
    var rate2 = profit > 0 ? total2 / profit : 0;
    var after2 = round2(profit - total2);
    var savings = round2(total1 - total2);

    return {
      filing: status, profit: profit, salary: salary, other: other, admin: admin,
      stateRate: stateRate, entityRate: entityRate, dcMode: dcMode,
      W: round2(W), dist: round2(dist), salaryCapped: salary > profit + 0.005 && profit > 0,
      seApplies: profit >= 400,
      seBase: round2(seBaseRaw), se: se, halfSe: halfSe, agi1: agi1, before1: before1,
      qbiRaw1: qbiRaw1, qbi1: qbi1, taxable1: taxable1, fed1: fed1, state1: state1,
      total1: total1, rate1: rate1, after1: after1, topRate1: topBracketRate(taxable1, br),
      payroll: payroll, erHalf: round2(erHalfRaw), eeHalf: round2(eeHalfRaw),
      k1: k1, entityBase: round2(entityBase), entityTax: entityTax,
      qbiRaw2: qbiRaw2, agi2: agi2, before2: before2, qbi2: qbi2, taxable2: taxable2,
      fed2: fed2, stateBase2: stateBase2, state2: state2, total2: total2, rate2: rate2, after2: after2,
      topRate2: topBracketRate(taxable2, br),
      savings: savings
    };
  }

  function calculateScorpCompare(inp) {
    var r = core(inp);
    r.breakEven = findBreakEven(inp);
    return r;
  }

  function findBreakEven(inp) {
    var hi = 2000000;
    function sav(p) { return core(Object.assign({}, inp, { profit: p })).savings; }
    if (sav(hi) < -0.005) return null;
    var step = 500, prev = 0, p = 0;
    while (p <= hi) {
      if (sav(p) >= -0.005) {
        var a = prev, b = p;
        for (var i = 0; i < 60; i++) {
          var m = (a + b) / 2;
          if (sav(m) >= -0.005) b = m; else a = m;
        }
        return round2(b);
      }
      prev = p;
      p += step;
    }
    return null;
  }

  /* ---------- UI ---------- */
  function read() {
    return {
      profit: Math.max(0, num($("profit"), 0)),
      salary: Math.max(0, num($("salary"), 0)),
      stateRate: clamp(num($("stateRate"), 0), 0, 20) / 100,
      entityRate: clamp(num($("entityRate"), 0), 0, 20) / 100,
      adminCost: Math.max(0, num($("adminCost"), 0)),
      filing: $("filing").value,
      otherIncome: Math.max(0, num($("otherIncome"), 0)),
      dcMode: DC_MODE
    };
  }

  var SALARY_SHARE = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7];
  var PROFIT_LEVELS = [75000, 100000, 125000, 150000, 200000, 300000];
  var STATE_LEVELS = [0, 0.0399, 0.044, 0.05, 0.06, 0.093];

  function uniqSorted(arr) {
    return arr.filter(function (v, i, a) { return a.indexOf(v) === i; }).sort(function (a, b) { return a - b; });
  }

  function salaryRow(w, inp, r) {
    var x = core(Object.assign({}, inp, { salary: w }));
    var here = Math.abs(w - r.salary) < 0.5 && !r.salaryCapped;
    return "<tr" + (here ? ' class="here"' : "") + ">" +
      "<td>" + money0(x.W) + " salary</td>" +
      '<td class="r">' + money0(x.dist) + "</td>" +
      '<td class="r">' + money0(x.payroll) + "</td>" +
      '<td class="r">' + money0(x.total2) + "</td>" +
      '<td class="r">' + pct1(x.rate2) + "</td>" +
      '<td class="r">' + signedMoney0(x.savings) + "</td></tr>";
  }

  function profitRow(p, inp, r) {
    var x = core(Object.assign({}, inp, { profit: p }));
    var here = Math.abs(p - r.profit) < 0.5;
    return "<tr" + (here ? ' class="here"' : "") + ">" +
      "<td>" + money0(p) + "</td>" +
      '<td class="r">' + money0(x.total1) + "</td>" +
      '<td class="r">' + money0(x.total2) + "</td>" +
      '<td class="r">' + signedMoney0(x.savings) + "</td></tr>";
  }

  function stateRow(sr, inp, r) {
    var x = core(Object.assign({}, inp, { stateRate: sr }));
    var here = Math.abs(sr - r.stateRate) < 0.00005;
    return "<tr" + (here ? ' class="here"' : "") + ">" +
      "<td>" + (Math.round(sr * 10000) / 100) + "%</td>" +
      '<td class="r">' + money0(x.total1) + "</td>" +
      '<td class="r">' + money0(x.total2) + "</td>" +
      '<td class="r">' + signedMoney0(x.savings) + "</td></tr>";
  }

  function render() {
    var inp = read();
    var r = calculateScorpCompare(inp);
    var positive = r.savings >= -0.005;

    /* headline: net annual savings */
    $("saveBig").textContent = money0(Math.abs(r.savings));
    $("saveBig").className = "bignum " + (positive ? "pos" : "neg");
    if (r.profit <= 0) {
      $("saveLab").textContent = "enter a net business profit to compare the two structures";
    } else if (positive) {
      $("saveLab").textContent = "net annual savings from an S-Corp \u00b7 after " + money0(r.admin) +
        " of running costs" + (r.entityTax > 0.004 ? " and " + money0(r.entityTax) + " of " + STATE.name + " entity tax" : "") +
        " \u00b7 sole prop " + money0(r.total1) + " (" + pct1(r.rate1) + ") vs S-Corp " + money0(r.total2) + " (" + pct1(r.rate2) + ")";
    } else {
      $("saveLab").textContent = "more a year an S-Corp would cost \u00b7 sole prop " + money0(r.total1) + " (" + pct1(r.rate1) +
        ") vs S-Corp " + money0(r.total2) + " (" + pct1(r.rate2) + ") including " + money0(r.admin) + " of running costs";
    }

    /* res CTA */
    $("rcProfit").textContent = money0(r.profit);
    $("rcSalary").textContent = money0(r.W);
    $("rcSave").textContent = money0(Math.abs(r.savings));
    $("rcAdmin").textContent = money0(r.admin);
    $("rcSe").textContent = money0(r.se);
    $("rcPay").textContent = money0(r.payroll);
    $("rcEntity").textContent = money0(r.entityTax);
    if ($("rcEntityWrap")) { $("rcEntityWrap").hidden = !(r.entityTax > 0.004); }

    /* stats */
    $("rsSole").textContent = money0(r.total1);
    $("rsSoleSub").textContent = "SE " + money0(r.se) + " + federal " + money0(r.fed1) + " + state " + money0(r.state1) +
      " \u00b7 " + pct1(r.rate1) + " of profit";
    $("rsScorp").textContent = money0(r.total2);
    $("rsScorp").className = "v " + (positive ? "acc" : "neg");
    $("rsScorpSub").textContent = "payroll " + money0(r.payroll) + " + federal " + money0(r.fed2) + " + state " + money0(r.state2) +
      (r.entityTax > 0.004 ? " + entity " + money0(r.entityTax) : "") + " + costs " + money0(r.admin) + " \u00b7 " + pct1(r.rate2);
    $("rsBe").textContent = r.breakEven === null ? "\u2014" : money0(r.breakEven);
    $("rsBeSub").textContent = r.breakEven === null
      ? "at this salary an S-Corp never catches up below $2,000,000 of profit"
      : ("with a " + money0(r.salary) + " salary, below this the S-Corp costs more than it saves");

    /* comparison table */
    $("cmpProfit").textContent = money0(r.profit);
    $("cSalary0").textContent = "$0";
    $("cSalary1").textContent = money0(r.W);
    $("cDist0").textContent = "\u2014";
    $("cDist1").textContent = money0(r.dist);
    $("cEmp0").textContent = money0(r.se);
    $("cEmp1").textContent = money0(r.payroll);
    $("cQbi0").textContent = money0(r.qbi1);
    $("cQbi1").textContent = money0(r.qbi2);
    $("cFed0").textContent = money0(r.fed1);
    $("cFed1").textContent = money0(r.fed2);
    $("cState0").textContent = money0(r.state1);
    $("cState1").textContent = money0(r.state2);
    $("cEntityLab").textContent = "State S-Corp entity tax" + (r.entityRate > 0 ? " \u00b7 " + STATE.entityPctLabel : "");
    $("cEntity0").textContent = "\u2014";
    $("cEntity1").textContent = money0(r.entityTax);
    $("cAdmin0").textContent = "$0";
    $("cAdmin1").textContent = money0(r.admin);
    $("cTotal0").textContent = money0(r.total1);
    $("cTotal1").textContent = money0(r.total2);
    $("cRate0").textContent = pct1(r.rate1);
    $("cRate1").textContent = pct1(r.rate2);
    $("cAfter0").textContent = money0(r.after1);
    $("cAfter1").textContent = money0(r.after2);
    $("cSave").textContent = signedMoney0(r.savings);
    $("cSave").className = "r " + (positive ? "pos" : "neg");

    /* sole prop ledger */
    $("lSoleProfit").textContent = money0(r.profit);
    $("lSoleBase").textContent = money0(r.seBase);
    $("lSoleSe").textContent = money0(r.se);
    $("lSoleHalf").textContent = "\u2212" + money0(r.halfSe);
    $("lSoleAgi").textContent = money0(r.agi1);
    $("lSoleAgiSub").textContent = "profit " + money0(r.profit) + " + other " + money0(r.other) + " \u2212 half SE tax";
    $("lSoleStdSub").textContent = FILING_LABEL[r.filing] + ", 2026";
    $("lSoleStd").textContent = "\u2212" + money0(BRACKETS[r.filing].std);
    $("lSoleBefore").textContent = money0(r.before1);
    $("lSoleQbi").textContent = "\u2212" + money0(r.qbi1);
    $("lSoleTaxable").textContent = money0(r.taxable1);
    $("lSoleFedSub").textContent = "2026 " + FILING_LABEL[r.filing] + " brackets \u2014 top bracket " + Math.round(r.topRate1 * 100) + "%";
    $("lSoleFed").textContent = money0(r.fed1);
    $("lSoleState").textContent = money0(r.state1);
    $("lSoleStateSub").textContent = pctW(r.stateRate * 100) + " \u00d7 " + money0(Math.max(0, r.profit - r.halfSe));
    $("lSoleTotal").textContent = money0(r.total1);
    $("lSoleRateSub").textContent = pct1(r.rate1) + " of net profit";
    $("lSoleAfter").textContent = money0(r.after1);

    /* S-Corp ledger */
    $("lScorpSalary").textContent = money0(r.W);
    $("lScorpPay").textContent = money0(r.payroll);
    $("lScorpPaySub").textContent = "12.4% SS to $184,500 + 2.9% Medicare on " + money0(r.W) + " of wages";
    $("lScorpErHalf").textContent = "\u2212" + money0(r.erHalf);
    $("lScorpAdmin").textContent = "\u2212" + money0(r.admin);
    $("lScorpK1").textContent = money0(Math.max(0, r.k1));
    $("lScorpK1Sub").textContent = "profit \u2212 salary \u2212 employer FICA \u2212 costs";
    $("lScorpAgi").textContent = money0(r.agi2);
    $("lScorpAgiSub").textContent = "W-2 wages " + money0(r.W) + " + K-1 income " + money0(Math.max(0, r.k1)) +
      (r.other > 0 ? " + other " + money0(r.other) : "");
    $("lScorpStdSub").textContent = FILING_LABEL[r.filing] + ", 2026";
    $("lScorpStd").textContent = "\u2212" + money0(BRACKETS[r.filing].std);
    $("lScorpBefore").textContent = money0(r.before2);
    $("lScorpQbi").textContent = "\u2212" + money0(r.qbi2);
    $("lScorpTaxable").textContent = money0(r.taxable2);
    $("lScorpFedSub").textContent = "2026 " + FILING_LABEL[r.filing] + " brackets \u2014 top bracket " + Math.round(r.topRate2 * 100) + "%";
    $("lScorpFed").textContent = money0(r.fed2);
    $("lScorpState").textContent = money0(r.state2);
    if (r.dcMode) {
      $("lScorpStateSub").textContent = pctW(r.stateRate * 100) + " \u00d7 " + money0(r.W) + " W-2 wage only (K-1 taxed at the entity level)";
    } else {
      $("lScorpStateSub").textContent = pctW(r.stateRate * 100) + " \u00d7 " + money0(r.stateBase2) + " (wages + K-1)";
    }
    $("lScorpEntity").textContent = money0(r.entityTax);
    $("lScorpEntitySub").textContent = r.entityRate > 0
      ? STATE.entityPctLabel + " \u00d7 " + money0(r.entityBase) + " S-Corp net income" + (r.dcMode ? " (Form D-20)" : "")
      : "no state-level S-Corp income tax in " + STATE.name + " \u2014 $0";
    $("lScorpTotal").textContent = money0(r.total2);
    $("lScorpRateSub").textContent = pct1(r.rate2) + " of net profit";
    $("lScorpAfter").textContent = money0(r.after2);

    /* callouts */
    $("coBeSalary").textContent = money0(r.salary);
    $("coBeBig").textContent = r.breakEven === null ? "\u2014" : money0(r.breakEven);
    if (r.breakEven === null) {
      $("coBeSub").textContent = "at this salary an S-Corp never catches up below $2,000,000 of net profit";
    } else {
      var gap = r.profit - r.breakEven;
      $("coBeSub").textContent = "at a " + money0(r.salary) + " salary an S-Corp starts saving above " + money0(r.breakEven) + " of net profit" +
        (gap >= 0
          ? (" \u00b7 you are " + money0(gap) + " above it \u2014 saving " + money0(Math.abs(r.savings)) + " a year")
          : (" \u00b7 you are " + money0(-gap) + " below it \u2014 an S-Corp costs " + money0(Math.abs(r.savings)) + " more at this profit"));
    }
    var empCut = r.se - r.payroll;
    var fedIncrease = r.fed2 - r.fed1;
    var stateIncrease = r.state2 - r.state1;
    $("coEmpBig").textContent = money0(empCut);
    $("coEmpSub").textContent = "SE tax " + money0(r.se) + " \u2192 payroll tax " + money0(r.payroll) +
      " \u00b7 less QBI adds " + money0(fedIncrease) + " federal + " + money0(stateIncrease) + " state" +
      (r.entityTax > 0.004 ? " + " + money0(r.entityTax) + " entity tax" : "") + " and " + money0(r.admin) +
      " of costs \u2192 " + signedMoney0(r.savings) + " net";

    /* ladders */
    var salLevels = SALARY_SHARE.map(function (p) { return Math.round(r.profit * p / 1000) * 1000; });
    if (r.salary > 0) salLevels.push(Math.round(r.salary));
    salLevels = uniqSorted(salLevels.filter(function (v) { return v <= Math.max(r.profit, r.salary); }));
    if (!salLevels.length) salLevels = [0];
    $("salaryBody").innerHTML = salLevels.map(function (w) { return salaryRow(w, inp, r); }).join("");
    $("salaryNoteProfit").textContent = money0(r.profit);
    $("salaryNote").textContent = money0(r.W);

    var pLevels = PROFIT_LEVELS.slice();
    if (r.profit > 0) pLevels.push(Math.round(r.profit));
    pLevels = uniqSorted(pLevels);
    $("profitBody").innerHTML = pLevels.map(function (p) { return profitRow(p, inp, r); }).join("");

    var sLevels = STATE_LEVELS.slice();
    var found = false;
    for (var i = 0; i < sLevels.length; i++) { if (Math.abs(sLevels[i] - r.stateRate) < 0.00005) found = true; }
    if (!found) sLevels.push(r.stateRate);
    sLevels = uniqSorted(sLevels);
    $("stateBody").innerHTML = sLevels.map(function (sr) { return stateRow(sr, inp, r); }).join("");

    /* warnings */
    var msgs = [];
    if (r.profit <= 0) msgs.push("Enter a net business profit to compare the two structures.");
    if (r.profit > 0 && r.salary <= 0) msgs.push("Reasonable salary is $0 \u2014 an S-Corp must pay reasonable W-2 wages for your services (IRS FS-2008-25). With no wages the savings shown are overstated.");
    if (r.salaryCapped) msgs.push("Reasonable salary (" + money0(r.salary) + ") is more than the net profit \u2014 salary was capped at " + money0(r.W) + " and there are no distributions.");
    if (r.profit > 0 && r.salary > 0 && !r.salaryCapped && r.salary < r.profit * 0.25) msgs.push("Salary is " + pct1(r.salary / r.profit) + " of net profit \u2014 the IRS can reclassify low wages as compensation (FS-2008-25; Watson v. U.S., 668 F.3d 1008 (8th Cir. 2012)). A common planning range is 40\u201360%.");
    if (r.profit > 0 && r.profit < 400) msgs.push("Net profit is under $400 \u2014 no self-employment tax applies on the sole prop side.");
    if (r.savings < -0.005 && r.profit > 0) msgs.push("At this profit and salary the S-Corp costs " + money0(-r.savings) + " more a year than the sole prop / single-member LLC" +
      (r.breakEven !== null ? " \u2014 break-even is " + money0(r.breakEven) + " of net profit at this salary." : "."));
    else if (r.savings > 0.005 && r.rate1 < 0.20) msgs.push("Check the inputs: the effective rate looks low for this profit (other income or deductions may matter).");
    if (r.taxable1 > QBI_THRESHOLD[r.filing] || r.taxable2 > QBI_THRESHOLD[r.filing]) msgs.push("QBI is simplified: above the 2026 \u00a7199A threshold ($201,750 single / $403,500 joint) the SSTB phase-out and the W-2 wage limit can reduce the deduction \u2014 this estimate does not model those limits.");
    if (r.filing === "mfs") msgs.push("Married filing separately uses the single brackets and standard deduction here \u2014 confirm the QBI and SE limits on your own return.");
    if (r.other > 0) msgs.push("Other income " + money0(r.other) + " is added to taxable income and counts toward the $184,500 Social Security wage base and the additional Medicare threshold.");
    if (r.W >= SS_BASE) msgs.push("Salary is at or above the $184,500 Social Security wage base \u2014 no 12.4% Social Security tax applies to wages above it.");
    if (r.stateRate === 0 && r.profit > 0 && !NO_TAX_STATE) msgs.push("State rate is 0% \u2014 the state line is $0. Enter your state rate above.");
    var w = $("warn");
    if (msgs.length) { w.hidden = false; w.textContent = msgs.join(" "); } else { w.hidden = true; w.textContent = ""; }
  }

  /* ---------- presets (this state's rate + running costs) ---------- */
  var PRESETS = {
    consultant: { profit: 180000, salary: 70000, stateRate: STATE.rate, adminCost: STATE.adminCost, filing: "single", otherIncome: 0 },
    smaller:    { profit: 120000, salary: 60000, stateRate: STATE.rate, adminCost: STATE.adminCost, filing: "single", otherIncome: 0 },
    agency:     { profit: 300000, salary: 100000, stateRate: STATE.rate, adminCost: STATE.adminCost, filing: "single", otherIncome: 0 },
    toosmall:   { profit: 70000, salary: 50000, stateRate: STATE.rate, adminCost: STATE.adminCost, filing: "single", otherIncome: 0 }
  };

  document.querySelectorAll(".presets button").forEach(function (b) {
    b.addEventListener("click", function () {
      var p = PRESETS[b.getAttribute("data-preset")];
      if (!p) return;
      Object.keys(p).forEach(function (k) {
        var el = $(k);
        if (el) el.value = p[k];
      });
      render();
    });
  });

  $("state").addEventListener("change", function () {
    var opt = $("state").options[$("state").selectedIndex];
    var rt = opt ? opt.getAttribute("data-rate") : null;
    if (rt !== null && rt !== "") {
      $("stateRate").value = rt;
    }
    render();
  });

  ["profit", "salary", "stateRate", "entityRate", "adminCost", "filing", "otherIncome"].forEach(function (id) {
    var el = $(id);
    el.addEventListener("input", render);
    el.addEventListener("change", render);
  });

  render();

  /* Expose for testing (no effect on the page) */
  window.KoraKitScorp = {
    calculateScorpCompare: calculateScorpCompare,
    core: core,
    incomeTax: incomeTax,
    findBreakEven: findBreakEven,
    state: STATE
  };
})();
"""

SALE_JS = r"""
/* Launch-week sale flags retire themselves after 2026-12-27 23:59 KST */
(function(){ if (Date.now() > Date.parse('2026-12-27T23:59:59+09:00')) { Array.prototype.forEach.call(document.querySelectorAll('.sale-flag,.rc-sale,.sale-only'), function(e){ e.remove(); }); } })();
"""


def res_cta_html(r180=None, name=""):
    if r180 is None:
        return ""
    ent_wrap = ' and <b id="rcEntity">%s</b> of state entity tax' % C.money0(r180["entityTax"])
    return """
        <div class="res-cta" id="resCta" aria-label="Full spreadsheet OS">
          <a class="rc-sale" href="https://www.etsy.com/listing/4644025326" target="_blank" rel="noopener">Launch Sale: 20%% Off on Etsy (Dec 20&ndash;27) &rarr;</a>
          <p class="rc-price sale-only">Etsy 20%% Off Launch Sale (Dec 20&ndash;27): <s>$12.90</s> &rarr; <b>$10.32</b></p>
          <div class="rc-k">N&deg;56 &middot; Small Business Bookkeeping, Cash Flow &amp; Quarterly Tax OS &middot; $12.90 Launch Price</div>
          <p class="rc-line">At <b id="rcProfit">%(profit)s</b> of net profit and a <b id="rcSalary">%(salary)s</b> salary, an S-Corp keeps <b id="rcSave">%(save)s</b> a year after <b id="rcAdmin">%(admin)s</b> of running costs<span id="rcEntityWrap">%(ent)s</span> &mdash; employment tax drops from <b id="rcSe">%(se)s</b> to <b id="rcPay">%(pay)s</b>. The full OS keeps the ledger, P&amp;L by channel, Schedule C quarterly tax with the safe-harbor check, a 12-month cash-flow forecast, invoices &amp; AR aging and sales by customer, plus the new What-If Scenario Studio: 9 tabs, 3,880 formulas.</p>
          <a class="rc-btn" href="https://ko-fi.com/s/2f98a63a18" target="_blank" rel="noopener" data-kit="kit-56-bookkeeping">Get the full Small Business OS (Excel + Google Sheets)</a>
          <p class="rc-trust"><span>Instant download</span><span>0 formula errors verified &middot; 3,880 live formulas</span><span>9-tab Excel &amp; Google Sheets + 14-page PDF playbook</span><span>New What-If Scenario Studio tab</span></p>
          <p class="rc-more">Kit card on the hub: <a href="../kits.html#kit-56-bookkeeping">N&deg;56 Small Business Bookkeeping, Cash Flow &amp; Quarterly Tax OS &mdash; $12.90</a> &middot; Also on Payhip: <a href="https://payhip.com/b/R4OFL" target="_blank" rel="noopener">Small Business OS &mdash; $12.90</a> &middot; on Etsy: <a href="https://www.etsy.com/listing/4644025326" target="_blank" rel="noopener">Small Business OS &mdash; $12.90</a>.</p>
        </div>""" % {"profit": C.money0(r180["profit"]), "salary": C.money0(r180["W"]), "save": C.money0(abs(r180["savings"])),
                     "admin": C.money0(r180["admin"]), "ent": ent_wrap, "se": C.money0(r180["se"]), "pay": C.money0(r180["payroll"])}


def cta_grid_html(sd):
    return """
    <section class="cta-grid" aria-label="Next step">
      <div class="cta cta-main">
        <figure class="cta-shot"><img class="cta-prev" src="../assets/previews/kit-56.webp" width="640" height="480" decoding="async" alt="Small Business Bookkeeping, Cash Flow &amp; Quarterly Tax OS — workbook preview" /></figure>
        <div class="cta-body">
          <a class="sale-flag" href="https://www.etsy.com/listing/4644025326" target="_blank" rel="noopener">Launch Sale: 20% Off on Etsy (Dec 20&ndash;27)</a>
          <p class="cta-sale-price sale-only">Etsy 20% Off Launch Sale (Dec 20&ndash;27): <s>$12.90</s> &rarr; <b>$10.32</b></p>
          <span class="num">N&deg;56 &middot; $12.90 Launch Price &middot; Ko-fi</span>
          <h3>Small Business Bookkeeping, Cash Flow &amp; Quarterly Tax OS (2026)</h3>
          <p>Nine-tab workbook + 14-page playbook: 3,880 formulas, 9 charts, plus the new What-If Scenario Studio. 362-row ledger, P&amp;L by channel, Schedule C quarterly tax with the safe-harbor check, 12-month cash-flow forecast, 27 invoices &amp; AR aging, customer concentration and a monthly tax-reserve schedule. Excel &amp; Google Sheets, no macros.</p>
          <p class="cta-export">Export your numbers into the full 9-tab Excel &amp; Google Sheets OS</p>
          <p class="cta-trust"><span>Instant download</span><span>0 formula errors verified &middot; 3,880 live formulas</span><span>9-tab Excel &amp; Google Sheets + 14-page PDF playbook</span><span>New What-If Scenario Studio tab</span></p>
          <a class="btn" href="https://ko-fi.com/s/2f98a63a18" target="_blank" rel="noopener" data-kit="kit-56-bookkeeping">Get the workbook &mdash; $12.90</a>
          <span class="url">ko-fi.com/s/2f98a63a18</span>
          <p class="alt-links">Kit card on the hub: <a href="../kits.html#kit-56-bookkeeping">N&deg;56 Small Business Bookkeeping OS</a> &middot; Also on <a href="https://payhip.com/b/R4OFL" target="_blank" rel="noopener">Payhip</a> &middot; <a href="https://www.etsy.com/listing/4644025326" target="_blank" rel="noopener">Etsy</a></p>
        </div>
      </div>
      <div class="cta">
        <span class="num">N&deg;55 &middot; $11.90 &middot; Etsy</span>
        <h3>Personal Finance, Net Worth, Debt Snowball &amp; FIRE OS (2026)</h3>
        <p>Keep the business money separate from the household money: budget, a six-debt snowball vs avalanche engine, net worth, subscriptions and a FIRE projection. Free tool: the mortgage extra payment &amp; payoff calculator.</p>
        <a class="btn" href="https://www.etsy.com/listing/4644030847" target="_blank" rel="noopener" data-kit="kit-55-finance">See the Personal Finance OS &mdash; $11.90</a>
        <span class="url">etsy.com/listing/4644030847 &middot; Also on <a href="https://payhip.com/b/bHxUR" target="_blank" rel="noopener">Payhip</a> &middot; <a href="https://ko-fi.com/s/3afc6f9dbb" target="_blank" rel="noopener">Ko-fi</a> &middot; <a href="../mortgage-extra-payment-payoff-calculator.html">Mortgage payoff calculator &rarr;</a></span>
        <p class="alt-links">Kit card on the hub: <a href="../kits.html#kit-55-finance">N&deg;55 Personal Finance OS</a></p>
      </div>
      <div class="cta">
        <span class="num">50 states + DC</span>
        <h3>Compare another state &mdash; the full 51-jurisdiction hub</h3>
        <p>Every state's 2026 top rate, S-Corp entity-level tax, minimum franchise fee and $180,000 saving in one table &mdash; plus the national calculator with all 50 states in the picker.</p>
        <a class="btn" href="./index.html">Browse All 50 US State Calculators &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/states/</span>
        <p class="alt-links">National version: <a href="../llc-vs-scorp-tax-savings-calculator.html">LLC vs S-Corp Tax Savings Calculator (all states)</a> &middot; <a href="../kits.html">All 55 kits</a></p>
      </div>
    </section>"""


def footer_html():
    return """
  <footer>
    <span>&copy; 2026 KoraKit Lab &middot; Free tool &middot; Built by An Man &middot; <a href="mailto:polo4800@gmail.com">polo4800@gmail.com</a></span>
    <span><a href="./index.html">All 50 state calculators</a> &middot; <a href="../kits.html">All kits</a> &middot; <a href="../llc-vs-scorp-tax-savings-calculator.html">LLC vs S-Corp (national)</a> &middot; <a href="../etsy-fee-calculator.html">Etsy fee</a> &middot; <a href="../1099-tax-calculator.html">1099 tax</a> &middot; <a href="../small-business-quarterly-tax-calculator.html">Quarterly tax</a> &middot; <a href="../airbnb-cohost-calculator.html">Airbnb co-host</a> &middot; <a href="../homebuyer-cash-to-close-calculator.html">Homebuyer cash-to-close</a> &middot; <a href="../import-tariff-landed-cost-calculator.html">Import landed cost</a> &middot; <a href="../restaurant-food-cost-calculator.html">Restaurant food cost</a> &middot; <a href="../saas-unit-economics-runway-calculator.html">SaaS runway</a> &middot; <a href="../tiktok-shop-margin-calculator.html">TikTok Shop margin</a> &middot; <a href="../debt-snowball-avalanche-fire-calculator.html">Debt snowball &amp; FIRE</a> &middot; <a href="../wedding-budget-vendor-calculator.html">Wedding budget</a> &middot; <a href="../home-renovation-roi-bid-calculator.html">Renovation ROI</a> &middot; <a href="../airbnb-str-tax-depreciation-calculator.html">Airbnb STR tax</a> &middot; <a href="../youtube-rpm-creator-profit-calculator.html">YouTube RPM &amp; profit</a> &middot; <a href="../gc-construction-job-cost-retainage-calculator.html">GC retainage &amp; draw</a> &middot; <a href="../mortgage-extra-payment-payoff-calculator.html">Mortgage payoff</a> &middot; <a href="../etsy-vs-shopify-profit-margin-calculator.html">Etsy vs Shopify</a> &middot; <a href="../401k-roth-ira-fire-retirement-calculator.html">401k &amp; FIRE</a> &middot; <a href="../freelance-hourly-rate-retainer-calculator.html">Freelance rate</a> &middot; <a href="../ecommerce-roas-break-even-calculator.html">ROAS break-even</a> &middot; <a href="../privacy.html">Privacy</a></span>
  </footer>"""


# --------------------------------------------------------------------------- FAQ copy
def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s)


def build_faq(sd, r180, tiers):
    name = sd["name"]
    rate_disp = D.rate_display(sd)
    ent = sd["entity_rate"]
    ent_pct = ("%.4g%%" % ent) if ent else "0%"
    be = r180["breakEven"]
    be_txt = C.money0(be) if be is not None else "not within $2,000,000"
    admin = 2500 + sd["min_fee"]
    faq = []

    # 1 — entity level
    if ent > 0:
        a1 = (sd["entity"] + " On this page's $180,000 profit / $70,000 salary default the " + name +
              " entity-level tax is " + C.money0(r180["entityTax"]) + " a year — " + ent_pct + " of the " +
              C.money0(r180["entityBase"]) + " of S-Corp net income left after the salary and running costs. " +
              sd["min_fee_note"])
    elif sd["tax_type"] == "none":
        a1 = (sd["entity"] + " " + sd["min_fee_note"] +
              " So " + name + " charges your S-Corp no state income tax on its profit — and " + name + " has no individual income tax either, so the state line in the calculator is $0 on both sides.")
    else:
        a1 = (sd["entity"] + " " + sd["min_fee_note"] +
              " So " + name + " charges your S-Corp no second layer of income tax on its profit — the state line in the calculator is the shareholder-level state income tax on each structure.")
    faq.append(("Does " + name + " tax an S-Corp at the entity level?", a1))

    # 2 — 2026 rate
    if sd["tax_type"] == "none":
        a2 = (name + " levies no individual income tax in 2026: wages, S-Corp distributions and business profit are not taxed by the state. Federal income tax, the 15.3% self-employment / payroll tax (92.35% base, Social Security capped at $184,500 of wages) and the 20% QBI deduction still apply.")
    elif sd["tax_type"] == "flat":
        a2 = (name + " taxes individual income at a single flat rate of " + rate_disp + " for 2026 — the same marginal rate at every income level. This page uses that flat rate on state taxable profit.")
    elif sd["tax_type"] == "flat_plus":
        a2 = ("Massachusetts taxes individual income at 5% flat plus a 4% surtax on taxable income over $1,107,750 for 2026 — a top marginal rate of 9%. At $150,000–$250,000 of profit the 5% rate is what applies; this page uses the 9% top rate as a conservative upper bound — enter 5 in the state rate field to model the base rate.")
    else:
        cut = (" — the top " + rate_disp + " bracket starts at " + sd["top_cut"] + " of taxable income") if sd.get("top_cut") else ""
        a2 = (name + " uses a graduated 2026 rate schedule: " + sd["range"] + cut +
              ". This page uses the 2026 top marginal rate of " + rate_disp +
              " as a flat planning rate on state taxable profit — a conservative upper bound in a graduated state. Type your own marginal bracket in the state rate field to refine it, and watch the state-rate ladder below.")
    faq.append(("What is " + name + "'s 2026 individual income tax rate?", a2))

    # 3 — $180,000 savings
    saved_word = "saving" if r180["savings"] >= 0 else "cost"
    a3 = ("With a $70,000 salary, " + C.money0(admin) + " of S-Corp running costs and a flat " + rate_disp +
          " state rate: a sole prop / single-member LLC pays " + C.money0(r180["total1"]) + " (" + C.pct1(r180["rate1"]) +
          " of profit) — SE tax " + C.money0(r180["se"]) + ", federal income tax " + C.money0(r180["fed1"]) +
          ", state income tax " + C.money0(r180["state1"]) + ". The S-Corp pays " + C.money0(r180["total2"]) + " (" +
          C.pct1(r180["rate2"]) + ") — payroll tax " + C.money0(r180["payroll"]) + ", federal income tax " + C.money0(r180["fed2"]) +
          ", state income tax " + C.money0(r180["state2"]) + ", state entity tax " + C.money0(r180["entityTax"]) +
          ", running costs " + C.money0(r180["admin"]) + ". The " + name + " " + saved_word + " is " +
          C.signed_money0(r180["savings"]) + " a year. Break-even at a $70,000 salary: " + be_txt + " of net profit.")
    faq.append(("How much does an S-Corp save in " + name + " on $180,000 of profit?", a3))

    # 4 — worth it / break-even
    ent_phrase = ""
    if ent > 0:
        ent_phrase = " and the " + ent_pct + " " + name + " entity-level tax"
    elif sd["tax_type"] == "none":
        ent_phrase = ""
    a4 = ("At a $70,000 salary an S-Corp breaks even at " + be_txt + " of net profit in " + name + "; at $180,000 it " +
          ("saves " + C.money0(abs(r180["savings"])) + " a year" if r180["savings"] >= 0 else "costs " + C.money0(abs(r180["savings"])) + " more a year") +
          ". Above the break-even, the 15.3% self-employment tax avoided on the distributions outweighs the smaller QBI deduction and the " +
          C.money0(admin) + " running cost" + ent_phrase + ".")
    if sd["tax_type"] == "none":
        a4 += (" " + name + " has no individual income tax, so there is no state offset at all — the whole saving comes from federal payroll tax.")
    a4 += (" The table above runs the same comparison at $100,000, $150,000, $180,000 and $250,000 of net profit.")
    faq.append(("Is an S-Corp worth it in " + name + "?", a4))

    # 5 — election & return
    a5 = sd["election"]
    faq.append(("Do I need a separate " + name + " S-Corp election or return?", a5))

    # 6 — local & extra
    a6 = sd["local"] + " " + sd["extra"]
    faq.append(("What local or extra taxes apply to an S-Corp in " + name + "?", a6))

    # 7 — kit
    a7 = ("A nine-tab Excel and Google Sheets workbook (3,880 formulas, 9 charts) plus a 14-page playbook, $12.90 ($10.32 with the 20% Etsy sale through Dec 27): " +
          "a 362-row transactions ledger, P&amp;L by channel, Schedule C quarterly tax with the safe-harbor check, a 12-month cash-flow forecast, 27 invoices and AR aging, sales and customers, the Dashboard and the new What-If Scenario Studio. " +
          "It is on <a href=\"https://www.etsy.com/listing/4644025326\" target=\"_blank\" rel=\"noopener\">Etsy (listing 4644025326)</a>, <a href=\"https://ko-fi.com/s/2f98a63a18\" target=\"_blank\" rel=\"noopener\">Ko-fi</a> and <a href=\"https://payhip.com/b/R4OFL\" target=\"_blank\" rel=\"noopener\">Payhip (payhip.com/b/R4OFL)</a>. " +
          "Paying yourself a salary in " + name + " too? Run the <a href=\"../small-business-quarterly-tax-calculator.html\">Schedule C quarterly tax calculator</a> or compare another state on the <a href=\"./index.html\">50-state hub</a>.")
    faq.append(("What is in the N\u00b056 Small Business Bookkeeping, Cash Flow &amp; Quarterly Tax OS?", a7))
    return faq


# --------------------------------------------------------------------------- state page
def build_state_page(sd, base_css):
    name = sd["name"]
    abbr = sd["abbr"]
    rate = sd["rate"]
    rate_disp = D.rate_display(sd)
    ent = sd["entity_rate"]
    ent_pct = ("%.4g%%" % ent) if ent else None
    admin = 2500 + sd["min_fee"]
    canon = state_url(sd)

    d = C.state_defaults(sd)
    r180 = C.calculate(d)
    tiers = C.tier_rows(sd)
    be = r180["breakEven"]
    be_txt = C.money0(be) if be is not None else "over $2,000,000"
    positive = r180["savings"] >= 0
    saving_txt = C.money0(abs(r180["savings"]))
    faq = build_faq(sd, r180, tiers)

    # ---------- title / description / og
    if ent > 0:
        short_ent = {"CA": "1.5% franchise tax", "IL": "1.5% replacement tax", "DC": "DC franchise tax"}.get(abbr, ent_pct + " entity tax")
        title = "%s LLC vs S-Corp Tax Calculator 2026 — %s state tax + %s | KoraKit Lab" % (name, rate_disp, short_ent)
    elif sd["tax_type"] == "none":
        title = "%s LLC vs S-Corp Tax Calculator 2026 — no income tax, SE tax vs payroll tax | KoraKit Lab" % name
    elif sd["tax_type"] == "flat":
        title = "%s LLC vs S-Corp Tax Calculator 2026 — %s flat state tax, SE tax & QBI | KoraKit Lab" % (name, rate_disp)
    else:
        title = "%s LLC vs S-Corp Tax Calculator 2026 — %s top state tax, SE tax & QBI | KoraKit Lab" % (name, rate_disp)

    desc_ent = (" + %s %s" % (ent_pct, "S-Corp franchise tax" if abbr == "CA" else ("S-Corp replacement tax" if abbr == "IL" else "DC corporation franchise tax"))) if ent > 0 else ""
    desc = ("2026 %s LLC vs S-Corp calculator: %s state tax%s. On $180,000 an S-Corp %s %s a year after %s of running costs; break-even %s. $100k–$250k table, FAQ." % (
        name, rate_disp, desc_ent,
        "saves" if positive else "costs", saving_txt + ("" if positive else " more"), C.money0(admin), be_txt))

    keywords = "%s llc vs scorp calculator, s corp tax savings %s, %s s corp tax 2026, reasonable salary %s, %s state income tax rate 2026, %s franchise tax, scorp payroll tax calculator %s, qbi deduction %s" % (
        sd["slug"].replace("-", " "), name.lower(), name.lower(), name.lower(), name.lower(), name.lower(), name.lower(), name.lower())

    # ---------- hero
    ent_eyebrow = (" + %s %s" % (ent_pct, "S-Corp franchise tax" if abbr == "CA" else ("S-Corp replacement tax" if abbr == "IL" else "DC corporation franchise tax"))) if ent > 0 else ""
    h1 = ("In %s, $180,000 of profit: <em>%s a year</em> an S-Corp %s &mdash; after %s of running costs%s." % (
        name, saving_txt, "saves" if positive else "costs more", C.money0(admin),
        (" and the " + ent_pct + " " + name + " entity tax") if ent > 0 else "")) if positive else (
        "In %s, an S-Corp costs <em>%s more</em> a year at $180,000 &mdash; break-even is %s." % (name, saving_txt, be_txt))

    if sd["tax_type"] == "none":
        state_blurb = " &mdash; %s has no individual income tax, so the state line is $0%s" % (name, " and the state's business tax is explained in the watch-out box below" if abbr in ("NH", "TN", "TX", "WA", "NV") else "")
    elif ent > 0:
        state_blurb = ", its S-Corp entity-level tax (%s) and its %s minimum" % (ent_pct, C.money0(sd["min_fee"])) if sd["min_fee"] else ", its S-Corp entity-level tax (%s)" % ent_pct
    else:
        state_blurb = " and its %s S-Corp rules (state minimum %s)" % (name, C.money0(sd["min_fee"]) if sd["min_fee"] else "$0")

    lede = ("Enter your net business profit, your state rate and a <b>reasonable salary</b>. This calculator is pre-set to <b>%s's 2026 top income tax rate of %s</b>%s. "
            "See the <b>self-employment tax</b> a sole proprietor or single-member LLC pays on all of it vs an S-Corp paying <b>FICA on wages only</b>, the <b>20%% QBI deduction</b> on each side, "
            "the S-Corp running costs%s, your <b>annual effective tax</b>, the <b>net annual savings</b> and the <b>break-even profit</b> &mdash; recalculated as you type. "
            "Nothing you type is sent anywhere." % (name, rate_disp, state_blurb, (" and the " + ent_pct + " entity-level tax") if ent > 0 else ""))

    if sd["tax_type"] == "none":
        struct_small = "no individual income tax in " + name
    elif sd["tax_type"] == "flat":
        struct_small = sd["range"]
    elif sd["tax_type"] == "flat_plus":
        struct_small = sd["range"]
    else:
        struct_small = sd["range"]

    facts = """
      <div class="hero-facts">
        <div class="hf"><div class="k">2026 state rate used</div><div class="v">%s</div><div class="s">%s</div></div>
        <div class="hf"><div class="k">S-Corp entity-level tax</div><div class="v">%s</div><div class="s">%s</div></div>
        <div class="hf"><div class="k">Minimum / annual fee</div><div class="v">%s</div><div class="s">%s</div></div>
        <div class="hf"><div class="k">Break-even at a $70k salary</div><div class="v">%s</div><div class="s">S-Corp wins above this in %s</div></div>
      </div>""" % (
        rate_disp, esc(struct_small),
        esc(sd["entity_label"]),
        esc("%s of S-Corp net income + %s min" % (ent_pct, C.money0(sd["min_fee"])) if ent > 0 else "no state income tax on S-Corp profit"),
        esc(sd["min_fee_label"]), esc(sd["min_fee_note"]),
        be_txt, esc(name))

    # ---------- state select options
    state_options = '<option value="%s" data-rate="%s" selected>%s — %s %s 2026 rate</option>\n              <option value="custom" data-rate="">Custom rate — type the %s rate below</option>' % (
        abbr, ("%.2f" % rate).rstrip("0").rstrip(".") if rate else "0", esc(name), rate_disp,
        {"none": "(no income tax)", "flat": "flat", "flat_plus": "top", "graduated": "top"}[sd["tax_type"]], esc(name))

    state_rate_hint = ("Default: <b>%s</b> — %s's 2026 top marginal rate, used as a flat planning rate on state taxable profit (%s). Override with your own bracket." % (rate_disp, name, esc(sd["range"]))
                       if sd["tax_type"] != "none" else "Default: <b>0%%</b> — %s has no individual income tax (%s)." % (name, esc(sd["range"])))

    if ent > 0:
        ent_hint = {
            "CA": "<b>California: 1.5%</b> S-Corp franchise tax on net income (Form 100S) — the $800 minimum is already inside the running-cost field. Set to 0 to see the federal-only comparison.",
            "IL": "<b>Illinois: 1.5%</b> Personal Property Replacement Tax on S-Corp net income (Form IL-1120-ST). Set to 0 to exclude it.",
            "DC": "<b>DC: 8.25%</b> corporation franchise tax on S-Corp net income (Form D-20) — DC does not recognise the S election. The DC individual rate applies to the W-2 wage only.",
        }[abbr]
    elif abbr == "NY":
        ent_hint = "<b>New York State: 0%</b> (the fixed dollar minimum applies instead). New York City charges 8.85% General Corporation Tax — enter <b>8.85</b> to model an NYC-based S-Corp."
    else:
        ent_hint = "No state-level S-Corp income tax in %s — <b>0%%</b>. Enter a city or local entity tax here if one applies." % esc(name)

    if sd["min_fee"] > 0:
        admin_hint = "$2,500 baseline (payroll service, Form 1120-S, registered agent) + %s %s = %s." % (
            C.money0(sd["min_fee"]), esc(sd["min_fee_label"].replace("$", "").replace("%d" % sd["min_fee"], "").strip()), C.money0(admin))
    else:
        admin_hint = "$2,500 baseline (payroll service, Form 1120-S, registered agent and state annual report) — no separate %s minimum S-Corp fee." % esc(name)

    not_modelled = ("Not modelled: %s Local taxes: %s Also excluded: itemised deductions (SALT cap), retirement plan contributions, child tax credit and the QBI SSTB phase-out / W-2 wage limit above the 2026 threshold ($201,750 single / $403,500 joint)." % (
        esc(sd["extra"]), esc(sd["local"])))

    # ---------- result panel
    result_html = result_panel_html(sd, r180, admin, ent_pct)

    # ---------- state box
    state_box = """
    <section class="state-box" id="stateBox" aria-label="%s S-Corp rules 2026">
      <h2>%s S-Corp watch-outs (2026)</h2>
      <p class="sb-sub">Checked 20 December 2026 against %s's 2026 tax schedules. These are the state rules that change the LLC vs S-Corp answer &mdash; the calculator above already includes the state rate%s.</p>
      <div class="sb-grid">
        <div class="sb-item"><span class="k">2026 state income tax</span><b>%s</b><p>%s</p></div>
        <div class="sb-item"><span class="k">S-Corp entity-level tax</span><b>%s</b><p>%s</p></div>
        <div class="sb-item"><span class="k">Minimum / annual fee</span><b>%s</b><p>%s</p></div>
        <div class="sb-item"><span class="k">State S-Corp election &amp; return</span><b>%s</b><p>%s</p></div>
        <div class="sb-item"><span class="k">Local taxes</span><b>%s</b><p>%s</p></div>
        <div class="sb-item"><span class="k">At $180,000 in %s</span><b>%s a year</b><p>sole prop %s (%s) vs S-Corp %s (%s) with a $70,000 salary and %s of running costs &middot; break-even %s.</p></div>
      </div>
    </section>""" % (
        esc(name), esc(name), esc(name),
        (" and the %s entity-level tax" % ent_pct) if ent > 0 else "",
        esc(rate_disp + (" top" if sd["tax_type"] == "graduated" else (" flat" if sd["tax_type"] == "flat" else (" (5% flat + 4% surtax)" if sd["tax_type"] == "flat_plus" else " (no individual income tax)")))),
        esc(rate_note(sd)),
        esc(sd["entity_label"]), esc(sd["entity"]),
        esc(sd["min_fee_label"]), esc(sd["min_fee_note"]),
        esc(sd["election_label"]), esc(sd["election"]),
        esc(sd["local_label"]), esc(sd["local"]),
        esc(name), C.signed_money0(r180["savings"]), C.money0(r180["total1"]), C.pct1(r180["rate1"]),
        C.money0(r180["total2"]), C.pct1(r180["rate2"]), C.money0(admin), be_txt)

    # ---------- tier table
    rows = []
    for t in tiers:
        cls = "pos" if t["savings"] >= 0 else "neg"
        rows.append(
            '<tr id="tier%d"><td>%s</td><td class="r">%s</td><td class="r">%s</td><td class="r">%s</td><td class="r">%s</td><td class="r">%s</td><td class="r %s">%s</td></tr>' % (
                t["profit"] // 1000, C.money0(t["profit"]), C.money0(t["salary"]), C.money0(t["state1"]), C.money0(t["total1"]),
                C.money0(t["state2"] + t["entityTax"]), C.money0(t["total2"]), cls, C.signed_money0(t["savings"])))
    tier_html = """
    <section class="ladder" id="tierSection" aria-label="%s S-Corp savings at $100k, $150k, $180k and $250k">
      <h3>%s &mdash; what an S-Corp saves at $100k / $150k / $180k / $250k of net profit</h3>
      <p>Same assumptions as the calculator's default: single filer, a reasonable salary of 40%% of net profit (rounded to $1,000), a flat <b>%s</b> %s state rate%s, and <b>%s</b> of S-Corp running costs (%s). The $180k row uses a 40%% salary ($72,000) — the calculator above defaults to a $70,000 salary.</p>
      <div class="table-scroll">
        <table class="tier-table" id="tierTable">
          <thead><tr><th>Net profit</th><th class="r">Reasonable salary</th><th class="r">Sole prop state tax</th><th class="r">Sole prop total tax</th><th class="r">S-Corp state tax + entity</th><th class="r">S-Corp total + costs</th><th class="r">S-Corp saves</th></tr></thead>
          <tbody>
            %s
          </tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Sole prop state tax = state rate &times; (net profit &minus; half SE tax). S-Corp state tax = state rate &times; (%s) + %s. Total tax includes self-employment tax or payroll tax (both halves), 2026 federal income tax after the standard deduction and 20%% QBI, state tax%s, and S-Corp running costs. Break-even at a $70,000 salary in %s: <b>%s</b> of net profit.</p>
    </section>""" % (
        esc(name), esc(name), rate_disp, esc(name),
        (" + " + ent_pct + " entity tax") if ent > 0 else "",
        C.money0(admin), esc(sd["min_fee_label"]), "\n            ".join(rows),
        "W-2 wage only (DC K-1 taxed at the entity level)" if sd["dc_mode"] else "W-2 wages + K-1 income",
        ("%s &times; S-Corp net income (entity tax)" % ent_pct) if ent > 0 else "no entity-level tax ($0)",
        (" + state entity tax" if ent > 0 else ""), esc(name), be_txt)

    # ---------- explain boxes
    explain_html = """
    <section class="explain" aria-label="How the numbers work">
      <h3>How the numbers work in %s</h3>
      <div class="grid">
        <div class="box">
          <b>1 &middot; Sole prop / single-member LLC in %s</b>
          <p>Self-employment tax = 92.35%% &times; 15.3%% on the net profit (Social Security 12.4%% to $184,500 of wages + 2.9%% Medicare, +0.9%% over $200,000). At $180,000 that is %s; half (%s) is deductible. State income tax at the flat %s planning rate is %s, and 20%% QBI gives a %s deduction.</p>
        </div>
        <div class="box">
          <b>2 &middot; S-Corp: wages + distributions</b>
          <p>A reasonable W-2 salary of $70,000 pays payroll tax of %s (employer half deductible). The other $110,000 is a distribution with no SE tax &mdash; but salary is not QBI, and the employer half plus %s of running costs come out of K-1 income: %s.%s</p>
        </div>
        <div class="box">
          <b>3 &middot; The QBI trade-off</b>
          <p>&sect;199A gives 20%% of QBI: %s for the sole prop on %s vs %s for the S-Corp on %s &mdash; a smaller deduction that lifts federal income tax from %s to %s. Simplified: no SSTB phase-out or W-2 wage limit above $201,750 (single) / $403,500 (joint).</p>
        </div>
        <div class="box">
          <b>4 &middot; Break-even, reasonable pay and %s rules</b>
          <p>At a $70,000 salary an S-Corp wins above <b>%s</b> of net profit in %s; below it the fixed costs, the lost QBI%s outweigh the SE tax saved. The IRS can reclassify low wages as compensation (FS-2008-25; Watson v. U.S., 668 F.3d 1008 (8th Cir. 2012)). %s</p>
        </div>
      </div>
    </section>""" % (
        esc(name), esc(name),
        C.money0(r180["se"]), C.money0(r180["halfSe"]), rate_disp, C.money0(r180["state1"]), C.money0(r180["qbi1"]),
        C.money0(r180["payroll"]), C.money0(admin), C.money0(max(0, r180["k1"])),
        (" The %s %s entity-level tax is %s of S-Corp net income (%s) — so the S-Corp is taxed once at the entity level and once at the shareholder level." % (ent_pct, esc(name), C.money0(r180["entityTax"]), C.money0(r180["entityBase"]))) if ent > 0 and not sd["dc_mode"] else (
        (" DC does not recognise the S election: the S-Corp's net income (%s) is taxed once at the 8.25%% entity level (%s), and the DC individual rate applies to the W-2 wage only." % (C.money0(r180["entityBase"]), C.money0(r180["entityTax"]))) if sd["dc_mode"] else ""),
        C.money0(r180["qbi1"]), C.money0(r180["qbiRaw1"]), C.money0(r180["qbi2"]), C.money0(r180["qbiRaw2"]),
        C.money0(r180["fed1"]), C.money0(r180["fed2"]),
        esc(name), be_txt, esc(name), (" and the entity-level tax" if ent > 0 else ""),
        esc(sd["election"]))

    # ---------- FAQ html
    faq_items = "\n".join(
        '      <details class="qa"><summary>%s</summary>\n        <p>%s</p></details>' % (q, a) for q, a in faq)

    # ---------- other states links
    neighbors = other_state_links(sd)

    # ---------- JSON-LD
    app_ld = {
        "@context": "https://schema.org", "@type": "WebApplication",
        "name": "KoraKit %s LLC vs S-Corp Tax Savings Calculator (2026)" % name,
        "url": canon,
        "applicationCategory": "FinanceApplication",
        "operatingSystem": "Any browser",
        "browserRequirements": "Requires JavaScript",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        "areaServed": {"@type": "State", "name": name},
        "description": ("Free 2026 %s LLC vs S-Corp calculator: %s state income tax rate, %s S-Corp rules, reasonable salary → sole prop / single-member LLC self-employment tax (92.35%% × 15.3%%) and 20%% QBI deduction vs S-Corp payroll tax on wages only, QBI on K-1 income, state entity tax and S-Corp running costs: annual tax, effective rate, net savings and break-even net profit. $100k/$150k/$180k/$250k comparison table. Runs entirely in the browser." % (
            name, rate_disp, sd["entity_label"].lower() if ent > 0 else ("no entity-level S-Corp tax" if sd["tax_type"] != "none" else "state business taxes noted"))),
        "featureList": [
            "%s 2026 top individual income tax rate (%s) pre-set as a flat planning rate" % (name, rate_disp),
            "State S-Corp entity-level tax: %s" % (("%s on S-Corp net income" % ent_pct) if ent > 0 else "none on ordinary S-Corp income"),
            "State minimum / annual S-Corp fee: %s (included in the default running costs)" % sd["min_fee_label"],
            "Self-employment tax 92.35% × 15.3% with the $184,500 Social Security base and 0.9% additional Medicare",
            "S-Corp reasonable W-2 salary, payroll tax on wages only, 20% QBI on K-1 income and running costs",
            "Annual effective tax rate on each side, net annual savings and break-even net profit",
            "$100k / $150k / $180k / $250k comparison table and salary, net profit and state-rate ladders",
            "Works offline after load, no signup, no data sent",
        ],
        "publisher": {"@type": "Organization", "name": "KoraKit Lab", "url": SITE + "/kits.html"},
        "inLanguage": "en",
    }
    faq_ld = {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": strip_tags(q),
                        "acceptedAnswer": {"@type": "Answer", "text": strip_tags(a)}} for q, a in faq],
    }
    crumb_ld = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "KoraKit Lab", "item": SITE + "/kits.html"},
            {"@type": "ListItem", "position": 2, "name": "50 US State LLC vs S-Corp Calculators", "item": HUB_URL},
            {"@type": "ListItem", "position": 3, "name": name + " LLC vs S-Corp Tax Calculator", "item": canon},
        ],
    }

    state_json = json.dumps({"abbr": abbr, "name": name, "slug": sd["slug"], "rate": sd["rate"],
                             "entityRate": ent, "entityPctLabel": (ent_pct or "0%"), "adminCost": admin, "minFee": sd["min_fee"],
                             "dcMode": bool(sd["dc_mode"]), "noTaxState": sd["tax_type"] == "none"}).replace("</", "<\\/")
    js = STATE_JS.replace("@@STATE_JSON@@", state_json)

    # ---------- assemble: form fields
    form_html = """
      <form class="card" id="form" autocomplete="off" novalidate>
        <h2>The business &mdash; profit, salary and %s</h2>

        <div class="presets" role="group" aria-label="Example presets">
          <button type="button" data-preset="consultant">Consultant &middot; $180k profit &middot; $70k salary</button>
          <button type="button" data-preset="smaller">$120k profit &middot; $60k salary</button>
          <button type="button" data-preset="agency">Agency &middot; $300k profit &middot; $100k salary</button>
          <button type="button" data-preset="toosmall">Too small &middot; $70k profit &middot; $50k salary</button>
        </div>

        <div class="row2">
          <div class="field">
            <label for="profit">Net business profit</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="profit" inputmode="decimal" min="0" step="1000" value="180000" />
            </div>
            <span class="hint">Net profit before owner pay &mdash; what Schedule C line 31 would show for the sole prop / single-member LLC.</span>
          </div>
          <div class="field">
            <label for="salary">Reasonable salary (W-2)</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="salary" inputmode="decimal" min="0" step="1000" value="70000" />
            </div>
            <span class="hint">Reasonable wages for your services (IRS FS-2008-25). A common planning range is 40&ndash;60%% of profit; the rest is a distribution.</span>
          </div>
        </div>

        <div class="row2">
          <div class="field">
            <label for="state">State</label>
            <select id="state" aria-label="State">
              %s
            </select>
            <span class="hint">Pre-set to <b>%s</b>. Compare all 51 jurisdictions on the <a href="./index.html">50-state hub</a>, or pick Custom to type any rate.</span>
          </div>
          <div class="field">
            <label for="stateRate">State income tax rate %%</label>
            <div class="input-wrap"><span class="pre">%%</span>
              <input type="number" id="stateRate" inputmode="decimal" min="0" max="20" step="0.01" value="%s" />
            </div>
            <span class="hint">%s</span>
          </div>
        </div>

        <div class="row2">
          <div class="field">
            <label for="entityRate">State S-Corp entity tax rate %%</label>
            <div class="input-wrap"><span class="pre">%%</span>
              <input type="number" id="entityRate" inputmode="decimal" min="0" max="20" step="0.01" value="%s" />
            </div>
            <span class="hint">%s</span>
          </div>
          <div class="field">
            <label for="adminCost">S-Corp running costs / year</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="adminCost" inputmode="decimal" min="0" step="100" value="%d" />
            </div>
            <span class="hint">%s</span>
          </div>
        </div>

        <div class="row2">
          <div class="field">
            <label for="filing">Filing status</label>
            <select id="filing" aria-label="Filing status">
              <option value="single" selected>Single</option>
              <option value="mfj">Married filing jointly</option>
              <option value="hoh">Head of household</option>
              <option value="mfs">Married filing separately</option>
            </select>
            <span class="hint">Sets the 2026 federal brackets, standard deduction and additional Medicare threshold.</span>
          </div>
          <div class="field">
            <label for="otherIncome">Other W-2 or interest income (optional)</label>
            <div class="input-wrap"><span class="pre">$</span>
              <input type="number" id="otherIncome" inputmode="decimal" min="0" step="1000" value="0" />
            </div>
            <span class="hint">Adds to taxable income and counts toward the $184,500 Social Security wage base and the 0.9%% additional Medicare threshold.</span>
          </div>
        </div>

        <details class="adv">
          <summary>What is not modelled in %s</summary>
          <p class="hint" style="display:block;margin-top:8px;font-size:12px;line-height:1.5">%s</p>
        </details>

        <p class="hint" style="margin:14px 0 0;color:var(--faint);font-size:11.5px">
          Sole prop / single-member LLC: SE tax = (net profit &times; 92.35%% &times; 15.3%%, Social Security 12.4%% to $184,500 of wages + 2.9%% Medicare + 0.9%% above $200,000) &middot; half SE tax is deductible &middot; QBI deduction = 20%% &times; the smaller of (profit &minus; half SE tax) and taxable income before QBI &middot; state tax = state rate &times; (profit &minus; half SE tax) &middot;
          S-Corp: salary W = min(reasonable salary, profit), distributions = profit &minus; W &middot; payroll tax = 12.4%% Social Security + 2.9%% Medicare on W (+ 0.9%% above $200,000), employer half is deductible &middot; K-1 income = profit &minus; W &minus; employer FICA &minus; running costs &middot; QBI = K-1 income (wages are not QBI) &middot; state S-Corp entity tax = entity rate &times; K-1 income (California 1.5%%, Illinois 1.5%%, DC 8.25%%) &middot; state tax = state rate &times; (W + K-1) &mdash; DC: state rate &times; W only &middot; total = payroll tax + federal income tax + state tax + entity tax + running costs &middot;
          break-even = the lowest net profit at which the S-Corp&rsquo;s total tax + costs is no more than the sole prop&rsquo;s, at the salary entered.
        </p>
      </form>""" % (
        esc(name), state_options, esc(name), ("%.2f" % rate).rstrip("0").rstrip(".") if rate else "0",
        state_rate_hint, ("%.2f" % ent).rstrip("0").rstrip(".") if ent else "0", ent_hint, admin, admin_hint,
        esc(name), not_modelled)

    page = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>%s</title>
<meta name="description" content="%s" />
<meta name="keywords" content="%s" />
<meta name="author" content="KoraKit Lab" />
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1" />
<meta name="theme-color" content="#F4F1EC" />
<link rel="canonical" href="%s" />
<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,600;0,700;1,600&family=Inter:wght@400;500;600;700&display=swap" />

<!-- OpenGraph -->
<meta property="og:type" content="website" />
<meta property="og:site_name" content="KoraKit Lab" />
<meta property="og:locale" content="en_US" />
<meta property="og:title" content="%s" />
<meta property="og:description" content="%s" />
<meta property="og:url" content="%s" />
<meta property="og:image" content="%s/assets/korakit-og.png" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="%s LLC vs S-Corp Tax Calculator 2026 — free" />
<meta name="twitter:description" content="%s 2026 state rate, S-Corp entity tax and minimum fee → sole prop SE tax and QBI vs S-Corp payroll tax on wages only: annual savings and break-even." />
<meta name="twitter:image" content="%s/assets/korakit-og.png" />

<script type="application/ld+json">
%s
</script>
<script type="application/ld+json">
%s
</script>
<script type="application/ld+json">
%s
</script>

<style>%s</style>
<style>%s</style>
</head>
<body>
<div class="wrap">
  <div class="meta-row">
    <span>KORAKIT LAB &middot; FREE TOOL &middot; 50 STATES &middot; %s &middot; 2026</span>
    <span><a href="./index.html">All 50 states</a> &middot; <a href="../kits.html">All 55 kits &rarr;</a></span>
  </div>

  <header class="hero">
    <p class="eyebrow">%s &middot; LLC vs S-Corp &middot; 2026 %s state income tax%s</p>
    <h1>%s</h1>
    <p class="lede">%s</p>
    %s
  </header>

  <main>
    <div class="calc">
%s
      <section class="result" id="result" aria-live="polite">
%s
      </section>
    </div>
%s
%s
    <section class="ladder" aria-label="Reasonable salary sensitivity">
      <h3>What each salary does &mdash; the reasonable-compensation trade-off in %s</h3>
      <p>Same <b id="salaryNoteProfit">$180,000</b> net profit and %s state rate &mdash; only the W-2 salary changes (the rest is a distribution). Your current <b id="salaryNote">$70,000</b> salary is the bold row. Higher salary means more payroll tax; lower salary means less QBI deduction.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Salary</th><th class="r">Distributions</th><th class="r">Payroll tax</th><th class="r">Total tax + costs</th><th class="r">Effective rate</th><th class="r">vs sole prop</th></tr></thead>
          <tbody id="salaryBody"></tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Total tax + costs = payroll tax (both halves) + federal income tax + state tax%s + S-Corp running costs. &ldquo;vs sole prop&rdquo; is the S-Corp&rsquo;s savings against the sole prop / single-member LLC at the same profit.</p>
    </section>

    <section class="ladder" aria-label="Net profit sensitivity">
      <h3>What each net profit level does in %s</h3>
      <p>Same salary, state rate, filing status and running costs &mdash; only the net profit changes. Your current profit is the bold row. Below the break-even the S-Corp loses money.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Net profit</th><th class="r">Sole prop / SMLLC tax</th><th class="r">S-Corp tax + costs</th><th class="r">S-Corp saves</th></tr></thead>
          <tbody id="profitBody"></tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">Salary is capped at the net profit when profit is lower than the salary entered. Savings are after the S-Corp running costs%s.</p>
    </section>

    <section class="ladder" aria-label="State rate sensitivity">
      <h3>What each state rate does</h3>
      <p>The same $180,000 profit and $70,000 salary at different state rates. Your %s rate (%s) is the bold row. State tax here = flat rate &times; state taxable profit &mdash; no state brackets, credits%s.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th>State rate</th><th class="r">Sole prop / SMLLC total</th><th class="r">S-Corp total</th><th class="r">S-Corp saves</th></tr></thead>
          <tbody id="stateBody"></tbody>
        </table>
      </div>
      <p style="margin:10px 0 0;font-size:12px;color:var(--faint)">No-income-tax states (0%%) still pay federal income tax and the 15.3%% self-employment / payroll tax &mdash; and states such as California, Illinois, New York and Massachusetts add S-corp fees and entity taxes shown in the watch-out box above.</p>
    </section>
%s
%s

    <section class="faq" id="faq">
      <h2>%s LLC vs S-Corp: questions owners ask before the election</h2>
%s
    </section>

    <section class="ladder" id="otherStates" aria-label="Other state calculators">
      <h3>Other states &mdash; LLC vs S-Corp calculators</h3>
      <p>Every state page carries its own 2026 rate, S-Corp entity tax, minimum fee, $100k&ndash;$250k table and FAQ.</p>
      <div class="state-link-grid">
%s
      </div>
    </section>
  </main>
%s
</div>

<script>
%s
</script>
<script>
%s
</script>
</body>
</html>
""" % (
        esc(title), esc(desc), esc(keywords), canon,
        esc(title), esc(desc), canon, SITE,
        esc(name), esc(desc[:160]), SITE,
        json.dumps(app_ld, ensure_ascii=False), json.dumps(faq_ld, ensure_ascii=False), json.dumps(crumb_ld, ensure_ascii=False),
        base_css, EXTRA_CSS,
        abbr, esc(name), rate_disp, ent_eyebrow, h1, lede, facts,
        form_html, result_html, state_box, tier_html,
        esc(name), esc(name),
        (" + state entity tax" if ent > 0 else ""), esc(name),
        (" + state entity tax" if ent > 0 else ""), esc(name), rate_disp, ((" + entity tax" if ent > 0 else "")), 
        explain_html, cta_grid_html(sd),
        esc(name), faq_items, neighbors,
        footer_html(), js, SALE_JS)

    return page


def rate_note(sd):
    name = sd["name"]
    if sd["tax_type"] == "none":
        if sd["abbr"] == "NH":
            return "No tax on wages. NH's Business Profits Tax (7.5%) and Business Enterprise Tax (0.55%) apply to the business with or without an S election."
        if sd["abbr"] == "TN":
            return "No tax on wages (Hall tax repealed 2021). TN's franchise & excise tax applies to S-Corps and LLCs alike."
        if sd["abbr"] == "WA":
            return "No individual income tax. The B&O tax (1.5%–2.1% services, 0.471% retailing) applies to gross receipts regardless of entity type."
        if sd["abbr"] == "TX":
            return "No individual income tax. The Texas franchise (margin) tax applies only above $2.65 million of total revenue (2026–2027 report years)."
        return "No individual income tax in " + name + " — wages, S-Corp distributions and business profit are not taxed by the state."
    if sd["tax_type"] == "flat":
        return name + " taxes individual income at a single flat rate of " + D.rate_display(sd) + " for 2026 (" + sd["range"] + ")."
    if sd["tax_type"] == "flat_plus":
        return "Massachusetts taxes individual income at 5% flat plus a 4% surtax on taxable income over $1,107,750 for 2026 — a 9% top marginal rate."
    cut = (" The top " + D.rate_display(sd) + " bracket starts at " + sd["top_cut"] + " of taxable income.") if sd.get("top_cut") else ""
    return name + " uses a graduated 2026 schedule: " + sd["range"] + "." + cut


def other_state_links(sd):
    popular = ["CA", "TX", "FL", "NY", "WA", "IL", "NJ", "GA"]
    names = [s["abbr"] for s in D.STATES]
    idx = names.index(sd["abbr"])
    picks = []
    for ab in popular:
        if ab != sd["abbr"]:
            picks.append(D.BY_ABBR[ab])
    for delta in (-1, 1, -2, 2):
        s = D.STATES[(idx + delta) % len(D.STATES)]
        if s["abbr"] != sd["abbr"] and s not in picks:
            picks.append(s)
    picks = picks[:12]
    out = []
    for s in picks:
        out.append('        <a href="./%s-llc-vs-scorp-tax-calculator.html">%s LLC vs S-Corp &rarr;<span>%s &middot; %s &middot; entity tax %s</span></a>' % (
            s["slug"], esc(s["name"]), esc(D.rate_label(s)), esc(D.structure_label(s)), esc(s["entity_label"])))
    return "\n".join(out)


def result_panel_html(sd, r180, admin, ent_pct):
    name = sd["name"]
    rate_disp = D.rate_display(sd)
    ent_label = (ent_pct or "0%")
    return """
        <h2>Annual tax in %s: sole prop / single-member LLC vs S-Corp</h2>
        <div id="saveBig" class="bignum pos">%s</div>
        <div class="biglab" id="saveLab">net annual savings from an S-Corp &middot; after %s of running costs%s &middot; %s &rarr; %s effective</div>
%s
        <div class="stat-row">
          <div class="stat">
            <div class="k">Sole prop / single-member LLC</div>
            <div class="v" id="rsSole">%s</div>
            <div class="s" id="rsSoleSub">SE %s + federal %s + state %s &middot; %s of profit</div>
          </div>
          <div class="stat">
            <div class="k">S-Corp &middot; tax + costs</div>
            <div class="v acc" id="rsScorp">%s</div>
            <div class="s" id="rsScorpSub">payroll %s + federal %s + state %s%s + costs %s &middot; %s</div>
          </div>
          <div class="stat">
            <div class="k">Break-even net profit</div>
            <div class="v" id="rsBe">%s</div>
            <div class="s" id="rsBeSub">with a $70,000 salary, below this the S-Corp costs more than it saves</div>
          </div>
        </div>

        <div class="table-scroll">
          <table class="cmp" aria-label="Sole prop vs S-Corp tax comparison">
            <thead><tr><th>At <span id="cmpProfit">%s</span> net profit</th><th>Sole prop / SMLLC</th><th>S-Corp</th></tr></thead>
            <tbody>
              <tr><td>Reasonable W-2 salary</td><td class="r" id="cSalary0">$0</td><td class="r" id="cSalary1">$70,000</td></tr>
              <tr><td>Distributions (no SE tax / FICA)</td><td class="r" id="cDist0">&mdash;</td><td class="r" id="cDist1">$110,000</td></tr>
              <tr><td>SE tax / payroll tax (both halves)</td><td class="r" id="cEmp0">%s</td><td class="r" id="cEmp1">%s</td></tr>
              <tr><td>QBI deduction &mdash; 20%%</td><td class="r" id="cQbi0">%s</td><td class="r" id="cQbi1">%s</td></tr>
              <tr><td>Federal income tax</td><td class="r" id="cFed0">%s</td><td class="r" id="cFed1">%s</td></tr>
              <tr><td>State income tax &mdash; %s</td><td class="r" id="cState0">%s</td><td class="r" id="cState1">%s</td></tr>
              <tr><td id="cEntityLab">State S-Corp entity tax%s</td><td class="r" id="cEntity0">&mdash;</td><td class="r" id="cEntity1">%s</td></tr>
              <tr><td>S-Corp running costs</td><td class="r" id="cAdmin0">$0</td><td class="r" id="cAdmin1">%s</td></tr>
              <tr class="total"><td>Total annual tax + costs</td><td class="r" id="cTotal0">%s</td><td class="r" id="cTotal1">%s</td></tr>
              <tr><td>Effective rate on net profit</td><td class="r" id="cRate0">%s</td><td class="r" id="cRate1">%s</td></tr>
              <tr><td>After-tax take-home</td><td class="r" id="cAfter0">%s</td><td class="r" id="cAfter1">%s</td></tr>
              <tr class="total"><td>S-Corp annual savings</td><td class="r">&mdash;</td><td class="r pos" id="cSave">%s</td></tr>
            </tbody>
          </table>
        </div>

        <div class="two-col">
          <div>
            <div class="stack-title">Sole prop / SMLLC &mdash; how the tax is built</div>
            <table class="ledger" aria-label="Sole prop tax stack">
              <tbody>
                <tr><td>Net business profit</td><td class="r" id="lSoleProfit">%s</td></tr>
                <tr><td>SE earnings base<span class="sub">92.35%% of net profit</span></td><td class="r" id="lSoleBase">%s</td></tr>
                <tr><td>Self-employment tax<span class="sub">12.4%% Social Security to $184,500 + 2.9%% Medicare</span></td><td class="r" id="lSoleSe">%s</td></tr>
                <tr><td>Deductible half of SE tax</td><td class="r" id="lSoleHalf">&minus;%s</td></tr>
                <tr><td>Adjusted gross income<span class="sub" id="lSoleAgiSub">profit &minus; half SE tax</span></td><td class="r" id="lSoleAgi">%s</td></tr>
                <tr><td>Standard deduction<span class="sub" id="lSoleStdSub">single, 2026</span></td><td class="r" id="lSoleStd">&minus;$16,100</td></tr>
                <tr><td>Taxable income before QBI</td><td class="r" id="lSoleBefore">%s</td></tr>
                <tr><td>QBI deduction &mdash; 20%%<span class="sub">QBI %s</span></td><td class="r" id="lSoleQbi">&minus;%s</td></tr>
                <tr><td>Federal taxable income<span class="sub" id="lSoleFedSub">top bracket 24%%</span></td><td class="r" id="lSoleTaxable">%s</td></tr>
                <tr><td>Federal income tax</td><td class="r" id="lSoleFed">%s</td></tr>
                <tr><td>State income tax<span class="sub" id="lSoleStateSub">%s &times; %s</span></td><td class="r" id="lSoleState">%s</td></tr>
                <tr class="total"><td>Total annual tax<span class="sub" id="lSoleRateSub">%s of net profit</span></td><td class="r" id="lSoleTotal">%s</td></tr>
                <tr><td>After-tax take-home</td><td class="r" id="lSoleAfter">%s</td></tr>
              </tbody>
            </table>
          </div>
          <div>
            <div class="stack-title indigo">S-Corp &mdash; how the tax is built</div>
            <table class="ledger" aria-label="S-Corp tax stack">
              <tbody>
                <tr><td>Reasonable W-2 salary</td><td class="r" id="lScorpSalary">$70,000</td></tr>
                <tr><td>Payroll tax &mdash; both halves<span class="sub" id="lScorpPaySub">12.4%% SS + 2.9%% Medicare on wages</span></td><td class="r" id="lScorpPay">%s</td></tr>
                <tr><td>Employer half &mdash; deductible<span class="sub">business expense, nets against K-1 income</span></td><td class="r" id="lScorpErHalf">&minus;%s</td></tr>
                <tr><td>S-Corp running costs<span class="sub">payroll service, 1120-S, state annual report</span></td><td class="r" id="lScorpAdmin">&minus;%s</td></tr>
                <tr><td>K-1 ordinary income (QBI)<span class="sub" id="lScorpK1Sub">profit &minus; salary &minus; employer FICA &minus; costs</span></td><td class="r" id="lScorpK1">%s</td></tr>
                <tr><td>Adjusted gross income<span class="sub" id="lScorpAgiSub">W-2 wages + K-1 income</span></td><td class="r" id="lScorpAgi">%s</td></tr>
                <tr><td>Standard deduction<span class="sub" id="lScorpStdSub">single, 2026</span></td><td class="r" id="lScorpStd">&minus;$16,100</td></tr>
                <tr><td>Taxable income before QBI</td><td class="r" id="lScorpBefore">%s</td></tr>
                <tr><td>QBI deduction &mdash; 20%%<span class="sub">on K-1 income only &mdash; wages are not QBI</span></td><td class="r" id="lScorpQbi">&minus;%s</td></tr>
                <tr><td>Federal taxable income<span class="sub" id="lScorpFedSub">top bracket 24%%</span></td><td class="r" id="lScorpTaxable">%s</td></tr>
                <tr><td>Federal income tax</td><td class="r" id="lScorpFed">%s</td></tr>
                <tr><td>State income tax<span class="sub" id="lScorpStateSub">%s &times; %s</span></td><td class="r" id="lScorpState">%s</td></tr>
                <tr><td>State S-Corp entity tax<span class="sub" id="lScorpEntitySub">%s</span></td><td class="r" id="lScorpEntity">%s</td></tr>
                <tr class="total"><td>Total annual tax + costs<span class="sub" id="lScorpRateSub">%s of net profit</span></td><td class="r" id="lScorpTotal">%s</td></tr>
                <tr><td>After-tax take-home</td><td class="r" id="lScorpAfter">%s</td></tr>
              </tbody>
            </table>
          </div>
        </div>

        <div class="callout two">
          <div>
            <div class="t">Break-even net profit &middot; at a <span id="coBeSalary">$70,000</span> salary</div>
            <div class="n" id="coBeBig">%s</div>
            <div class="s" id="coBeSub">below this the S-Corp costs more than it saves &middot; at $180,000 it saves %s</div>
          </div>
          <div>
            <div class="t">Employment tax cut</div>
            <div class="n" id="coEmpBig">%s</div>
            <div class="s" id="coEmpSub">SE tax %s &rarr; payroll tax %s &middot; less QBI adds %s federal + %s state%s and %s of costs &rarr; %s net</div>
          </div>
        </div>

        <div class="warn" id="warn" hidden></div>

        <p class="note-foot">
          Sample figures are editable and come from one fictional %s consultant &mdash; $180,000 of net profit, a $70,000 salary, single filer, %s flat %s state rate, %s of S-Corp running costs%s (USD).
          2026 federal brackets and standard deduction, Schedule SE on 92.35%% of net profit, Social Security base $184,500, 0.9%% additional Medicare over $200,000 ($250,000 married filing jointly), and a simplified 20%% QBI deduction.
          QBI phase-outs for specified service businesses above $201,750 (single) / $403,500 (joint) and the W-2 / UBIA limits are not modelled. State tax is a flat rate estimate; %s state rules beyond the entity rate are summarised in the watch-out box below.
          Not tax, legal or accounting advice &mdash; confirm with a CPA before electing S-Corp status.
          Already a sole prop? <a href="../small-business-quarterly-tax-calculator.html" style="color:#9FD3C7">Schedule C quarterly tax calculator &rarr;</a> &middot; <a href="../llc-vs-scorp-tax-savings-calculator.html" style="color:#9FD3C7">National LLC vs S-Corp calculator &rarr;</a>
        </p>
%s
""" % (
        esc(name), C.money0(abs(r180["savings"])), C.money0(admin),
        (" and " + C.money0(r180["entityTax"]) + " of " + name + " entity tax") if r180["entityTax"] > 0 else "",
        C.pct1(r180["rate1"]), C.pct1(r180["rate2"]),
        res_cta_html(r180, name),
        C.money0(r180["total1"]), C.money0(r180["se"]), C.money0(r180["fed1"]), C.money0(r180["state1"]), C.pct1(r180["rate1"]),
        C.money0(r180["total2"]), C.money0(r180["payroll"]), C.money0(r180["fed2"]), C.money0(r180["state2"]),
        (" + entity " + C.money0(r180["entityTax"])) if r180["entityTax"] > 0 else "", C.money0(r180["admin"]), C.pct1(r180["rate2"]),
        C.money0(r180["breakEven"]),
        C.money0(180000),
        C.money0(r180["se"]), C.money0(r180["payroll"]), C.money0(r180["qbi1"]), C.money0(r180["qbi2"]),
        C.money0(r180["fed1"]), C.money0(r180["fed2"]), esc(name), C.money0(r180["state1"]), C.money0(r180["state2"]),
        (" \u00b7 " + (ent_pct or "")) if r180["entityTax"] > 0 else "", C.money0(r180["entityTax"]),
        C.money0(r180["admin"]), C.money0(r180["total1"]), C.money0(r180["total2"]),
        C.pct1(r180["rate1"]), C.pct1(r180["rate2"]), C.money0(r180["after1"]), C.money0(r180["after2"]),
        C.signed_money0(r180["savings"]),
        C.money0(r180["profit"]), C.money0(r180["seBase"]), C.money0(r180["se"]), C.money0(r180["halfSe"]),
        C.money0(r180["agi1"]), C.money0(r180["before1"]), C.money0(r180["qbiRaw1"]), C.money0(r180["qbi1"]),
        C.money0(r180["taxable1"]), C.money0(r180["fed1"]),
        D.rate_display(sd), C.money0(max(0, r180["profit"] - r180["halfSe"])), C.money0(r180["state1"]),
        C.pct1(r180["rate1"]), C.money0(r180["total1"]), C.money0(r180["after1"]),
        C.money0(r180["payroll"]), C.money0(r180["erHalf"]), C.money0(r180["admin"]), C.money0(max(0, r180["k1"])),
        C.money0(r180["agi2"]), C.money0(r180["before2"]), C.money0(r180["qbi2"]), C.money0(r180["taxable2"]),
        C.money0(r180["fed2"]), D.rate_display(sd),
        C.money0(r180["W"]) if sd["dc_mode"] else C.money0(r180["stateBase2"]), C.money0(r180["state2"]),
        (("%s \u00d7 %s S-Corp net income" % (ent_pct, C.money0(r180["entityBase"]))) if r180["entityRate"] > 0 else "no state-level S-Corp income tax in " + name + " \u2014 $0"),
        C.money0(r180["entityTax"]), C.pct1(r180["rate2"]), C.money0(r180["total2"]), C.money0(r180["after2"]),
        C.money0(r180["breakEven"]) if r180["breakEven"] is not None else "\u2014", C.money0(abs(r180["savings"])),
        C.money0(max(0, r180["se"] - r180["payroll"])), C.money0(r180["se"]), C.money0(r180["payroll"]),
        C.money0(r180["fed2"] - r180["fed1"]), C.money0(r180["state2"] - r180["state1"]),
        (" + " + C.money0(r180["entityTax"]) + " entity tax") if r180["entityTax"] > 0 else "",
        C.money0(r180["admin"]), C.signed_money0(r180["savings"]),
        esc(name), esc(rate_disp), esc(name), C.money0(admin),
        (" + the " + (ent_pct or "") + " entity tax") if r180["entityTax"] > 0 else "", esc(name),
        sources_placeholder_sources(sd))


def sources_placeholder_sources(sd):
    return "\n" + STATE_SOURCES_TEMPLATE(sd)


def STATE_SOURCES_TEMPLATE(sd):
    name = sd["name"]
    rate_disp = D.rate_display(sd)
    ent = sd["entity_rate"]
    ent_pct = ("%.4g%%" % ent) if ent else None
    ent_desc = (ent_pct + " S-Corp entity tax") if ent > 0 else "no state S-Corp entity tax"
    return """        <p class="note-foot" id="sources">
          <b>Sources &amp; last checked: 20 December 2026.</b> 2026 federal brackets and standard deduction &mdash; IRS Rev. Proc. 2025-32: 10%% to $12,400, 12%% to $50,400, 22%% to $105,700, 24%% to $201,775 (single); standard deduction $16,100 single / $32,200 joint.
          Self-employment tax 15.3%% (92.35%% base; 12.4%% Social Security to $184,500 + 2.9%% Medicare, plus 0.9%% over $200,000) &mdash; IRS Schedule SE. S-Corp reasonable compensation and officer wages as FICA wages &mdash; IRS FS-2008-25 and the Instructions for Form 1120-S. S-Corp election &mdash; IRS Form 2553. 20%% QBI deduction &mdash; IRC &sect;199A and Form 8995.
          %s state rules &mdash; %s 2026 top individual income tax rate (%s), %s, annual minimum %s and election rule (%s), checked against the %s Department of Revenue's 2026 schedules and the Tax Foundation / Tax Admin 2026 state rate tables.
          <a href="https://www.irs.gov/pub/irs-drop/rp-25-32.pdf" target="_blank" rel="noopener">Rev. Proc. 2025-32</a> &middot;
          <a href="https://www.ssa.gov/news/en/cola/factsheets/2026.html" target="_blank" rel="noopener">SSA 2026 COLA</a> &middot;
          <a href="https://www.irs.gov/businesses/small-businesses-self-employed/self-employment-tax-social-security-and-medicare-taxes" target="_blank" rel="noopener">IRS self-employment tax</a> &middot;
          <a href="https://www.irs.gov/forms-pubs/about-schedule-se-form-1040" target="_blank" rel="noopener">IRS Schedule SE</a> &middot;
          <a href="https://www.irs.gov/instructions/i1120s" target="_blank" rel="noopener">Instructions for Form 1120-S</a> &middot;
          <a href="https://www.irs.gov/pub/irs-news/fs-08-25.pdf" target="_blank" rel="noopener">IRS FS-2008-25 (PDF)</a> &middot;
          <a href="https://www.irs.gov/forms-pubs/about-form-2553" target="_blank" rel="noopener">IRS Form 2553</a> &middot;
          <a href="https://www.irs.gov/forms-pubs/about-form-8995" target="_blank" rel="noopener">IRS Form 8995</a> &middot;
          <a href="https://taxfoundation.org/data/all/state/state-income-tax-rates-2026/" target="_blank" rel="noopener">Tax Foundation 2026 state income tax rates</a> &middot;
          <a href="https://taxadmin.org/wp-content/uploads/resources/tax_rates/2026-state-individual-income-tax-rates.pdf" target="_blank" rel="noopener">Tax Admin 2026 rates (PDF)</a>.
          Not tax, legal or accounting advice &mdash; confirm with a CPA before electing S-Corp status in %s.
        </p>""" % (
        esc(name), esc(name), esc(rate_disp), esc(ent_desc), esc(sd["min_fee_label"]),
        esc(sd["election_label"].lower()), esc(name), esc(name))


# --------------------------------------------------------------------------- hub page
def build_hub(base_css):
    rows_data = []
    for sd in sorted(D.STATES, key=lambda s: s["name"]):
        r = C.calculate(C.state_defaults(sd))
        rows_data.append((sd, r))
    rows = []
    for sd, r in rows_data:
        ent_tag = ('<span class="tag entity">%s</span>' % esc(sd["entity_label"])) if sd["entity_rate"] > 0 else ('<span class="tag none">%s</span>' % esc(sd["entity_label"]))
        rows.append(
            '<tr><td><a href="./%s-llc-vs-scorp-tax-calculator.html">%s</a></td><td class="r">%s<br><span style="font-weight:400;font-size:11px;color:var(--muted)">%s</span></td><td>%s</td><td class="r">%s</td><td class="r">%s</td><td class="r">%s</td></tr>' % (
                sd["slug"], esc(sd["name"]), esc(D.rate_label(sd)), esc(D.structure_label(sd)), ent_tag,
                esc(sd["min_fee_label"]), C.signed_money0(r["savings"]), C.money0(r["breakEven"]) if r["breakEven"] is not None else "—"))
    table_rows = "\n          ".join(rows)

    ranked = sorted(rows_data, key=lambda x: -x[1]["savings"])
    top10 = "".join('<li><a href="./%s-llc-vs-scorp-tax-calculator.html"><b>%s</b></a> &mdash; %s a year on $180,000 <span>(%s &middot; %s)</span></li>' % (
        sd["slug"], esc(sd["name"]), C.money0(r["savings"]), esc(D.rate_label(sd)), esc(sd["entity_label"])) for sd, r in ranked[:10])
    low5 = "".join('<li><a href="./%s-llc-vs-scorp-tax-calculator.html"><b>%s</b></a> &mdash; %s a year <span>(%s &middot; %s)</span></li>' % (
        sd["slug"], esc(sd["name"]), C.money0(r["savings"]), esc(D.rate_label(sd)), esc(sd["entity_label"])) for sd, r in ranked[-5:])
    no_tax = [sd for sd in D.STATES if sd["tax_type"] == "none"]
    no_tax_links = " ".join('<a href="./%s-llc-vs-scorp-tax-calculator.html">%s</a>' % (sd["slug"], esc(sd["name"])) for sd in sorted(no_tax, key=lambda s: s["name"]))
    ent_states = [sd for sd in D.STATES if sd["entity_rate"] > 0]
    ent_links = ", ".join('<a href="./%s-llc-vs-scorp-tax-calculator.html">%s (%s%%)</a>' % (sd["slug"], esc(sd["name"]), ("%.4g" % sd["entity_rate"])) for sd in ent_states)

    faq = [
        ("Which states have no individual income tax in 2026?",
         "Nine jurisdictions levy no individual income tax in 2026: Alaska, Florida, Nevada, New Hampshire, South Dakota, Tennessee, Texas, Washington and Wyoming. Three of them still tax the business another way: New Hampshire's 7.5% Business Profits Tax and 0.55% Business Enterprise Tax, Tennessee's 6.5% franchise & excise tax on LLCs and S-Corps, and Washington's B&O gross receipts tax; Texas's franchise (margin) tax applies only above $2.65 million of total revenue. In a no-income-tax state the S-Corp saving is almost entirely federal — about $8,700 on $180,000 of profit at a $70,000 salary."),
        ("Which states tax an S-Corp at the entity level in 2026?",
         "Three jurisdictions charge an S-Corp a percentage of its own income on top of the shareholder-level tax: California (1.5% of net income, $800 minimum), Illinois (1.5% Personal Property Replacement Tax, no minimum) and the District of Columbia (8.25% corporation franchise tax, minimum $250 — DC does not recognise the S election at all). New York City has no S election either and charges the 8.85% General Corporation Tax to S-Corps in the five boroughs. Many other states charge a fixed minimum or franchise fee — New York $25–$4,500 by receipts, New Jersey $375–$1,500, Massachusetts $456, Rhode Island $400, North Carolina $200 — which is why the minimum-fee column is shown next to every state."),
        ("How is the state rate on each page chosen?",
         "Each state page uses the state's 2026 top marginal individual income tax rate for a single filer as a flat planning rate on state taxable profit: flat-tax states use their single rate (Arizona 2.5%, Colorado 4.4%, Georgia 4.99%, Illinois 4.95%, Indiana 2.95%, Iowa 3.8%, Kentucky 3.5%, Louisiana 3%, Michigan 4.25%, Mississippi 4%, North Carolina 3.99%, Ohio 2.75%, Pennsylvania 3.07%, Utah 4.45%); graduated states use the top rate (California 13.3%, New York 10.9%, New Jersey 10.75%, Minnesota 9.85%, Oregon 9.9%, Hawaii 11%, Maine 9.15%, DC 10.75%); the nine no-income-tax states use 0%. In a graduated state the top rate is a conservative upper bound — type your own marginal bracket in the state rate field, and the state-rate ladder on every page shows what each rate does."),
        ("What salary and running costs are assumed in the $100k / $150k / $180k / $250k table?",
         "The tier table on every state page uses a single filer, a reasonable W-2 salary of 40% of net profit rounded to the nearest $1,000 ($40,000, $60,000, $72,000 and $100,000), and S-Corp running costs of $2,500 a year plus that state's minimum / annual S-Corp fee (for example $3,300 in California: $2,500 + the $800 minimum franchise tax). The $180,000 default view on the calculator uses a $70,000 salary, matching the national LLC vs S-Corp calculator."),
        ("Is an S-Corp worth it in a no-income-tax state?",
         "Yes — the federal saving is largest there because no state tax base difference offsets it. At a $70,000 salary the break-even is about $110,000 of net profit in Texas, Florida, Washington, Nevada, South Dakota, Wyoming, Alaska, New Hampshire and Tennessee (about $110,000–$111,500 depending on the state's minimum fee), and at $180,000 the saving is about $8,700 before the state's own business taxes (Texas franchise tax above $2.65 million, Washington B&O, Tennessee F&E, New Hampshire BPT/BET)."),
        ("What is in the N°56 Small Business Bookkeeping, Cash Flow & Quarterly Tax OS?",
         "A nine-tab Excel and Google Sheets workbook (3,880 formulas, 9 charts) plus a 14-page playbook, $12.90 ($10.32 with the 20% Etsy sale through Dec 27): a 362-row transactions ledger, P&amp;L by channel, Schedule C quarterly tax with the safe-harbor check, a 12-month cash-flow forecast, 27 invoices and AR aging, sales and customers, the Dashboard and the new What-If Scenario Studio. It is on <a href=\"https://www.etsy.com/listing/4644025326\" target=\"_blank\" rel=\"noopener\">Etsy (listing 4644025326)</a>, <a href=\"https://ko-fi.com/s/2f98a63a18\" target=\"_blank\" rel=\"noopener\">Ko-fi</a> and <a href=\"https://payhip.com/b/R4OFL\" target=\"_blank\" rel=\"noopener\">Payhip (payhip.com/b/R4OFL)</a>."),
    ]
    faq_html = "\n".join('      <details class="qa"><summary>%s</summary>\n        <p>%s</p></details>' % (q, a) for q, a in faq)

    canon = HUB_URL
    title = "50-State LLC vs S-Corp Tax Calculator Directory 2026 — All 50 States + DC | KoraKit Lab"
    desc = ("All 50 US states + DC LLC vs S-Corp calculators for 2026: each state's top income tax rate, S-Corp entity-level tax (California 1.5% + $800, Illinois 1.5%, DC 8.25%), minimum franchise fee, break-even and the S-Corp saving on $180,000 of profit. $100k–$250k tables, state FAQ, no signup.")
    kw = "llc vs scorp calculator by state, s corp tax savings by state 2026, 50 state s corp calculator, state income tax rates 2026, s corp franchise tax by state, s corp break-even by state, no income tax states 2026, reasonable salary by state"

    item_list = {
        "@context": "https://schema.org", "@type": "ItemList",
        "name": "LLC vs S-Corp Tax Savings Calculators — 50 US states + DC (2026)",
        "numberOfItems": 51,
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": "%s LLC vs S-Corp Tax Calculator 2026" % sd["name"], "url": state_url(sd)}
            for i, sd in enumerate([x[0] for x in rows_data])
        ],
    }
    coll_ld = {
        "@context": "https://schema.org", "@type": "CollectionPage",
        "name": title, "url": canon, "description": desc,
        "isPartOf": {"@type": "WebSite", "name": "KoraKit Lab", "url": SITE + "/kits.html"},
        "hasPart": {"@type": "ItemList", "numberOfItems": 51,
                    "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": state_url(sd), "name": sd["name"]} for i, (sd, r) in enumerate(rows_data)]},
    }
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage",
              "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": strip_tags(a)}} for q, a in faq]}
    crumb_ld = {"@context": "https://schema.org", "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "KoraKit Lab", "item": SITE + "/kits.html"},
                    {"@type": "ListItem", "position": 2, "name": "50 US State LLC vs S-Corp Calculators", "item": HUB_URL},
                ]}

    html_out = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>%s</title>
<meta name="description" content="%s" />
<meta name="keywords" content="%s" />
<meta name="author" content="KoraKit Lab" />
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1" />
<meta name="theme-color" content="#F4F1EC" />
<link rel="canonical" href="%s" />
<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,600;0,700;1,600&family=Inter:wght@400;500;600;700&display=swap" />
<meta property="og:type" content="website" />
<meta property="og:site_name" content="KoraKit Lab" />
<meta property="og:locale" content="en_US" />
<meta property="og:title" content="%s" />
<meta property="og:description" content="%s" />
<meta property="og:url" content="%s" />
<meta property="og:image" content="%s/assets/korakit-og.png" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="50-State LLC vs S-Corp Tax Calculator Directory (2026) — free" />
<meta name="twitter:description" content="All 50 states + DC: 2026 top state rate, S-Corp entity-level tax, minimum fee, break-even and the S-Corp saving on $180,000 of profit." />
<meta name="twitter:image" content="%s/assets/korakit-og.png" />
<script type="application/ld+json">
%s
</script>
<script type="application/ld+json">
%s
</script>
<script type="application/ld+json">
%s
</script>
<script type="application/ld+json">
%s
</script>
<style>%s</style>
<style>%s</style>
</head>
<body>
<div class="wrap">
  <div class="meta-row">
    <span>KORAKIT LAB &middot; FREE TOOL &middot; 50 STATES + DC &middot; 2026</span>
    <span><a href="../llc-vs-scorp-tax-savings-calculator.html">National calculator</a> &middot; <a href="../kits.html">All 55 kits &rarr;</a></span>
  </div>

  <header class="hero">
    <p class="eyebrow">LLC vs S-Corp &middot; state by state &middot; 2026 state rates, S-Corp entity taxes &amp; break-even</p>
    <h1>LLC vs S-Corp in all 50 states + DC &mdash; <em>2026</em> state calculators</h1>
    <p class="lede">The federal S-Corp arithmetic is the same everywhere; the state line is what changes the answer. Pick your state for a calculator pre-set to its <b>2026 top income tax rate</b>, its <b>S-Corp entity-level tax</b>, its <b>minimum franchise fee</b>, a <b>$100k / $150k / $180k / $250k</b> comparison table and state-specific rules. Nothing you type leaves your browser.</p>
    <div class="intro-links">
      <a href="../llc-vs-scorp-tax-savings-calculator.html">National LLC vs S-Corp calculator (all states in one picker) &rarr;</a>
      <a href="../kits.html#kit-56-bookkeeping">N&deg;56 Small Business Bookkeeping &amp; Quarterly Tax OS &mdash; $12.90</a>
    </div>
    <div class="hub-stats">
      <div class="hf"><div class="k">Jurisdictions</div><div class="v">51</div><div class="s">50 states + District of Columbia</div></div>
      <div class="hf"><div class="k">No income tax</div><div class="v">9</div><div class="s">AK &middot; FL &middot; NV &middot; NH &middot; SD &middot; TN &middot; TX &middot; WA &middot; WY</div></div>
      <div class="hf"><div class="k">S-Corp entity tax</div><div class="v">3</div><div class="s">California 1.5%% &middot; Illinois 1.5%% &middot; DC 8.25%%</div></div>
      <div class="hf"><div class="k">Flat rate states</div><div class="v">15</div><div class="s">plus Massachusetts (5%% + 4%% surtax)</div></div>
    </div>
  </header>

  <main>
    <section id="table" aria-label="2026 state comparison">
      <div class="section-title" style="display:flex;justify-content:space-between;align-items:baseline;gap:12px;margin:26px 0 6px">
        <h2 style="font-family:var(--serif);font-size:26px;margin:0">All 51 jurisdictions at a glance</h2>
        <span style="font-size:12px;color:var(--faint)">checked 20 Dec 2026 &middot; $180,000 profit, $70,000 salary, single filer</span>
      </div>
      <p style="font-size:13px;color:var(--muted);margin:0 0 10px">The saving column is the S-Corp&rsquo;s net annual saving against a sole prop / single-member LLC at $180,000 of net profit, a $70,000 salary, a flat state rate equal to the state&rsquo;s 2026 top marginal rate and $2,500 of S-Corp running costs plus the state minimum fee. Each link opens that state&rsquo;s calculator, watch-out box and $100k&ndash;$250k table.</p>
      <div class="table-scroll">
        <table class="hub-table" id="hubTable">
          <thead><tr><th>State</th><th class="r">2026 rate · structure</th><th>S-Corp entity-level tax</th><th class="r">Min. / annual fee</th><th class="r">S-Corp saves at $180k</th><th class="r">Break-even</th></tr></thead>
          <tbody>
          %s
          </tbody>
        </table>
      </div>
    </section>

    <div class="two-col" style="margin-top:18px">
      <section class="ladder">
        <h3>Where an S-Corp saves the most on $180,000</h3>
        <ol style="margin:0;padding-left:20px;font-size:13.5px;line-height:1.65">%s</ol>
        <p style="font-size:12px;color:var(--faint);margin-top:8px">No-income-tax states lead; the three entity-level-tax jurisdictions (California, Illinois, DC) have the lowest saving or add their own entity cost on top of the shareholder tax.</p>
      </section>
      <section class="ladder">
        <h3>Where the saving is smallest</h3>
        <ol style="margin:0;padding-left:20px;font-size:13.5px;line-height:1.65">%s</ol>
        <p style="font-size:12px;color:var(--faint);margin-top:8px">Even here an S-Corp wins at $180,000 because the federal 15.3%% self-employment tax on distributions is larger than the lost QBI deduction and the state entity tax &mdash; but the break-even is higher and a $70,000–$100,000 salary must be defensible as reasonable compensation.</p>
      </section>
    </div>

    <section class="explain" style="margin-top:14px" aria-label="How to read this table">
      <h3>How to read this table</h3>
      <div class="grid">
        <div class="box"><b>2026 rate</b><p>The state&rsquo;s 2026 top marginal individual income tax rate for a single filer, used as a flat planning rate on state taxable profit. Flat states show their single rate; the nine no-income-tax states show 0%%. In a graduated state your effective rate is lower &mdash; open the state page and type your own bracket.</p></div>
        <div class="box"><b>S-Corp entity-level tax</b><p>The tax the state charges the S-Corporation itself on top of the shareholder&rsquo;s state income tax: California 1.5%% + $800 minimum, Illinois 1.5%% PPRT, DC 8.25%% (DC treats S-Corps as C corporations), New York City 8.85%% GCT. Every other state&rsquo;s entity tax is $0 on ordinary S-Corp income.</p></div>
        <div class="box"><b>Min. / annual fee</b><p>The annual state minimum or franchise fee added to the default $2,500 of S-Corp running costs on that state&rsquo;s page: California $800, Massachusetts $456, Rhode Island $400, Delaware $400, New Jersey $375, Maryland $300, Vermont $250, North Carolina $200, Kentucky $175, Arkansas $150, Oregon $150, Virginia $100, Tennessee $100, Wyoming $60, New Mexico $50, New York $50, and so on.</p></div>
        <div class="box"><b>Break-even</b><p>The net profit at which the S-Corp&rsquo;s total tax and costs equal the sole prop&rsquo;s at a $70,000 salary. Below it the S-Corp costs more; above it the 15.3%% self-employment tax saved on distributions wins. About $110,000 in most states, about $120,000 in California at $70,000 salary.</p></div>
      </div>
    </section>

    <section class="ladder" aria-label="No-income-tax states">
      <h3>The nine no-income-tax states (2026)</h3>
      <p>%s. No individual income tax in 2026 &mdash; but New Hampshire (BPT 7.5%% + BET 0.55%%), Tennessee (franchise &amp; excise 6.5%% + 0.25%%), Washington (B&amp;O tax on gross receipts) and Texas (franchise tax above $2.65M of revenue) tax the business another way, and the calculator pages for those states explain how.</p>
    </section>

    <section class="ladder" aria-label="Entity-level S-corp tax states">
      <h3>The states that tax an S-Corp at the entity level</h3>
      <p>%s. California charges the greater of 1.5%% of net income or the $800 minimum franchise tax; Illinois charges the 1.5%% Personal Property Replacement Tax; the District of Columbia does not recognise the S election and taxes the S-Corp as a C corporation at 8.25%% on Form D-20. New York City does not recognise the S election either and charges the 8.85%% General Corporation Tax.</p>
    </section>

    <section class="cta-grid" aria-label="Next step">
      <div class="cta cta-main">
        <figure class="cta-shot"><img class="cta-prev" src="../assets/previews/kit-56.webp" width="640" height="480" decoding="async" alt="Small Business Bookkeeping, Cash Flow &amp; Quarterly Tax OS — workbook preview" /></figure>
        <div class="cta-body">
          <a class="sale-flag" href="https://www.etsy.com/listing/4644025326" target="_blank" rel="noopener">Launch Sale: 20%% Off on Etsy (Dec 20&ndash;27)</a>
          <p class="cta-sale-price sale-only">Etsy 20%% Off Launch Sale (Dec 20&ndash;27): <s>$12.90</s> &rarr; <b>$10.32</b></p>
          <span class="num">N&deg;56 &middot; $12.90 Launch Price &middot; Ko-fi</span>
          <h3>Small Business Bookkeeping, Cash Flow &amp; Quarterly Tax OS (2026)</h3>
          <p>Nine-tab workbook + 14-page playbook: 3,880 formulas, 9 charts, plus the new What-If Scenario Studio. 362-row ledger, P&amp;L by channel, Schedule C quarterly tax with the safe-harbor check, 12-month cash-flow forecast, 27 invoices &amp; AR aging, customer concentration and a monthly tax-reserve schedule. Excel &amp; Google Sheets, no macros.</p>
          <p class="cta-export">Export your numbers into the full 9-tab Excel &amp; Google Sheets OS</p>
          <p class="cta-trust"><span>Instant download</span><span>0 formula errors verified &middot; 3,880 live formulas</span><span>9-tab Excel &amp; Google Sheets + 14-page PDF playbook</span><span>New What-If Scenario Studio tab</span></p>
          <a class="btn" href="https://ko-fi.com/s/2f98a63a18" target="_blank" rel="noopener" data-kit="kit-56-bookkeeping">Get the workbook &mdash; $12.90</a>
          <span class="url">ko-fi.com/s/2f98a63a18</span>
          <p class="alt-links">Kit card on the hub: <a href="../kits.html#kit-56-bookkeeping">N&deg;56 Small Business Bookkeeping OS</a> &middot; Also on <a href="https://payhip.com/b/R4OFL" target="_blank" rel="noopener">Payhip</a> &middot; <a href="https://www.etsy.com/listing/4644025326" target="_blank" rel="noopener">Etsy</a></p>
        </div>
      </div>
      <div class="cta">
        <span class="num">National calculator</span>
        <h3>LLC vs S-Corp Tax Savings Calculator (all states)</h3>
        <p>The flagship calculator with all 50 states and the District of Columbia in one picker, salary, net-profit and state-rate ladders, and full sources.</p>
        <a class="btn" href="../llc-vs-scorp-tax-savings-calculator.html">Open the national calculator &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/llc-vs-scorp-tax-savings-calculator.html</span>
      </div>
      <div class="cta">
        <span class="num">All 55 kits</span>
        <h3>KoraKit Lab &mdash; every kit in one place</h3>
        <p>Etsy &amp; Airbnb profit spreadsheets, import and food-cost OS kits, SaaS finance, clinic margin OS kits, creator kits and Chrome extensions. $7.90&ndash;$29, instant download.</p>
        <a class="btn" href="../kits.html">Browse the hub &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/kits.html</span>
      </div>
    </section>

    <section class="faq" id="faq">
      <h2>Questions about S-Corp taxes by state</h2>
%s
    </section>
  </main>
%s
</div>
<script>
/* Launch-week sale flags retire themselves after 2026-12-27 23:59 KST */
(function(){ if (Date.now() > Date.parse('2026-12-27T23:59:59+09:00')) { Array.prototype.forEach.call(document.querySelectorAll('.sale-flag,.rc-sale,.sale-only'), function(e){ e.remove(); }); } })();
</script>
</body>
</html>
""" % (
        esc(title), esc(desc), esc(kw), canon,
        esc(title), esc(desc), canon, SITE, SITE,
        json.dumps(coll_ld, ensure_ascii=False), json.dumps(item_list, ensure_ascii=False), json.dumps(faq_ld, ensure_ascii=False), json.dumps(crumb_ld, ensure_ascii=False),
        base_css, EXTRA_CSS,
        table_rows, top10, low5, no_tax_links, ent_links, faq_html, footer_hub_html())
    return html_out


def footer_hub_html():
    return """
  <footer>
    <span>&copy; 2026 KoraKit Lab &middot; Free tool &middot; Built by An Man &middot; <a href="mailto:polo4800@gmail.com">polo4800@gmail.com</a></span>
    <span><a href="../kits.html">All kits</a> &middot; <a href="../llc-vs-scorp-tax-savings-calculator.html">LLC vs S-Corp (national)</a> &middot; <a href="../etsy-fee-calculator.html">Etsy fee</a> &middot; <a href="../1099-tax-calculator.html">1099 tax</a> &middot; <a href="../small-business-quarterly-tax-calculator.html">Quarterly tax</a> &middot; <a href="../airbnb-cohost-calculator.html">Airbnb co-host</a> &middot; <a href="../homebuyer-cash-to-close-calculator.html">Homebuyer cash-to-close</a> &middot; <a href="../import-tariff-landed-cost-calculator.html">Import landed cost</a> &middot; <a href="../restaurant-food-cost-calculator.html">Restaurant food cost</a> &middot; <a href="../saas-unit-economics-runway-calculator.html">SaaS runway</a> &middot; <a href="../tiktok-shop-margin-calculator.html">TikTok Shop margin</a> &middot; <a href="../debt-snowball-avalanche-fire-calculator.html">Debt snowball &amp; FIRE</a> &middot; <a href="../wedding-budget-vendor-calculator.html">Wedding budget</a> &middot; <a href="../home-renovation-roi-bid-calculator.html">Renovation ROI</a> &middot; <a href="../airbnb-str-tax-depreciation-calculator.html">Airbnb STR tax</a> &middot; <a href="../youtube-rpm-creator-profit-calculator.html">YouTube RPM &amp; profit</a> &middot; <a href="../gc-construction-job-cost-retainage-calculator.html">GC retainage &amp; draw</a> &middot; <a href="../mortgage-extra-payment-payoff-calculator.html">Mortgage payoff</a> &middot; <a href="../etsy-vs-shopify-profit-margin-calculator.html">Etsy vs Shopify</a> &middot; <a href="../401k-roth-ira-fire-retirement-calculator.html">401k &amp; FIRE</a> &middot; <a href="../freelance-hourly-rate-retainer-calculator.html">Freelance rate</a> &middot; <a href="../ecommerce-roas-break-even-calculator.html">ROAS break-even</a> &middot; <a href="../privacy.html">Privacy</a></span>
  </footer>"""


# --------------------------------------------------------------------------- sitemap + patches
def update_sitemap():
    path = os.path.join(ROOT, "sitemap.xml")
    with open(path, encoding="utf-8") as f:
        xml = f.read()
    # remove any existing state entries so the script is idempotent
    xml = re.sub(r"\s*<url>\s*<loc>https://lewis4800\.github\.io/feedgrid-mvp/states/[^<]*</loc>.*?</url>", "", xml, flags=re.S)
    entries = []
    entries.append("""  <url>
    <loc>%s</loc>
    <lastmod>%s</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.8</priority>
  </url>""" % (HUB_URL, LAST_MOD))
    for sd in sorted(D.STATES, key=lambda s: s["name"]):
        entries.append("""  <url>
    <loc>%s</loc>
    <lastmod>%s</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>""" % (state_url(sd), LAST_MOD))
    block = "\n".join(entries) + "\n"
    if "</urlset>" not in xml:
        raise SystemExit("sitemap.xml has no </urlset>")
    xml = xml.replace("</urlset>", block + "</urlset>")
    with open(path, "w", encoding="utf-8") as f:
        f.write(xml)
    return len(entries)


HUB_LINK_KITS = """
    <p id="states-hub-link" style="margin:18px 0 0;padding:14px 16px;background:var(--panel,#EBE8E0);border:1px solid var(--rule,#D6D1C9);border-radius:10px;font-size:13.5px;line-height:1.55">
      <a href="./states/index.html"><b>Browse All 50 US State Calculators &rarr;</b></a> &mdash; the LLC vs S-Corp tax savings calculator for all 50 states and DC: each state&rsquo;s 2026 top income tax rate, S-Corp entity-level tax (California 1.5% + $800, Illinois 1.5%, DC 8.25%), minimum franchise fee and a $100k&ndash;$250k net-profit comparison table.
    </p>
"""


def patch_base():
    path = os.path.join(ROOT, BASE_NAME)
    with open(path, encoding="utf-8") as f:
        s = f.read()
    changed = False
    if "states/index.html" not in s:
        # 1) hero line under the lede
        anchor = "      the <b>net annual savings</b> and the <b>break-even profit</b> &mdash; recalculated as you type. Nothing you type is sent anywhere.</p>"
        if anchor in s:
            s = s.replace(anchor, anchor + '\n    <p class="intro-links" style="margin-top:10px;font-size:13.5px"><a href="./states/index.html" style="font-weight:700">Browse All 50 US State Calculators &rarr;</a> &mdash; this calculator pre-set to your state&rsquo;s 2026 rate, S-Corp entity tax and minimum fee.</p>', 1)
            changed = True
        # 2) state field hint
        old_hint = '<span class="hint">Picking a state fills the rate at right; you can override it.</span>'
        if old_hint in s:
            s = s.replace(old_hint, '<span class="hint">Picking a state fills the rate at right; you can override it. State-specific rules? <a href="./states/index.html">Browse All 50 US State Calculators &rarr;</a></span>', 1)
            changed = True
        # 3) CTA card: add a 50-state hub card after the "All 55 kits" card
        old_card = '''        <a class="btn" href="./kits.html">Browse the hub &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/kits.html</span>
      </div>
    </section>'''
        new_card = '''        <a class="btn" href="./kits.html">Browse the hub &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/kits.html</span>
      </div>
      <div class="cta">
        <span class="num">50 states + DC</span>
        <h3>LLC vs S-Corp calculator for every state</h3>
        <p>California, Texas, New York, Florida and 47 more &mdash; each state page has its 2026 top rate, S-Corp entity-level tax, minimum franchise fee, $100k&ndash;$250k table and a state-specific FAQ.</p>
        <a class="btn" href="./states/index.html">Browse All 50 US State Calculators &rarr;</a>
        <span class="url">lewis4800.github.io/feedgrid-mvp/states/</span>
      </div>
    </section>'''
        if old_card in s:
            s = s.replace(old_card, new_card, 1)
            changed = True
        # 4) footer link
        old_foot = '<a href="./llc-vs-scorp-tax-savings-calculator.html">LLC vs S-Corp</a> &middot;'
        if old_foot in s:
            s = s.replace(old_foot, '<a href="./llc-vs-scorp-tax-savings-calculator.html">LLC vs S-Corp</a> &middot; <a href="./states/index.html">50-state LLC vs S-Corp</a> &middot;', 1)
            changed = True
    if changed:
        with open(path, "w", encoding="utf-8") as f:
            f.write(s)
    return changed


def patch_kits():
    path = os.path.join(ROOT, "kits.html")
    with open(path, encoding="utf-8") as f:
        s = f.read()
    if "states/index.html" in s:
        return False
    anchor = '''      </div>
    </section>

    <section class="faq" id="faq">'''
    if anchor not in s:
        raise SystemExit("kits.html: free-tools anchor not found")
    s = s.replace(anchor, '''      </div>
    </section>
''' + HUB_LINK_KITS + '''
    <section class="faq" id="faq">''', 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(s)
    return True


def main():
    os.makedirs(STATES_DIR, exist_ok=True)
    base_css = read_base_css()
    written = 0
    for sd in D.STATES:
        page = build_state_page(sd, base_css)
        with open(state_file(sd), "w", encoding="utf-8") as f:
            f.write(page)
        written += 1
    with open(os.path.join(STATES_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(build_hub(base_css))
    n = update_sitemap()
    pb = patch_base()
    pk = patch_kits()
    print("state pages written: %d (+ hub states/index.html)" % written)
    print("sitemap urls added: %d" % n)
    print("patched base calculator:", pb, "| patched kits.html:", pk)


if __name__ == "__main__":
    main()
