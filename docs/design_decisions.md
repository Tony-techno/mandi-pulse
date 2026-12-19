# Design decisions (verified on real data)

1. Fetch one state-day per request, never page. Paging returned duplicated and
   missing rows while the row count still matched (tested 28 Nov 2026).
2. Raw layer keeps every row as received, in Parquet, under a timestamped path:
   agmarknet/state=<s>/arrival_date=<d>/extract_ts=<t>/data.parquet.
   Re-extracting a day never overwrites an earlier extract.
3. ops.extract_log records every attempt (success / empty / failed). A day is
   "done" when it has a success or empty row. Failed days are retried on re-run.
4. The source has no unique key. On most dates, 28-35% of rows share
   (district, market, commodity, variety, grade, date) in pairs, and some dates
   have none. There is no timestamp to say which row is later.
   Staging (dbt) will collapse each key to its median price and add
   n_reports, has_conflict and price_gap_pct. Extreme gaps get flagged.
5. No arrivals/quantity column exists in this source, so metrics use price
   spread, markets reporting per day, and modal-vs-min/max measures.

## Analytics layer (verified on the full 1.12M-row history)
6. The key uses commodity_code, never the name. 25 codes carry several names, mostly
   spacing variants or renames over time (code 49 had 3 names, 40 days with 2 at once).
   dim_commodity picks the latest name among names covering at least 5% of the code's rows.
7. Zero prices are missing values (30 rows), converted to NULL and flagged, never dropped.
   Extreme prices (above 500,000, 6 rows) are flagged, not removed.
8. fct_daily_prices collapses repeated reports to the median. For pairs (98% of collapsed
   keys) that equals the mean. n_reports, has_conflict, price_gap_pct and flag_large_gap
   (gap above 50%, 2,235 keys) record what happened.
9. Kutki (codes 415 and 426) stays separate: both appear in the same market on the same day
   with different prices. Nigella (424 and 445) is an open question: the codes co-occur in
   545 market-days with similar prices, so they could be one product. Not merged.
10. Open: the lowercase "kutki" rows have prices about 14x the capitalised rows (likely a
    unit or entry error). The share of rows sharing a key jumped from 0.8% (Nov 2025) to 27%
    (Dec 2025), so n_reports is not comparable across that date.

## Market identity (verified 30 Nov 2026)
11. A trailing " APMC" in market names is a rename, not a different market. Old spelling:
    26 Nov 2024 to 4 Nov 2025, new spelling from 1 Nov 2025, 3 to 35 days of overlap
    (314 markets). Only the trailing suffix is stripped: Indore(F&V) and Indore are
    different markets and stay separate.
12. 20 markets changed district label between 1 Aug and 8 Sep 2026 (for example Itarsi:
    Hoshangabad to Narmadapuram). During overlaps the same records appear under both
    labels (98-99% with identical modal prices). District is therefore not in the fact key.
    dim_market stores the latest label.
13. fct_daily_prices key: (date, market_clean, commodity_code, variety, grade).
    n_source_rows counts raw rows (conserved, tested). n_reports counts distinct price
    reports. Multi-report keys concentrate in grain APMC markets (15-33%) and are rare in
    fruit and vegetable markets (0.1-0.4%), so the cause is market-level reporting practice.
    The data has no lot id or quantity, so we can't say which of lots, revisions or double
    entry produces them.
14. Several source changes line up around 1 Nov 2025: commodity spelling changes, market
    renames, and the jump in shared-key rows. The cause is unknown.

## Series quality (checked 1 Dec 2026, 18 modelable reference series)
15. 17 of 18 series have no gap longer than 11 days without a reliable price. Cotton has a
    96-day gap (cause not yet checked).
16. 12 series are smooth (at most 5 day-to-day moves above 20%, most have none).
    Coriander (leaves), Onion, Garlic and Paddy move a lot (Coriander up to 648% in a day).
    Cause not yet established: real volatility, unit or entry mixing, or changes in which
    markets report. A fixed-panel test follows.
