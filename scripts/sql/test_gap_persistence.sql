CREATE TEMP TABLE p AS
SELECT s.display_name, f.arrival_date, f.market, m.current_district AS district, f.modal_price,
       (f.arrival_date >= DATE '2025-11-01') AS after_change
FROM marts.fct_daily_prices f
JOIN marts.dim_commodity_series s
  ON s.commodity_code = f.commodity_code AND s.reference_variety = f.variety AND s.reference_grade = f.grade
JOIN marts.dim_market m ON m.market = f.market
WHERE s.is_modelable AND s.quality_tier = 'smooth'
  AND f.modal_price IS NOT NULL AND NOT f.has_extreme_price AND NOT f.has_zero_price;

CREATE TEMP TABLE halves AS
SELECT a.display_name, a.district, a.market AS market_a, b.market AS market_b, a.after_change,
       count(*) AS days,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY (a.modal_price - b.modal_price) / b.modal_price) AS med_gap,
       avg((a.modal_price > b.modal_price)::int) AS share_a_higher
FROM p a JOIN p b
  ON a.display_name = b.display_name AND a.district = b.district
 AND a.arrival_date = b.arrival_date AND a.market < b.market
GROUP BY 1, 2, 3, 4, 5;

CREATE TEMP TABLE w AS
SELECT h1.display_name, h1.district, h1.market_a, h1.market_b,
       h1.med_gap AS g1, h1.share_a_higher AS s1, h2.med_gap AS g2, h2.share_a_higher AS s2
FROM halves h1
JOIN halves h2 ON h2.display_name = h1.display_name AND h2.district = h1.district
              AND h2.market_a = h1.market_a AND h2.market_b = h1.market_b
WHERE NOT h1.after_change AND h2.after_change AND h1.days >= 50 AND h2.days >= 50;

\echo '=== A: pairs with 50+ common days both before and after 1 Nov 2025'
SELECT count(*) AS pairs_in_both_periods FROM w;

\echo '=== B: pairs that looked persistent BEFORE (gap 5%+, one market higher on 80%+ of days): what happens AFTER?'
SELECT count(*) AS persistent_before,
       count(*) FILTER (WHERE sign(g1) = sign(g2)) AS same_direction_after,
       count(*) FILTER (WHERE sign(g1) = sign(g2) AND abs(g2) >= 0.05 AND (s2 >= 0.8 OR s2 <= 0.2)) AS still_persistent_after,
       round((percentile_cont(0.5) WITHIN GROUP (ORDER BY abs(g2) / abs(g1)))::numeric, 2) AS median_gap_ratio_after_to_before
FROM w WHERE abs(g1) >= 0.05 AND (s1 >= 0.8 OR s1 <= 0.2);

\echo '=== C: for comparison, pairs NOT persistent before: how many look persistent after?'
SELECT count(*) AS not_persistent_before,
       count(*) FILTER (WHERE abs(g2) >= 0.05 AND (s2 >= 0.8 OR s2 <= 0.2)) AS persistent_after
FROM w WHERE NOT (abs(g1) >= 0.05 AND (s1 >= 0.8 OR s1 <= 0.2));

\echo '=== D: by commodity'
SELECT display_name, count(*) AS persistent_before,
       count(*) FILTER (WHERE sign(g1) = sign(g2) AND abs(g2) >= 0.05 AND (s2 >= 0.8 OR s2 <= 0.2)) AS still_persistent_after
FROM w WHERE abs(g1) >= 0.05 AND (s1 >= 0.8 OR s1 <= 0.2)
GROUP BY 1 ORDER BY 2 DESC;
