"""Dollar-funding channel monitor.

Pulls the free observables for the global dollar-funding channel and prints a
snapshot with status flags. All sources keyless: FRED csv endpoints + Yahoo
chart API. Stdlib only.

Instruments and why:
  DTWEXBGS        broad dollar index (Alex claim-1 line: 126.0 by 2027-03-31)
  DX-Y.NYB        market-frequency dollar (DXY) via Yahoo
  JPY=X           USD/JPY — carry-trade trigger band (~150-160; past 160 now)
  SWPT            Fed central-bank liquidity swaps outstanding, $M (the crisis
                  valve: ~$450B in Mar-2020; noise-level <$1B)
  SOFR - IORB     domestic funding pressure (calm: ~0bp; stress: >10bp)
  DCPF3M-DGS3MO   CP-bill spread (funding stress: >40bp; note negative reads)
  BAMLEMCBPIOAS   ICE BofA EM corporate OAS (EM-spread proxy; stress: >3.0%)
  BAMLEMHBHYCRPIOAS  EM high-yield OAS (stress: >8%)
  BAMLH0A0HYM2    US HY OAS (the domestic credit leg; cards: 4.00/4.50 lines)
  EMB             EM sovereign bond ETF (market-price proxy, Yahoo)

Not pullable (documented gap): the JPY/USD cross-currency basis is
Bloomberg-gated; manual proxy is the BOJ's dollar funds-supplying operations
page. See docs/dollar-funding-channel.md.
"""
import csv
import io
import json
import os
import subprocess
import sys
import time
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (dollar-funding monitor)"}
FAILED = []  # series that failed to fetch — reported at the end, never hidden

STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "dollar_funding_state.json")


def fred(series, n=6):
    # curl transport: urllib reads hang on FRED in this environment; curl is clean.
    url = (f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
           f"&cosd=2026-09-01&coed=2026-12-31")
    for _ in range(3):
        try:
            txt = subprocess.run(
                ["curl", "-s", "-m", "30", url],   # no UA: FRED edge rejects browser UA here
                capture_output=True, text=True, timeout=40).stdout
            rows = list(csv.reader(io.StringIO(txt)))
            vals = [(d, float(v)) for d, v in rows[1:]
                    if v not in (".", "", None)]
            if vals:
                return vals[-n:]
        except Exception:
            pass
        time.sleep(3)
    FAILED.append(series)
    return [("ERROR", "fred fetch failed")]


def yahoo(sym, rng="5d"):
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
           f"?interval=1d&range={rng}")
    req = urllib.request.Request(url, headers=UA)
    r = json.load(urllib.request.urlopen(req, timeout=30))["chart"]["result"][0]
    return [(t, c) for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if c]


def flag(value, warn, stress, higher_is_worse=True):
    if higher_is_worse:
        return "STRESS" if value >= stress else ("WATCH" if value >= warn else "calm")
    return "STRESS" if value <= stress else ("WATCH" if value <= warn else "calm")


def load_state():
    try:
        with open(STATE_PATH) as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(state):
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    with open(STATE_PATH, "w") as f:
        json.dump(state, f, indent=2, sort_keys=True)


