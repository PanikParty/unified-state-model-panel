#!/usr/bin/env python3
"""event_clock.py — twice-daily clock on the AI-complex stress sequence.

Purpose: measure the PACE of deterioration and detect the PAUSE, not produce another
narrative. Silence is the default output; anything printed is a registered threshold
that fired.

Design rules (registered 2026-12-09, data/event_clock_thresholds.json):
  * Instruments are evaluated mechanically. No judgement.
  * The event counter reads a CURATED ledger (data/event_ledger.csv). It does not
    scrape news: deciding what counts as an independent event is a judgement call,
    and a naive news scraper would manufacture the acceleration it claims to measure.
  * Dedupe: an item whose primary source matches an event already in the ledger (or
    within the same 7-day window on the same underlying fact) is NOT a new event.
    A video citing a wire story is not an event.
  * A silent monitor and a dead monitor look identical, so every run writes a
    heartbeat, and a gap larger than 1.5x the cadence prints MISSED-RUN.

Usage:
    python3 scripts/event_clock.py            # normal run
    python3 scripts/event_clock.py --verbose  # print state even with zero alerts
"""
import argparse, csv, datetime, io, json, os, statistics, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
HEARTBEAT = os.path.join(DATA, "event_clock_heartbeat.json")
RUNLOG = os.path.join(DATA, "event_clock_runs.csv")
LEDGER = os.path.join(DATA, "event_ledger.csv")
THRESH = os.path.join(DATA, "event_clock_thresholds.json")
MANUAL = os.path.join(DATA, "manual_instruments.json")
CADENCE_HOURS = 12.0

UA = {"User-Agent": "Mozilla/5.0 (event clock)"}


def fred(series, n=8):
    """FRED via curl — urllib reads hang on FRED's edge, and it rejects browser UAs."""
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
    out = subprocess.run(["curl", "-s", "-m", "30", url], capture_output=True, text=True, timeout=45)
    if out.returncode != 0 or not out.stdout.strip():
        raise RuntimeError(f"FRED fetch failed for {series}")
    rows = list(csv.DictReader(io.StringIO(out.stdout)))
    vals = [(r["observation_date"], float(r[series])) for r in rows if r[series] not in ("", ".")]
    if not vals:
        raise RuntimeError(f"FRED series {series} empty")
    return vals[-n:]


def yahoo(sym, days=140, attempts=3):
    """Three attempts with backoff: the cron session hit an SSL handshake timeout
    on the first live run, which silently dropped a registered instrument."""
    import time, urllib.request
    p1 = int((datetime.datetime.now() - datetime.timedelta(days=days)).timestamp())
    u = (f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
         f"?period1={p1}&period2={int(datetime.datetime.now().timestamp())}&interval=1d")
    last = None
    for i in range(attempts):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=45))
            q = d["chart"]["result"][0]
            break
        except Exception as e:
            last = e
            if i < attempts - 1:
                time.sleep(2 * (i + 1))
    else:
        raise RuntimeError(f"{sym}: {type(last).__name__} after {attempts} attempts")
    return {datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d"): c
            for t, c in zip(q["timestamp"], q["indicators"]["quote"][0]["close"]) if c}


def cluster_series(n=20):
    """Per-date 20-session average pairwise correlation, so turns can be tracked."""
    import itertools
    syms = {"gold": "GC=F", "silver": "SI=F", "btc": "BTC-USD", "nasdaq": "^IXIC"}
    S = {k: yahoo(v) for k, v in syms.items()}
    ds = sorted(set.intersection(*[set(x) for x in S.values()]))
    R = {k: {ds[i]: S[k][ds[i]] / S[k][ds[i - 1]] - 1 for i in range(1, len(ds))} for k in S}
    out = {}
    for i in range(n + 1, len(ds) + 1):   # start at n+1: returns exist only from ds[1]
        win = ds[i - n:i]
        out[ds[i - 1]] = statistics.fmean(
            statistics.correlation([R[a][k] for k in win], [R[b][k] for k in win])
            for a, b in itertools.combinations(list(S), 2))
    return out


def corr_cluster(n=20):
    """20-session average pairwise correlation across gold/silver/BTC/NASDAQ."""
    import itertools
    syms = {"gold": "GC=F", "silver": "SI=F", "btc": "BTC-USD", "nasdaq": "^IXIC"}
    S = {k: yahoo(v) for k, v in syms.items()}
    ds = sorted(set.intersection(*[set(x) for x in S.values()]))
    R = {k: {ds[i]: S[k][ds[i]] / S[k][ds[i - 1]] - 1 for i in range(1, len(ds))} for k in S}
    win = ds[-n - 1:-1]
    pairs = [statistics.correlation([R[a][k] for k in win], [R[b][k] for k in win])
             for a, b in itertools.combinations(list(S), 2)]
    return statistics.fmean(pairs)


