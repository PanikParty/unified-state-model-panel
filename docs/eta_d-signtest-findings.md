# η_d sign-flip test — first pass (roadmap item 1)

**Method pre-registered 2026-12-09** in `pre_registered_constants.yaml`
(`eta_d_calm_window`, `eta_d_crisis_window`, `eta_d_method_statement`)
**before** any data below was pulled. Windows were fixed by calendar
adjacency to the measured Nov-20 liquidation low, not chosen after looking
at which window produces the cleanest result.

## What this tests

Sec 2.1/2.3's claim that Λ flips sign between regimes: in a calm regime,
demand should rise as price falls (value buying, Λ>0, stabilizing); in a
forced-liquidation regime, demand should fall as price falls too
(momentum/forced selling, Λ<0, self-reinforcing). This is a **sign
comparison across two windows**, not an estimate of a structural elasticity
— the crisis window's price and quantity are jointly determined by the same
liquidation event, so a single-window regression there would be close to
tautological. See the pre-registered method statement for the full
identification-limit disclosure.

## Data

- **GLD**: daily price + tonnes of gold held in the trust, 2004-11-18
  through 2026-12-10, pulled from SPDR's own public historical-archive API
  (`api.spdrgoldshares.com/api/v1/historical-archive?product=gld`, no key,
  XLSX format). 5,549 trading-day rows.
- **SLV**: daily NAV + shares outstanding, 2006-04-21 through 2026-12-11,
  pulled from BlackRock's public fund-document API for the iShares Silver
  Trust (`get-fund-document` endpoint, no key, legacy SpreadsheetML XML
  format). 5,195 rows.
- Demand proxy = net creation/redemption of the physical-backed trust
  (tonnes held for GLD, shares outstanding for SLV) — the cleanest free
  observable for investor demand that is not itself just a restatement of
  price.

## Results

Correlation of daily (Δlog price, Δlog demand-proxy quantity) pairs within
each pre-registered window. Convention: a **negative** correlation is the
normal downward-sloping demand curve (price falls, quantity demanded rises
— net creations). A **positive** correlation means the proxy moved *with*
price (redemptions tracking a falling price — the Λ<0 perverse register).

| | Calm window (2026-08-17 to 11-16) | Crisis window (2026-11-17 to 11-25) | Sign flip? |
|---|---|---|---|
| **GLD** (tonnes) | n=64, corr=**+0.333** | n=6, corr=**+0.474** | **No** — both positive |
| **SLV** (shares out.) | n=64, corr=**−0.123** | n=6, corr=**+0.249** | **Point-estimate flip; regime difference not detected** |

## Inference correction (2026-12-12)

The original wording below called silver a confirmation. That was an
overstatement of a point-estimate sign change. Fisher-z 95% intervals on the
committed correlations are:

| Asset | Calm r [95% CI] | Crisis r [95% CI] | Crisis − calm z-test |
|---|---|---|---|
| GLD | n=64, +0.333 [+0.095, +0.535] | n=6, +0.474 [−0.549, +0.928] | z=+0.29, p=0.776 |
| SLV | n=64, −0.123 [−0.358, +0.126] | n=6, +0.249 [−0.705, +0.882] | z=+0.64, p=0.522 |
| BTC | n=65, +0.696 [+0.545, +0.804] | n=7, +0.116 [−0.698, +0.799] | z=−1.44, p=0.150 |

Every crisis interval contains zero, and every crisis interval contains
the corresponding calm point estimate. No regime change is detected at
0.05 in any asset. This is not evidence that the model is false either;
the test is underpowered, and these are reduced-form correlations. The
correct status is **instrumented, not measured**. The CI script is
`scripts/eta_d_inference.py`; results are
`data/eta_d/eta_d_inference_results.json`.

## Two-episode scoreboard (read this before the details)

