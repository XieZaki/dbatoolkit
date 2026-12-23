WITH ranked AS MATERIALIZED (
 SELECT c.oid, n.nspname AS schema_name, c.relname AS relation_name,
        c.relkind AS relation_kind, pg_total_relation_size(c.oid) AS total_bytes
 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE c.relkind IN ('r','m','p')
   AND n.nspname NOT IN ('pg_catalog','information_schema')
   AND n.nspname NOT LIKE 'pg_toast%'
   AND n.nspname NOT LIKE 'pg_temp_%'
 ORDER BY total_bytes DESC, n.nspname, c.relname
 LIMIT 200
)
SELECT schema_name, relation_name, relation_kind,
       pg_relation_size(oid) AS relation_bytes, pg_table_size(oid) AS table_bytes,
       pg_indexes_size(oid) AS index_bytes, total_bytes
FROM ranked
ORDER BY total_bytes DESC, schema_name, relation_name
