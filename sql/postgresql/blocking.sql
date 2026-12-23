WITH activity AS MATERIALIZED (
    SELECT pid, backend_start, datid, datname, wait_event_type, wait_event, backend_type
    FROM pg_stat_activity
)
SELECT a.pid AS blocked_pid, blockers.blocker_pid,
    blockers.native_order, statement_timestamp() AS edge_sampled_at,
    a.backend_start AS blocked_backend_start, owner.backend_start AS blocker_backend_start,
    a.datid AS blocked_datid, owner.datid AS blocker_datid,
    a.datname AS blocked_datname, owner.datname AS blocker_datname,
    a.wait_event_type, a.wait_event
FROM activity AS a
CROSS JOIN LATERAL unnest(pg_blocking_pids(a.pid)) WITH ORDINALITY AS blockers(blocker_pid, native_order)
LEFT JOIN activity AS owner ON owner.pid = blockers.blocker_pid
WHERE a.pid <> pg_backend_pid() AND a.backend_type = 'client backend'
ORDER BY a.pid, blockers.native_order;
