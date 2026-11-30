\echo '=== A1: market names differing only by an APMC suffix'
CREATE TEMP VIEW mdays AS
SELECT market, btrim(regexp_replace(market, '\s*APMC\s*$', '', 'i')) AS base, arrival_date
FROM staging.stg_agmarknet_prices GROUP BY 1, 2, 3;

CREATE TEMP VIEW multi AS SELECT base FROM mdays GROUP BY base HAVING count(DISTINCT market) > 1;

SELECT (SELECT count(DISTINCT market) FROM mdays) AS raw_market_names,
       (SELECT count(DISTINCT base) FROM mdays) AS names_without_apmc_suffix,
       (SELECT count(*) FROM multi) AS base_names_with_2plus_spellings;

\echo '=== A2: date ranges of each spelling (6 biggest cases)'
WITH top AS (
    SELECT base, count(*) AS d FROM mdays JOIN multi USING (base) GROUP BY base ORDER BY d DESC LIMIT 6
)
SELECT m.base, m.market AS spelling, min(m.arrival_date) AS first_day, max(m.arrival_date) AS last_day, count(*) AS days
FROM mdays m JOIN top USING (base)
GROUP BY m.base, m.market ORDER BY m.base, first_day;

\echo '=== A3: days a base name reported under both spellings at once'
SELECT count(*) AS base_days_under_both_spellings
FROM (SELECT base, arrival_date FROM mdays JOIN multi USING (base) GROUP BY 1, 2 HAVING count(DISTINCT market) > 1) t;

\echo '=== B1: markets under several districts, and when'
CREATE TEMP VIEW mdist AS
SELECT market, district, arrival_date FROM staging.stg_agmarknet_prices GROUP BY 1, 2, 3;

WITH multi_d AS (SELECT market FROM mdist GROUP BY market HAVING count(DISTINCT district) > 1),
top AS (SELECT market, count(*) AS d FROM mdist JOIN multi_d USING (market) GROUP BY market ORDER BY d DESC LIMIT 6)
SELECT market, district, min(arrival_date) AS first_day, max(arrival_date) AS last_day, count(*) AS days
FROM mdist JOIN top USING (market) GROUP BY market, district ORDER BY market, first_day;

\echo '=== B2: market-days reported under two districts at once'
SELECT count(*) AS market_days_under_both_districts
FROM (SELECT market, arrival_date FROM mdist GROUP BY 1, 2 HAVING count(DISTINCT district) > 1) t;

\echo '=== C1: share of keys with 2+ reports, by commodity (10 most common)'
SELECT c.display_name AS commodity, count(*) AS keys,
       round(100.0 * count(*) FILTER (WHERE f.n_reports > 1) / count(*), 1) AS pct_with_2plus_reports
FROM marts.fct_daily_prices f JOIN marts.dim_commodity c USING (commodity_code)
GROUP BY 1 ORDER BY keys DESC LIMIT 10;

\echo '=== C2: share of keys with 2+ reports, by market (10 biggest)'
SELECT market, count(*) AS keys,
       round(100.0 * count(*) FILTER (WHERE n_reports > 1) / count(*), 1) AS pct_with_2plus_reports
FROM marts.fct_daily_prices GROUP BY 1 ORDER BY keys DESC LIMIT 10;
