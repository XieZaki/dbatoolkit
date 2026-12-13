SELECT e.extversion AS extension_version, n.nspname AS extension_schema, p.oid AS function_oid,
       pg_catalog.has_schema_privilege(n.oid, 'USAGE') AS schema_usage,
       pg_catalog.has_function_privilege(p.oid, %s) AS function_execute
FROM pg_catalog.pg_extension e
JOIN pg_catalog.pg_namespace n ON n.oid = e.extnamespace
LEFT JOIN pg_catalog.pg_proc p ON p.pronamespace = n.oid AND p.proname = 'pgstattuple_approx'
    AND p.pronargs = 1 AND p.proargtypes[0] = 'pg_catalog.regclass'::pg_catalog.regtype
    AND p.prokind = 'f' AND p.prorettype = 'pg_catalog.record'::pg_catalog.regtype
    AND EXISTS (SELECT 1 FROM pg_catalog.pg_depend m
                WHERE m.classid = 'pg_catalog.pg_proc'::pg_catalog.regclass AND m.objid = p.oid
                  AND m.refclassid = 'pg_catalog.pg_extension'::pg_catalog.regclass
                  AND m.refobjid = e.oid AND m.deptype = 'e')
WHERE e.extname = 'pgstattuple'
