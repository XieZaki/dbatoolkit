WITH runtime AS (
 SELECT pg_is_in_recovery() AS in_recovery
), positions AS (
 SELECT in_recovery,
        CASE WHEN in_recovery THEN pg_last_wal_receive_lsn() ELSE pg_current_wal_lsn() END AS current_lsn,
        CASE WHEN in_recovery THEN pg_last_wal_replay_lsn() END AS replay_lsn
 FROM runtime
)
SELECT in_recovery, current_lsn::text AS current_lsn, replay_lsn::text AS local_replay_lsn,
 CASE WHEN in_recovery AND current_lsn >= replay_lsn
      THEN pg_wal_lsn_diff(current_lsn, replay_lsn) END AS receive_replay_distance_bytes,
 current_setting('wal_keep_size') AS wal_keep_size,
 current_setting('max_slot_wal_keep_size') AS max_slot_wal_keep_size,
 current_setting('max_wal_size') AS max_wal_size
FROM positions
