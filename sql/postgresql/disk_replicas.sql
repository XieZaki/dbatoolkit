SELECT pid, backend_start, application_name, client_addr::text AS client_addr,
 state, sync_state, replay_lag,
 sent_lsn::text AS sent_lsn, write_lsn::text AS write_lsn, flush_lsn::text AS flush_lsn,
 replay_lsn::text AS replay_lsn,
 EXTRACT(EPOCH FROM write_lag)::double precision AS write_lag_seconds,
 EXTRACT(EPOCH FROM flush_lag)::double precision AS flush_lag_seconds,
 EXTRACT(EPOCH FROM replay_lag)::double precision AS replay_lag_seconds,
 CASE WHEN sent_lsn >= replay_lsn THEN pg_wal_lsn_diff(sent_lsn, replay_lsn) END AS sent_replay_distance_bytes
FROM pg_stat_replication
ORDER BY application_name, pid
