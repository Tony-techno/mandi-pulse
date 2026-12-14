CREATE TABLE IF NOT EXISTS ops.pipeline_run (
    id           BIGSERIAL PRIMARY KEY,
    run_id       TEXT NOT NULL,
    started_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    step         TEXT NOT NULL,
    status       TEXT NOT NULL CHECK (status IN ('ok', 'failed')),
    seconds      NUMERIC NOT NULL,
    output_tail  TEXT
);
