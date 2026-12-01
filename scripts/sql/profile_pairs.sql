CREATE TEMP TABLE pairs AS
WITH ser AS (
    SELECT commodity_code, display_name, reference_variety AS v, reference_grade AS g
    FROM marts.dim_commodity_series
    WHERE is_modelable AND quality_tier = 'smooth'
),
p AS (
    SELECT s.display_name, f.arrival_date, f.market, m.current_district AS district, f.modal_price
    FROM marts.fct_daily_prices f
    JOIN ser s ON s.commodity_code = f.commodity_code AND s.v = f.variety AND s.g = f.grade
    JOIN marts.dim_market m ON m.market = f.market
    WHERE f.modal_price IS NOT NULL AND NOT f.has_extreme_price AND NOT f.has_zero_price
)
SELECT a.display_name, a.district, a.market AS market_a, b.market AS market_b,
       count(*) AS common_days,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY (a.modal_price - b.modal_price) / b.modal_price) AS med_gap,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY a.modal_price - b.modal_price) AS med_gap_rs,
       avg((a.modal_price > b.modal_price)::int) AS share_a_higher
FROM p a JOIN p b
  ON a.display_name = b.display_name AND a.district = b.district
 AND a.arrival_date = b.arrival_date AND a.market < b.market
GROUP BY 1, 2, 3, 4;

\echo '=== A: same-district market pairs per commodity (smooth reference series only)'
SELECT display_name,
       count(*) AS pairs_all,
       count(*) FILTER (WHERE common_days >= 100) AS pairs_100plus_days,
       count(DISTINCT district) FILTER (WHERE common_days >= 100) AS districts,
       round((percentile_cont(0.5) WITHIN GROUP (ORDER BY abs(med_gap)) FILTER (WHERE common_days >= 100))::numeric * 100, 1) AS median_abs_gap_pct,
       round((percentile_cont(0.9) WITHIN GROUP (ORDER BY abs(med_gap)) FILTER (WHERE common_days >= 100))::numeric * 100, 1) AS p90_abs_gap_pct,
       count(*) FILTER (WHERE common_days >= 100 AND (share_a_higher >= 0.8 OR share_a_higher <= 0.2)) AS persistent_direction_pairs
FROM pairs GROUP BY 1 ORDER BY pairs_100plus_days DESC;

\echo '=== B: the 12 pairs with the largest persistent gap (one market higher on 80%+ of common days, 100+ days)'
SELECT display_name, district, market_a, market_b, common_days,
       round(med_gap::numeric * 100, 1) AS median_gap_pct_a_vs_b,
       round(med_gap_rs::numeric) AS median_gap_rs,
       round(share_a_higher::numeric, 2) AS share_a_higher
FROM pairs
WHERE common_days >= 100 AND (share_a_higher >= 0.8 OR share_a_higher <= 0.2)
ORDER BY abs(med_gap) DESC LIMIT 12;
