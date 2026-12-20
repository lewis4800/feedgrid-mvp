#!/usr/bin/env python3
"""Python mirror of the state-page home renovation cost & ROI JS.

The state pages (states-renovation/*.html) carry the same calculateRenovation()
core as home-renovation-roi-bid-calculator.html, plus state defaults (median
home value, regional cost index -> budget & bids, regional Cost vs. Value
recoup -> value added) and a state renovation sales-tax estimate (materials
share or full contract, depending on how the state taxes a remodel).

Rounding matches the JS exactly (Math.floor(x + 0.5 + 1e-9)) so the Playwright
test can compare the JS against an independent implementation.
"""
import math

import state_reno_data as D

CATS = [
    {"id": "kitchen", "label": "Kitchen"},
    {"id": "baths", "label": "Bathrooms"},
    {"id": "flooring", "label": "Flooring & living areas"},
    {"id": "exterior", "label": "Windows, doors, siding & deck"},
    {"id": "sys", "label": "Electrical, plumbing & HVAC"},
    {"id": "surfaces", "label": "Paint, trim & drywall"},
    {"id": "fees", "label": "Permits, design & GC fee"},
    {"id": "fixtures", "label": "Fixtures, lighting & appliances"},
]

SCOPES = {
    "kitchen": {"label": "Kitchen & baths", "weights": {"kitchen": 0.34, "baths": 0.22, "flooring": 0.12, "exterior": 0.08, "sys": 0.07, "surfaces": 0.06, "fees": 0.06, "fixtures": 0.05}},
    "whole": {"label": "Whole home", "weights": {"kitchen": 0.18, "baths": 0.14, "flooring": 0.18, "exterior": 0.14, "sys": 0.12, "surfaces": 0.09, "fees": 0.08, "fixtures": 0.07}},
    "basement": {"label": "Basement / ADU", "weights": {"kitchen": 0.10, "baths": 0.12, "flooring": 0.20, "exterior": 0.10, "sys": 0.16, "surfaces": 0.10, "fees": 0.10, "fixtures": 0.12}},
    "outdoor": {"label": "Exterior & curb appeal", "weights": {"kitchen": 0.04, "baths": 0.04, "flooring": 0.10, "exterior": 0.40, "sys": 0.08, "surfaces": 0.06, "fees": 0.10, "fixtures": 0.18}},
    "systems": {"label": "Energy & systems", "weights": {"kitchen": 0.02, "baths": 0.04, "flooring": 0.06, "exterior": 0.22, "sys": 0.42, "surfaces": 0.08, "fees": 0.10, "fixtures": 0.06}},
}

BID_NAMES = ["Bid A", "Bid B", "Bid C"]

BASE_BUDGET = 60000.0            # national sample: kitchen & baths budget (all-in)
BASE_BID_RATIOS = (58.0 / 60.0, 63.5 / 60.0, 71.0 / 60.0)
BASE_AREA = 1800
BASE_CONTINGENCY_PCT = 15.0
MATERIALS_SHARE_PCT = 40.0       # planning share of hard cost that is materials
CVV_BASEMENT_RECOUP = 0.71       # Zonda 2025 national basement remodel recoup (no regional table)

# national preset envelopes (identical to the base calculator presets)
WHOLE_BUDGET = 120000.0
WHOLE_BIDS = (112000.0, 124000.0, 139500.0)
BASEMENT_BUDGET = 45000.0
BASEMENT_BIDS = (46000.0, 43000.0, 49000.0)
OUTDOOR_BUDGET = 22000.0
OUTDOOR_BIDS = (21500.0, 24000.0, 26500.0)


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


def r100(x):
    return int(math.floor(x / 100.0 + 0.5 + 1e-9)) * 100


def r500(x):
    return int(math.floor(x / 500.0 + 0.5 + 1e-9)) * 500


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


def pct1(v):
    return "%.1f%%" % (v * 100)


def roi_str(v):
    return ("\u2212" if v < 0 else "") + "%.1f%%" % (abs(v) * 100)


def pct_w(w):
    x = round(w * 1000) / 10.0
    s = "%.1f" % x
    return (s[:-2] if s.endswith(".0") else s) + "%"


def int_str(n):
    return "{:,}".format(int(rh(n)))


