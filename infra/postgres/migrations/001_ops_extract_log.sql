CREATE TABLE IF NOT EXISTS ops.extract_log (
    id              BIGSERIAL PRIMARY KEY,
    source          TEXT        NOT NULL,
    state           TEXT        NOT NULL,
    arrival_date    DATE        NOT NULL,
    status          TEXT        NOT NULL CHECK (status IN ('success', 'empty', 'failed')),
    rows_extracted  INTEGER,
    source_total    INTEGER,
    s3_key          TEXT,
    error           TEXT,
    extracted_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_extract_log_lookup
    ON ops.extract_log (source, state, arrival_date, status);
