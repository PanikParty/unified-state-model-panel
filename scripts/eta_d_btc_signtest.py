"""BTC leg of the eta_d sign-test: signed ETF-flow operationalization.

Pre-registration: pre_registered_constants.yaml, eta_d_method_statement (2026-12-09)
fixed BTC's proxy as "aggregate spot-ETF net flow (Farside Investors convention)".
The GLD/SLV implementation used delta-log of a positive quantity; ETF flow is signed
USD and crosses zero, so delta-log is undefined. This script operationalizes the
signed-flow proxy pre-registered for BTC as:

    flow_imbalance_t = flow_usd_t / mean(abs(flow_usd)) over the trailing 30
                       settled sessions BEFORE t

paired with delta-log(BTC-USD daily close). Same calm/crisis windows as GLD/SLV.
This is an operational EXTENSION registered in the constants after the proxy
language was fixed and before this script's first result; it is supplementary,
not directly equivalent to a delta-log demand-quantity correlation.
"""
import csv
import datetime
import json
import math
import os

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "eta_d")

CALM_START, CALM_END = datetime.date(2026, 8, 17), datetime.date(2026, 11, 16)
CRISIS_START, CRISIS_END = datetime.date(2026, 11, 17), datetime.date(2026, 11, 25)
TRAIL = 30


def load_flows():
    with open(os.path.join(DATA_DIR, "btc_etf_flows.csv"), newline="") as f:
        rows = list(csv.DictReader(f))
    out = [(datetime.date.fromisoformat(r["trade_date"]), float(r["flow_usd"]))
           for r in rows if r["status"] == "final"]
    return sorted(out)


def load_prices():
    with open(os.path.join(DATA_DIR, "btc_usd_daily.json")) as f:
        rows = json.load(f)
    return {datetime.date.fromisoformat(r["date"]): float(r["close"]) for r in rows}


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
    return sum((x - mx) * (y - my) for x, y in pairs) / (sx * sy)


def window_pairs(flows, prices, start, end):
    pairs, rows = [], []
    for i, (d, f) in enumerate(flows):
        if not (start <= d <= end):
            continue
        if d not in prices or i == 0:
            continue
        dp, pp = flows[i - 1][0], prices.get(flows[i - 1][0])
        p0 = prices.get(d)
        if dp not in prices or pp is None or p0 is None or pp <= 0 or p0 <= 0:
            continue
        hist = [abs(v) for _, v in flows[:i]][-TRAIL:]
        if len(hist) < TRAIL or sum(hist) / TRAIL == 0:
            continue
        denom = sum(hist) / TRAIL
        dlogp = math.log(p0 / pp)
        imbalance = f / denom
        pairs.append((dlogp, imbalance))
        rows.append({"date": str(d), "previous_trade_date": str(dp),
                     "dlog_price": dlogp, "flow_usd": f,
                     "flow_imbalance": imbalance})
    return pairs, rows


def main():
    flows = load_flows()
    prices = load_prices()
    results = {"name": "BTC (price return vs signed ETF flow imbalance)",
               "normalization": f"flow / trailing-{TRAIL}-session mean(abs(flow))",
               "windows": {}}
    for label, s, e in [("calm", CALM_START, CALM_END),
                        ("crisis", CRISIS_START, CRISIS_END)]:
        pairs, rows = window_pairs(flows, prices, s, e)
        c = corr(pairs)
        results["windows"][label] = {"start": str(s), "end": str(e),
                                    "n": len(pairs), "corr": c,
                                    "observations": rows}
        print(f"=== BTC {label} {s}..{e}: n={len(pairs)} corr={c}")
        for r in rows:
            print(f"  {r['date']} dlog_price={r['dlog_price']:+.5f} "
                  f"flow=${r['flow_usd']/1e6:+,.1f}M imbalance={r['flow_imbalance']:+.2f}")
        print()

    out = os.path.join(DATA_DIR, "btc_etf_signtest_results.json")
    with open(out, "w") as f:
        json.dump(results, f, indent=2)
    print("Written:", out)


if __name__ == "__main__":
    main()
