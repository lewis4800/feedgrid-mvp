#!/usr/bin/env python3
"""Python mirror of the state-page LLC vs S-Corp calculator JS (core()).

Same rounding (Math.floor(x + 0.5 + 1e-9)) and same order of operations as
the script embedded in states/*-llc-vs-scorp-tax-calculator.html so the
Playwright test can compare JS output against an independent implementation.

State-page additions vs the national calculator (llc-vs-scorp-tax-savings-calculator.html):
  * entityRate  - state S-Corp entity-level income tax % on S-Corp net income (K-1)
                  (California 1.5%, Illinois 1.5%, DC 8.25%, 0% elsewhere)
  * dcMode      - DC does not recognise the S election: the shareholder's DC
                  individual tax applies to the W-2 wage only; the S-Corp's net
                  income is taxed once at the entity level (Form D-20).
"""
import math

SS_BASE = 184500

BRACKETS = {
    "single": {"std": 16100, "thresholds": [0, 12400, 50400, 105700, 201775, 256225, 640600],
               "rates": [0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37], "addl": 200000},
    "mfs": {"std": 16100, "thresholds": [0, 12400, 50400, 105700, 201775, 256225, 640600],
            "rates": [0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37], "addl": 200000},
    "mfj": {"std": 32200, "thresholds": [0, 24800, 100800, 211400, 403550, 512450, 768700],
            "rates": [0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37], "addl": 250000},
    "hoh": {"std": 24150, "thresholds": [0, 17700, 67450, 105700, 201750, 256200, 640600],
            "rates": [0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37], "addl": 200000},
}
QBI_THRESHOLD = {"single": 201750, "mfs": 201775, "mfj": 403500, "hoh": 201750}
FILING_LABEL = {"single": "single", "mfj": "married filing jointly",
                "hoh": "head of household", "mfs": "married filing separately"}


def rh(x):
    return math.floor(x + 0.5 + 1e-9)


def round2(v):
    return rh(v * 100) / 100.0


def clamp(v, lo, hi):
    return min(hi, max(lo, v))


def max0(v):
    return max(0.0, v if v == v and v not in (float("inf"), float("-inf")) else 0.0)


def income_tax(taxable, br):
    if taxable <= 0:
        return 0.0
    tax = 0.0
    th = br["thresholds"]
    for i, lo in enumerate(th):
        hi = th[i + 1] if i + 1 < len(th) else float("inf")
        if taxable > lo:
            tax += (min(taxable, hi) - lo) * br["rates"][i]
    return tax


def top_bracket_rate(taxable, br):
    if taxable <= 0:
        return 0.0
    r = br["rates"][0]
    for i, lo in enumerate(br["thresholds"]):
        if taxable > lo:
            r = br["rates"][i]
    return r


def _num(d, key, fallback=0.0):
    v = d.get(key, fallback)
    try:
        v = float(v)
    except (TypeError, ValueError):
        return fallback
    if v != v or v in (float("inf"), float("-inf")):
        return fallback
    return v


