CREATE TEMP TABLE cand AS
SELECT * FROM (VALUES
    ('Kabuli Chana(Chickpeas-White)', 'Agar', 'Shajapur'),
    ('Kabuli Chana(Chickpeas-White)', 'Manawar', 'Rajgarh'),
    ('Kabuli Chana(Chickpeas-White)', 'Badnawar', 'Dhamnod'),
    ('Lentil(Masur)(Whole)', 'Jeerapur', 'Kurawar'),
    ('Maize', 'Dewas', 'Khategaon'),
    ('buttery', 'Bamora', 'Bina')
) AS v(display_name, market_a, market_b);

CREATE TEMP VIEW p AS
SELECT s.display_name, f.arrival_date, f.market, f.modal_price, f.n_reports
FROM marts.fct_daily_prices f
JOIN marts.dim_commodity_series s
  ON s.commodity_code = f.commodity_code
 AND s.reference_variety = f.variety AND s.reference_grade = f.grade
WHERE f.modal_price IS NOT NULL AND NOT f.has_extreme_price AND NOT f.has_zero_price;

\echo '=== A: each candidate pair by quarter (quarters with 10+ common days)'
SELECT c.display_name, c.market_a || ' vs ' || c.market_b AS pair,
       to_char(date_trunc('quarter', a.arrival_date), 'YYYY-"Q"Q') AS quarter,
       count(*) AS common_days,
       round((percentile_cont(0.5) WITHIN GROUP (ORDER BY (a.modal_price - b.modal_price) / b.modal_price))::numeric * 100, 1) AS med_gap_pct,
       round(avg((a.modal_price > b.modal_price)::int)::numeric, 2) AS share_a_higher
FROM cand c
JOIN p a ON a.display_name = c.display_name AND a.market = c.market_a
JOIN p b ON b.display_name = c.display_name AND b.market = c.market_b AND b.arrival_date = a.arrival_date
GROUP BY 1, 2, 3
HAVING count(*) >= 10
ORDER BY 1, 2, 3;

\echo '=== B: how regularly each candidate market reports (reference series)'
SELECT c.display_name, m.market, count(*) AS days, min(m.arrival_date) AS first_day, max(m.arrival_date) AS last_day,
       round(100.0 * avg((m.n_reports > 1)::int), 1) AS pct_days_multi_report
FROM (SELECT display_name, market_a AS market FROM cand UNION SELECT display_name, market_b FROM cand) c
JOIN p m ON m.display_name = c.display_name AND m.market = c.market
GROUP BY 1, 2 ORDER BY 1, 2;
