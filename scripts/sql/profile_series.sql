\echo '=== A: longest run of days without a reliable price, per modelable series'
WITH s AS (
    SELECT commodity_code, display_name, reference_variety AS v, reference_grade AS g
    FROM marts.dim_commodity_series WHERE is_modelable
),
j AS (
    SELECT s.commodity_code, s.display_name, d.date_day, coalesce(f.is_reliable, false) AS rel
    FROM s CROSS JOIN marts.dim_date d
    LEFT JOIN marts.fct_commodity_day f
      ON f.arrival_date = d.date_day AND f.commodity_code = s.commodity_code
     AND f.variety = s.v AND f.grade = s.g
),
marked AS (
    SELECT *, sum(CASE WHEN rel THEN 1 ELSE 0 END)
              OVER (PARTITION BY commodity_code ORDER BY date_day) AS grp FROM j
),
gaps AS (
    SELECT commodity_code, display_name, grp, count(*) FILTER (WHERE NOT rel) AS gap_len
    FROM marked GROUP BY 1, 2, 3
)
SELECT display_name, max(gap_len) AS longest_gap_days FROM gaps GROUP BY 1 ORDER BY 2 DESC;

\echo '=== B: day-to-day jumps in the reference series (consecutive reliable days only)'
WITH x AS (
    SELECT s.display_name, f.arrival_date, f.median_modal_price AS p,
           lag(f.median_modal_price) OVER w AS prev, lag(f.arrival_date) OVER w AS prev_d
    FROM marts.fct_commodity_day f
    JOIN marts.dim_commodity_series s
      ON s.commodity_code = f.commodity_code AND s.reference_variety = f.variety
     AND s.reference_grade = f.grade
    WHERE s.is_modelable AND f.is_reliable
    WINDOW w AS (PARTITION BY s.display_name ORDER BY f.arrival_date)
)
SELECT display_name, count(*) AS day_pairs,
       count(*) FILTER (WHERE abs(p - prev) / prev > 0.2) AS jumps_over_20pct,
       count(*) FILTER (WHERE abs(p - prev) / prev > 0.5) AS jumps_over_50pct,
       round(max(abs(p - prev) / prev), 2) AS max_jump,
       round(min(p)) AS min_price, round(max(p)) AS max_price
FROM x WHERE arrival_date - prev_d = 1 AND prev > 0
GROUP BY 1 ORDER BY jumps_over_20pct DESC;

\echo '=== C: the "buttery" commodity'
SELECT commodity_code, canonical_name, n_name_variants, total_rows, first_seen, last_seen
FROM marts.dim_commodity WHERE lower(canonical_name) LIKE '%butter%';

SELECT commodity_name_raw, variety, grade, count(*) AS rows, count(DISTINCT market) AS markets,
       round(avg(modal_price)) AS avg_modal
FROM staging.stg_agmarknet_prices
WHERE lower(commodity_name_raw) LIKE '%butter%'
GROUP BY 1, 2, 3 ORDER BY rows DESC LIMIT 5;
