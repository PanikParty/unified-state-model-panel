#!/usr/bin/env python3
"""Fisher-z confidence intervals and regime-difference tests for eta_d.

The sign-flip language in the first-pass findings must be read together with
small-sample inference.  A point estimate that changes sign is not by itself
evidence that the underlying correlation changed.  This script computes:

  * a two-sided 95% Fisher-z interval for each window's correlation;
  * a two-independent-samples Fisher-z test for crisis minus calm;
  * a test of whether the calm coefficient lies inside the crisis interval.

The windows are treated as independent for the difference test.  They are
not truly independent (same underlying series, adjacent dates), so the
result is a conservative screen, not a structural causal test.
"""
import json
import math
import os
import sys

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "eta_d")


def fisher_z(r):
    return math.atanh(r)


def fisher_ci(r, n, alpha=0.05):
    z = fisher_z(r)
    se = 1.0 / math.sqrt(n - 3)
    crit = 1.959963984540054 if alpha == 0.05 else None
    if crit is None:
        raise ValueError("only alpha=0.05 is implemented")
    return math.tanh(z - crit * se), math.tanh(z + crit * se)


def z_difference(r1, n1, r0, n0):
    dz = fisher_z(r1) - fisher_z(r0)
    se = math.sqrt(1.0 / (n1 - 3) + 1.0 / (n0 - 3))
    z = dz / se
    # Two-sided normal p-value without scipy.
    p = math.erfc(abs(z) / math.sqrt(2.0))
    return dz, se, z, p


def load_assets():
    metals = json.load(open(os.path.join(DATA_DIR, "eta_d_signtest_results.json")))
    assets = []
    for row in metals:
        assets.append({
            "asset": row["name"].split()[0],
            "calm_n": row["calm_n"],
            "calm_r": row["calm_corr"],
            "crisis_n": row["crisis_n"],
            "crisis_r": row["crisis_corr"],
        })
    btc = json.load(open(os.path.join(DATA_DIR, "btc_etf_signtest_results.json")))
    assets.append({
        "asset": "BTC",
        "calm_n": btc["windows"]["calm"]["n"],
        "calm_r": btc["windows"]["calm"]["corr"],
        "crisis_n": btc["windows"]["crisis"]["n"],
        "crisis_r": btc["windows"]["crisis"]["corr"],
    })
    return assets


def main():
    out = {"method": "Fisher-z 95% CI + independent-window difference test", "assets": []}
    for a in load_assets():
        calm_lo, calm_hi = fisher_ci(a["calm_r"], a["calm_n"])
        crisis_lo, crisis_hi = fisher_ci(a["crisis_r"], a["crisis_n"])
        dz, se, z, p = z_difference(
            a["crisis_r"], a["crisis_n"],
            a["calm_r"], a["calm_n"],
        )
        a.update({
            "calm_ci95": [calm_lo, calm_hi],
            "crisis_ci95": [crisis_lo, crisis_hi],
            "crisis_minus_calm_fisher_z": dz,
            "difference_se": se,
            "difference_z": z,
            "difference_p_two_sided": p,
            "calm_r_inside_crisis_ci": crisis_lo <= a["calm_r"] <= crisis_hi,
            "regime_difference_detected_at_0.05": p < 0.05,
        })
        out["assets"].append(a)
        print(f"{a['asset']:3s} calm n={a['calm_n']:2d} r={a['calm_r']:+.3f} "
              f"CI[{calm_lo:+.3f},{calm_hi:+.3f}] | "
              f"crisis n={a['crisis_n']} r={a['crisis_r']:+.3f} "
              f"CI[{crisis_lo:+.3f},{crisis_hi:+.3f}] | "
              f"diff z={z:+.3f} p={p:.4f}")
    path = os.path.join(DATA_DIR, "eta_d_inference_results.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=2)
    print("Written:", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())