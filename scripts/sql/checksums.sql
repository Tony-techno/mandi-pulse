SELECT 'stg_agmarknet_prices' AS model, count(*) AS n,
       md5(string_agg(md5(t::text), '' ORDER BY md5(t::text))) AS checksum
FROM (SELECT arrival_date, market_clean, commodity_code, variety, grade, min_price, max_price, modal_price FROM staging.stg_agmarknet_prices) t
UNION ALL
SELECT 'fct_daily_prices', count(*), md5(string_agg(md5(t::text), '' ORDER BY md5(t::text)))
FROM (SELECT arrival_date, market, commodity_code, variety, grade, n_source_rows, n_reports, min_price, max_price, modal_price FROM marts.fct_daily_prices) t
UNION ALL
SELECT 'fct_commodity_day', count(*), md5(string_agg(md5(t::text), '' ORDER BY md5(t::text)))
FROM (SELECT arrival_date, commodity_code, variety, grade, n_markets, median_modal_price FROM marts.fct_commodity_day) t
UNION ALL
SELECT 'dim_commodity_series', count(*), md5(string_agg(md5(t::text), '' ORDER BY md5(t::text)))
FROM (SELECT commodity_code, reference_variety, reference_grade, days_reliable, jumps_over_20pct, quality_tier FROM marts.dim_commodity_series) t
ORDER BY 1;
