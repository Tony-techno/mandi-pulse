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
