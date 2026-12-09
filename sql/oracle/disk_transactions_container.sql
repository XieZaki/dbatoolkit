SELECT TO_NUMBER(SYS_CONTEXT('USERENV', 'INSTANCE')) AS inst_id,
 s.con_id, s.sid, s.serial# AS serial_number, s.logon_time,
 t.xidusn || '.' || t.xidslot || '.' || t.xidsqn AS xid,
 t.start_date AS transaction_start_time, SYSDATE AS transaction_sampled_at,
 ROUND((SYSDATE - t.start_date) * 86400) AS transaction_age_seconds,
 t.used_ublk, t.used_urec, t.status AS transaction_status,
 s.username, s.machine, s.port AS client_port, s.program, s.module,
 s.event, s.wait_class, s.state, s.status AS session_status,
 s.sql_id, s.sql_child_number AS child_number, s.prev_sql_id,
 CASE WHEN 0/*dba_text_chars*/ = 0 THEN SUBSTR(q.sql_text, 1, 1000)
      ELSE SUBSTR4(q.sql_text, 1, 1000/*dba_text_chars*/) END AS sql_text,
 CASE WHEN q.sql_text IS NULL THEN NULL
      WHEN LENGTH(q.sql_text) >= 1000 OR LENGTH4(q.sql_text) > 1000/*dba_text_chars*/ THEN 1
      ELSE 0 END AS sql_text_truncated,
 'V$SQL.SQL_TEXT' AS source_text_view, LENGTHB(q.sql_text) AS source_text_bytes
FROM v$transaction t JOIN v$session s ON s.taddr = t.addr AND s.con_id = t.con_id
LEFT JOIN v$sql q ON s.status = 'ACTIVE' AND q.sql_id = s.sql_id
 AND q.con_id = s.con_id AND q.address = s.sql_address AND q.child_number = s.sql_child_number
WHERE s.type = 'USER' AND s.con_id = TO_NUMBER(SYS_CONTEXT('USERENV', 'CON_ID'))
ORDER BY t.start_date, s.sid, s.serial#
