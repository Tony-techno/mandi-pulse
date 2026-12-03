# Dashboard: Same-district mandi price gaps (Madhya Pradesh)

Four Metabase questions plus a text card. Metabase keeps dashboards in a Docker volume that
git does not track, so the queries live here.

| File | Card |
| --- | --- |
| 01_typical_gap_by_commodity.sql | Typical price gap between same-district markets (Row chart) |
| 02_share_persistent_by_commodity.sql | Share of market pairs with a persistent price gap (Row chart) |
| 03_gap_repeats_out_of_sample.sql | Does a persistent gap repeat after 1 Nov 2025? (Bar chart) |
| 04_dewas_khategaon_quarterly_gap.sql | Dewas vs Khategaon maize: price gap by quarter (Line chart, Y axis from 0) |

## Rebuild
1. `docker compose up -d`, then `dbt build` so the marts exist.
2. Create the read-only user: infra/postgres/migrations/003_readonly_grants.sql.
3. In Metabase add PostgreSQL: host `postgres`, port 5432, database `mandi`, user `metabase_ro`.
4. Create each question as a native SQL query from the files above, then add them to a dashboard
   under a text card stating the finding, the limits (no distances, transport costs or
   quantities; price unit assumed to be rupees per quintal) and the method.