17. The commodity named "buttery" (code 416) has 11,160 rows in 166 markets with stable
    prices. It behaves like real data, but I could not identify the product from this data,
    so its name is unverified.

## Fixed-panel test and quality tiers (1 Dec 2026)
18. Recomputing the 18 modelable series on a fixed panel of markets (present on 40%+ of days)
    barely changed the jumpy ones: Onion 127 to 122 jumps above 20%, Garlic 70 to 74,
    Coriander 166 to 108, Paddy 70 to 39. The staples stayed smooth. So the market mix explains
    little of the volatility in Onion and Garlic. Whether that volatility is real or entry
    error cannot be settled from this data (no quantities, no lot ids, no second price
    source). We did not rebuild the metric around a panel. The 40% panel threshold was not varied.
19. Cotton's 96-day gap is seasonal (about 3 reliable days in June, none in July and August,
    in both years), not missing data.
20. dim_commodity_series carries a quality_tier from the share of consecutive-day moves above
    20%: smooth (2% or less), moderate (up to 10%), volatile (above 10%), insufficient
    (fewer than 100 day pairs). The thresholds are variables and the 2% cutoff is arbitrary
    (Green Peas is at 2.02%). The tier describes the reference series only.
    Result: 13 smooth, 1 moderate, 4 volatile among the 18 modelable series. 137 of 179
    commodities are insufficient.

## Dashboard layer (1 Dec 2026)
21. Pair-gap logic lives in the dbt model fct_market_pair_gaps (tested), not in Metabase
    questions. It reproduces the memo: 4,111 pairs, 1,359 analysed (100+ shared days),
    141 persistent (one market higher on 80%+ of days). Thresholds are dbt variables.
22. Metabase connects as metabase_ro: SELECT on the marts schema only, read-only sessions,
    no access to raw. Grants are in infra/postgres/migrations/003_readonly_grants.sql and must
    be re-run if the marts schema is ever dropped and recreated.
23. The out-of-sample persistence test is the dbt model fct_pair_gap_split (tested against
    fct_market_pair_gaps). It reproduces the scripted result: 1,033 pairs, 40 persistent
    before 1 Nov 2025, all 40 same direction after, 21 (52.5%) still persistent, median gap
    ratio 0.86, and 40 of 993 (4.0%) non-persistent pairs becoming persistent.
24. fct_pair_gap_quarterly splits each pair's gap by calendar quarter (20,638 rows, 4,111
    pairs). A reconciliation test checks that quarter days add up to common_days in
    fct_market_pair_gaps. The Dewas vs Khategaon maize series (nine quarters, gap 7.1% to
    13.6%, Dewas higher on 77% to 94% of days) matches the memo.

## Forecast backtest (7 Dec 2026)
25. Task fixed before any model was scored: the 18 modelable reference series, a 10/50/90
    range at 7 and 14 days, baselines of persistence and an empirical past-change range,
    rolling origins (about 5,600 per horizon), retraining every 30 days on rows whose
    target was already known at that date.
26. A pooled quantile gradient-boosted model on price-history features beat the empirical
    range baseline on pinball loss in 17 of 18 series at 7 days and 16 of 18 at 14 days
    (median ratio 0.97 and 0.96), which passed the pre-set rule (12 of 18 and smooth-tier
    coverage closer to 80%: 79.2 vs 75.7 and 77.2 vs 75.3). The gain is concentrated in
    the volatile series (Coriander 8.5 to 6.6, Onion 7.8 to 6.8, Paddy 4.5 to 3.9 at 7 days).
    For staples the loss is about equal (Wheat 0.5 vs 0.5).
27. Adding calendar month and market count did not help (better in 15 of 18 at 7 days and
    9 of 18 at 14 days, smooth-tier coverage 71.5 at 14 days). Not adopted.
