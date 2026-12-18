-- Postgres cancels any statement from this role that runs longer than 10 minutes, even if the client is gone.
ALTER ROLE CURRENT_USER SET statement_timeout = '10min';
