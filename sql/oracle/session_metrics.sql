SELECT TO_NUMBER(SYS_CONTEXT('USERENV', 'INSTANCE')) AS inst_id,
 s.sid, s.serial# AS serial_number, s.logon_time,
 MAX(CASE WHEN n.name = 'CPU used by this session' THEN st.value * 10 END) AS session_cpu_ms,
 MAX(CASE WHEN n.name = 'session pga memory' THEN st.value END) AS session_pga_bytes,
 MAX(CASE WHEN n.name = 'physical reads' THEN st.value END) AS session_physical_reads,
 MAX(CASE WHEN n.name = 'session logical reads' THEN st.value END) AS session_logical_reads
FROM v$session s
JOIN v$sesstat st ON st.sid = s.sid
JOIN v$statname n ON n.statistic# = st.statistic#
WHERE s.type = 'USER' AND s.status = 'ACTIVE' AND s.sql_id IS NOT NULL
 AND s.sid <> TO_NUMBER(SYS_CONTEXT('USERENV', 'SID'))
 AND n.name IN ('CPU used by this session', 'session pga memory', 'physical reads', 'session logical reads')
GROUP BY s.sid, s.serial#, s.logon_time
