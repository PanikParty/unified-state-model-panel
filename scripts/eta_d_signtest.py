#!/usr/bin/env python3
"""
eta_d_signtest.py -- Sign-flip test for demand elasticity (roadmap item 1).

Tests Sec 2.1/2.3's core claim: Lambda flips sign between regimes. In a
"normal" (calm) regime, demand should rise as price falls (value buying,
Lambda>0, stabilizing). In a forced-liquidation (crisis) regime, demand
should fall as price falls too (momentum/forced selling, Lambda<0,
self-reinforcing).

Demand proxy: GLD tonnes-held and SLV shares-outstanding (both = net
creation/redemption of the physical-backed trust, the cleanest free proxy
for investor demand distinct from price itself).

Method is pre-registered in pre_registered_constants.yaml BEFORE this script
was run against real data (eta_d_calm_window, eta_d_crisis_window,
eta_d_method_statement, committed 2026-12-09).

This is explicitly NOT a structural elasticity estimate -- see the
pre-registered method statement for the identification limit. It is a sign
comparison: for each window, compute the correlation between daily
delta-log(price) and delta-log(demand proxy), and compare sign/magnitude
between the calm and crisis windows.
"""
import datetime
import json
import math
import os

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "eta_d")

CALM_START, CALM_END = datetime.date(2026, 8, 17), datetime.date(2026, 11, 16)
CRISIS_START, CRISIS_END = datetime.date(2026, 11, 17), datetime.date(2026, 11, 25)

GLD_DATE_FMT = "%d-%b-%Y"
SLV_DATE_FMT = "%b %d, %Y"


def load_gld():
    with open(os.path.join(DATA_DIR, "gld_daily.json")) as f:
        rows = json.load(f)
    out = []
    for r in rows:
        try:
            d = datetime.datetime.strptime(r["date"], GLD_DATE_FMT).date()
        except ValueError:
            continue
        if r["price"] in (None, "US Holiday") or r["tonnes"] in (None, "US Holiday"):
            continue
        out.append((d, float(r["price"]), float(r["tonnes"])))
    out.sort()
    return out


def load_slv():
    with open(os.path.join(DATA_DIR, "slv_daily.json")) as f:
        rows = json.load(f)
    out = []
    for r in rows:
        try:
            d = datetime.datetime.strptime(r["date"], SLV_DATE_FMT).date()
        except ValueError:
            continue
        out.append((d, float(r["nav"]), float(r["shares_outstanding"])))
    out.sort()
    return out


def delta_logs(series, start, end):
    """series: list of (date, price, quantity) sorted by date, quantity>0.
    Returns list of (dlog_price, dlog_qty) for consecutive-day pairs with
    both dates inside [start, end]."""
    window = [row for row in series if start <= row[0] <= end]
    out = []
    for i in range(1, len(window)):
        p0, q0 = window[i - 1][1], window[i - 1][2]
        p1, q1 = window[i][1], window[i][2]
        if p0 <= 0 or p1 <= 0 or q0 <= 0 or q1 <= 0:
            continue
        out.append((math.log(p1 / p0), math.log(q1 / q0)))
    return out


def corr(pairs):
    n = len(pairs)
    if n < 2:
        return None
    xs = [p for p, _ in pairs]
    ys = [q for _, q in pairs]
    mx, my = sum(xs) / n, sum(ys) / n
    sx = sum((x - mx) ** 2 for x in xs) ** 0.5
    sy = sum((y - my) ** 2 for y in ys) ** 0.5
    if sx == 0 or sy == 0:
        return None
    cov = sum((x - mx) * (y - my) for x, y in pairs)
    return cov / (sx * sy)


def summarize(name, series, calm_s, calm_e, crisis_s, crisis_e):
    calm = delta_logs(series, calm_s, calm_e)
    crisis = delta_logs(series, crisis_s, crisis_e)
    calm_corr = corr(calm)
    crisis_corr = corr(crisis)
    print(f"=== {name} ===")
    print(f"  calm window   {calm_s}..{calm_e}: n={len(calm)} corr(dlog price, dlog qty)={calm_corr}")
    print(f"  crisis window {crisis_s}..{crisis_e}: n={len(crisis)} corr(dlog price, dlog qty)={crisis_corr}")
    if calm_corr is not None and crisis_corr is not None:
        flipped = (calm_corr < 0) != (crisis_corr < 0)
        print(f"  SIGN FLIP DETECTED: {flipped} "
              f"(calm sign {'+' if calm_corr>=0 else '-'}, crisis sign {'+' if crisis_corr>=0 else '-'})")
    print()
    return {
        "name": name,
        "calm_window": [str(calm_s), str(calm_e)],
        "crisis_window": [str(crisis_s), str(crisis_e)],
        "calm_n": len(calm), "crisis_n": len(crisis),
        "calm_corr": calm_corr, "crisis_corr": crisis_corr,
    }


def main():
    gld = load_gld()
    slv = load_slv()
    results = []
    results.append(summarize("GLD (price vs tonnes held)", gld, CALM_START, CALM_END, CRISIS_START, CRISIS_END))
    results.append(summarize("SLV (price vs shares outstanding)", slv, CALM_START, CALM_END, CRISIS_START, CRISIS_END))

    print("NOTE: correlation of daily log-returns, not a fitted elasticity.")
    print("Convention: in classical demand theory, dlog(qty)/dlog(price) < 0")
    print("is a normal downward-sloping demand curve (price falls -> qty")
    print("demanded rises, i.e. net creations). A POSITIVE correlation here")
    print("means qty moved WITH price (redemptions tracking price falls --")
    print("the Lambda<0 perverse register). Calm-regime negative + crisis-")
    print("regime positive is the sign flip the model predicts.")

    out_path = os.path.join(DATA_DIR, "eta_d_signtest_results.json")
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nWritten: {out_path}")


if __name__ == "__main__":
    main()
