WITH p AS (
    SELECT *,
        CASE WHEN min_price   ~ '^[0-9]+(\.[0-9]+)?$' THEN min_price::numeric   END AS mn,
        CASE WHEN max_price   ~ '^[0-9]+(\.[0-9]+)?$' THEN max_price::numeric   END AS mx,
        CASE WHEN modal_price ~ '^[0-9]+(\.[0-9]+)?$' THEN modal_price::numeric END AS mo
    FROM raw.agmarknet_prices
),
grp AS (
    SELECT count(*) OVER (PARTITION BY arrival_date_raw, district, market, commodity, variety, grade) AS c
    FROM raw.agmarknet_prices
)
SELECT '01 total rows' AS check_name, count(*)::bigint AS n FROM p
UNION ALL SELECT '02 date not dd/mm/yyyy',        count(*) FROM p WHERE arrival_date_raw !~ '^[0-9]{2}/[0-9]{2}/[0-9]{4}$'
UNION ALL SELECT '03 non-numeric min price',      count(*) FROM p WHERE mn IS NULL
UNION ALL SELECT '04 non-numeric max price',      count(*) FROM p WHERE mx IS NULL
UNION ALL SELECT '05 non-numeric modal price',    count(*) FROM p WHERE mo IS NULL
UNION ALL SELECT '06 any price <= 0',             count(*) FROM p WHERE mn <= 0 OR mx <= 0 OR mo <= 0
UNION ALL SELECT '07 min > max',                  count(*) FROM p WHERE mn > mx
UNION ALL SELECT '08 modal outside min..max',     count(*) FROM p WHERE mo < mn OR mo > mx
UNION ALL SELECT '09 price above 500000',         count(*) FROM p WHERE mx > 500000
UNION ALL SELECT '10 names with stray spaces',    count(*) FROM p WHERE commodity <> btrim(commodity) OR market <> btrim(market) OR district <> btrim(district) OR variety <> btrim(variety) OR grade <> btrim(grade)
UNION ALL SELECT '11 empty/null names',           count(*) FROM p WHERE coalesce(btrim(commodity),'') = '' OR coalesce(btrim(market),'') = '' OR coalesce(btrim(district),'') = '' OR coalesce(btrim(variety),'') = '' OR coalesce(btrim(grade),'') = ''
UNION ALL SELECT '12 distinct states',            count(DISTINCT state) FROM p
UNION ALL SELECT '13 distinct commodities',       count(DISTINCT commodity) FROM p
UNION ALL SELECT '14 ...ignoring case/spaces',    count(DISTINCT lower(btrim(commodity))) FROM p
UNION ALL SELECT '15 distinct markets',           count(DISTINCT market) FROM p
UNION ALL SELECT '16 ...ignoring case/spaces',    count(DISTINCT lower(btrim(market))) FROM p
UNION ALL SELECT '17 distinct districts',         count(DISTINCT district) FROM p
UNION ALL SELECT '18 commodity codes with >1 name', count(*) FROM (SELECT commodity_code FROM p GROUP BY 1 HAVING count(DISTINCT commodity) > 1) t
UNION ALL SELECT '19 commodity names with >1 code', count(*) FROM (SELECT commodity FROM p GROUP BY 1 HAVING count(DISTINCT commodity_code) > 1) t
UNION ALL SELECT '20 rows sharing a key',         count(*) FROM grp WHERE c > 1
UNION ALL SELECT '21 largest group on that key',  max(c) FROM grp
ORDER BY 1;
