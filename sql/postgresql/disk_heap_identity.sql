SELECT d.oid AS database_oid, d.datname AS database_name, n.oid AS schema_oid, n.nspname AS schema_name,
       c.oid, c.relname AS table_name, c.relfilenode AS filenode,
       COALESCE(NULLIF(c.reltablespace, 0), d.dattablespace) AS tablespace_oid,
       pg_catalog.pg_relation_size(c.oid, 'main') AS heap_bytes, c.relpages, c.reltuples
FROM pg_catalog.pg_class c
JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
JOIN pg_catalog.pg_database d ON d.datname = pg_catalog.current_database()
JOIN pg_catalog.pg_am a ON a.oid = c.relam AND a.amname = 'heap'
WHERE c.oid = %s::pg_catalog.oid AND c.relfilenode <> 0 AND c.relkind = 'r'
  AND c.relpersistence <> 't' AND n.nspname NOT IN ('pg_catalog', 'information_schema')
  AND n.nspname NOT LIKE 'pg_toast%%'