| Asset | Acute Nov episode | Broad Jan–Feb episode | Stable direction? |
|---|---|---|---|
| GLD | +0.333 calm → +0.474 crisis; p=0.776 | +0.323 calm → +0.039 episode; p=0.204 | No detected difference in either |
| SLV | −0.123 calm → +0.249 crisis; p=0.522 | +0.153 calm → **−0.422 episode**; **p=0.0097** | Opposite signs across episodes |
| BTC | +0.696 calm → +0.116 crisis; p=0.150 | +0.424 calm → +0.388 episode; p=0.853 | Positive in both, no difference |

The broad Jan–Feb test uses the BIS-backed episode range already seeded in
`episodes.json` and the prior 90-calendar-day calm window. It is not an exact
match for November's acute 2-day/3-day bracket; it is a distinct robustness
test with 30–31 observations per asset. Silver's episode interval is
[−0.679, −0.072], so that episode's negative direction is itself
statistically distinguishable from zero. But it is the **opposite** sign
from November's positive +0.249 point estimate. Two episodes therefore do
not establish a stable regime-flip direction. The honest result is
**direction unstable across these window definitions, mechanism not
measured**, not “silver confirms.” The broad episode is not a clean
contradiction of the acute test because the two windows estimate different
things; it is evidence against generalizing the acute point estimate.

## Honest read, not a cherry-picked one

**Silver's point estimate flips in the direction the model predicts in the
acute November window**, but that move is not distinguishable from zero. In
the broader Jan–Feb episode the estimate is negative and the calm-to-
episode difference is detected, in the opposite direction. That kills any
“one asset confirmed the model” summary. It is evidence that the measured
relationship is window- and mechanism-dependent.

## What this does NOT establish

- No structural demand elasticity for either asset (identification limit
  stated up front).
- No claim about gold's official-sector (K0) demand, which GLD flows do not
  capture — a central-bank buyer's walk-in demand is invisible to this
  proxy by construction.
- No claim this generalizes beyond the two episodes tested. The second
  episode has more observations (30–31) but is a broader window, not an
  exact replication of the acute November bracket.
- No claimed confirmation of a regime change. The point-estimate sign
  comparison is reported, but no acute-window calm-versus-crisis difference
  clears 0.05; the broad-episode SLV difference is detected in the opposite
  direction.

## What would add power

Duncan's proposed next step is directionally correct, with two caveats.
First, n≈30–50 is a single-correlation precision calculation, not a
regime-difference calculation: a ±0.25 CI half-width around r≈0.25 needs
about n=50, while an independently-windowed difference test needs roughly
66 observations per window to detect a Fisher-z difference of 0.5 at 80%
power, and ~113 per window for the SLV-sized difference of 0.378.

Second, selecting sessions by |Δlog price| ≥ 3% conditions on the outcome
and changes the estimand from a time-window regime comparison to a
move-size-conditioned comparison. It is a defensible separate test, not a
quiet expansion of the registered window. It must be pre-registered and
reported as such. Pooling the independently pre-registered Jan–Feb 2026
episode is preferable because it preserves the window definition.

## Second-episode registration correction

The second test's first drafted anchor used an unsupported exact trough and
price levels, and the first attempted BIS fetch landed on the wrong article.
Those claims were not used. The final registration uses only the full
BIS-backed episode range already committed in `episodes.json`
(2026-01-14..2026-02-28), with the preceding 90 calendar days as calm
(2025-10-16..2026-01-13). The protocol was written to the working tree before
the second-episode correlations were computed, but it was committed with
the results rather than committed before computation. Treat it as
post-hoc robustness relative to the original claim, not independent
confirmatory replication. BIS's actual article is
`https://www.bis.org/publications/qr-202603/boom-and-bust-recent-silver-and-gold-rush-role-leveraged-retail-investors`;
it reports a roughly 30% one-day silver fall in late January 2026 and
describes leveraged-ETF/margin amplification. The exact trough date is not
used in the broad-window test.

## Reproduce

```
python3 scripts/eta_d_signtest.py
python3 scripts/eta_d_inference.py
python3 scripts/eta_d_janfeb_episode.py
```
Reads `data/eta_d/gld_daily.json` and `data/eta_d/slv_daily.json` (both
committed), writes `data/eta_d/eta_d_signtest_results.json`.
