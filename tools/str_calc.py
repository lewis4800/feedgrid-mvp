#!/usr/bin/env python3
"""Python mirror of the state-page Airbnb STR tax & depreciation JS.

The state pages (states-airbnb/*.html) carry the same calculateStrTax() /
sl27Schedule() / macrsSchedule() core as airbnb-str-tax-depreciation-calculator.html,
plus state defaults (median home price, market ADR x occupancy rent, combined
federal + state marginal rate, state lodging tax) and a four-scenario table
(27.5-year only vs cost segregation, passive vs material participation).

Rounding matches the JS exactly (Math.floor(x + 0.5 + 1e-9)) so the Playwright
test can compare the JS against an independent implementation.
"""
import math

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

# IRS Pub. 946 (2025) Table A-1 — half-year convention
MACRS = {
    5: [0.20, 0.32, 0.192, 0.1152, 0.1152, 0.0576],
    7: [0.1429, 0.2449, 0.1749, 0.1249, 0.0893, 0.0892, 0.0893, 0.0446],
    15: [0.05, 0.095, 0.0855, 0.077, 0.0693, 0.0623, 0.059, 0.059, 0.0591, 0.059,
         0.0591, 0.059, 0.0591, 0.059, 0.0591, 0.0295],
}

FED_MARGINAL = 24.0          # federal marginal assumption used on the base calculator
LAND_PCT = 22.5
RENTAL_SHARE_PCT = 92.16
S5_PCT, S7_PCT, S15_PCT = 9.5, 1.6, 14.9
BONUS_PCT = 100.0
PLACED_MONTH = 4             # April (mid-month convention)
OPEX_RATIO = 50330.45 / 72540.0   # sample cabin: costs are 69.38% of gross rents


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


def _finite(v, fallback=0.0):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return fallback
    if v != v or v in (float("inf"), float("-inf")):
        return fallback
    return v


# ------------------------------------------------------------------ money / text
def money0(v):
    neg = v < 0
    s = "{:,}".format(int(rh(abs(v))))
    return ("\u2212$" if neg else "$") + s


def money2(v):
    neg = v < 0
    s = "{:,.2f}".format(round2(abs(v)))
    return ("\u2212$" if neg else "$") + s


def signed_money0(v):
    if abs(v) < 0.005:
        return "$0"
    return ("+" if v > 0 else "\u2212") + "$" + "{:,}".format(int(rh(abs(v))))


def signed_money2(v):
    if abs(v) < 0.005:
        return "$0.00"
    return ("+" if v > 0 else "\u2212") + money2(abs(v))


def pct1(v):
    return "%.1f%%" % (v * 100)


def pct2(v):
    return "%.2f%%" % (v * 100)


def pct3(v):
    return "%.3f%%" % (v * 100)


def pct_w(w):
    x = round(w * 10) / 10.0
    s = "%.1f" % x
    return (s[:-2] if s.endswith(".0") else s) + "%"


# ------------------------------------------------------------------ pure schedules
def sl27_schedule(basis, month):
    arr = []
    if not (basis > 0):
        return arr
    m = clamp(round(_finite(month, 1)), 1, 12)
    f = (12.5 - m) / 12.0
    life = 27.5
    arr.append(basis * (f / life))
    rem = life - f
    while rem > 1e-9:
        take = min(1.0, rem)
        arr.append(basis * (take / life))
        rem -= take
    return arr


def macrs_schedule(cost, life, bonus_rate):
    tr = MACRS[life]
    out = []
    bonus = cost * bonus_rate
    rest = cost - bonus
    for i in range(len(tr)):
        out.append(rest * tr[i])
    out[0] += bonus
    return out


def add_sched(a, b):
    n = max(len(a), len(b))
    return [(a[i] if i < len(a) else 0.0) + (b[i] if i < len(b) else 0.0) for i in range(n)]


def sched_at(arr, i):
    return arr[i] if i < len(arr) else 0.0


def _js_round(x):
    """Math.round for positive values (half up)."""
    return math.floor(x + 0.5)


