"""BTC ETF flow alignment sensitivity — post-hoc robustness diagnostic.

Trigger: while reproducing the signed-quantity decomposition, the BTC crisis
correlation changed from +0.116 to +0.241 depending on whether the price
return ended on the previous settled ETF session or the previous calendar
day. The GLD/SLV results reproduced exactly; the BTC result did not.

This script preserves the original same-session test and computes two
alternative alignments:

  A settled_session   return previous-settled-ETF-session -> today, flow_t
  B calendar_day      return previous-calendar-day -> today, flow_t
  C next_session      return today -> next-settled-ETF-session, flow_t
                       (a timing/lead-lag check; NOT the main estimand)

All three use the registered normalization (trailing-30-session mean absolute
flow) and the same windows. The purpose is to determine whether the crisis
sign and magnitude are robust to observation alignment. The test is post hoc
and was registered before the lead/lag result was computed. No alternative
is selected because it confirms or rejects the model; all are reported.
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


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def corr(xs, ys):
    if len(xs) < 2:
        return None
    mx, my = mean(xs), mean(ys)
    sx = sum((x - mx) ** 2 for x in xs) ** 0.5
    sy = sum((y - my) ** 2 for y in ys) ** 0.5
    if sx == 0 or sy == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def main():
    with open(os.path.join(DATA_DIR, "btc_etf_flows.csv"), newline="") as f:
        rows = list(csv.DictReader(f))
    flows = sorted((datetime.date.fromisoformat(r["trade_date"]),
                    float(r["flow_usd"])) for r in rows if r["status"] == "final")
    prices = {datetime.date.fromisoformat(r["date"]): float(r["close"])
              for r in load_json("btc_usd_daily.json")}

    normalized = {}
    for i, (d, flow) in enumerate(flows):
        history = [abs(v) for _, v in flows[max(0, i - TRAIL):i]]
        denominator = mean(history)
        if len(history) < TRAIL or denominator is None or denominator == 0:
            continue
        normalized[d] = flow / denominator

    def return_between(start, end):
        if start not in prices or end not in prices:
            return None
        if prices[start] <= 0 or prices[end] <= 0:
            return None
        return math.log(prices[end] / prices[start])

    variants = {key: {} for key in ("settled_session", "calendar_day", "next_session")}
    for label, (start, end) in (("calm", CALM), ("crisis", CRISIS)):
        for key in variants:
            variants[key][label] = []
        for i, (d, flow) in enumerate(flows):
            if not (start <= d <= end) or d not in normalized:
                continue

            prev_etf = flows[i - 1][0] if i > 0 else None
            next_etf = flows[i + 1][0] if i + 1 < len(flows) else None
            prev_calendar = max([p for p in prices if p < d], default=None)

            pair_specs = {
                "settled_session": (prev_etf, d),
                "calendar_day": (prev_calendar, d),
                "next_session": (d, next_etf),
            }
            for key, (p0, p1) in pair_specs.items():
                if p0 is None or p1 is None:
                    continue
                dlogp = return_between(p0, p1)
                if dlogp is None:
                    continue
                variants[key][label].append({
                    "date": d,
                    "return_start": p0,
                    "return_end": p1,
                    "dlogp": dlogp,
                    "normalized_flow": normalized[d],
                })

    result = {"name": "BTC ETF alignment sensitivity (post-hoc)",
              "windows": {}}
    print("BTC ETF alignment sensitivity (post-hoc)")
    print("Same normalized flow, different return/ordering conventions.\n")
    for label in ("calm", "crisis"):
        print(f"=== {label} ===")
        result["windows"][label] = {}
        for key in ("settled_session", "calendar_day", "next_session"):
            obs = variants[key][label]
            c = corr([o["dlogp"] for o in obs],
                     [o["normalized_flow"] for o in obs])
            result["windows"][label][key] = {
                "n": len(obs), "corr": c,
                "observations": [
                    {**o, "date": str(o["date"]),
                     "return_start": str(o["return_start"]),
                     "return_end": str(o["return_end"])}
                    for o in obs
                ],
            }
            print(f"  {key:18s} n={len(obs):3d} corr={c}")
        print()

    out = os.path.join(DATA_DIR, "btc_etf_alignment_sensitivity.json")
    with open(out, "w") as f:
        json.dump(result, f, indent=2)
    print("Written:", out)


if __name__ == "__main__":
    main()
