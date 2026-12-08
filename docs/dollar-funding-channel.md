# The dollar-funding channel — instruments, thresholds, card mapping

**Why this channel exists.** The dollar is the one variable on the board that transmits
globally. With trillions in global dollar-denominated debt, a rising dollar *increases*
demand for dollars (debt service, margin calls, carry unwinds) — demand that rises as price
rises, the perverse register (Λ<0) applied to FX. Historically the terminal phase of extreme
dollar strength has not been a rate response but a *plumbing* response: central-bank swap
lines (2008, 2020; ~$450B drawn in March 2020) and Plaza-style coordinated intervention
(1985). The rate channel inverts last; the funding channel inverts first. This monitor
exists to see it happen in the right order.

**Run:** `python3 scripts/dollar_funding_monitor.py` — stdlib only, keyless (FRED csv via
curl transport, Yahoo chart API). FRED's edge rejects browser User-Agent strings from this
host — plain curl only.

## Instruments and thresholds (heuristics, stated 2026-12-09, calibrate with history)

| Instrument | Source | Watch | Stress | Rationale |
|---|---|---|---|---|
| DTWEXBGS broad dollar | FRED | 124.5 | 126.0 | Alex claim-1 line is 126.0 by 2027-03-31 |
| DXY | Yahoo | — | — | market-frequency companion; not a card series |
| USD/JPY | Yahoo | 155 | 160 | MoF historical intervention band ~150–160 |
| SWPT swap lines, $M | FRED | 1,000 | 10,000 | noise-level in calm times; 2020 peak ~$450B |
| SOFR − IORB | FRED | +5bp | +10bp | domestic funding pressure gauge |
| DCPF3M − DGS3MO (CP-bill) | FRED | — | +40bp | classic funding-stress spread; see inversion note |
| BAMLEMCBPIOAS (EM corp OAS) | FRED | 2.5% | 3.0% | EMBI proxy; 2020 peak >4% |
| BAMLEMHBHYCRPIOAS (EM HY OAS) | FRED | 6.0% | 8.0% | 2020 peak >10% |
| BAMLH0A0HYM2 (US HY OAS) | FRED | 4.0% | 4.5% | the domestic credit leg; card lines |
| EMB | Yahoo | — | — | market-price EM-debt proxy |

## First snapshot (2026-12-08/09 data)

DTWEXBGS **124.59** (+0.60 in a week — claim-1 direction, WATCH) · USD/JPY **160.75**
(STRESS — past the historical intervention band) · swap lines **$118M** (noise) ·
SOFR−IORB **+1bp** (calm) · CP-bill **−13bp** (inverted — see note) · EM corp OAS **1.91%**
(calm) · EM HY **4.18%** (calm) · US HY **3.63%** (calm) · EMB +0.3%/5d.

**Read:** the dollar leg is running and the yen is past its historical trigger, but no
funding-stress instrument has fired — swaps idle, domestic spreads calm, EM spreads calm.
A strong dollar *without* a funding squeeze is the current state; the monitor's job is to
catch the transition if it comes.

## The CP-bill inversion (observed oddity, recorded not explained)

DCPF3M (4.24) below DGS3MO (4.37) by 13bp. CP normally prices above bills. A negative read
can indicate bill-yield distortion (issuance/scarcity dynamics) or a CP-market quirk; we do
not have the bill-supply data pulled to distinguish. Recorded as an open question; if the
inversion persists or widens, pull Treasury bill auction data before interpreting.

## Documented gap

The JPY/USD **cross-currency basis** — the cleanest dollar-funding-stress gauge — is
Bloomberg/Refinitiv-gated. Manual proxy: the Bank of Japan's dollar funds-supplying
operations page (usage counts). If the yen leg deteriorates, that page becomes a manual
watch item.

## Card mapping

- **Alex claim 1** (dollar >126.0 by 2027-03-31): DTWEXBGS row.
- **Alex claim 7 / T8** (Japan fights the carry trade): USD/JPY row + BOJ dollar-ops manual watch.
- **Alex claim 8 / Oliver E3** (Fed reversal / printing): SWPT row is the *first* valve —
  swap-line activation precedes any rate cut in the historical sequence.
- **G7 / T1** (correlation cluster): a funding-stress firing would likely re-spike the
  cluster toward 1.0 — cross-check with the risk-toolkit monitor when readings move.
