#!/usr/bin/env python3
"""Python mirror of the state-page mortgage + extra payment + PITI JS.

The state pages (states-mortgage/*.html) carry the same amortize() /
calculateMortgage() core as mortgage-extra-payment-payoff-calculator.html,
plus a PITI layer (property tax on the home value at the state effective
rate, homeowners insurance, HOA). This module re-implements it with the
same rounding (Math.floor(x + 0.5 + 1e-9)) so the Playwright test can
compare the JS against an independent implementation.
"""
import math

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

BASE_RATE = 6.5
BASE_TERM = 30
BASE_START = "2027-01"

# 4-bracket comparison table: (label, extra monthly, one-time lump in month 12)
BRACKETS = [
    ("Original loan (no extra)", 0, 0),
    ("+$200 a month", 200, 0),
    ("+$500 a month", 500, 0),
    ("+$200 a month + $5,000 one-time in month 12", 200, 5000),
]


def rh(x):
    return math.floor(x + 0.5 + 1e-9)


def round2(v):
    return rh(v * 100) / 100.0


def max0(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return 0.0
    if v != v or v in (float("inf"), float("-inf")):
        return 0.0
    return max(0.0, v)


def clamp(v, lo, hi):
    return min(hi, max(lo, v))


# ------------------------------------------------------------------ money / text
def money0(v):
    neg = v < 0
    s = "{:,}".format(int(round(abs(v))))
    return ("\u2212$" if neg else "$") + s


def money2(v):
    neg = v < 0
    s = "{:,.2f}".format(round2(abs(v)))
    return ("\u2212$" if neg else "$") + s


def signed_money0(v):
    if abs(v) < 0.005:
        return "$0"
    return ("+" if v > 0 else "\u2212") + "$" + "{:,}".format(int(round(abs(v))))


def signed_money2(v):
    if abs(v) < 0.005:
        return "$0.00"
    return ("+" if v > 0 else "\u2212") + money2(abs(v))


def pct1(v):
    return "%.1f%%" % (v * 100)


def pct_w(w):
    x = round(w * 10) / 10.0
    s = "%.1f" % x
    return (s[:-2] if s.endswith(".0") else s) + "%"


def rate_text(r):
    return "%s%%" % (round(r * 100) / 100.0)


def span_text(m):
    if m <= 0:
        return "0 mo"
    y, mo = divmod(int(m), 12)
    if y and mo:
        return "%d yr %d mo" % (y, mo)
    if y:
        return "%d yr" % y
    return "%d mo" % mo


def parse_start(s):
    try:
        parts = (s or "").split("-")
        y = int(parts[0])
        mo = int(parts[1]) - 1
        if 0 <= mo <= 11:
            return (y, mo)
    except Exception:
        pass
    return (2027, 0)


def date_at(start, k):
    t = start[0] * 12 + start[1] + k
    return (t // 12, t % 12)


def date_label(d):
    return "%s %d" % (MONTHS[d[1]], d[0])


# ------------------------------------------------------------------ core
def amortize(principal, annual_rate_pct, years, extra_monthly=0, lump_sum=0, lump_month=1, extra_annual=0):
    n = max(0, int(round(years * 12)))
    P = max0(principal)
    r = max0(annual_rate_pct) / 100.0 / 12.0
    out = {
        "valid": False, "n": n, "payment": 0.0, "months": 0, "totalInterest": 0.0,
        "totalPaid": 0.0, "totalExtra": 0.0, "rows": [], "lumpsApplied": False, "lumpIgnored": False,
    }
    if not (n > 0 and P > 0):
        return out
    out["valid"] = True
    M = P / n if r == 0 else P * r / (1 - math.pow(1 + r, -n))
    out["payment"] = M
    bal = P
    month = 0
    ti = tp = te = 0.0
    em = max0(extra_monthly)
    lump = max0(lump_sum)
    annual = max0(extra_annual)
    lm = int(rh(lump_month))
    while bal > 0.005 and month < n:
        month += 1
        interest = bal * r
        sched = M - interest
        if sched < 0:
            sched = 0.0
        extra = em
        if annual > 0 and month % 12 == 0:
            extra += annual
        if lump > 0 and lm == month:
            extra += lump
            out["lumpsApplied"] = True
        principal_paid = sched + extra
        extra_used = extra
        if principal_paid >= bal:
            principal_paid = bal
            extra_used = max(0.0, principal_paid - sched)
        payment = interest + principal_paid
        bal = bal - principal_paid
        ti += interest
        tp += payment
        te += extra_used
        out["rows"].append({
            "m": month, "interest": interest, "principal": principal_paid,
            "extra": extra_used, "payment": payment, "bal": max(0.0, bal),
        })
    out["months"] = month
    out["totalInterest"] = ti
    out["totalPaid"] = tp
    out["totalExtra"] = te
    out["lumpIgnored"] = lump > 0 and lm > month
    return out


def _finite(v, fallback=0.0):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return fallback
    if v != v or v in (float("inf"), float("-inf")):
        return fallback
    return v


def calculate_mortgage(inp):
    loan = max0(inp.get("loan", 0))
    rate = clamp(_finite(inp.get("rate", 0)), 0, 30)
    term = clamp(_finite(inp.get("term", 0)), 0, 50)
    em = max0(inp.get("extraMonthly", 0))
    lump = max0(inp.get("lumpSum", 0))
    lump_month = int(rh(clamp(_finite(inp.get("lumpMonth", 1), 1), 1, 600)))
    annual = max0(inp.get("extraAnnual", 0))
    base = amortize(loan, rate, term, 0, 0, 1, 0)
    with_x = amortize(loan, rate, term, em, lump, lump_month, annual)
    saved_raw = base["totalInterest"] - with_x["totalInterest"]
    months_saved = base["months"] - with_x["months"]
    has_extra = em > 0 or lump > 0 or annual > 0
    return {
        "loan": round2(loan), "rate": rate, "term": term,
        "extraMonthly": round2(em), "lumpSum": round2(lump), "lumpMonth": lump_month,
        "extraAnnual": round2(annual), "hasExtra": has_extra,
        "base": base, "extra": with_x,
        "interestSaved": round2(saved_raw), "monthsSaved": months_saved,
        "pctOfBase": (saved_raw / base["totalInterest"]) if base["totalInterest"] > 0 else 0.0,
    }


def piti(inp):
    """Monthly PITI for the same input dict (uses the scheduled P&I payment)."""
    r = calculate_mortgage({
        "loan": inp.get("loan", 0), "rate": inp.get("rate", 0), "term": inp.get("term", 0),
        "extraMonthly": 0, "lumpSum": 0, "lumpMonth": 1, "extraAnnual": 0,
    })
    pi = r["base"]["payment"] if r["base"]["valid"] else 0.0
    home = max0(inp.get("homeValue", 0))
    ptax = clamp(_finite(inp.get("ptaxRate", 0)), 0, 10)
    ins = max0(inp.get("insAnnual", 0))
    hoa = max0(inp.get("hoaMonthly", 0))
    annual_tax = round2(home * ptax / 100.0)
    m_tax = annual_tax / 12.0
    m_ins = ins / 12.0
    total = pi + m_tax + m_ins + hoa
    return {
        "pi": pi, "annualTax": annual_tax, "monthlyTax": m_tax, "monthlyIns": m_ins,
        "hoa": hoa, "monthlyPITI": total, "annualPITI": total * 12.0,
        "withExtra": total + max0(inp.get("extraMonthly", 0)),
    }


# ------------------------------------------------------------------ state helpers
def state_defaults(sd):
    home = sd["home"]
    loan = int(round(home * 0.8 / 1000.0)) * 1000
    return {
        "loan": loan, "rate": BASE_RATE, "term": BASE_TERM, "startMonth": BASE_START,
        "extraMonthly": 200, "extraAnnual": 1200, "lumpSum": 5000, "lumpMonth": 12,
        "homeValue": home, "ptaxRate": sd["ptax"], "insAnnual": sd["ins"], "hoaMonthly": 0,
    }


def bracket_rows(sd):
    """Four extra-payment brackets on the state's typical loan (P&I only)."""
    d = state_defaults(sd)
    start = parse_start(d["startMonth"])
    out = []
    for label, em, lump in BRACKETS:
        inp = {
            "loan": d["loan"], "rate": BASE_RATE, "term": BASE_TERM, "startMonth": d["startMonth"],
            "extraMonthly": em, "lumpSum": lump, "lumpMonth": 12, "extraAnnual": 0,
        }
        r = calculate_mortgage(inp)
        last = r["extra"]["months"] - 1 if r["extra"]["months"] > 0 else 0
        out.append({
            "label": label, "extraMonthly": em, "lumpSum": lump,
            "payoff": date_label(date_at(start, last)),
            "months": r["extra"]["months"], "monthsSaved": r["monthsSaved"],
            "interestSaved": r["interestSaved"],
            "totalInterest": round2(r["extra"]["totalInterest"]),
            "totalExtra": round2(r["extra"]["totalExtra"]),
            "totalPaid": round2(r["extra"]["totalPaid"]),
        })
    return out


def tax_bill(sd):
    """Annual property tax on the state median home at the effective rate."""
    return round2(sd["home"] * sd["ptax"] / 100.0)
