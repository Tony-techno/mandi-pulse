\echo '=== A: jumps over 20% and 50%, all reporting markets vs a fixed panel (markets present on 40%+ of days)'
WITH ser AS (
    SELECT commodity_code, display_name, reference_variety AS v, reference_grade AS g, days_reported
    FROM marts.dim_commodity_series WHERE is_modelable
),
mk AS (
    SELECT s.commodity_code, s.display_name, s.days_reported, p.market, p.arrival_date, p.modal_price
    FROM ser s
    JOIN marts.fct_daily_prices p
      ON p.commodity_code = s.commodity_code AND p.variety = s.v AND p.grade = s.g
    WHERE p.modal_price IS NOT NULL
),
panel AS (
    SELECT commodity_code, market
    FROM mk
    GROUP BY commodity_code, market, days_reported
    HAVING count(DISTINCT arrival_date)::numeric / days_reported >= 0.4
),
panel_size AS (
    SELECT commodity_code, count(*) AS panel_markets FROM panel GROUP BY 1
),
pday AS (
    SELECT m.commodity_code, m.display_name, m.arrival_date,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY m.modal_price) AS pmed
    FROM mk m JOIN panel p ON p.commodity_code = m.commodity_code AND p.market = m.market
    GROUP BY 1, 2, 3
    HAVING count(*) >= 3
),
pcmp AS (
    SELECT display_name, arrival_date, pmed,
           lag(pmed) OVER w AS prev, lag(arrival_date) OVER w AS prev_d
    FROM pday WINDOW w AS (PARTITION BY display_name ORDER BY arrival_date)
),
panel_jumps AS (
    SELECT display_name, count(*) AS pairs_panel,
           count(*) FILTER (WHERE abs(pmed - prev) / prev > 0.2) AS j20_panel,
           count(*) FILTER (WHERE abs(pmed - prev) / prev > 0.5) AS j50_panel
    FROM pcmp WHERE arrival_date - prev_d = 1 AND prev > 0 GROUP BY 1
),
acmp AS (
    SELECT s.display_name, f.arrival_date, f.median_modal_price AS p,
           lag(f.median_modal_price) OVER w AS prev, lag(f.arrival_date) OVER w AS prev_d
    FROM marts.fct_commodity_day f
    JOIN marts.dim_commodity_series s
      ON s.commodity_code = f.commodity_code AND s.reference_variety = f.variety AND s.reference_grade = f.grade
    WHERE s.is_modelable AND f.is_reliable
    WINDOW w AS (PARTITION BY s.display_name ORDER BY f.arrival_date)
),
all_jumps AS (
    SELECT display_name, count(*) AS pairs_all,
           count(*) FILTER (WHERE abs(p - prev) / prev > 0.2) AS j20_all,
           count(*) FILTER (WHERE abs(p - prev) / prev > 0.5) AS j50_all
    FROM acmp WHERE arrival_date - prev_d = 1 AND prev > 0 GROUP BY 1
)
SELECT a.display_name, ps.panel_markets, a.pairs_all, a.j20_all, a.j50_all,
       pj.pairs_panel, pj.j20_panel, pj.j50_panel
FROM all_jumps a
JOIN ser s ON s.display_name = a.display_name
JOIN panel_size ps ON ps.commodity_code = s.commodity_code
LEFT JOIN panel_jumps pj ON pj.display_name = a.display_name
ORDER BY a.j20_all DESC;

\echo '=== B: Cotton, reliable days per month'
SELECT to_char(f.arrival_date, 'YYYY-MM') AS month,
       count(*) FILTER (WHERE f.is_reliable) AS reliable_days,
       count(*) AS days_reported
FROM marts.fct_commodity_day f
JOIN marts.dim_commodity_series s
  ON s.commodity_code = f.commodity_code AND s.reference_variety = f.variety AND s.reference_grade = f.grade
WHERE s.display_name = 'Cotton'
GROUP BY 1 ORDER BY 1;
