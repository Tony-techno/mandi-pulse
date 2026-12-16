-- A statement that waits on a lock for more than 60 seconds fails instead of hanging.
-- Applies to the role that runs dbt and the pipeline; Metabase's read-only role is untouched.
ALTER ROLE CURRENT_USER SET lock_timeout = '60s';