# ------------------------------------------------------------------ core model
def calculate_str_tax(inp):
    price = max0(inp.get("price", 0))
    land_pct = clamp(_finite(inp.get("landPct", 0)), 0, 100)
    building_pct = 100.0 - land_pct
    building_basis = price * building_pct / 100.0
    land_value = price - building_basis

    rent = max0(inp.get("rent", 0))
    opex = max0(inp.get("opex", 0))
    rental_share = clamp(_finite(inp.get("rentalSharePct", 0)), 0, 100) / 100.0
    rate = clamp(_finite(inp.get("marginalRatePct", 0)), 0, 100) / 100.0
    month = clamp(_js_round(_finite(inp.get("month", 1), 1)), 1, 12)

    s5 = max0(inp.get("s5Pct", 0))
    s7 = max0(inp.get("s7Pct", 0))
    s15 = max0(inp.get("s15Pct", 0))
    total_share_pct = s5 + s7 + s15
    rescaled = False
    if total_share_pct > 100:
        rescaled = True
        b5 = building_basis * s5 / total_share_pct
        b7 = building_basis * s7 / total_share_pct
        b15 = building_basis * s15 / total_share_pct
        b27 = 0.0
    else:
        b5 = building_basis * s5 / 100.0
        b7 = building_basis * s7 / 100.0
        b15 = building_basis * s15 / 100.0
        b27 = building_basis * (1.0 - total_share_pct / 100.0)
    bonus_rate = clamp(_finite(inp.get("bonusPct", 0)), 0, 100) / 100.0

    std27 = sl27_schedule(building_basis, month)
    cs27 = sl27_schedule(b27, month)
    sched5 = macrs_schedule(b5, 5, bonus_rate)
    sched7 = macrs_schedule(b7, 7, bonus_rate)
    sched15 = macrs_schedule(b15, 15, bonus_rate)
    cs_sched = add_sched(add_sched(cs27, sched5), add_sched(sched7, sched15))

    non_passive = bool(inp.get("materialParticipation", False))

    def year1(sched):
        dep_raw = sched[0] if len(sched) else 0.0
        dep_rental_raw = dep_raw * rental_share
        opex_rental_raw = opex * rental_share
        taxable_raw = rent - opex_rental_raw - dep_rental_raw
        suspended_raw = 0.0
        if non_passive:
            tax_effect_raw = taxable_raw * rate
            saving_raw = -tax_effect_raw
        else:
            if taxable_raw < 0:
                tax_effect_raw = 0.0
                saving_raw = 0.0
                suspended_raw = -taxable_raw
            else:
                tax_effect_raw = taxable_raw * rate
                saving_raw = -tax_effect_raw
        cash_raw = rent - opex_rental_raw
        after_raw = cash_raw - tax_effect_raw
        return {
            "depRaw": dep_raw, "savingRaw": saving_raw, "taxEffectRaw": tax_effect_raw,
            "dep": round2(dep_raw), "depRental": round2(dep_rental_raw),
            "opexRental": round2(opex_rental_raw), "taxable": round2(taxable_raw),
            "taxEffect": round2(tax_effect_raw), "saving": round2(saving_raw),
            "suspended": round2(suspended_raw), "cashBeforeTax": round2(cash_raw),
            "afterTaxCash": round2(after_raw),
        }

    std = year1(std27)
    cs = year1(cs_sched)
    tax_swing = round2(cs["savingRaw"] - std["savingRaw"])

    years = []
    cum_std = cum_cs = cum_diff = cum_benefit = 0.0
    for y in range(5):
        sd_raw = sched_at(std27, y)
        cd_raw = sched_at(cs_sched, y)
        diff_raw = cd_raw - sd_raw
        ben_raw = diff_raw * rental_share * rate if non_passive else 0.0
        cum_std += sd_raw
        cum_cs += cd_raw
        cum_diff += diff_raw
        cum_benefit += ben_raw
        years.append({
            "year": y + 1, "std": round2(sd_raw), "cs": round2(cd_raw),
            "diff": round2(diff_raw), "benefit": round2(ben_raw),
            "cumStd": round2(cum_std), "cumCs": round2(cum_cs),
            "cumDiff": round2(cum_diff), "cumBenefit": round2(cum_benefit),
        })

    bonus_amt = round2((b5 + b7 + b15) * bonus_rate)
    b27_dep = round2(cs27[0] if len(cs27) else 0.0)
    first_year_rate = ((12.5 - month) / 12.0) / 27.5

    lodging_rate = clamp(_finite(inp.get("lodgingRate", 0), 0), 0, 100)
    lodging_tax = round2(rent * lodging_rate / 100.0)

    return {
        "price": round2(price), "landPct": land_pct, "buildingPct": building_pct,
        "landValue": round2(land_value), "buildingBasis": round2(building_basis),
        "b27": round2(b27), "b5": round2(b5), "b7": round2(b7), "b15": round2(b15),
        "totalSharePct": total_share_pct, "rescaled": rescaled,
        "bonusPct": bonus_rate * 100, "bonusAmt": bonus_amt, "b27Dep": b27_dep,
        "firstYearRate": first_year_rate, "month": month, "monthName": MONTHS[int(month) - 1],
        "rent": round2(rent), "opex": round2(opex), "rentalShare": rental_share,
        "rate": rate, "materialParticipation": non_passive,
        "lodgingRate": lodging_rate, "lodgingTax": lodging_tax,
        "std": std, "cs": cs, "taxSwing": tax_swing, "years": years,
        "bonusEligible": round2(b5 + b7 + b15),
    }