def core(inp):
    status = inp.get("filing", "single")
    if status not in BRACKETS:
        status = "single"
    br = BRACKETS[status]
    profit = max0(_num(inp, "profit", 0))
    salary = max0(_num(inp, "salary", 0))
    other = max0(_num(inp, "otherIncome", 0))
    admin = max0(_num(inp, "adminCost", 0))
    state_rate = clamp(_num(inp, "stateRate", 0), 0, 1)
    entity_rate = clamp(_num(inp, "entityRate", 0), 0, 1)
    dc_mode = bool(inp.get("dcMode", False))

    # ---- sole prop / single-member LLC ----
    se_base_raw = profit * 0.9235
    se = 0.0
    if profit >= 400:
        ss_cap = max(0.0, SS_BASE - other)
        ss = 0.124 * min(se_base_raw, ss_cap)
        med = 0.029 * se_base_raw + 0.009 * max(0.0, se_base_raw + other - br["addl"])
        se = round2(max(0.0, ss + med))
    half_se = round2(se / 2)
    agi1 = profit + other - half_se
    before1 = max(0.0, agi1 - br["std"])
    qbi_raw1 = max(0.0, profit - half_se)
    qbi1 = round2(0.2 * min(qbi_raw1, before1))
    taxable1 = max(0.0, before1 - qbi1)
    fed1 = round2(income_tax(taxable1, br))
    state1 = round2(max(0.0, profit - half_se) * state_rate)
    total1 = round2(se + fed1 + state1)
    rate1 = total1 / profit if profit > 0 else 0.0
    after1 = round2(profit - total1)

    # ---- S-Corp ----
    W = min(salary, profit)
    cap_left = max(0.0, SS_BASE - other)
    ss_w = min(W, cap_left)
    er_half_raw = 0.062 * ss_w + 0.0145 * W
    ee_half_raw = er_half_raw + 0.009 * max(0.0, W + other - br["addl"])
    payroll = round2(er_half_raw + ee_half_raw)
    k1 = profit - W - er_half_raw - admin
    dist = max(0.0, profit - W)
    entity_base = max(0.0, k1)
    entity_tax = round2(entity_base * entity_rate)
    qbi_raw2 = max(0.0, k1)
    agi2 = W + other + k1
    before2 = max(0.0, agi2 - br["std"])
    qbi2 = round2(0.2 * min(qbi_raw2, before2))
    taxable2 = max(0.0, before2 - qbi2)
    fed2 = round2(income_tax(taxable2, br))
    state_base2 = max(0.0, W) if dc_mode else max(0.0, W + k1)
    state2 = round2(state_base2 * state_rate)
    total2 = round2(payroll + fed2 + state2 + admin + entity_tax)
    rate2 = total2 / profit if profit > 0 else 0.0
    after2 = round2(profit - total2)
    savings = round2(total1 - total2)

    return {
        "filing": status, "profit": profit, "salary": salary, "other": other, "admin": admin,
        "stateRate": state_rate, "entityRate": entity_rate, "dcMode": dc_mode,
        "W": round2(W), "dist": round2(dist), "salaryCapped": salary > profit + 0.005 and profit > 0,
        "seApplies": profit >= 400,
        "seBase": round2(se_base_raw), "se": se, "halfSe": half_se, "agi1": agi1, "before1": before1,
        "qbiRaw1": qbi_raw1, "qbi1": qbi1, "taxable1": taxable1, "fed1": fed1, "state1": state1,
        "total1": total1, "rate1": rate1, "after1": after1, "topRate1": top_bracket_rate(taxable1, br),
        "payroll": payroll, "erHalf": round2(er_half_raw), "eeHalf": round2(ee_half_raw),
        "k1": k1, "entityBase": round2(entity_base), "entityTax": entity_tax,
        "qbiRaw2": qbi_raw2, "agi2": agi2, "before2": before2, "qbi2": qbi2, "taxable2": taxable2,
        "fed2": fed2, "stateBase2": state_base2, "state2": state2, "total2": total2, "rate2": rate2,
        "after2": after2, "topRate2": top_bracket_rate(taxable2, br),
        "savings": savings,
    }


def _savings_at(inp, profit):
    d = dict(inp)
    d["profit"] = profit
    return core(d)["savings"]


def find_break_even(inp, hi=2000000):
    if _savings_at(inp, hi) < -0.005:
        return None
    step = 500
    prev = 0
    p = 0
    while p <= hi:
        if _savings_at(inp, p) >= -0.005:
            a, b = prev, p
            for _ in range(60):
                m = (a + b) / 2
                if _savings_at(inp, m) >= -0.005:
                    b = m
                else:
                    a = m
            return round2(b)
        prev = p
        p += step
    return None


def calculate(inp):
    r = core(inp)
    r["breakEven"] = find_break_even(inp)
    return r


# ---------------------------------------------------------------- formatting (JS parity)
def money0(v):
    neg = v < 0
    s = str(int(math.floor(abs(v) + 0.5))).replace(",", "")
    out = ""
    for i, ch in enumerate(reversed(s)):
        if i and i % 3 == 0:
            out = "," + out
        out = ch + out
    return ("\u2212$" if neg else "$") + out


def signed_money0(v):
    if abs(v) < 0.005:
        return "$0"
    return ("+" if v > 0 else "\u2212") + "$" + money0(abs(v))[1:]


def pct1(v):
    return "%.1f%%" % (v * 100)


def pct_w(w):
    """JS pctW: percent value -> compact ('4.4%', '5%', '13.3%')."""
    x = round(w * 10) / 10.0
    s = "%.1f" % x
    if s.endswith(".0"):
        s = s[:-2]
    return s + "%"


TIERS = [100000, 150000, 180000, 250000]


def tier_salary(profit):
    """40% of net profit rounded to the nearest $1,000 (same rule the pages state)."""
    return int(round(profit * 0.40 / 1000.0)) * 1000


def state_defaults(sd, profit=180000, salary=70000):
    return {
        "profit": profit,
        "salary": salary,
        "stateRate": sd["rate"] / 100.0,
        "entityRate": sd["entity_rate"] / 100.0,
        "adminCost": 2500 + sd["min_fee"],
        "filing": "single",
        "otherIncome": 0,
        "dcMode": bool(sd.get("dc_mode")),
    }


def tier_rows(sd):
    rows = []
    for p in TIERS:
        sal = tier_salary(p)
        inp = state_defaults(sd, profit=p, salary=sal)
        r = calculate(inp)
        rows.append({"profit": p, "salary": sal, **r})
    return rows
