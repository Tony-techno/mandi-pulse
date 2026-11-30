\echo '=== Kutki and nigella: usage per code and name'
SELECT commodity_code, commodity_name_raw AS name,
       count(*) AS rows, count(DISTINCT market) AS markets,
       min(arrival_date) AS first_day, max(arrival_date) AS last_day,
       round(avg(modal_price)) AS avg_modal
FROM staging.stg_agmarknet_prices
WHERE commodity_code IN ('415','426','424','445')
GROUP BY 1, 2 ORDER BY 1, 2;

\echo '=== Do the two kutki codes ever appear in the same market on the same day?'
SELECT count(*) AS market_days_with_both_codes
FROM (SELECT market, arrival_date FROM staging.stg_agmarknet_prices
      WHERE commodity_code IN ('415','426')
      GROUP BY 1, 2 HAVING count(DISTINCT commodity_code) = 2) t;

\echo '=== Same question for the two nigella codes'
SELECT count(*) AS market_days_with_both_codes
FROM (SELECT market, arrival_date FROM staging.stg_agmarknet_prices
      WHERE commodity_code IN ('424','445')
      GROUP BY 1, 2 HAVING count(DISTINCT commodity_code) = 2) t;

\echo '=== Code 49 (Arhar/Tur): which names, how often, in which months'
SELECT commodity_name_raw AS name, count(*) AS rows,
       min(arrival_date) AS first_day, max(arrival_date) AS last_day
FROM staging.stg_agmarknet_prices WHERE commodity_code = '49'
GROUP BY 1 ORDER BY rows DESC;
