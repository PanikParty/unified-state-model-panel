"""Commodity-layer price monitor — the race-to-the-bottom feed.

Tracks per-token API prices for a FIXED basket of models on OpenRouter
(https://openrouter.ai/api/v1/models — no key, live-verified 2026-12-09),
weekly snapshots appended to data/token_price_curve.csv.

Basket is pinned at build time (2026-12-09). Adding/removing/renaming members
requires an amendment note in docs/commodity-layer-race.md — the series is
worthless if the composition drifts silently. Missing members are recorded
MISSING, never substituted (the K-screen rule).

Blended price convention: (3*prompt + 1*completion)/4, reported in $/M tokens.

Debt-stack reference (the fixed schedule the commodity curve must service),
from CoreWeave's Q3-2026 10-Q (CIK 1769628, via the EDGAR coupling panel):
  interest expense, net: $846M in Q3-2026 (annualized ~$3.38B);
  $2,022M nine months ended 2026-09-30;
  debt maturities: $2,433M remaining 2026, $10,974M in 2027.
"""
import csv
import json
import os
import subprocess
import sys
import time
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (commodity price monitor)"}
OUT_CSV = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "data", "token_price_curve.csv")

FRONTIER = ["anthropic/claude-opus-5.5", "anthropic/claude-sonnet-5.5",
            "openai/gpt-5.5-pro"]
OPEN_WEIGHT = ["deepseek/deepseek-v4-pro", "qwen/qwen3.8-max-prime",
               "moonshotai/kimi-k3.1-pro", "z-ai/glm-5.4"]
# Coverage note: Google's frontier text models are not routed on OpenRouter
# (image-only variants present). Recorded as a gap, not substituted.

DEBT_REF = ("CoreWeave 10-Q Q3-26: interest $846M/qtr (~$3.38B/yr run-rate); "
            "maturities $2,433M rest-2026, $10,974M 2027")


def blended(pricing):
    p = float(pricing.get("prompt", 0)) * 1e6
    c = float(pricing.get("completion", 0)) * 1e6
    return (3 * p + c) / 4


def main():
    req = urllib.request.Request("https://openrouter.ai/api/v1/models", headers=UA)
    data = json.load(urllib.request.urlopen(req, timeout=40))["data"]
    prices = {m["id"]: m.get("pricing", {}) for m in data}

    today = time.strftime("%Y-%m-%d")
    rows, missing = [], []
    for group, members in [("frontier", FRONTIER), ("open_weight", OPEN_WEIGHT)]:
        vals = []
        for mid in members:
            if mid in prices and prices[mid].get("prompt"):
                b = blended(prices[mid])
                vals.append(b)
                rows.append((today, group, mid, f"{b:.4f}"))
            else:
                missing.append(mid)
                rows.append((today, group, mid, "MISSING"))
        if vals:
            rows.append((today, group, "__BASKET_AVG__",
                         f"{sum(vals)/len(vals):.4f}"))

    exists = os.path.exists(OUT_CSV)
    already_today = False
    if exists:
        with open(OUT_CSV) as f:
            already_today = any(line.startswith(today + ",") for line in f)
    if not already_today:
        with open(OUT_CSV, "a", newline="") as f:
            w = csv.writer(f)
            if not exists:
                w.writerow(["date", "group", "model", "blended_usd_per_mtok"])
            w.writerows(rows)

    alert_only = "--alert-only" in sys.argv
    if not alert_only:
        print(f"Commodity-layer snapshot {today}")
    for r in rows:
        if not alert_only:
            print(f"  {r[1]:12s} {r[2]:32s} {r[3]}")
    if missing and not alert_only:
        print("  MISSING (recorded, not substituted):", ", ".join(missing))
    if not alert_only:
        print(f"Debt-stack reference: {DEBT_REF}")

    # WoW basket moves; in --alert-only mode ONLY >=5% moves reach stdout
    # (empty stdout = silent week, for the cron watchdog)
    if exists:
        import collections
        hist = collections.defaultdict(dict)
        with open(OUT_CSV) as f:
            rdr = csv.reader(f)
            next(rdr, None)  # header
            for dte, grp, mid, val in rdr:
                if mid == "__BASKET_AVG__" and val != "MISSING":
                    hist[grp][dte] = float(val)
        for grp, series in hist.items():
            dates = sorted(series)
            if len(dates) >= 2 and dates[-1] == today:
                prev, cur = series[dates[-2]], series[dates[-1]]
                chg = (cur / prev - 1) * 100 if prev else 0.0
                if not alert_only:
                    print(f"  WoW {grp}: {prev:.4f} -> {cur:.4f} ({chg:+.1f}%)")
                if abs(chg) >= 5:
                    print(f"ALERT: {grp} token basket moved {chg:+.1f}% WoW "
                          f"({prev:.2f} -> {cur:.2f} $/Mtok) — race-to-the-bottom signal")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
