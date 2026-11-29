CREATE TABLE IF NOT EXISTS raw.agmarknet_prices (
    arrival_date_raw TEXT,
    commodity        TEXT,
    commodity_code   TEXT,
    district         TEXT,
    grade            TEXT,
    market           TEXT,
    max_price        TEXT,
    min_price        TEXT,
    modal_price      TEXT,
    state            TEXT,
    variety          TEXT,
    extracted_at     TIMESTAMPTZ,
    source_total     INTEGER,
    s3_key           TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_raw_prices_s3key ON raw.agmarknet_prices (s3_key);
