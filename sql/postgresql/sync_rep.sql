SELECT n.in_recovery, n.current_lsn::text AS current_lsn,
       c.setting AS synchronous_commit, c.source AS commit_source, c.unit AS commit_unit,
       s.setting AS synchronous_standby_names, s.source AS standby_source, s.unit AS standby_unit,
       r.pid, r.application_name, r.client_addr::text AS client_addr, r.state,
       r.sync_state, r.sync_priority, r.sent_lsn::text AS sent_lsn,
       r.write_lsn::text AS write_lsn, r.flush_lsn::text AS flush_lsn,
       r.replay_lsn::text AS replay_lsn, r.write_lag::text AS write_lag,
       r.flush_lag::text AS flush_lag, r.replay_lag::text AS replay_lag, r.reply_time,
       pg_wal_lsn_diff(n.current_lsn, r.sent_lsn) AS send_bytes,
       pg_wal_lsn_diff(r.sent_lsn, r.write_lsn) AS write_bytes,
       pg_wal_lsn_diff(r.write_lsn, r.flush_lsn) AS flush_bytes,
       pg_wal_lsn_diff(r.flush_lsn, r.replay_lsn) AS replay_bytes
FROM (SELECT pg_is_in_recovery() AS in_recovery,
             CASE WHEN NOT pg_is_in_recovery() THEN pg_current_wal_lsn() END AS current_lsn) AS n
LEFT JOIN pg_settings AS c ON c.name = 'synchronous_commit'
LEFT JOIN pg_settings AS s ON s.name = 'synchronous_standby_names'
LEFT JOIN pg_stat_replication AS r ON true
ORDER BY r.pid
LIMIT 101;
