\echo '=== A: commodity names differing only by case/spacing'
SELECT lower(btrim(commodity)) AS normalized, string_agg(DISTINCT commodity, ' | ') AS variants
FROM raw.agmarknet_prices GROUP BY 1 HAVING count(DISTINCT commodity) > 1;

\echo '=== B: codes with several names (days_with_several_names = same day, same code, 2+ names)'
WITH multi AS (
    SELECT commodity_code FROM raw.agmarknet_prices GROUP BY 1 HAVING count(DISTINCT commodity) > 1
),
rows_ AS (
    SELECT p.commodity_code, p.commodity, p.arrival_date_raw
    FROM raw.agmarknet_prices p JOIN multi USING (commodity_code)
),
per_day AS (
    SELECT commodity_code, arrival_date_raw, count(DISTINCT commodity) AS n FROM rows_ GROUP BY 1, 2
)
SELECT r.commodity_code,
       string_agg(DISTINCT r.commodity, ' | ' ORDER BY r.commodity) AS names,
       (SELECT count(*) FROM per_day d WHERE d.commodity_code = r.commodity_code AND d.n > 1) AS days_with_several_names
FROM rows_ r GROUP BY r.commodity_code ORDER BY length(r.commodity_code), r.commodity_code;

\echo '=== C: names with several codes'
SELECT commodity, string_agg(DISTINCT commodity_code, ',' ORDER BY commodity_code) AS codes
FROM raw.agmarknet_prices GROUP BY 1 HAVING count(DISTINCT commodity_code) > 1;

\echo '=== D: sample of the bad-price rows'
(SELECT 'price<=0' AS issue, arrival_date_raw, commodity, market, min_price, max_price, modal_price
 FROM raw.agmarknet_prices
 WHERE min_price::numeric <= 0 OR max_price::numeric <= 0 OR modal_price::numeric <= 0
 ORDER BY arrival_date_raw LIMIT 8)
UNION ALL
(SELECT 'max>500000', arrival_date_raw, commodity, market, min_price, max_price, modal_price
 FROM raw.agmarknet_prices WHERE max_price::numeric > 500000 LIMIT 6)
UNION ALL
(SELECT 'min>max', arrival_date_raw, commodity, market, min_price, max_price, modal_price
 FROM raw.agmarknet_prices WHERE min_price::numeric > max_price::numeric LIMIT 6);

\echo '=== E: share of rows sharing a key, by month'
WITH g AS (
    SELECT to_date(arrival_date_raw, 'DD/MM/YYYY') AS d,
           count(*) OVER (PARTITION BY arrival_date_raw, district, market, commodity, variety, grade) AS c
    FROM raw.agmarknet_prices
)
SELECT to_char(d, 'YYYY-MM') AS month, count(*) AS rows,
       round(100.0 * count(*) FILTER (WHERE c > 1) / count(*), 1) AS pct_rows_in_shared_key
FROM g GROUP BY 1 ORDER BY 1;