# ------------------------------------------------------------------ state helpers
def gross_rent(sd):
    """ADR x 365 nights x occupancy, rounded to the nearest $100."""
    return int(round(sd["adr"] * 365.0 * sd["occ"] / 100.0 / 100.0)) * 100


def state_defaults(sd):
    rent = gross_rent(sd)
    return {
        "price": sd["home"],
        "landPct": LAND_PCT,
        "rent": rent,
        "opex": round2(rent * OPEX_RATIO),
        "rentalSharePct": RENTAL_SHARE_PCT,
        "marginalRatePct": round(FED_MARGINAL + sd["income"], 2),
        "month": PLACED_MONTH,
        "materialParticipation": True,
        "s5Pct": S5_PCT, "s7Pct": S7_PCT, "s15Pct": S15_PCT,
        "bonusPct": BONUS_PCT,
        "lodgingRate": sd["lodging_rate"],
    }


SCENARIOS = [
    ("27.5-year only \u00b7 passive owner", dict(s5Pct=0, s7Pct=0, s15Pct=0), False),
    ("27.5-year only \u00b7 material participation", dict(s5Pct=0, s7Pct=0, s15Pct=0), True),
    ("Cost segregation 100% bonus \u00b7 passive owner", dict(), False),
    ("Cost segregation 100% bonus \u00b7 material participation", dict(), True),
]


def scenario_rows(sd):
    base = state_defaults(sd)
    out = []
    for label, ov, mp in SCENARIOS:
        inp = dict(base)
        inp.update(ov)
        inp["materialParticipation"] = mp
        r = calculate_str_tax(inp)
        out.append({
            "label": label, "dep": r["cs"]["dep"], "depRental": r["cs"]["depRental"],
            "taxable": r["cs"]["taxable"], "saving": r["cs"]["saving"],
            "suspended": r["cs"]["suspended"], "afterTaxCash": r["cs"]["afterTaxCash"],
            "participation": mp, "result": r,
        })
    return out


def share_rows(sd, levels=None):
    """Cost-segregation share sensitivity rows (same levels as the JS)."""
    inp = state_defaults(sd)
    total = inp["s5Pct"] + inp["s7Pct"] + inp["s15Pct"]
    mix = [inp["s5Pct"] / total, inp["s7Pct"] / total, inp["s15Pct"] / total] if total > 0 else [9.5 / 26, 1.6 / 26, 14.9 / 26]
    base = total if total > 0 else 26.0
    if levels is None:
        lv = [0, base * 0.5, base, base * 1.5, base * 2, base * 2.5]
        lv = [min(100, round(v * 10) / 10.0) for v in lv]
        seen = sorted(set(lv))
        if total > 0 and round(total * 10) / 10.0 not in seen:
            seen.append(round(total * 10) / 10.0)
        levels = sorted(seen)
    out = []
    for level in levels:
        j = dict(inp, s5Pct=level * mix[0], s7Pct=level * mix[1], s15Pct=level * mix[2])
        r = calculate_str_tax(j)
        out.append({"level": level, "dep": r["cs"]["dep"], "taxable": r["cs"]["taxable"],
                    "saving": r["cs"]["saving"], "afterTaxCash": r["cs"]["afterTaxCash"]})
    return out
