-- Creates the read-only dashboard role if it does not exist. Applied by scripts/setup.sh with -v ro_password=...
SELECT format('CREATE ROLE metabase_ro LOGIN PASSWORD %L', :'ro_password')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'metabase_ro')
\gexec
