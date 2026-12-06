SELECT l.pid, a.backend_start, a.datid, a.datname, l.locktype, l.database, l.relation,
    l.page, l.tuple, l.virtualxid, l.transactionid::text,
    l.classid, l.objid, l.objsubid, l.mode, l.granted, l.fastpath,
    NULL::timestamptz AS waitstart, statement_timestamp() AS lock_sampled_at,
    NULL::bigint AS lock_wait_ms,
    n.nspname AS object_schema, c.relname AS object_name, db.datname AS lock_database_name,
    CASE WHEN l.relation IS NULL THEN 'NOT_APPLICABLE'
         WHEN l.database <> 0 AND l.database IS DISTINCT FROM
              (SELECT oid FROM pg_database WHERE datname = current_database()) THEN 'CROSS_DATABASE'
         WHEN c.oid IS NULL THEN 'CATALOG_ROW_NOT_OBSERVED'
         WHEN n.nspname IS NULL THEN 'SCHEMA_METADATA_NOT_OBSERVED'
         ELSE 'RESOLVED' END AS object_resolution
FROM pg_locks AS l
LEFT JOIN pg_stat_activity AS a ON a.pid = l.pid
LEFT JOIN pg_database AS db ON db.oid = l.database
LEFT JOIN pg_class AS c ON c.oid = l.relation
    AND (l.database = (SELECT oid FROM pg_database WHERE datname = current_database())
         OR (l.database = 0 AND c.relisshared))
LEFT JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE l.pid = ANY(%s::int[])
ORDER BY l.pid, l.granted, l.locktype, l.mode;

