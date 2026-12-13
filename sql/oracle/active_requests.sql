SELECT TO_NUMBER(SYS_CONTEXT('USERENV', 'INSTANCE')) AS inst_id,
 s.sid, s.serial# AS serial_number, s.logon_time,
 s.sql_id, s.sql_child_number AS child_number,
 CASE WHEN 0/*dba_text_chars*/ = 0 THEN SUBSTR(q.sql_text, 1, 1000)
      ELSE SUBSTR4(q.sql_text, 1, 1000/*dba_text_chars*/) END AS sql_text,
 CASE WHEN s.sql_exec_start IS NOT NULL
  THEN ROUND((SYSDATE - s.sql_exec_start) * 86400)
  ELSE s.last_call_et END AS duration_seconds,
 CASE WHEN s.sql_exec_start IS NOT NULL THEN 'SQL_EXEC_START'
  ELSE 'LAST_CALL_ET_ACTIVE' END AS duration_source,
 s.last_call_et, q.elapsed_time AS sql_cumulative_elapsed_us,
 q.cpu_time AS sql_cumulative_cpu_us, q.buffer_gets AS sql_cumulative_buffer_gets,
 q.disk_reads AS sql_cumulative_disk_reads, q.executions AS sql_cumulative_executions,
 q.rows_processed AS sql_cumulative_rows_processed,
 s.port AS client_port, s.process AS client_process, s.osuser, s.action,
 s.module, s.machine, s.program, s.username, s.event, s.wait_class, s.state,
 s.status AS session_status, s.sql_exec_start,
 CASE WHEN s.state = 'WAITING' THEN s.wait_time_micro END AS current_wait_us,
 CASE WHEN q.sql_text IS NULL OR LENGTH(q.sql_text) >= 1000
   OR LENGTH4(q.sql_text) > 1000/*dba_text_chars*/ THEN 1 ELSE 0 END AS sql_text_truncated,
 s.blocking_session_status, s.blocking_session, s.blocking_instance
FROM v$session s LEFT JOIN v$sql q
 ON q.sql_id = s.sql_id AND q.child_number = s.sql_child_number
WHERE s.type = 'USER' AND s.status = 'ACTIVE'
 AND s.sql_id IS NOT NULL
 AND s.sid <> TO_NUMBER(SYS_CONTEXT('USERENV', 'SID'))
ORDER BY duration_seconds DESC NULLS LAST
