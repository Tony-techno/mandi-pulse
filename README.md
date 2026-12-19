# Mandi Pulse: farm price platform on Indian mandi data

An end-to-end data project on daily wholesale prices from Agmarknet (via data.gov.in), built as one pipeline with five roles, each with its own tested deliverable. Scope: Madhya Pradesh, from 26 Nov 2024, loaded daily. It runs locally on one 8 GB laptop with free tools.

## What it does
- Pulls one state-day at a time from the API, stores each extract as timestamped Parquet, loads it into Postgres, and keeps a ledger so re-runs are safe.
- Models the data in dbt: 179 commodity codes, 405 markets, one row per day, market, commodity, variety and grade, with 49 data tests.
- Analyses price gaps between markets in the same district (a memo and a Metabase dashboard).
- Forecasts 10th, 50th and 90th percentile prices 7 and 14 days ahead for 18 series, served by a FastAPI container.
- Runs every morning, logs its own forecasts, and scores them as outcomes arrive.

## Architecture
```
Agmarknet API (data.gov.in)
   |  ingestion/   one request per state-day, retries, extract ledger
   v
Parquet in object store (Silo, a MinIO fork)  ->  Postgres raw
   |  dbt_project/   staging -> marts, with tests
   v
marts --+--> Metabase dashboard and analyst memo   (analysis/)
        +--> daily series --> forecaster (ml/) --> MLflow registry
                                  |                      |
                                  v                      v
                      forecast log, monitor       FastAPI in Docker (serving/)

pipeline/daily.py runs the whole chain each morning (11 steps, each with a time limit)
```

## The five roles
| Role | What was built | Where |
| --- | --- | --- |
| Data engineer | API extractor with retries, timestamped Parquet, extract ledger, resumable backfill, freshness check, idempotent loader | `ingestion/` |
| Analytics engineer | dbt staging and marts, name cleanup, metric layer, quality tiers, row-conservation and rebuild-reproducibility checks | `dbt_project/` |
| Data analyst | Same-district price-gap analysis with an out-of-sample check, Metabase dashboard, decision memo | `analysis/` |
| Data scientist | Rolling-origin backtest, baselines, volatility-scaled range, a gradient-boosted model and its tuning, pre-registered rules | `ml/` |
| ML engineer | MLflow registry with promote and rollback, FastAPI service in Docker, daily job, forecast log, monitor, forward test | `serving/`, `pipeline/` |

A full rebuild of the staging and marts schemas from the raw table reproduces identical row counts and checksums.

## Findings and decisions that mattered
**The data fought back.**
- The API stalls on Python's default User-Agent but answers in about a second with a custom header.
- Paged requests returned duplicated and missing rows while the row count still matched, so each state-day is fetched in one request.
- The source has no quantity or arrivals column, and no timestamp or lot id. About 9% of day-market-commodity keys had more than one distinct report, which dbt collapses to the median and flags.
- Around 1 Nov 2025 the source began adding " APMC" to market names (333 markets) and changed some commodity spellings. The model maps these, and the key uses the commodity code, never the name.

**Analysis.** For 11 of 13 commodities the median gap between two markets in the same district is 0.9% to 2.5%. 141 of 1,359 market pairs (10%) have one market consistently higher. Of 40 pairs that looked persistent before 1 Nov 2025, 21 still were afterwards, against 4% of the others. This does not show whether a farmer would gain by travelling: the data has no distances, transport costs or quantities.

**Forecasting.** A volatility-scaled range (percentiles of past standardized price changes, times each series' recent volatility) ships. A gradient-boosted model scored slightly better on loss but its ranges covered too few outcomes in the volatile series, and even tuned it missed the rule set before scoring, narrowly. It is a near tie, not a clear win for either.

**Engineering choices.**
- No streaming layer: the source is a daily batch API, so a stream would add moving parts without a use.
- No Airflow: it would cost about 2 GB on an 8 GB machine. The daily job is a plain step list that Airflow could wrap later.
- A pre-registered forward test: both methods' forecasts are logged before outcomes exist and scored by a fixed rule, with the earliest verdict around late February 2027.
- Nothing is promoted automatically: a refit lands as `candidate`, and promotion and rollback are explicit commands.

## Limits and open questions
- Prices are assumed to be rupees per quintal. The API does not state a unit.
- One state, about two years, 18 series with enough history. Volatile series (Coriander, Onion, Garlic, Paddy) get very wide ranges, and the API flags them.
- Backtest samples are small and heavily overlapping. Differences of a few tenths of a point between methods are within noise.
- The forward test has not reached a verdict. The tuned model's rule was set after seeing the first round, which makes it less independent.
- Four times (13, 14, 15 and 18-19 Dec) the dbt models that join each market pair to itself ran for hours or stalled. Sleep, clock drift, memory pressure and lock waits were each checked and ruled out for the cases examined. Missing table statistics slow that query about 6x (53 s against 9 s on a copy) but do not explain hours. The cause is unknown. Containment: those models run as a last, non-fatal step, every step has a time limit, Postgres cancels any pipeline statement after 10 minutes, and leftover statements are cancelled on a timeout.
- The daily job needs the laptop awake and Docker running, and nobody is notified when it fails.
- Metabase keeps dashboards in a Docker volume that git does not track. The queries are in `analysis/dashboard_queries/`.
- The serving image pins its three direct dependencies, and the base image by tag, not digest.

## More
- `docs/design_decisions.md`: the decision log (45 items), including the mistakes caught along the way.
- `docs/api_findings.md`: verified behaviour of the source API.
- `docs/metrics.md`: metric definitions and known limitations.
