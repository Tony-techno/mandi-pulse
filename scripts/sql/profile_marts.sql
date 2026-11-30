\echo '=== A: markets listed under more than one district'
SELECT count(*) AS markets_total,
       count(*) FILTER (WHERE n_districts > 1) AS markets_in_several_districts
FROM (SELECT market, count(DISTINCT district) AS n_districts
      FROM staging.stg_agmarknet_prices GROUP BY market) t;

SELECT market, string_agg(DISTINCT district, ' | ' ORDER BY district) AS districts, count(*) AS rows
FROM staging.stg_agmarknet_prices
WHERE market IN (SELECT market FROM staging.stg_agmarknet_prices GROUP BY market HAVING count(DISTINCT district) > 1)
GROUP BY market ORDER BY rows DESC LIMIT 10;

\echo '=== B: the 10 largest price gaps between reports of the same key'
SELECT f.arrival_date, f.market, c.display_name AS commodity, f.variety, f.n_reports,
       f.modal_price_low AS low, f.modal_price_high AS high, round(f.price_gap_pct * 100) AS gap_pct
FROM marts.fct_daily_prices f JOIN marts.dim_commodity c USING (commodity_code)
WHERE f.flag_large_gap ORDER BY f.price_gap_pct DESC LIMIT 10;

\echo '=== C: where the large gaps concentrate (top 8 markets)'
SELECT market, count(*) AS large_gap_keys,
       round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS pct_of_all_large_gaps
FROM marts.fct_daily_prices WHERE flag_large_gap
GROUP BY market ORDER BY large_gap_keys DESC LIMIT 8;

\echo '=== D: large gaps by commodity (top 8)'
SELECT c.display_name AS commodity, count(*) AS large_gap_keys
FROM marts.fct_daily_prices f JOIN marts.dim_commodity c USING (commodity_code)
WHERE f.flag_large_gap GROUP BY 1 ORDER BY 2 DESC LIMIT 8;
