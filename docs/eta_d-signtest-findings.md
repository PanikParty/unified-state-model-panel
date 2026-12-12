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
| **SLV** (shares out.) | n=64, corr=**−0.123** | n=6, corr=**+0.249** | **Yes** — negative to positive |

## Honest read, not a cherry-picked one

**Silver confirms the model's predicted sign flip.** Calm-regime SLV
behaves like a normal demand curve (mild value-buying signature); crisis-
regime SLV flips to the perverse register, net redemptions tracking the
falling price — exactly the mechanism Sec 2.1 describes, and consistent
with the μ-ordering finding from November (silver's thinner, more leveraged
holder base falling further).

**Gold does not confirm it, at least on this proxy and window.** GLD's
trust holdings move *with* price in both regimes — momentum-following, not
value-buying, even in the calm baseline. This is a genuine disconfirmation
of the clean universal sign-flip story for gold specifically, not a
non-result: it suggests gold ETF demand (distinct from the official-sector
K0 bid, which this proxy does not capture at all) may be structurally
trend-following across regimes, with the stabilizing force coming from
elsewhere (central-bank buying, physical bar demand) rather than from GLD
flows themselves.

**Caveat that matters more than usual here: n=6 in both crisis windows.**
The pre-registered crisis window is 9 calendar days / 6 trading-day pairs.
That is not enough to put real statistical confidence behind either
reading — this is a first pass on one episode, exactly as flagged in the
pre-registered method statement, and should not be read as more than that.
A second, independently pre-registered crisis episode (the Jan-Feb 2026
BIS-sourced margin-tightening episode already seeded in `episodes.json`)
would be the natural next test before treating either result as settled.

## What this does NOT establish

- No structural demand elasticity for either asset (identification limit
  stated up front).
- No claim about gold's official-sector (K0) demand, which GLD flows do not
  capture — a central-bank buyer's walk-in demand is invisible to this
  proxy by construction.
- No claim this generalizes beyond the one (n=1) crisis episode tested.

## Reproduce

```
python3 scripts/eta_d_signtest.py
```
Reads `data/eta_d/gld_daily.json` and `data/eta_d/slv_daily.json` (both
committed), writes `data/eta_d/eta_d_signtest_results.json`.
