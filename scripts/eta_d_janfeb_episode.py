#!/usr/bin/env python3
"""Second-episode robustness test for roadmap item 1.

Pre-registration: pre_registered_constants.yaml,
`eta_d_janfeb_episode_second_test`.

Tests the full BIS-backed episode range 2026-01-14..2026-02-28 against the
prior 90-calendar-day calm window 2025-10-16..2026-01-13.  This is a broad
episode-window robustness test, not an exact replication of the November
2-day-lead-in/3-day-lag-out acute-liquidation design.

Demand proxies are unchanged:
  GLD: tonnes held
  SLV: shares outstanding
  BTC: signed ETF flow / trailing-30-session mean(abs(flow))

Reports point correlations and Fisher-z inference.  A point-estimate sign
flip is not a detected regime change unless the calm-versus-episode
difference clears the inference screen.
"""
import datetime
import json
import math
import os

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "eta_d")
CALM_START, CALM_END = datetime.date(2025, 10, 16), datetime.date(2026, 1, 13)
EPISODE_START, EPISODE_END = datetime.date(2026, 1, 14), datetime.date(2026, 2, 28)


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


def fisher_ci(r, n):
    z = math.atanh(r)
    se = 1.0 / math.sqrt(n - 3)
    return math.tanh(z - 1.959963984540054 * se), math.tanh(z + 1.959963984540054 * se)


def difference_test(r1, n1, r0, n0):
    dz = math.atanh(r1) - math.atanh(r0)
    se = math.sqrt(1.0 / (n1 - 3) + 1.0 / (n0 - 3))
    z = dz / se
    p = math.erfc(abs(z) / math.sqrt(2.0))
    return dz, z, p


def load_gl():
    out = []
    for r in json.load(open(os.path.join(DATA_DIR, "gld_daily.json"))):
        try:
            d = datetime.datetime.strptime(r["date"], "%d-%b-%Y").date()
        except ValueError:
            continue
        if r["price"] in (None, "US Holiday") or r["tonnes"] in (None, "US Holiday"):
            continue
        out.append((d, float(r["price"]), float(r["tonnes"])))
    return sorted(out)


def load_slv():
    out = []
    for r in json.load(open(os.path.join(DATA_DIR, "slv_daily.json"))):
        try:
            d = datetime.datetime.strptime(r["date"], "%b %d, %Y").date()
        except ValueError:
            continue
        out.append((d, float(r["nav"]), float(r["shares_outstanding"])))
    return sorted(out)


def delta_log_pairs(series, start, end):
    window = [row for row in series if start <= row[0] <= end]
    out = []
    for prev, cur in zip(window, window[1:]):
        p0, q0 = prev[1], prev[2]
        p1, q1 = cur[1], cur[2]
        if min(p0, p1, q0, q1) <= 0:
            continue
        out.append((math.log(p1 / p0), math.log(q1 / q0)))
    return out


def load_btc():
    flows = []
    import csv
    with open(os.path.join(DATA_DIR, "btc_etf_flows.csv"), newline="") as f:
        for r in csv.DictReader(f):
            if r["status"] == "final":
                flows.append((datetime.date.fromisoformat(r["trade_date"]), float(r["flow_usd"])))
    flows.sort()
    prices = {datetime.date.fromisoformat(r["date"]): float(r["close"])
              for r in json.load(open(os.path.join(DATA_DIR, "btc_usd_daily.json")))}
    out = []
    for i, (d, flow) in enumerate(flows):
        if i == 0 or flows[i - 1][0] not in prices or d not in prices:
            continue
        hist = [abs(v) for _, v in flows[max(0, i - 30):i]]
        if len(hist) < 30 or sum(hist) / len(hist) == 0:
            continue
        denom = sum(hist) / len(hist)
        p0, p1 = prices[flows[i - 1][0]], prices[d]
        if p0 <= 0 or p1 <= 0:
            continue
        out.append((d, math.log(p1 / p0), flow / denom))
    return out


def btc_pairs(rows, start, end):
    return [(dp, q) for d, dp, q in rows if start <= d <= end]


def summarize(name, calm, episode):
    nc, ne = len(calm), len(episode)
    rc, re = corr(calm), corr(episode)
    if rc is None or re is None:
        raise ValueError(f"{name}: correlation undefined (calm n={nc}, episode n={ne})")
    if min(nc, ne) <= 3:
        raise ValueError(f"{name}: Fisher-z CI undefined for n<=3 (calm n={nc}, episode n={ne})")
    clo, chi = fisher_ci(rc, nc)
    elo, ehi = fisher_ci(re, ne)
    dz, z, p = difference_test(re, ne, rc, nc)
    print(f"=== {name} ===")
    print(f"  calm   n={nc:3d} r={rc:+.3f} Fisher95[{clo:+.3f},{chi:+.3f}] {CALM_START}..{CALM_END}")
    print(f"  episode n={ne:2d} r={re:+.3f} Fisher95[{elo:+.3f},{ehi:+.3f}] {EPISODE_START}..{EPISODE_END}")
    print(f"  episode-minus-calm z={z:+.3f} p={p:.4f}")
    return {
        "name": name,
        "calm_window": [str(CALM_START), str(CALM_END)],
        "episode_window": [str(EPISODE_START), str(EPISODE_END)],
        "calm_n": nc, "episode_n": ne,
        "calm_corr": rc, "episode_corr": re,
        "calm_ci95": [clo, chi],
        "episode_ci95": [elo, ehi],
        "episode_minus_calm_z": z,
        "episode_minus_calm_p": p,
        "calm_r_inside_episode_ci": elo <= rc <= ehi,
        "episode_difference_detected_at_0.05": p < 0.05,
        "point_estimate_sign_flip": (rc < 0) != (re < 0),
    }


def main():
    results = []
    results.append(summarize(
        "GLD", delta_log_pairs(load_gl(), CALM_START, CALM_END),
        delta_log_pairs(load_gl(), EPISODE_START, EPISODE_END)))
    results.append(summarize(
        "SLV", delta_log_pairs(load_slv(), CALM_START, CALM_END),
        delta_log_pairs(load_slv(), EPISODE_START, EPISODE_END)))
    btc = load_btc()
    results.append(summarize(
        "BTC", btc_pairs(btc, CALM_START, CALM_END),
        btc_pairs(btc, EPISODE_START, EPISODE_END)))
    out = os.path.join(DATA_DIR, "eta_d_janfeb_episode_results.json")
    with open(out, "w") as f:
        json.dump({
            "name": "Second-episode robustness test (BIS Jan-Feb 2026 episode)",
            "calm_window": [str(CALM_START), str(CALM_END)],
            "episode_window": [str(EPISODE_START), str(EPISODE_END)],
            "assets": results,
        }, f, indent=2)
    print("Written:", out)


if __name__ == "__main__":
    main()