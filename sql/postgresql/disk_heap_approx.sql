WITH target AS MATERIALIZED (
    SELECT c.oid, pg_catalog.pg_relation_size(c.oid, 'main') AS guard_heap_bytes
    FROM pg_catalog.pg_class c
    JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
    JOIN pg_catalog.pg_database d ON d.datname = pg_catalog.current_database()
    JOIN pg_catalog.pg_am a ON a.oid = c.relam AND a.amname = 'heap'
    WHERE c.oid = %s::pg_catalog.oid AND d.oid = %s::pg_catalog.oid
      AND n.oid = %s::pg_catalog.oid AND c.relfilenode = %s::pg_catalog.oid
      AND COALESCE(NULLIF(c.reltablespace, 0), d.dattablespace) = %s::pg_catalog.oid
      AND d.datname = %s::text AND n.nspname = %s::text AND c.relname = %s::text
      AND c.relfilenode <> 0 AND c.relkind = 'r' AND c.relpersistence <> 't'
      AND n.nspname NOT IN ('pg_catalog', 'information_schema') AND n.nspname NOT LIKE 'pg_toast%%'
      AND EXISTS (
          SELECT 1 FROM pg_catalog.pg_extension e
          JOIN pg_catalog.pg_namespace x ON x.oid = e.extnamespace
          JOIN pg_catalog.pg_proc p ON p.pronamespace = x.oid
          JOIN pg_catalog.pg_depend m ON m.classid = 'pg_catalog.pg_proc'::pg_catalog.regclass
              AND m.objid = p.oid AND m.refclassid = 'pg_catalog.pg_extension'::pg_catalog.regclass
              AND m.refobjid = e.oid AND m.deptype = 'e'
          WHERE e.extname = 'pgstattuple' AND p.oid = %s::pg_catalog.oid AND x.nspname = %s::text
            AND p.proname = 'pgstattuple_approx' AND p.pronargs = 1
            AND p.proargtypes[0] = 'pg_catalog.regclass'::pg_catalog.regtype
      )
), eligible AS MATERIALIZED (
    SELECT * FROM target WHERE guard_heap_bytes = %s::bigint AND guard_heap_bytes BETWEEN 1 AND %s::bigint
)
SELECT r.*, eligible.guard_heap_bytes
FROM eligible
CROSS JOIN LATERAL __dba_pgstattuple_schema__.pgstattuple_approx(eligible.oid::pg_catalog.regclass) r