28. Caveats: volatile-tier coverage is below 80% for the model (74.8 and 71.3, baseline
    79.0 and 80.7). Per-series coverage differences of several points are within noise
    (rough estimate, not computed). Whether the model beats a simple volatility-scaled
    range is untested.

## Volatility-scaled range vs the GBM (7 Dec 2026)
29. A range with no ML (10/50/90 percentile of past standardized 7- and 14-day changes,
    multiplied by each series' recent volatility) was tested on the same origins, blocks and
    training rows. It beat the old fixed-window baseline in 13 of 18 series at 7 days and 12 of 18
    at 14 days, with the best coverage (smooth 78.9 and 79.6, volatile 79.9 and 80.9).
30. Pre-set rule for keeping the GBM: beats the volatility-scaled range in 12+ of 18 series at
    both horizons with a median pinball ratio below 0.97. Result: 11 of 18 with ratio 0.977 at 7
    days, 12 of 18 with 0.975 at 14 days. Not met. Its volatile-tier coverage (74.8 and 71.3) is
    also below the volatility-scaled range (79.9 and 80.9). Decision: serve the volatility-scaled
    range, keep the GBM as a documented alternative. The margin is thin and the thresholds are
    my choice.
31. The GBM helps most on Coriander (pinball 8.0 to 6.6 at 7 days), Onion (7.4 to 6.8) and Paddy
    (4.2 to 3.9), with ranges that are too narrow there. Only one GBM configuration was tried and
    it was not tuned. Weather and festival features were not tested.

## Tuning the GBM (8 Dec 2026)
32. Protocol: 24 random settings plus the original were scored on origins before 8 Jun 2026.
    Selection rule: lowest summed pinball among settings with volatile-tier coverage of 77% to
    83%. None qualified, so the closest to 80% was taken (depth 2, 100 trees, learning rate 0.03,
    minimum leaf 20, l2 1.0). It was scored on the later origins (about 2,000 per horizon)
    against the original GBM and the volatility-scaled range.
33. Result: the tuned GBM beat the volatility-scaled range in 14 of 18 series at both horizons
    but failed the pre-set rule on two near misses: 7-day median ratio 0.976 (needed below 0.97)
    and 14-day volatile coverage 76.7% (needed 77% to 83%). The original GBM also failed.
    Decision unchanged: serve the volatility-scaled range. It is a near tie.
34. On the later origins the volatility-scaled range covered 81.3% and 85.6% of volatile
    outcomes at 7 and 14 days (wider than needed at 14 days). The fair next test is forward:
    record both forecasts as new prices arrive and score them on outcomes neither has seen.

## Serving (13 Dec 2026)
35. The forecaster is registered in MLflow (SQLite backend, MLflow 3's recommended local store) as
    mandi-pulse-forecaster. The first version gets the alias champion; later versions get
    candidate and are promoted by hand. The model is six fitted numbers, so the registry holds a
    JSON file, with the commit that produced it logged on the run.
36. The API answers from two files: the exported champion model and a snapshot of each series'
    latest price and volatility. It returns the price's age and a stale flag (older than 3 days),
    counts forecast dates from the price date, and flags volatile series. It runs in a 290 MB
    container as a non-root user with a read-only filesystem and a 256 MB limit. Only the three
    direct dependencies are pinned, and the base image is pinned by tag, not digest.
37. No streaming layer (Kafka or similar). The source is a daily batch API, so a stream would
    add moving parts without a use. Ingestion is daily batch with a ledger, a freshness check
    and a loader.
38. The first catch-up (29 Nov to 12 Dec) was run by hand, after the data had gone 15 days
    without refresh because no scheduler existed. Automation follows.

## Pipeline stalls (16 Dec 2026)
39. Two dbt runs (13 and 15 Dec) each sat for hours inside one statement: a table creation on
    fct_pair_gap_split (399.5 min), and two table renames (about 352 min, ending together). A
    held read transaction does block a rename (tested on purpose, 60 s lock timeout then
    failed the build). But the 13 Dec statement had no obvious lock to wait on, and both
    stalls ended close to when the laptop owner returned, so Windows sleep is suspected. The
    cause was not confirmed when this was written.
40. The runner fails any step that exceeds its time limit (15 min for dbt) and records wall
    and monotonic time. The monotonic clock may not detect sleep under WSL2, because both clocks
    run inside the VM. lock_timeout is 60 s for the pipeline role (migration 007).
41. Correction to item 39: Windows' power log shows the laptop awake during both stalls
    (13 Dec 12:07-18:46 IST and 15 Dec 09:34-15:26 IST, no sleep events overlap). Modern Standby is
    not supported by this firmware and no standby events exist. The sleep suspicion is withdrawn
    and the cause is unknown. A held read transaction would explain the 15 Dec renames, but not
    the 13 Dec table creation. With lock_timeout at 60 s, a lock wait now fails fast, so a hang
    without that error is not a lock. On a step timeout the runner records the non-idle Postgres
    sessions with their blockers and the WSL-vs-Windows clock difference.

## Forward test, pre-registered 17 Dec 2026
42. The daily job logs both methods' forecasts (ops.forecast_log, from origin 12 Dec 2026). They
    are scored against the reliable price on the target date, using the backtest's own metric
    code. The tuned GBM replaces the volatility-scaled range only if, once the scored origins
    span at least 56 days, it passes the same rule as before at both horizons: lower pinball
    loss in 12 or more of 18 series, median loss ratio below 0.97, and volatile-tier coverage of
    77% to 83%. The rule is evaluated once, not repeatedly. If it is not met, the volatility-
    scaled range stays.
43. Known asymmetry: the logged volatility-scaled rows use the registered champion (fitted 28 Nov,
    quantiles fixed), while the GBM is refit every day. That favours the GBM. A scheduled refit
    and promotion of the champion (planned) should remove it before the evaluation.
44. Alignment (17 Dec 2026), resolving item 43: the logged GBM is fit as of the champion's
    date, not refit daily, so both methods share training data and change together when the
    champion is promoted (the backtest refit both every 30 days). GBM rows logged for origins
    12 to 16 Dec used a daily refit and are excluded from the rule: only origins from 17 Dec
    count (RULE_FROM_ORIGIN). Earliest verdict is about late February 2027 (my estimate).
45. Monitor levels (provisional, from history): warn above 30% outside the fitted range, alert
    above 38% or below 8% (20% expected). On 24 months of history (mostly in-sample) these would
    have fired in 4 of 48 month-horizon cells. Left unchanged.

## Stalls, evidence so far (19 Dec 2026)
46. Four stalls, all in the models that join each market pair to itself: fct_pair_gap_split (13 Dec,
    399 min), fct_market_pair_gaps and fct_pair_gap_quarterly (18 Dec, 5 h, active with no wait
    event, about one core each), and fct_pair_gap_split again (19 Dec, cancelled at 10 min by the
    new statement_timeout). The 15 Dec two-table rename wait is unexplained and may be a
    consequence of an orphaned 14 Dec query (untested). Ruled out for the cases examined: sleep (Windows
    power log), clock drift (0 s), memory pressure, power mode, and a lock wait (blocked_by empty).
    Missing statistics slowed the query from 9 s to 53 s on a copy but no run reproduced hours. Cause unknown.
47. Containment: the three pair models and their tests moved out of the daily build into a last
    non-fatal step (dbt_pairs, 5 min limit). statement_timeout = 10 min for the pipeline role
    (migration 009). On any step timeout the runner cancels leftover dbt statements in Postgres.
    The wrapper skips a start if a run succeeded in the last 6 hours, and waits up to 3 min
    for Docker. Wake, logon and 09:00 triggers are registered; the wake trigger is untested.
