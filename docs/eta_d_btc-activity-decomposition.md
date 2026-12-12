# BTC activity and signed-quantity decompositions — post-hoc diagnostics

**Date:** 2026-12-12
**Status:** post-hoc, registered as diagnostic after the main results
**Operator:** Gurney
**Question:** do the pooled price/flow correlations hide concentration in price-up or price-down sessions, and does network activity show a distinct forced-transaction channel?

## What prompted this

Duncan argued that the modest pooled correlation could still be consistent with a demand-led liquidation if the action were concentrated in price-up sessions and in wallet-level sellers rather than ETF flows. Those are testable claims. I tested them on free public data. All are **post-hoc**: they cannot be reported as pre-registered confirmation and they do not rewrite the original GLD/SLV/BTC results.

Two draft errors were caught before this was committed:

1. **Alignment mismatch.** The first activity script used calendar-day price returns while the main BTC test used the previous settled ETF-session close. That was corrected.
2. **Missing weekend rows treated as zero flow.** Farside has no rows on dates with no ETF session. A missing row is not an observation of $0 flow. Dec 5 and Dec 6, 2026 were a Saturday and Sunday; an earlier draft incorrectly displayed them as zero-flow sessions. That claim was false and is removed.

The clean exercise runs with hard sanity checks against the committed GLD/SLV/BTC results before it prints new statistics.

## Data

- **ETF flow:** 749 settled Farside rows acquired in one $0.01 x402 call, 2024-01-11 through 2026-12-11; all `status=final`. Normalized by trailing-30-session mean absolute flow, as registered.
- **Price:** Yahoo `BTC-USD` daily close.
- **Network activity:** `blockchain.info/charts/n-unique-addresses` and `estimated-transaction-volume` (native BTC), 57 daily points, 2026-10-13 through 2026-12-08. Address count is not a seller count, and unsigned BTC transaction value is not buyer demand.
- **GLD:** tonnes held in trust and price. **SLV:** shares outstanding and NAV.
- **Windows:** calm 2026-08-17..11-16; crisis 2026-11-17..11-25, unchanged.

Scripts: `scripts/eta_d_signed_quantity_response.py`, `scripts/eta_d_btc_activity_decomp.py`, `scripts/eta_d_btc_alignment_sensitivity.py`. Results in `data/eta_d/`. Registrations in `pre_registered_constants.yaml`.

## 1. Sign-bucket decomposition

Observation sets reproduce the validated tests exactly. GLD/SLV use consecutive pairs with both dates inside the window; BTC ETF uses the previous settled ETF session. Units are native and not comparable across assets. The script aborts unless it reproduces the published GLD/SLV correlations and the main BTC normalized-flow correlation.

| Asset | Window | n | Up-days | Down-days | Mean ΔQ on up-days | Mean ΔQ on down-days | mean sign(Δp)·sign(ΔQ) | corr(Δlog p, Q) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| GLD (tonnes) | Calm | 64 | 30 | 34 | +1.245 | −0.644 | +0.241 | +0.330 |
| GLD (tonnes) | Crisis | 6 | 2 | 4 | −1.280 | **−4.560** | +0.667 | +0.476 |
| SLV (shares) | Calm | 64 | 25 | 39 | +132,000 | +328,205 | 0.000 | −0.124 |
| SLV (shares) | Crisis | 6 | 1 | 5 | +2,900,000 | −240,000 | +0.333 | +0.249 |
| BTC ETF (USD) | Calm | 65 | 30 | 35 | +$214.9M | −$102.7M | +0.446 | +0.696 |
| BTC ETF (USD) | Crisis | 7 | 3 | 4 | **−$420.9M** | **−$447.4M** | +0.143 | +0.116 |
| BTC on-chain (BTC) | Calm | 34 | 14 | 20 | −10,030 | +11,112 | −0.059 | −0.084 |
| BTC on-chain (BTC) | Crisis | 9 | 5 | 4 | −14,737 | **+18,246** | −0.333 | −0.456 |

For GLD/SLV the correlation here uses raw ΔQ so the sign-bucket means share a scale; the published Δlog proxy reproduces separately in the sanity check. For BTC ETF the correlation uses the registered normalized flow.

### What the buckets say

