CREATE TEMP VIEW s AS
SELECT *, btrim(regexp_replace(market, '\s*APMC\s*$', '', 'i')) AS base
FROM staging.stg_agmarknet_prices;

\echo '=== A1: name overlap, how long and how widespread'
CREATE TEMP VIEW name_overlap AS
SELECT base, arrival_date FROM s GROUP BY 1, 2 HAVING count(DISTINCT market) > 1;

SELECT count(DISTINCT base) AS markets, count(*) AS market_days,
       min(arrival_date) AS first_day, max(arrival_date) AS last_day,
       (SELECT max(n) FROM (SELECT count(*) AS n FROM name_overlap GROUP BY base) x) AS max_overlap_days_one_market
FROM name_overlap;

\echo '=== A2: in the name overlap, do both spellings carry the same prices?'
SELECT count(*) AS keys,
       count(*) FILTER (WHERE n_spell >= 2) AS in_both_spellings,
       count(*) FILTER (WHERE n_spell >= 2 AND n_modal = 1) AS same_modal_in_both,
       count(*) FILTER (WHERE n_spell >= 2 AND n_modal > 1) AS different_modal_in_both,
       count(*) FILTER (WHERE n_spell = 1) AS in_one_spelling_only
FROM (SELECT s.base, s.arrival_date, s.commodity_code, s.variety, s.grade,
             count(DISTINCT s.market) AS n_spell, count(DISTINCT s.modal_price) AS n_modal
      FROM s JOIN name_overlap o USING (base, arrival_date)
      GROUP BY 1, 2, 3, 4, 5) t;

\echo '=== B1: district overlap, how long and how widespread'
CREATE TEMP VIEW dist_overlap AS
SELECT market, arrival_date FROM staging.stg_agmarknet_prices
GROUP BY 1, 2 HAVING count(DISTINCT district) > 1;

SELECT count(DISTINCT market) AS markets, count(*) AS market_days,
       min(arrival_date) AS first_day, max(arrival_date) AS last_day,
       (SELECT max(n) FROM (SELECT count(*) AS n FROM dist_overlap GROUP BY market) x) AS max_overlap_days_one_market
FROM dist_overlap;

\echo '=== B2: in the district overlap, do both districts carry the same prices?'
SELECT count(*) AS keys,
       count(*) FILTER (WHERE n_dist >= 2) AS in_both_districts,
       count(*) FILTER (WHERE n_dist >= 2 AND n_modal = 1) AS same_modal_in_both,
       count(*) FILTER (WHERE n_dist >= 2 AND n_modal > 1) AS different_modal_in_both,
       count(*) FILTER (WHERE n_dist = 1) AS in_one_district_only
FROM (SELECT p.market, p.arrival_date, p.commodity_code, p.variety, p.grade,
             count(DISTINCT p.district) AS n_dist, count(DISTINCT p.modal_price) AS n_modal
      FROM staging.stg_agmarknet_prices p JOIN dist_overlap o USING (market, arrival_date)
      GROUP BY 1, 2, 3, 4, 5) t;

\echo '=== C: row counts under the current key and the proposed key'
SELECT (SELECT count(*) FROM marts.fct_daily_prices) AS current_fact_rows,
       (SELECT count(*) FROM (SELECT 1 FROM s GROUP BY arrival_date, base, commodity_code, variety, grade) t) AS rows_under_proposed_key;
