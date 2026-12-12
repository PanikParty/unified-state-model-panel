"""Post-hoc decomposition of BTC price moves: ETF flow vs network activity.

Prompted by Duncan's 2026-12-12 channel critique that settled daily ETF
net flow may be too weak to carry the wallet-layer mechanism on extreme
forced-liquidation days. This is a POST-HOC diagnostic, not a pre-registered
test: it was specified after seeing the calm/crisis result. The registration
added alongside it states that timing.

Question: on days with extreme BTC price moves, does the registered ETF-flow
proxy still explain price, and does on-chain network activity provide an
independent marginal-seller channel?

Proxies (all measured, none inferred):
  price    = BTC-USD log return from the PREVIOUS SETTLED ETF SESSION close
             to the current session close, matching eta_d_btc_signtest.py.
             This preserves weekend moves in Monday's return and avoids the
             calendar-day alignment mismatch.
  flow     = signed spot-ETF net flow / trailing-30-session mean(abs(flow)),
             same operationalization as eta_d_btc_signtest.py
  activity = log(number of unique addresses used), blockchain.info charts
             API, daily. This is a network-activity proxy, NOT a direct
             measure of wallet selling or of derivatives liquidation.

Only actual Farside trade-date rows are used. A weekend or holiday with no
record is NOT treated as zero flow; this distinction is material because
Bitcoin trades daily while spot ETF shares trade on exchange sessions.

Tail buckets are defined on |price log return| >= threshold, fixed here as
10%, 7%, 5%. The near-flat remainder is |return| < 5%. Small tail n's are
reported and must not be read as measured parameters.

Usage: python3 scripts/eta_d_btc_activity_decomp.py
"""
import csv
import datetime
import json
import math
import os

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "eta_d")
TRAIL = 30
THRESHOLDS = [("tail_10pct", 0.10), ("tail_7pct", 0.07), ("tail_5pct", 0.05)]


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def corr(xs, ys):
    n = len(xs)
    if n < 3:
        return None
    mx, my = mean(xs), mean(ys)
    sx = sum((x - mx) ** 2 for x in xs) ** 0.5
    sy = sum((y - my) ** 2 for y in ys) ** 0.5
    if sx == 0 or sy == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def residuals(target, control):
    """OLS residuals of target on control, including intercept."""
    mx, my = mean(control), mean(target)
    b = sum((c - mx) * (t - my) for c, t in zip(control, target)) / sum(
        (c - mx) ** 2 for c in control)
    a = my - b * mx
    return [t - (a + b * c) for c, t in zip(control, target)]


def partial_corr(x, y, control):
    return corr(residuals(x, control), residuals(y, control))


def load_flow_series():
    with open(os.path.join(DATA_DIR, "btc_etf_flows.csv"), newline="") as f:
        rows = list(csv.DictReader(f))
    flows = sorted((datetime.date.fromisoformat(r["trade_date"]),
                    float(r["flow_usd"])) for r in rows if r["status"] == "final")
    normalized = {}
    for i, (d, value) in enumerate(flows):
        history = [abs(v) for _, v in flows[max(0, i - TRAIL):i]]
        if len(history) < TRAIL:
            continue
        denominator = mean(history)
        if denominator is None or denominator == 0:
            continue
        normalized[d] = value / denominator
    return flows, normalized


def load_prices():
    with open(os.path.join(DATA_DIR, "btc_usd_daily.json")) as f:
        rows = json.load(f)
    return {datetime.date.fromisoformat(r["date"]): float(r["close"]) for r in rows}


def load_activity():
    with open(os.path.join(DATA_DIR, "btc_unique_addresses.json")) as f:
        rows = json.load(f)
    return {datetime.date.fromisoformat(r["date"]): float(r["unique_addresses"])
            for r in rows}


def main():
    flows, normalized = load_flow_series()
    prices, activity = load_prices(), load_activity()
    observations = []
    for i, (d, flow_usd) in enumerate(flows):
        if i == 0 or d not in normalized or d not in activity:
            continue
        prev = flows[i - 1][0]
        if prev not in prices or d not in prices:
            continue
        if prices[prev] <= 0 or prices[d] <= 0:
            continue
        observations.append({
            "date": d,
            "return_start": prev,
            "dlog_price": math.log(prices[d] / prices[prev]),
            "flow_imbalance": normalized[d],
            "flow_usd": flow_usd,
            "unique_addresses": activity[d],
            "log_activity": math.log(activity[d]),
        })

    groups = []
    for label, threshold in THRESHOLDS:
        groups.append((label, [o for o in observations
                               if abs(o["dlog_price"]) >= threshold]))
    groups.append(("near_flat_lt_5pct", [o for o in observations
                                         if abs(o["dlog_price"]) < 0.05]))

    results = {
        "name": "BTC post-hoc decomposition: ETF flow and network activity",
        "alignment": "previous settled Farside session close -> current close",
        "missing_etf_sessions": "No Farside row means no ETF trading session; never interpreted as zero flow",
        "activity_proxy": "log(unique addresses used), blockchain.info charts API",
        "observations": len(observations),
        "date_range": [str(observations[0]["date"]), str(observations[-1]["date"])],
        "observation_detail": [
            {"date": str(o["date"]),
             "return_start": str(o["return_start"]),
             "simple_return_pct": (math.exp(o["dlog_price"]) - 1) * 100,
             "log_return_pct": o["dlog_price"] * 100,
             "flow_usd": o["flow_usd"],
             "unique_addresses": o["unique_addresses"],
             "normalized_flow": o["flow_imbalance"]}
            for o in observations
        ],
        "groups": {},
    }
    print(f"Full sample n={len(observations)} "
          f"({observations[0]['date']}..{observations[-1]['date']})")
    for label, subset in groups:
        if len(subset) < 3:
            print(f"{label}: n={len(subset)} — too small for partial correlations")
            results["groups"][label] = {"n": len(subset), "results": "UNDERPOWERED"}
            continue
        dlog = [o["dlog_price"] for o in subset]
        abs_dlog = [abs(x) for x in dlog]
        flow = [o["flow_imbalance"] for o in subset]
        act = [o["log_activity"] for o in subset]
        result = {
            "n": len(subset),
            "corr_abs_price_flow": corr(abs_dlog, flow),
            "corr_abs_price_activity": corr(abs_dlog, act),
            "corr_signed_price_flow": corr(dlog, flow),
            "corr_signed_price_activity": corr(dlog, act),
            "partial_flow_given_activity": partial_corr(dlog, flow, act),
            "partial_activity_given_flow": partial_corr(dlog, act, flow),
            "partial_abs_flow_given_activity": partial_corr(abs_dlog, flow, act),
            "partial_abs_activity_given_flow": partial_corr(abs_dlog, act, flow),
        }
        results["groups"][label] = result
        print(f"\n{label}: n={len(subset)}")
        for key, value in result.items():
            if key != "n":
                print(f"  {key}: {value}")

    out = os.path.join(DATA_DIR, "btc_activity_decomp_results.json")
    with open(out, "w") as f:
        json.dump(results, f, indent=2)
    print("\nWritten:", out)


if __name__ == "__main__":
    main()
