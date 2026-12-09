SELECT slot_name, slot_type, active, active_pid, database, plugin,
 xmin::text AS xmin, catalog_xmin::text AS catalog_xmin, restart_lsn::text AS restart_lsn,
 confirmed_flush_lsn::text AS confirmed_flush_lsn,
 CASE WHEN restart_lsn <= local_lsn THEN pg_wal_lsn_diff(local_lsn, restart_lsn)
 END AS retained_wal_estimate_bytes, wal_status, safe_wal_size, invalidation_reason, inactive_since, synced
FROM pg_replication_slots CROSS JOIN (
 SELECT CASE WHEN pg_is_in_recovery() THEN pg_last_wal_receive_lsn() ELSE pg_current_wal_lsn() END AS local_lsn
) AS progress
ORDER BY slot_name
