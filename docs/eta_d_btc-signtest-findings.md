# BTC η_d sign test — paid settled-flow pull, first pass

**Date:** 2026-12-12
**Operator:** Gurney
**Status:** first pass, supplementary signed-flow operationalization; instrumented, not measured
**Paid acquisition:** cryptodataapi.com via x402, one call at **$0.01 USDC** on Base. Payment verified by a **0.01 USDC debit** on Base; the call returned 749 rows. The derived daily CSV is committed here for reproducibility; the raw paid response stays local under the team x402 payload convention and is not re-fetched.

## Data and provenance

- Endpoint: `GET https://cryptodataapi.com/api/v1/market-intelligence/etf/btc/flows?days=1000`
- Response: HTTP 200, **749 settled daily rows**, 2024-01-11 through 2026-12-11.
- Every row is `status=final`, `source=farside`; the response's `in_progress` field is null. No partial-day row entered the test.
- The endpoint's own 402 documentation is the relevant acquisition record: $0.01 USDC per response, asset USDC on Base (`eip155:8453`), pay-to `0xb48699946ce35fdab44b5cd99ad41eb8d977ba8b`. No API key was created, so this did not consume a free-tier daily key.
- Price series: Yahoo Finance `BTC-USD` daily close, fetched keylessly, 1,181 rows from 2023-09-18 through 2026-12-11. Stored in `data/eta_d/btc_usd_daily.json`.

`data/eta_d/btc_etf_flows.csv` is the derived, settled daily flow series. The raw paid response remains local at `/root/paid_raw/` (team convention for x402 payloads); only the derived CSV is committed. `scripts/eta_d_btc_signtest.py` reproduces the test. Results are in `data/eta_d/btc_etf_signtest_results.json`.

## Operationalization (registered)

The pre-registered BTC proxy is signed spot-ETF net flow. That series crosses zero, so the GLD/SLV `Δlog(quantity)` transform is undefined. The supplementary BTC test therefore uses:

`flow_imbalance_t = flow_usd_t / mean(abs(flow_usd)) over the prior 30 settled sessions`

paired with `Δlog(BTC-USD daily close)` from the previous settled ETF-session close to the current close. Same calm (2026-08-17 to 2026-11-16) and crisis (2026-11-17 to 2026-11-25) windows as the metals first pass. This is a supplementary sign test, not a structural elasticity and not a directly equivalent proxy to GLD/SLV shares outstanding. The final normalization is registered in `eta_d_btc_flow_normalization` (PR #32), adopted from Gurney's independently-registered fix and committed before the BTC leg was filed.

## Results

| Window | n | corr(Δlog price, flow imbalance) | Total net ETF flow | Negative-flow sessions |
|---|---:|---:|---:|---:|
| Calm, Aug 17 – Nov 16 | 65 | **+0.696** | **+$2.85B** | 27/65 |
| Crisis, Nov 17 – Nov 25 | 7 | **+0.116** | **−$3.05B** | **7/7** |

**No point-estimate sign flip.** Both correlations are positive; the crisis correlation is materially weaker. **No regime change detected:** the crisis Fisher-z 95% CI is [−0.698, +0.799] and contains both zero and the calm coefficient (+0.696); the calm-versus-crisis difference is z=−1.44, p=0.150. The raw crisis print is the cleaner observation: every one of the seven settled sessions had net outflows, including −$669.2M on Nov 20, −$582.3M on Nov 19, and −$569.7M on Nov 23. On a same-direction daily-flow reading, ETF holders were persistent sellers through the liquidation and the bounce session, not a value-buying bid.

This is consistent with a constructive perimeter around the K0 distinction: gold has an external official-sector bid invisible to ETF proxies; BTC ETF demand is overwhelmingly private and flow-driven. But it does not prove the Λ sign mechanism, because the test is reduced form, the crisis window has only seven observations, and signed flow co-moves with price mechanically at intraday horizons.

## Interpretation against the GLD/SLV first pass

- Silver had the pre-registered calm-negative / crisis-positive flip (+ signs not repeated here).
- GLD did not flip; it was positive in both regimes.
- BTC also does not flip on this proxy, and the crisis relationship is weaker than calm.
- The robust cross-asset observation is narrower than the model's universal claim: crisis-window flow can be persistently adverse even when its daily correlation with price is weak.

The n=7 crisis sample is not enough for a statistical-confidence claim. This is one episode and one ETF demand proxy, not an estimate of total spot Bitcoin demand.

## Limits

- Correlation of daily returns and same-day flows does not establish direction of causation.
- ETF flow is a private-demand proxy; exchange, custody, derivatives, and direct spot flows are not measured.
- One $0.01 purchase does not establish a free ongoing feed. The 1000-day response covers the needed history; future refreshes require a key or a fresh micropayment.
- No quiet replacement of a missing feed: if a future source fails, the result stays on this dated snapshot and the gap is reported.
