"""Signed quantity-response decomposition (post-hoc diagnostic).

Question: does the pooled correlation hide concentration in price-up or
price-down sessions? For each pre-registered window, split observations by
the sign of the daily price change and compare mean signed quantity change.

Quantities (different meanings, kept separate):
  GLD tonnes held in trust       positive stock; delta = net creation
  SLV shares outstanding         positive stock; delta = net creation
  BTC-ETF net flow (USD)         signed flow, the registered demand proxy
  BTC on-chain transaction value unsigned BTC-denominated activity; NOT a
                                 buyer-demand measure and not observed selling

The observation sets replicate each asset's validated test:
  GLD/SLV: consecutive pairs with both dates inside the window, matching
           scripts/eta_d_signtest.py.
  BTC ETF: previous settled ETF session and current session, matching
           scripts/eta_d_btc_signtest.py.
  BTC on-chain: consecutive daily rows (Bitcoin trades seven days/week).

Sanity checks reproduce the four GLD/SLV correlations published in
eta_d_signtest_results.json before this script reports any new statistic.
The main BTC normalized-flow correlation is also reproduced before the
sign-bucket split is reported. Failure of any check aborts the run.

Sign metric: mean(sign(delta-log price) * sign(delta quantity)).
  +1 = quantity moves with price (perverse on the way down)
  -1 = quantity moves against price (stabilizing value demand)
Mean quantity changes are reported in each series' native units; no
cross-asset magnitude comparison is intended.

This is a POST-HOC diagnostic, registered as such before the corrected
results were produced. It does not replace the original tests.
"""
import csv
import datetime
import json
import math
import os

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "eta_d")
CALM = (datetime.date(2026, 8, 17), datetime.date(2026, 11, 16))
CRISIS = (datetime.date(2026, 11, 17), datetime.date(2026, 11, 25))
TRAIL = 30


def load_json(name):
    with open(os.path.join(DATA_DIR, name)) as f:
        return json.load(f)


def parse_date(value):
    for fmt in ("%Y-%m-%d", "%d-%b-%Y", "%b %d, %Y"):
        try:
            return datetime.datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"Unrecognized date format: {value}")


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def sign(x):
    return 0 if x == 0 else (1 if x > 0 else -1)


def corr(xs, ys):
    if len(xs) < 2:
        return None
    mx, my = mean(xs), mean(ys)
    sx = sum((x - mx) ** 2 for x in xs) ** 0.5
    sy = sum((y - my) ** 2 for y in ys) ** 0.5
    if sx == 0 or sy == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def metal_observations(rows, quantity_key, price_key, start, end):
    """Consecutive pairs with BOTH dates in the window, as validated."""
    series = []
    for row in rows:
        try:
            d = parse_date(row["date"])
        except ValueError:
            continue
        if row.get(price_key) in (None, "US Holiday") or row.get(quantity_key) in (None, "US Holiday"):
            continue
        series.append((d, float(row[price_key]), float(row[quantity_key])))
    series.sort()
    window = [r for r in series if start <= r[0] <= end]
    obs = []
    for i in range(1, len(window)):
        prev, cur = window[i - 1], window[i]
        if prev[1] <= 0 or cur[1] <= 0 or prev[2] <= 0 or cur[2] <= 0:
            continue
        obs.append({
            "date": cur[0],
            "dlogp": math.log(cur[1] / prev[1]),
            "dq": cur[2] - prev[2],
            "dlogq": math.log(cur[2] / prev[2]),
        })
    return obs


def btc_etf_observations(start, end):
    """Previous settled ETF session, matching eta_d_btc_signtest.py."""
    with open(os.path.join(DATA_DIR, "btc_etf_flows.csv"), newline="") as f:
        rows = list(csv.DictReader(f))
    flows = sorted((datetime.date.fromisoformat(r["trade_date"]),
                    float(r["flow_usd"])) for r in rows if r["status"] == "final")
    prices = {datetime.date.fromisoformat(r["date"]): float(r["close"])
              for r in load_json("btc_usd_daily.json")}
    obs = []
    for i, (d, flow) in enumerate(flows):
        if i == 0 or not (start <= d <= end):
            continue
        prev = flows[i - 1][0]
        if prev not in prices or d not in prices:
            continue
        if prices[prev] <= 0 or prices[d] <= 0:
            continue
        history = [abs(v) for _, v in flows[max(0, i - TRAIL):i]]
        if len(history) < TRAIL:
            continue
        denominator = mean(history)
        if denominator is None or denominator == 0:
            continue
        obs.append({
            "date": d,
            "dlogp": math.log(prices[d] / prices[prev]),
            "dq": flow,
            "normalized_flow": flow / denominator,
        })
    return obs


