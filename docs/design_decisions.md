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
