CREATE TABLE IF NOT EXISTS ops.forecast_log (
    id              BIGSERIAL PRIMARY KEY,
    made_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    method          TEXT NOT NULL CHECK (method IN ('volatility_scaled', 'gbm_tuned')),
    model_ref       TEXT NOT NULL,
    series_code     TEXT NOT NULL,
    series_name     TEXT NOT NULL,
    tier            TEXT NOT NULL,
    origin_date     DATE NOT NULL,
    horizon_days    INTEGER NOT NULL,
    target_date     DATE NOT NULL,
    price_at_origin NUMERIC NOT NULL,
    p10             NUMERIC NOT NULL,
    p50             NUMERIC NOT NULL,
    p90             NUMERIC NOT NULL,
    UNIQUE (method, series_code, origin_date, horizon_days)
);
