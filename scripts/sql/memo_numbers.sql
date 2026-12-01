\echo '=== reference numbers for the memo'
SELECT count(*) AS pairs_100plus_days,
       count(*) FILTER (WHERE share_a_higher >= 0.8 OR share_a_higher <= 0.2) AS persistent_direction
FROM (
    WITH ser AS (SELECT commodity_code, display_name, reference_variety v, reference_grade g
                 FROM marts.dim_commodity_series WHERE is_modelable AND quality_tier = 'smooth'),
    p AS (SELECT s.display_name, f.arrival_date, f.market, m.current_district district, f.modal_price
          FROM marts.fct_daily_prices f
          JOIN ser s ON s.commodity_code = f.commodity_code AND s.v = f.variety AND s.g = f.grade
          JOIN marts.dim_market m ON m.market = f.market
          WHERE f.modal_price IS NOT NULL AND NOT f.has_extreme_price AND NOT f.has_zero_price)
    SELECT a.display_name, a.district, a.market, b.market,
           count(*) AS common_days, avg((a.modal_price > b.modal_price)::int) AS share_a_higher
    FROM p a JOIN p b ON a.display_name = b.display_name AND a.district = b.district
     AND a.arrival_date = b.arrival_date AND a.market < b.market
    GROUP BY 1, 2, 3, 4 HAVING count(*) >= 100
) t;
