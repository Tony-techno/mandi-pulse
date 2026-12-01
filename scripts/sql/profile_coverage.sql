\echo '=== A: grade mix across the whole fact table'
SELECT grade, count(*) AS keys,
       round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS pct
FROM marts.fct_daily_prices GROUP BY grade ORDER BY keys DESC LIMIT 6;

\echo '=== B: coverage of the 15 commodities with the most keys'
WITH cd AS (
    SELECT commodity_code, arrival_date, count(DISTINCT market) AS n_markets, count(*) AS n_keys
    FROM marts.fct_daily_prices GROUP BY 1, 2
),
agg AS (
    SELECT commodity_code, sum(n_keys) AS keys, count(*) AS days_reported,
           round(avg(n_markets), 1) AS avg_markets_per_day,
           count(*) FILTER (WHERE n_markets >= 10) AS days_with_10plus_markets
    FROM cd GROUP BY 1
)
SELECT d.display_name, a.keys, a.days_reported, a.avg_markets_per_day, a.days_with_10plus_markets
FROM agg a JOIN marts.dim_commodity d USING (commodity_code)
ORDER BY a.keys DESC LIMIT 15;

\echo '=== C: variety and grade mix inside the 8 biggest commodities'
WITH top AS (
    SELECT commodity_code FROM marts.fct_daily_prices GROUP BY 1 ORDER BY count(*) DESC LIMIT 8
),
t AS (
    SELECT commodity_code, variety, grade, count(*) AS n
    FROM marts.fct_daily_prices WHERE commodity_code IN (SELECT commodity_code FROM top)
    GROUP BY 1, 2, 3
)
SELECT d.display_name, count(DISTINCT variety) AS varieties, count(DISTINCT grade) AS grades,
       round(100.0 * sum(n) FILTER (WHERE grade = 'FAQ') / sum(n), 1) AS faq_pct,
       round(100.0 * max(n) / sum(n), 1) AS largest_variety_grade_combo_pct
FROM t JOIN marts.dim_commodity d USING (commodity_code)
GROUP BY d.display_name ORDER BY sum(n) DESC;

\echo '=== D: how many distinct markets report per day, by month'
SELECT to_char(arrival_date, 'YYYY-MM') AS month,
       round(avg(n)) AS avg_markets_per_day, min(n) AS min_day, max(n) AS max_day
FROM (SELECT arrival_date, count(DISTINCT market) AS n FROM marts.fct_daily_prices GROUP BY 1) t
GROUP BY 1 ORDER BY 1;
