SELECT (SELECT COUNT(*) FROM v$log_history
        WHERE first_time >= SYSDATE - 1) AS redo_switches_24h,
       COUNT(*) AS archived_count_24h,
       CASE WHEN COUNT(log_bytes) = COUNT(*) THEN COALESCE(SUM(log_bytes), 0) END AS archived_bytes_24h
FROM (
 SELECT MAX(CASE WHEN blocks > 0 AND block_size > 0 THEN blocks * block_size END) AS log_bytes
 FROM v$archived_log
 WHERE archived = 'YES' AND completion_time IS NOT NULL AND creator NOT IN ('RMAN', 'SRMN')
 GROUP BY resetlogs_change#, resetlogs_time, thread#, sequence#, first_change#
 HAVING MIN(completion_time) >= SYSDATE - 1
)