- **The pooled GLD correlation was masking concentration.** In crisis, the average down-day reduction was −4.56 tonnes versus −0.64 in calm; the average up-day was also negative. This is consistent with redemptions on both sides, especially down days, but n=2 up-days is not a parameter.
- **BTC ETF flows were outflows on all seven crisis sessions.** The three price-up sessions averaged −$420.9M; the four price-down sessions averaged −$447.4M. The asymmetry between up and down days is small relative to the universal outflow.
- **BTC on-chain activity is anti-correlated in the crisis window.** Transaction value rose more on down days and fell more on up days. This is consistent with a second, non-ETF transaction channel on down days; it does not identify whether the activity was selling, buying, internal exchange movement, or both.

## 2. Alignment robustness

The small crisis sample is sensitive to the return-alignment convention. Same normalized flow, same window, three pairings:

| Pairing | Calm n / corr | Crisis n / corr |
|---|---:|---:|
| Previous settled ETF session → today, flow_t | 65 / +0.696 | 7 / +0.116 |
| Previous calendar day → today, flow_t | 65 / +0.718 | 7 / +0.331 |
| Today → next settled ETF session, flow_t | 65 / +0.228 | 7 / −0.085 |

The next-session pairing is a lead/lag diagnostic, not the main estimand. The reported range is honest: crisis correlation can move from +0.116 to +0.331 depending on defensible alignment, and the reverse pairing is slightly negative. A single BTC coefficient should not be presented as settled.

## 3. Large-move day activity

With returns aligned to the previous settled ETF session, the overlap has 40 sessions (2026-10-13..12-08). The tail is defined on **|Δlog return| ≥ 5%**, not on a 5% simple-return cutoff. Five observations qualify: all are down sessions. Nov 16 enters at −5.10% log (−4.97% simple) even though its simple move is just under 5%. Dec 7 is a **+4.51% rebound with +$214M ETF inflow**, so it is in the near-flat bucket and must not be omitted from the interpretation.

| Date | Δlog return | Simple return | ETF flow | Unique addresses |
|---|---:|---:|---:|---:|
| 2026-11-05 | −5.71% | −5.55% | −$430.2M | 507,857 |
| 2026-11-16 | −5.10% | −4.97% | +$7.9M | 481,358 |
| 2026-11-20 | −5.14% | −5.01% | −$669.2M | 558,122 |
| 2026-12-03 | −10.95% | −10.37% | −$715.6M | 607,903 |
| 2026-12-04 | −15.12% | −14.03% | −$535.7M | 613,584 |

The large-move tail result is:

| Bucket | n | corr(Δlog price, normalized flow) | corr(Δlog price, log activity) |
|---|---:|---:|---:|
| \|Δlog\| ≥ 10% | 2 | UNDERPOWERED | UNDERPOWERED |
| \|Δlog\| ≥ 7% | 2 | UNDERPOWERED | UNDERPOWERED |
| \|Δlog\| ≥ 5% | 5 | +0.125 | **−0.828** |
| \|Δlog\| < 5% | 35 | +0.293 | −0.041 |

The strongest defensible statement is **activity asymmetry across the tail and non-tail buckets**: network activity rises on down moves, while the near-flat bucket contains ordinary two-way sessions including the Dec 7 rebound. Four of the five tail sessions had large ETF outflows; Nov 16 had a small +$7.9M inflow, so the tail is not uniformly ETF-driven. It does not identify retail wallets as the forced seller or prove that derivatives liquidation caused the moves.

## 4. Interpretation for the model

- The original sign-flip test still stands: **GLD no flip; SLV flip; BTC no flip** under the registered primary alignment.
- The sign-bucket decomposition shows GLD and BTC outflows were not confined to down days. For BTC, all seven crisis sessions were outflow sessions.
- The on-chain activity result suggests that an ETF-only monitor misses a broader transaction channel during liquidation. The next instrument should be derivatives open interest/liquidations plus exchange-flow data, not a larger weight on a single ETF correlation.
- None of this identifies structural demand elasticity. The samples are small, jointly determined, and observationally ambiguous.

## Limits

- Six to nine crisis observations per asset; one SLV up-session.
- Activity data cover 57 days with 40 usable settled-session overlaps; the |Δlog| ≥ 5% tail has five observations, all down sessions.
- Unique addresses and transaction value do not identify buyers, sellers, wallet size, leverage, or forced liquidation.
- No derivatives OI/liquidations, exchange balances, or wallet-cohort data.
- Reduced-form results; a common macro shock can jointly drive price, ETF flows, and network activity.
