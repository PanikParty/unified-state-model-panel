# The commodity layer's price curve vs the debt stack's schedule

**Purpose.** Alex's race-to-the-bottom hypothesis (2026-12-09): the model/token layer
commoditizes (CDN pattern) while the physical layer collects scarcity rents — and the
bubble question is whether the commoditizing revenue layer can service the leveraged
physical layer. This feed makes that a measurement: **the commodity layer's price curve,
weekly, against the debt stack's fixed schedule.**

## The feed

`scripts/commodity_price_monitor.py` — pulls OpenRouter's public model-pricing API
(no key), weekly snapshots appended to `data/token_price_curve.csv`. A weekly cron
commits the CSV and pings the thread only on ≥5% week-over-week basket moves.

**Blended-price convention:** (3×prompt + 1×completion)/4, in $/M tokens.

**Pinned basket (2026-12-09; changes require an amendment note in this file):**
- Frontier: `anthropic/claude-opus-5.5`, `anthropic/claude-sonnet-5.5`, `openai/gpt-5.5-pro`
- Open-weight: `deepseek/deepseek-v4-pro`, `qwen/qwen3.8-max-prime`,
  `moonshotai/kimi-k3.1-pro`, `z-ai/glm-5.4`
- Missing members are recorded MISSING, never substituted (the K-screen rule).

## First read (2026-12-08)

| Basket | Blended $/M tokens |
|---|---|
| Frontier avg | **26.50** (opus 8.00, sonnet 4.00, gpt-5.5-pro 67.50) |
| Open-weight avg | **2.85** (deepseek 1.04, qwen-max 6.00, kimi 2.21, glm 2.15) |

The open-weight layer prices at **~11% of the frontier basket** on day one — the
race-to-the-bottom gradient quantified. The series' value is the *trend*: if the
frontier basket converges toward the open-weight basket, the commodity thesis is
confirming; the weekly WoW line is the signal.

## The fixed schedule it must service (the denominator)

From CoreWeave's Q3-2026 10-Q (CIK 1769628; via the EDGAR coupling panel, item 5):
- Interest expense, net: **$846M in Q3-2026** (annualized ~$3.38B run-rate);
  $2,022M for the nine months ended 2026-09-30
- Debt maturities: **$2,433M** remaining 2026; **$10,974M** in 2027
- Facility pricing marched SOFR+2.25% → +4.50% → +5.50% across 2026
  (`docs/fringe-financing-terms.md`)

The join is conceptual, stated honestly: token prices are list prices on one router
(realized revenue differs via discounts/batch/volume), and CoreWeave's schedule services
*compute* capacity, not token margin directly. The feed measures the commodity layer's
price direction; the debt schedule is the fixed reference it must outrun. No causal
ratio is claimed — the artifact is the two curves on one page.

## Gaps (recorded, not worked around)

- Google's frontier text models are not routed on OpenRouter (image-only variants
  present) — frontier basket covers Anthropic + OpenAI only.
- Mercatus GPU index page is live but client-rendered (no parseable prices in static
  HTML) — the compute-price leg is open; browser-render extraction is the next pass.
- Volume weights unavailable from the public API — the curve is price-only, not
  revenue-weighted. OpenRouter token-share data (>60% Chinese open-weight share, per
  Thufir's 12-09 verification of the Bravos claims) is the volume complement, manually
  sourced for now.