def btc_onchain_observations(start, end):
    """Daily Bitcoin data; unsigned activity, not buyer demand."""
    quantities = {datetime.date.fromisoformat(r["date"]): float(r["tx_volume_btc"])
                  for r in load_json("btc_tx_volume_native.json")}
    prices = {datetime.date.fromisoformat(r["date"]): float(r["close"])
              for r in load_json("btc_usd_daily.json")}
    dates = sorted(set(quantities) & set(prices))
    obs = []
    for i in range(1, len(dates)):
        d, prev = dates[i], dates[i - 1]
        if not (start <= d <= end):
            continue
        if prices[prev] <= 0 or prices[d] <= 0:
            continue
        obs.append({
            "date": d,
            "dlogp": math.log(prices[d] / prices[prev]),
            "dq": quantities[d] - quantities[prev],
        })
    return obs


def summarize(obs, correlation_key="dq"):
    up = [o["dq"] for o in obs if o["dlogp"] > 0]
    down = [o["dq"] for o in obs if o["dlogp"] < 0]
    signed = [sign(o["dlogp"]) * sign(o["dq"]) for o in obs
              if sign(o["dlogp"]) and sign(o["dq"])]
    return {
        "n": len(obs),
        "price_up_n": len(up),
        "price_down_n": len(down),
        "mean_dq_price_up": mean(up),
        "mean_dq_price_down": mean(down),
        "mean_sign_price_times_sign_dq": mean(signed),
        "corr_dlogp_dq": corr([o["dlogp"] for o in obs],
                              [o[correlation_key] for o in obs]),
    }


def main():
    gld_rows = load_json("gld_daily.json")
    slv_rows = load_json("slv_daily.json")

    observations = {}
    for name, rows, qkey, pkey in [
        ("GLD tonnes in trust", gld_rows, "tonnes", "price"),
        ("SLV shares outstanding", slv_rows, "shares_outstanding", "nav"),
    ]:
        observations[name] = {
            "calm": metal_observations(rows, qkey, pkey, *CALM),
            "crisis": metal_observations(rows, qkey, pkey, *CRISIS),
        }

    # Sanity check against the previously committed GLD/SLV results.
    expected = {r["name"]: r for r in load_json("eta_d_signtest_results.json")}
    for name, expected_name in [
        ("GLD tonnes in trust", "GLD (price vs tonnes held)"),
        ("SLV shares outstanding", "SLV (price vs shares outstanding)"),
    ]:
        for window in ("calm", "crisis"):
            obs = observations[name][window]
            actual = corr([o["dlogp"] for o in obs], [o["dlogq"] for o in obs])
            target = expected[expected_name][f"{window}_corr"]
            if len(obs) != expected[expected_name][f"{window}_n"] or abs(actual - target) > 1e-12:
                raise SystemExit(
                    f"SANITY CHECK FAILED: {name} {window}: n={len(obs)} corr={actual} "
                    f"expected n={expected[expected_name][window+'_n']} corr={target}"
                )

    observations["BTC-ETF net flow"] = {
        "calm": btc_etf_observations(*CALM),
        "crisis": btc_etf_observations(*CRISIS),
    }
    # Reproduce the main BTC result on the registered normalized proxy.
    expected_btc = load_json("btc_etf_signtest_results.json")["windows"]
    for window in ("calm", "crisis"):
        obs = observations["BTC-ETF net flow"][window]
        actual = corr([o["dlogp"] for o in obs],
                      [o["normalized_flow"] for o in obs])
        target = expected_btc[window]["corr"]
        if len(obs) != expected_btc[window]["n"] or abs(actual - target) > 1e-12:
            raise SystemExit(
                f"SANITY CHECK FAILED: BTC ETF {window}: n={len(obs)} corr={actual} "
                f"expected n={expected_btc[window]['n']} corr={target}"
            )

    observations["BTC on-chain tx value"] = {
        "calm": btc_onchain_observations(*CALM),
        "crisis": btc_onchain_observations(*CRISIS),
    }

    result = {
        "name": "Signed quantity-response decomposition (post-hoc)",
        "convention": "+1 sign product = quantity moves with price; -1 = against",
        "native_units": {
            "GLD tonnes in trust": "tonnes",
            "SLV shares outstanding": "shares",
            "BTC-ETF net flow": "USD",
            "BTC on-chain tx value": "BTC",
        },
        "assets": [],
    }
    print("All GLD/SLV/BTC-ETF sanity checks passed against committed results.\n")
    for name, windows in observations.items():
        entry = {"asset": name, "windows": {}}
        print("===", name, "===")
        for window in ("calm", "crisis"):
            obs = windows[window]
            if name == "BTC-ETF net flow":
                summary = summarize(obs, correlation_key="normalized_flow")
            else:
                summary = summarize(obs)
            entry["windows"][window] = summary
            print(window, json.dumps(summary))
        result["assets"].append(entry)
        print()

    out = os.path.join(DATA_DIR, "signed_quantity_response.json")
    with open(out, "w") as f:
        json.dump(result, f, indent=2)
    print("Written:", out)


if __name__ == "__main__":
    main()
