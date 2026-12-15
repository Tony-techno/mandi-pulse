ALTER TABLE ops.pipeline_run ADD COLUMN IF NOT EXISTS monotonic_seconds NUMERIC;