# ------------------------------------------------------------------ core model
def calculate_renovation(inp):
    scope_key = inp.get("scope") if inp.get("scope") in SCOPES else "kitchen"
    scope = SCOPES[scope_key]
    w = scope["weights"]

    budget = round2(max0(inp.get("budget", 0)))
    area = max0(inp.get("area", 0))
    cont_pct = clamp(max0(inp.get("contingencyPct", 0)), 0, 100) / 100.0
    home_value = round2(max0(inp.get("homeValue", 0)))
    after_value = round2(max0(inp.get("afterValue", 0)))

    inputs = [max0(inp.get("bidA", 0)), max0(inp.get("bidB", 0)), max0(inp.get("bidC", 0))]
    bids = []
    for i in range(3):
        if inputs[i] > 0:
            b = round2(inputs[i])
            c_amt = round2(b * cont_pct)
            all_in = round2(b + c_amt)
            bids.append({"idx": i, "name": BID_NAMES[i], "bid": b, "contingency": c_amt, "allIn": all_in})

    min_bid = 0.0
    max_bid_val = 0.0
    best_idx = -1
    max_bid_allowed = 0.0
    if bids:
        min_bid = bids[0]["bid"]
        max_bid_val = bids[0]["bid"]
        best_idx = 0
        for j in range(1, len(bids)):
            if bids[j]["bid"] < min_bid:
                min_bid = bids[j]["bid"]
                best_idx = j
            if bids[j]["bid"] > max_bid_val:
                max_bid_val = bids[j]["bid"]
    if budget > 0:
        max_bid_allowed = round2(budget / (1 + cont_pct))

    value_added = round2(after_value - home_value)
    gain_pct = (value_added / home_value) if home_value > 0 else 0.0

    best_bid = 0.0
    best_name = ""
    cont_amt = 0.0
    all_in = 0.0
    budget_gap = 0.0
    net_gain = 0.0
    roi = 0.0
    recoup = 0.0
    cost_per_sqft = 0.0
    bid_per_sqft = 0.0
    budget_per_sqft = (budget / area) if area > 0 else 0.0
    spread = 0.0
    spread_pct = 0.0
    over_budget = False
    over_amt = 0.0
    bid_count = len(bids)

    for k in range(len(bids)):
        x = bids[k]
        x["isBest"] = (k == best_idx)
        x["valueAdded"] = value_added
        x["budgetGap"] = round2(budget - x["allIn"])
        x["over"] = budget > 0 and x["allIn"] > budget + 0.005
        x["netGain"] = round2(value_added - x["allIn"])
        x["roi"] = (x["netGain"] / x["allIn"]) if x["allIn"] > 0 else 0.0
        x["recoup"] = (value_added / x["allIn"]) if x["allIn"] > 0 else 0.0
        x["perSqft"] = (x["allIn"] / area) if area > 0 else 0.0
        x["bidPerSqft"] = (x["bid"] / area) if area > 0 else 0.0

    if bids:
        best = bids[best_idx]
        best_bid = best["bid"]
        best_name = best["name"]
        cont_amt = best["contingency"]
        all_in = best["allIn"]
        budget_gap = best["budgetGap"]
        over_budget = best["over"]
        over_amt = round2(best["allIn"] - budget) if over_budget else 0.0
        net_gain = best["netGain"]
        roi = best["roi"]
        recoup = best["recoup"]
        cost_per_sqft = best["perSqft"]
        bid_per_sqft = best["bidPerSqft"]
        spread = round2(max_bid_val - min_bid)
        spread_pct = (spread / min_bid) if min_bid > 0 else 0.0

    cats = []
    for cat in CATS:
        cw = w[cat["id"]]
        plan = round2(budget * cw)
        cats.append({"id": cat["id"], "label": cat["label"], "weight": cw, "plan": plan,
                     "perSqft": (plan / area) if area > 0 else 0.0})

    # state renovation sales tax estimate
    sales_rate = clamp(_finite(inp.get("salesTaxPct", 0), 0), 0, 100)
    mat_share = clamp(_finite(inp.get("materialsSharePct", 0), 0), 0, 100) / 100.0
    sales_mode = inp.get("salesMode") or "materials"
    if sales_mode not in ("materials", "full", "none"):
        sales_mode = "materials"
    tax_base = 0.0
    if bids:
        if sales_mode == "full":
            tax_base = best_bid
        elif sales_mode == "materials":
            tax_base = round2(best_bid * mat_share)
    sales_tax = round2(tax_base * sales_rate / 100.0)

    return {
        "scope": scope_key, "scopeLabel": scope["label"],
        "budget": budget, "area": area, "contingencyPct": cont_pct,
        "homeValue": home_value, "afterValue": after_value,
        "bids": bids, "bidCount": bid_count, "bestName": best_name, "bestBid": best_bid,
        "contingencyAmt": cont_amt, "allIn": all_in, "budgetGap": budget_gap,
        "overBudget": over_budget, "overAmt": over_amt,
        "maxBidAllowed": max_bid_allowed, "valueAdded": value_added, "gainPct": gain_pct,
        "netGain": net_gain, "roi": roi, "recoup": recoup,
        "costPerSqft": cost_per_sqft, "bidPerSqft": bid_per_sqft, "budgetPerSqft": budget_per_sqft,
        "spread": spread, "spreadPct": spread_pct, "cats": cats,
        "salesTaxPct": sales_rate, "materialsSharePct": mat_share * 100.0,
        "salesMode": sales_mode, "salesTaxBase": tax_base, "salesTax": sales_tax,
    }


# ------------------------------------------------------------------ Cost vs. Value helpers
def region_cvv(sd):
    return D.REGION_CVV[sd["division"]]