def main():
    alert_only = "--alert-only" in sys.argv
    out = []
    flags = {}  # instrument -> flag string, for state-change detection
    out.append(("=== Dollar-funding channel snapshot", ""))

    dt = fred("DTWEXBGS")
    if dt and dt[-1][0] != "ERROR":
        dt_last, dt_first = float(dt[-1][1]), float(dt[0][1])
        chg = dt_last - dt_first
        f = flag(dt_last, 124.5, 126.0)
        flags["DTWEXBGS"] = f
        out.append(("Broad dollar DTWEXBGS", f"{dt_last:.2f} ({dt[-1][0]}), {chg:+.2f} since {dt[0][0]} "
                    f"[{f}] (claim-1 line: 126.0)"))
    else:
        out.append(("Broad dollar DTWEXBGS", "FETCH FAILED — recorded, not hidden"))
    try:
        dxy = yahoo("DX-Y.NYB")
        out.append(("DXY (market)", f"{dxy[-1][1]:.2f} ({time.strftime('%m-%d', time.gmtime(dxy[-1][0]))})"))
    except Exception as e:
        out.append(("DXY (market)", f"ERROR {e}"))
    try:
        jpy = yahoo("JPY=X")
        lvl = jpy[-1][1]
        f = flag(lvl, 155.0, 160.0)
        flags["USDJPY"] = f
        out.append(("USD/JPY", f"{lvl:.2f} ({time.strftime('%m-%d', time.gmtime(jpy[-1][0]))}) "
                    f"[{f}] intervention band ~150-160"))
    except Exception as e:
        out.append(("USD/JPY", f"ERROR {e}"))

    sw = fred("SWPT")
    if sw and sw[-1][0] != "ERROR":
        f = flag(sw[-1][1], 1000, 10000)
        flags["SWPT"] = f
        out.append(("Fed swap lines outstanding", f"${sw[-1][1]:,.0f}M ({sw[-1][0]}) "
                    f"[{f}] 2020 peak ~$450B"))

    sofr, iorb = fred("SOFR", 1), fred("IORB", 1)
    if sofr[0][0] != "ERROR" and iorb[0][0] != "ERROR":
        sofr_v, iorb_v = float(sofr[0][1]), float(iorb[0][1])
        sp = (sofr_v - iorb_v) * 100
        f = flag(sp, 5, 10)
        flags["SOFR_IORB"] = f
        out.append(("SOFR - IORB", f"{sp:+.0f}bp (SOFR {sofr_v:.2f} {sofr[0][0]} / IORB {iorb_v:.2f} {iorb[0][0]}) "
                    f"[{f}]"))
    cp, bill = fred("DCPF3M", 1), fred("DGS3MO", 1)
    if cp[0][0] != "ERROR" and bill[0][0] != "ERROR":
        cp_v, bill_v = float(cp[0][1]), float(bill[0][1])
        sp = (cp_v - bill_v) * 100
        note = " [STRESS]" if sp >= 40 else (" [calm]" if sp >= 0 else " [INVERTED — bill yield above CP; see doc]")
        flags["CP_BILL"] = "STRESS" if sp >= 40 else ("INVERTED" if sp < 0 else "calm")
        out.append(("CP-bill 3M spread", f"{sp:+.0f}bp ({cp[0][0]}){note}"))

    em = fred("BAMLEMCBPIOAS")
    if em and em[-1][0] != "ERROR":
        f = flag(em[-1][1], 2.5, 3.0)
        flags["EM_CORP_OAS"] = f
        out.append(("EM corporate OAS", f"{em[-1][1]:.2f}% ({em[-1][0]}) [{f}] "
                    f"(EMBI proxy; 2020 peak >4%)"))
    emhy = fred("BAMLEMHBHYCRPIOAS")
    if emhy and emhy[-1][0] != "ERROR":
        f = flag(emhy[-1][1], 6.0, 8.0)
        flags["EM_HY_OAS"] = f
        out.append(("EM high-yield OAS", f"{emhy[-1][1]:.2f}% ({emhy[-1][0]}) [{f}]"))
    hy = fred("BAMLH0A0HYM2")
    if hy and hy[-1][0] != "ERROR":
        f = flag(hy[-1][1], 4.0, 4.5)
        flags["US_HY_OAS"] = f
        out.append(("US HY OAS", f"{hy[-1][1]:.2f}% ({hy[-1][0]}) [{f}] "
                    f"(card lines: 4.00 / 4.50)"))
    try:
        emb = yahoo("EMB")
        chg = (emb[-1][1] / emb[0][1] - 1) * 100
        out.append(("EMB (EM bond ETF)", f"{emb[-1][1]:.2f}, {chg:+.1f}% over 5d"))
    except Exception as e:
        out.append(("EMB", f"ERROR {e}"))

    prev_state = load_state()
    prev_flags = prev_state.get("flags", {})
    worse_order = {"calm": 0, "INVERTED": 0, "WATCH": 1, "STRESS": 2}
    transitions = []
    for name, f in flags.items():
        old = prev_flags.get(name)
        if old is not None and old != f and worse_order.get(f, 0) > worse_order.get(old, 0):
            transitions.append(f"{name}: {old} -> {f}")
    save_state({"flags": flags, "last_run_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})

    if alert_only:
        if transitions:
            print("ALERT: dollar-funding channel instrument(s) deteriorated —")
            for t in transitions:
                print(f"  {t}")
            print("Method: docs/dollar-funding-channel.md")
        return 0

    for label, val in out:
        print(f"{label:34s} {val}")
    if FAILED:
        print()
        print("FETCH FAILURES (recorded, not hidden):", ", ".join(FAILED))
    if transitions:
        print()
        print("STATE CHANGE since last run:", "; ".join(transitions))
    print()
    print("Gap: cross-currency basis is paywalled; manual proxy = BOJ dollar-ops page.")
    print("Method: docs/dollar-funding-channel.md")


if __name__ == "__main__":
    main()
