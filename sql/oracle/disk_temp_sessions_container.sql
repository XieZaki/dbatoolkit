SELECT TO_NUMBER(SYS_CONTEXT('USERENV', 'INSTANCE')) AS inst_id,
 s.con_id, s.sid, s.serial# AS serial_number, s.logon_time, s.username, s.machine, s.module,
 s.sql_id AS current_sql_id, u.tablespace AS tablespace_name, u.segtype AS segment_type,
 SUM(u.blocks * t.block_size) AS allocated_bytes,
 SUM(SUM(u.blocks * t.block_size)) OVER (PARTITION BY s.sid, s.serial#) AS session_allocated_bytes,
 COUNT(*) AS segment_count,
 CASE WHEN COUNT(u.sql_id) = COUNT(*) AND COUNT(DISTINCT u.sql_id) = 1
      THEN MIN(u.sql_id) END AS segment_sql_id
FROM v$tempseg_usage u
JOIN v$session s ON s.saddr = u.session_addr AND s.serial# = u.session_num AND s.con_id = u.con_id
JOIN dba_tablespaces t ON t.tablespace_name = u.tablespace
WHERE u.contents = 'TEMPORARY' AND s.type = 'USER' AND s.con_id = TO_NUMBER(SYS_CONTEXT('USERENV', 'CON_ID'))
GROUP BY s.con_id, s.sid, s.serial#, s.logon_time, s.username, s.machine, s.module, s.sql_id, u.tablespace, u.segtype
ORDER BY session_allocated_bytes DESC, s.sid, s.serial#, u.tablespace, u.segtype
