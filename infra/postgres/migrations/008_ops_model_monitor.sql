CREATE TABLE IF NOT EXISTS ops.model_monitor (
    id                 BIGSERIAL PRIMARY KEY,
    checked_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    data_through       DATE NOT NULL,
    model_ref          TEXT NOT NULL,
    horizon_days       INTEGER NOT NULL,
    window_days        INTEGER NOT NULL,
    n_origins          INTEGER NOT NULL,
    share_below        NUMERIC,
    share_above        NUMERIC,
    outside_share      NUMERIC,
    median_std_change  NUMERIC,
    vol_spike_series   INTEGER,
    reliable_share_30d NUMERIC,
    status             TEXT NOT NULL CHECK (status IN ('ok', 'warn', 'alert', 'insufficient')),
    UNIQUE (data_through, model_ref, horizon_days)
);