def full_scope(region):
    """Major kitchen (midrange) + 2 baths (midrange) + vinyl windows + asphalt roof.

    REGION_CVV stores the recoup fraction (112.9% recouped -> 1.129).
    Returns (cost, resale value, recoup fraction, value).
    """
    c = (region["major"][0] + 2 * region["bath"][0] + region["win"][0] + region["roof"][0])
    v = (region["major"][0] * region["major"][1] + 2 * region["bath"][0] * region["bath"][1]
         + region["win"][0] * region["win"][1] + region["roof"][0] * region["roof"][1])
    return c, v, (v / c if c else 0.0), v


def project_rows(sd):
    """Four project-scale rows: national baseline, state estimate at cost index, resale, recoup."""
    idx = sd["cost_idx"]
    region = region_cvv(sd)
    nat = D.NATIONAL_CVV
    out = []

    def row(key, label, us_cost, recoup):
        st = r100(us_cost * idx)
        resale = r100(st * recoup)
        out.append({"key": key, "label": label, "us": us_cost, "state": st,
                    "recoup": recoup, "resale": resale, "roi": resale / st - 1.0 if st else 0.0})

    row("minor", "Kitchen \u2014 minor (midrange)", nat["minor"][0], region["minor"][1])
    row("major", "Kitchen \u2014 major (midrange)", nat["major"][0], region["major"][1])
    row("bath", "Bath \u2014 midrange", nat["bath"][0], region["bath"][1])
    fcost, fval, f_recoup, _ = full_scope(region)
    row("full", "Full scope \u2014 major kitchen + 2 baths + vinyl windows + asphalt roof",
        nat["major"][0] + 2 * nat["bath"][0] + nat["win"][0] + nat["roof"][0], f_recoup)
    return out


def full_scope_national():
    """National full-scope baseline cost, resale value and recoup (for hub / copy)."""
    nat = D.NATIONAL_CVV
    c = nat["major"][0] + 2 * nat["bath"][0] + nat["win"][0] + nat["roof"][0]
    v = (nat["major"][0] * nat["major"][1] + 2 * nat["bath"][0] * nat["bath"][1]
         + nat["win"][0] * nat["win"][1] + nat["roof"][0] * nat["roof"][1])
    return c, v, v / c


def state_defaults(sd):
    """Default calculator inputs for a state page."""
    idx = sd["cost_idx"]
    recoup = region_cvv(sd)["minor"][1]
    budget = r500(BASE_BUDGET * idx)
    bid_a = r100(budget * BASE_BID_RATIOS[0])
    bid_b = r100(budget * BASE_BID_RATIOS[1])
    bid_c = r100(budget * BASE_BID_RATIOS[2])
    all_in = round2(bid_a + round2(bid_a * BASE_CONTINGENCY_PCT / 100.0))
    value_added = r500(all_in * recoup)
    home = sd["home"]
    return {
        "budget": budget, "area": BASE_AREA, "scope": "kitchen",
        "contingencyPct": BASE_CONTINGENCY_PCT,
        "bidA": bid_a, "bidB": bid_b, "bidC": bid_c,
        "homeValue": home, "afterValue": home + value_added,
        "salesTaxPct": sd["reno_tax_rate"], "materialsSharePct": MATERIALS_SHARE_PCT,
        "salesMode": sd["sales_mode"],
    }


def _preset(idx, home, recoup, budget0, area, scope, cont, bids0):
    """recoup = recoup fraction (1.129 for 112.9% recouped)."""
    budget = r500(budget0 * idx)
    bids = [r100(b * idx) for b in bids0]
    lowest = min(bids)
    all_in = round2(lowest + round2(lowest * cont / 100.0))
    value_added = r500(all_in * recoup)
    return {
        "budget": budget, "area": area, "scope": scope, "contingencyPct": cont,
        "bidA": bids[0], "bidB": bids[1], "bidC": bids[2],
        "homeValue": home, "afterValue": home + value_added,
    }


def state_presets(sd):
    idx = sd["cost_idx"]
    home = sd["home"]
    region = region_cvv(sd)
    d = state_defaults(sd)
    _, _, full_recoup, _ = full_scope(region)
    return {
        "typical": {
            "budget": d["budget"], "area": d["area"], "scope": d["scope"],
            "contingencyPct": d["contingencyPct"],
            "bidA": d["bidA"], "bidB": d["bidB"], "bidC": d["bidC"],
            "homeValue": d["homeValue"], "afterValue": d["afterValue"],
        },
        "whole": _preset(idx, home, full_recoup, WHOLE_BUDGET, 2400, "whole", 15, WHOLE_BIDS),
        "basement": _preset(idx, home, CVV_BASEMENT_RECOUP, BASEMENT_BUDGET, 900, "basement", 20, BASEMENT_BIDS),
        "outdoor": _preset(idx, home, region["siding"][1], OUTDOOR_BUDGET, 1600, "outdoor", 10, OUTDOOR_BIDS),
    }
