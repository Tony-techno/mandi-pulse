GRANT CONNECT ON DATABASE mandi TO metabase_ro;
GRANT USAGE ON SCHEMA marts TO metabase_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA marts TO metabase_ro;
ALTER DEFAULT PRIVILEGES IN SCHEMA marts GRANT SELECT ON TABLES TO metabase_ro;
ALTER ROLE metabase_ro SET default_transaction_read_only = on;
