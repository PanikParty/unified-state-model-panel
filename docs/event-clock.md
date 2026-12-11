# Event clock — pace measurement for the AI-complex sequence

**Built 2026-12-09.** Twice daily, 08:30 and 20:30 PT. Silence is the default
output; anything printed is a registered threshold that fired.

## Why this exists and what it is not

The board has four monitors that describe *levels* (credit spreads, dollar
funding, correlation, token prices). None of them measures **pace** — how fast
consecutive adverse events are arriving. On 2026-12-09 the sequence was measured
by hand: 5 events in the 126 days to 11/18, then 9 events in the 21 days after,
a mean interval compression from 25 days to 2.9 days. That result is the reason
this script exists: it should be recomputed automatically, not remembered.

It is **not** a news scraper. Deciding whether two reports describe one event or
two is a judgement call, and a naive scraper would manufacture the acceleration
it claims to measure. The counter reads a curated ledger; the script's job is
arithmetic and threshold evaluation.

## Registered thresholds

Fixed in `data/event_clock_thresholds.json` **before the first automated run**.

| Trigger | Line | Rationale |
|---|---|---|
| Event clustering | ≥3 independent negative events in trailing 14d | The observed December rate is 6 |
| Pause (falsifier) | ≥14d with no new event class | Breaks the compression claim; must be reported, not hidden |
| HY OAS | ≥4.00% | Card D5 line |
| Correlation cluster | <0.50 | G7 / D8 end-phase line |
| Cluster stress (reported) | ≥0.65 | Beginning-phase signature |
| Swap lines | ≥$1.0bn | The crisis valve engaging (current: $118M noise floor) |
| Broad dollar | ≥126.0 | Card D12 target |
| 10y breakeven | ≥2.25% | Card D7 |
| CoreWeave CDS (manual) | ≥1,400bp | Access-impairment escalation |
| Oracle CDS (manual) | <250bp | Short-thesis exit rule |

Changing any value requires an amendment below with a date and reason.

## Ledger discipline

`data/event_ledger.csv` columns: `date, class, valence, headline, primary_url,
dedupe_key, independent, added_by`.

- **Primary source only.** A YouTube video citing a Reuters story is not a new
  event; it is a re-report of an existing one. This rule is what makes event
  counts commensurable between differently-built lists.
- **`independent: false`** for anything that is a restatement, a follow-up
  report on the same underlying fact, or a derivative analysis.
- **Classes** follow `event_calendar.yaml`: Capital, Demand, Administrative,
  Resource.
- **Valence** is what the counter filters on; only `negative` counts.

## Liveness

A silent monitor and a dead monitor are indistinguishable, so every run writes:

- `data/event_clock_heartbeat.json` — last_run, status, alerts, all metrics, errors.
- `data/event_clock_runs.csv` — one row per run, permanently.

If the previous heartbeat is older than **1.5× the cadence (18h)**, the next run
prints `MISSED-RUN` with the gap in hours. A gap is therefore reported on the
next successful run rather than passing silently.

A fetch failure is recorded in `errors` and printed under the alert block — it
never silently drops a row. (FRED's edge rejects browser user-agents from this
host; the script uses plain curl, the same finding Gurney recorded on the
dollar-funding monitor.)

## Known open issue — the correlation cluster has two definitions

At build time the clock computed **0.5086** for the 20-day average pairwise
correlation across gold/silver/BTC/NASDAQ. Gurney reported **0.460** for "the
cluster," which he described as including QQQ and different pairs.

Both are honest; they are not the same instrument. This matters because G7
("cluster breaks below 0.50") resolves on this number, and 0.5086 vs 0.460 is
the difference between "not crossed" and "crossed."

**Registered method, pending amendment:** the instrument set is
gold + silver + BTC + NASDAQ Composite (`^IXIC`), 20 sessions, equal-weighted
average of the six pairwise correlations of daily returns. Any other
construction is a *variant* and must be labelled as such when quoted against
G7. This should be amended explicitly before 2027-05-26, not argued after.

## Amendments

*(none yet)*

---

## Amendment A1 — 2026-12-09 (found by the first live fire, not by review)

The verification run of the cron job failed to fetch the correlation series
(`_ssl.c:1064 handshake timed out`) and **printed only the event-clustering
alert**. The cluster threshold was never evaluated, and the run looked clean.

That is the exact failure this document claimed to have designed out. Two
defects, both fixed:

1. **No retries on the Yahoo fetch.** One transient handshake timeout silently
   dropped a registered instrument. Now three attempts with 2s/4s backoff.
2. **A blind run printed nothing.** `errors` were only emitted alongside an
   alert, so a fetch failure with no alert produced an empty message — identical
   to a genuinely quiet tick. Now any failed registered instrument emits
   `INSTRUMENT BLIND: <names> — registered threshold(s) NOT evaluated this tick`
   at the top of the alert block, and is recorded in a `blind` field in the
   heartbeat.

**Rule established:** a monitor may be silent only when it actually looked. Not
looking is a reportable event, not an absence of one.

---

## Amendment A2 — 2026-12-09 (alert fatigue; found by Thufir, confirmed by the run log)

The job fired **on every scheduled tick while a condition stayed true**, rather
than once per crossing. Run log:

```
2026-12-09T20:30:03 ALERT 1 6 events   <- fires
2026-12-10T08:30:03 ALERT 1 5 events   <- fires again, condition unchanged
2026-12-10T20:30:03 ALERT 1 5 events   <- fires again
```

Three posts, one condition. That is the exact failure mode that trains a reader
to ignore the monitor.

**Cause:** the check was `count >= 3` evaluated fresh each tick, and the alert
text embedded the count — so a rolling 14-day window ageing from 6 events to 5
also *looked* like a new message.

**Fix:** every condition now has a stable **ID** (`threshold:event_clustering`,
`pause`, `blind:<instrument>`, …). Each tick diffs the current ID set against the
previous heartbeat and speaks only on transition:

- **new** condition → printed once
- **persisting** condition → recorded in the heartbeat, not printed
- **cleared** condition → printed once as `CLEARED: <id>`

The count moving 6 → 5 is now correctly a *value* change on an already-firing
condition, not a new event. State lives in `alert_ids` / `new_this_tick` /
`cleared_this_tick` in the heartbeat.

**Verified across six consecutive runs:** migration tick silent · same condition
silent · forced new condition fires once · repeat silent · resolution prints
`CLEARED` once · silence resumes.

**Separate note on the run log:** rows before `2026-12-09T20:30` are manual tests
(including two with a truncated ledger used to exercise the pause path, which is
why `events_in_window` reads 0 and `days_since_event` reads 64). They are left in
place rather than rewritten — a clean-looking log that omits its own test runs is
worse than a messy one.
