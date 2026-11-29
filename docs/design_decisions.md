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