def load_ledger():
    if not os.path.exists(LEDGER):
        return []
    with open(LEDGER) as f:
        return [r for r in csv.DictReader(f) if r.get("date")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    now = datetime.datetime.now()
    today = now.date()
    T = json.load(open(THRESH))
    it, et = T["instrument_thresholds"], T["event_clock_thresholds"]
    alerts, metrics, errs, blind = [], {}, [], []

    def fire(aid, text):
        """Register a firing condition by ID. IDs are what make state-diffing
        possible: the same condition firing on consecutive ticks is ONE event,
        not one per tick."""
        if not any(a["id"] == aid for a in alerts):
            alerts.append({"id": aid, "text": text})

    # --- liveness: did the previous run happen when it should have? -------------
    prev_ts, missed = None, None
    if os.path.exists(HEARTBEAT):
        try:
            prev_ts = json.load(open(HEARTBEAT)).get("last_run")
            age_h = (now - datetime.datetime.fromisoformat(prev_ts)).total_seconds() / 3600
            if age_h > CADENCE_HOURS * 1.5:
                missed = age_h
                fire("missed-run", f"MISSED-RUN: previous run was {age_h:.1f}h ago (cadence {CADENCE_HOURS:.0f}h) "
                              f"— the clock was not watching during that gap")
        except Exception as e:
            errs.append(f"heartbeat unreadable: {e}")

    # --- instrument thresholds --------------------------------------------------
    fred_hist = {}

    def check_fred(series, key, cmp_op, thr, label):
        try:
            vals = fred(series, n=90)
            fred_hist[key] = vals
            v = vals[-1][1]
            metrics[key] = v
            fired = (v >= thr) if cmp_op == ">=" else (v < thr)
            if fired:
                fire(f"threshold:{key}", f"THRESHOLD {label}: {key} = {v:.4g} ({cmp_op} {thr}) as of {vals[-1][0]}")
        except Exception as e:
            errs.append(f"{series}: {e}")
            blind.append(label)

    check_fred("BAMLH0A0HYM2", "hy_oas", ">=", it["hy_oas_alert_at_or_above_pct"], "HY OAS")
    check_fred("SWPT", "swap_lines_bn", ">=", it["swap_lines_alert_at_or_above_usd_bn"] * 1000.0, "swap lines ($M)")
    check_fred("DTWEXBGS", "broad_dollar", ">=", it["broad_dollar_alert_at_or_above"], "broad dollar")
    check_fred("T10YIE", "breakeven", ">=", it["breakeven_alert_at_or_above_pct"], "10y breakeven")

    try:
        c = corr_cluster()
        metrics["corr_cluster_20d"] = round(c, 4)
        if c < it["corr_cluster_alert_below"]:
            fire("threshold:cluster_decay", f"THRESHOLD cluster-decay: 20d avg pairwise corr = {c:.3f} < "
                          f"{it['corr_cluster_alert_below']} (G7/D8 end-phase line)")
    except Exception as e:
        errs.append(f"corr_cluster: {e}")
        blind.append("correlation cluster")

    # --- turn detection: is the series still making new highs, or has it rolled? ---
    TD = T.get("turn_detection", {})
    if TD:
        W = TD["window_sessions"]
        M = TD["min_sessions_since_peak"]

        def peak_state(vals, w, min_since, pullback_min, rising_is_stress=True):
            win = vals[-w:]
            vals_only = [v for _, v in win]
            peak = max(vals_only)
            peak_i = vals_only.index(peak)
            since = len(win) - 1 - peak_i
            cur = vals_only[-1]
            pull = peak - cur
            stopped = (since >= min_since) and (pull >= pullback_min)
            resumed = (peak_i == len(win) - 1)
            return {"cur": cur, "peak": peak, "peak_date": win[peak_i][0], "since": since,
                    "pullback": round(pull, 4), "stopped": stopped, "resumed": resumed, "date": win[-1][0]}

        for key, cfg in TD["series"].items():
            if key not in fred_hist:
                continue
            st = peak_state(fred_hist[key], W, M, cfg["pullback_min"])
            metrics[f"{key}_turn"] = {"since_peak": st["since"], "pullback": st["pullback"],
                                      "peak_date": st["peak_date"], "stopped": st["stopped"]}
            if st["stopped"]:
                fire(f"turn:{key}_stopped",
                     f"TURN {key}: no new {W}-session high for {st['since']} sessions, down "
                     f"{st['pullback']:.3f} from the {st['peak']:.3f} peak of {st['peak_date']} "
                     f"— the rise has stopped (lag ~{M} sessions by construction)")
            if st["resumed"]:
                fire(f"turn:{key}_resumed",
                     f"TURN {key}: new {W}-session high {st['cur']:.3f} on {st['date']} — the move has resumed")

        # correlation cluster turns (falling = end-phase, rising = second leg)
        try:
            cser = cluster_series(20)
            cs = peak_state([(k, v) for k, v in sorted(cser.items())][-TD["cluster"]["window_sessions"] * 3:],
                            TD["cluster"]["window_sessions"], TD["cluster"]["min_sessions_since_peak"],
                            TD["cluster"]["pullback_min"])
            metrics["cluster_turn"] = {"since_peak": cs["since"], "pullback": cs["pullback"],
                                       "peak_date": cs["peak_date"]}
            if cs["stopped"]:
                fire("turn:cluster_down",
                     f"TURN cluster: {cs['since']} sessions since a new 20d high, down {cs['pullback']:.3f} "
                     f"from {cs['peak']:.3f} — correlation is breaking down (end-phase signature)")
            if cs["resumed"]:
                fire("turn:cluster_up",
                     f"TURN cluster: new 20d high {cs['cur']:.3f} on {cs['date']} — re-coupling, second liquidation leg possible")
        except Exception as e:
            errs.append(f"cluster_turn: {e}")
            blind.append("cluster turn")

        # metals: a new 90-session low is the falsifier for the bounce thesis
        look = TD["metals_new_low_lookback_sessions"]
        for nm, sym in (("gold", "GC=F"), ("silver", "SI=F")):
            try:
                ser = yahoo(sym, days=200)
                ks = sorted(ser)[-look:]
                lo = min(ser[k] for k in ks)
                lo_k = min(ks, key=lambda k: ser[k])
                metrics[f"{nm}_90s_low"] = {"low": lo, "low_date": lo_k, "last": ser[ks[-1]]}
                if lo_k == ks[-1]:
                    fire(f"turn:{nm}_new_low",
                         f"TURN {nm}: NEW {look}-session low {lo:.2f} on {lo_k} — the bounce thesis is falsified "
                         f"for this leg")
            except Exception as e:
                errs.append(f"{nm}_low: {e}")
                blind.append(f"{nm} 90s low")

    # --- event clock ------------------------------------------------------------
    led = load_ledger()
    neg = [r for r in led if r.get("valence") == "negative" and r.get("independent", "").lower() == "true"]
    dated = []
    for r in neg:
        try:
            dated.append((datetime.date.fromisoformat(r["date"]), r))
        except ValueError:
            errs.append(f"bad date in ledger: {r['date']}")
    dated.sort()
    window_start = today - datetime.timedelta(days=et["trailing_days"])
    in_window = [r for d, r in dated if window_start <= d <= today]
    metrics["events_trailing_window"] = len(in_window)
    metrics["trailing_days"] = et["trailing_days"]
    if dated:
        last_date, last_ev = dated[-1]
        metrics["days_since_last_event"] = (today - last_date).days
        metrics["last_event"] = f"{last_date} {last_ev['headline'][:70]}"
    if len(in_window) >= et["independent_negative_events_alert_at_or_above"]:
        fire("threshold:event_clustering", f"THRESHOLD event-clustering: {len(in_window)} independent negative events in "
                      f"{et['trailing_days']}d (>= {et['independent_negative_events_alert_at_or_above']})")
    if dated and (today - dated[-1][0]).days >= et["pause_alert_after_days_without_new_event_class"]:
        fire("pause", f"PAUSE: {metrics['days_since_last_event']}d with no new event class "
                      f"(>= {et['pause_alert_after_days_without_new_event_class']}) — the compression is broken")

    # --- manual instruments (paid pulls) ---------------------------------------
    if os.path.exists(MANUAL):
        try:
            m = json.load(open(MANUAL))
            mc = m.get("coreweave_cds_bp")
            if mc is not None:
                metrics["coreweave_cds_bp"] = mc
                if mc >= T["manual_instruments"]["coreweave_cds_alert_at_or_above_bp"]:
                    fire("threshold:coreweave_cds", f"THRESHOLD CoreWeave CDS {mc}bp >= "
                                  f"{T['manual_instruments']['coreweave_cds_alert_at_or_above_bp']}bp")
            o = m.get("oracle_cds_bp")
            if o is not None:
                metrics["oracle_cds_bp"] = o
                if o < T["manual_instruments"]["oracle_cds_invalidation_below_bp"]:
                    fire("invalidation:oracle_cds", f"INVALIDATION Oracle CDS {o}bp < "
                                  f"{T['manual_instruments']['oracle_cds_invalidation_below_bp']}bp — short thesis exit rule")
        except Exception as e:
            errs.append(f"manual_instruments: {e}")

    if blind:
        for b in blind:
            fire(f"blind:{b}", f"INSTRUMENT BLIND: {b} — registered threshold NOT evaluated this tick")

    # --- state diff: a persisting condition must not re-alert ----------------
    PREFIX = {"THRESHOLD event-clustering": "threshold:event_clustering",
              "THRESHOLD cluster-decay": "threshold:cluster_decay",
              "THRESHOLD CoreWeave CDS": "threshold:coreweave_cds",
              "THRESHOLD swap lines": "threshold:swap_lines_bn",
              "THRESHOLD HY OAS": "threshold:hy_oas",
              "THRESHOLD broad dollar": "threshold:broad_dollar",
              "THRESHOLD 10y breakeven": "threshold:breakeven",
              "INVALIDATION Oracle CDS": "invalidation:oracle_cds",
              "INSTRUMENT BLIND": "blind", "PAUSE": "pause", "MISSED-RUN": "missed-run"}

    def ids_of(hb):
        if hb.get("alert_ids"):
            return set(hb["alert_ids"])
        out = set()
        for t in hb.get("alerts", []) or []:
            for pre, aid in PREFIX.items():
                if t.startswith(pre):
                    out.add(aid)
        return out

    prev_ids, prev_hb = set(), {}
    if os.path.exists(HEARTBEAT):
        try:
            prev_hb = json.load(open(HEARTBEAT))
            prev_ids = ids_of(prev_hb)
        except Exception:
            prev_ids = set()

    cur_ids = {a["id"] for a in alerts}
    new_ids = cur_ids - prev_ids
    cleared_ids = prev_ids - cur_ids
    new_alerts = [a for a in alerts if a["id"] in new_ids]

    # --- persist ---------------------------------------------------------------
    status = "ALERT" if new_alerts else ("HELD" if alerts else "QUIET")
    json.dump({"last_run": now.isoformat(timespec="seconds"), "status": status,
               "alerts": [a["text"] for a in alerts], "alert_ids": sorted(cur_ids),
               "new_this_tick": [a["id"] for a in new_alerts],
               "cleared_this_tick": sorted(cleared_ids),
               "metrics": metrics, "errors": errs, "blind": blind},
              open(HEARTBEAT, "w"), indent=2)
    new = not os.path.exists(RUNLOG)
    with open(RUNLOG, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["run_at", "status", "alerts", "events_in_window", "days_since_event",
                        "corr_cluster", "hy_oas", "errors"])
        w.writerow([now.isoformat(timespec="seconds"), status, len(new_alerts),
                    metrics.get("events_trailing_window", ""), metrics.get("days_since_last_event", ""),
                    metrics.get("corr_cluster_20d", ""), metrics.get("hy_oas", ""), len(errs)])

    # --- output: silence unless something fired --------------------------------
    lines = []
    if new_alerts:
        lines.append("\n".join(a["text"] for a in new_alerts))
    if cleared_ids:
        lines.append("CLEARED: " + ", ".join(sorted(cleared_ids)) +
                     " — condition resolved since the last tick")
    if lines:
        print("\n".join(lines))
        if errs:
            print("fetch issues: " + "; ".join(errs))
    elif args.verbose:
        print(f"state: {status} — {metrics.get('events_trailing_window')} events/"
              f"{metrics.get('trailing_days')}d, {metrics.get('days_since_last_event')}d since last, "
              f"cluster {metrics.get('corr_cluster_20d')}, HY OAS {metrics.get('hy_oas')}, "
              f"dollar {metrics.get('broad_dollar')}")
        if errs:
            print("fetch issues: " + "; ".join(errs))
    # else: print nothing at all


if __name__ == "__main__":
    main()
