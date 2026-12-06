SELECT TO_NUMBER(SYS_CONTEXT('USERENV', 'INSTANCE')) AS inst_id,
 s.sid, s.serial# AS serial_number, s.logon_time, s.prev_sql_id, s.prev_child_number,
 CASE WHEN LENGTH(q.sql_text) >= 1000 OR LENGTH4(q.sql_text) > 1000/*dba_text_chars*/
   THEN 1 ELSE 0 END AS previous_sql_truncated,
 CASE WHEN 0/*dba_text_chars*/ = 0 THEN SUBSTR(q.sql_text, 1, 1000)
      ELSE SUBSTR4(q.sql_text, 1, 1000/*dba_text_chars*/) END AS previous_sql_text
FROM v$session s LEFT JOIN v$sql q
 ON q.sql_id = s.prev_sql_id AND q.child_number = s.prev_child_number
WHERE s.type = 'USER' AND s.blocking_session IS NULL
 AND (s.status <> 'ACTIVE' OR s.sql_id IS NULL) AND s.prev_sql_id IS NOT NULL
 AND EXISTS (SELECT 1 FROM v$session w WHERE w.blocking_session = s.sid AND w.blocking_session_status = 'VALID'
  AND w.blocking_instance = TO_NUMBER(SYS_CONTEXT('USERENV', 'INSTANCE')))
