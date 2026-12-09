# Mandi Pulse: Farm Price & Risk Platform

End-to-end data platform on Indian mandi (agricultural market) prices.
One project, five role deliverables:

| Role | Folder | Deliverable |
|---|---|---|
| Data Engineer | `ingestion/` | Raw tables, event streams, freshness SLAs |
| Analytics Engineer | `dbt_project/` | Tested marts, metric definitions |
| Data Analyst | `analysis/` | Dashboard + decision memo |
| Data Scientist | `ml/` | Forecast model + evaluation report |
| ML Engineer | `serving/` | API, monitoring, retraining |

## Local infrastructure
Postgres 16 (warehouse) and Silo (S3-compatible object store, a community
fork of MinIO) run via Docker Compose. MinIO stopped publishing images,
so Silo replaces it with the same ports and environment variables.

    cp .env.example .env
    docker compose up -d
    python scripts/verify_step1.py

## Status
- [x] Step 1: environment, Postgres, object store
- [x] Step 2: API verified (resource ID, User-Agent fix, schema, no arrivals column)
- [x] Step 3: Data Engineer ingestion: extractor, raw Parquet, extract ledger, resumable backfill, freshness check
      (733 days of Madhya Pradesh, 26 Nov 2024 to 28 Nov 2026, 1,121,653 rows, 0 gaps)
- [x] Step 4: raw layer loaded into Postgres (raw.agmarknet_prices, 1,121,653 rows, matches ledger)
- [x] Step 5-6a: dbt project + staging model (typed columns, zeros to NULL, quality flags)
- [x] Step 5-6: Analytics Engineer layer: staging, dim_commodity, dim_market, dim_date,
      fct_daily_prices, fct_commodity_day, dim_commodity_series (34 data tests, all passing)
- [x] Step 7: full rebuild of staging and marts from raw is reproducible (4 models, identical checksums, 41 of 41 dbt steps pass)
- [x] Step 8: Data Analyst: same-district price gap analysis and decision memo (queries in scripts/sql)
- [x] Step 9a-c: Metabase running (1.5 GB cap), read-only user, fct_market_pair_gaps model reproduces memo numbers
- [x] Step 9: Data Analyst: memo (Claude doc), Metabase dashboard with 4 cards, queries in analysis/dashboard_queries
- [x] Step 10-12: Data Scientist: 7 and 14 day price ranges, rolling backtest, GBM vs volatility-scaled baseline (the simple method wins under the pre-set rule)
- [x] Step 13: GBM tuned on a selection period and scored on later origins; still short of the pre-set rule, so the volatility-scaled range ships
