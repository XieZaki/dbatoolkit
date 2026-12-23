SELECT TO_NUMBER(SYS_CONTEXT('USERENV', 'INSTANCE')) AS inst_id,
 s.sid AS blocked_sid, s.serial# AS blocked_serial_number, s.logon_time AS blocked_logon_time,
 b.sid AS blocker_sid, b.serial# AS blocker_serial_number, b.logon_time AS blocker_logon_time,
 s.seq# AS wait_sequence, s.con_id,
 s.row_wait_obj# AS row_wait_obj,
 w.type AS lock_type, w.id1 AS lock_id1, w.id2 AS lock_id2,
 w.request AS request_mode, h.lmode AS held_mode, h.block AS block_flag,
 o.owner AS object_schema, o.object_name, o.object_type, o.subobject_name, o.data_object_id,
 SYS_CONTEXT('USERENV', 'DB_NAME') AS database_name,
 CASE WHEN w.type = 'TX' AND s.event = 'enq: TX - row lock contention'
       AND s.row_wait_obj# > 0 THEN s.row_wait_obj#
      WHEN w.type = 'TM' THEN w.id1 END AS object_id,
 CASE WHEN w.type = 'TM' THEN 'V$LOCK.ID1'
      WHEN w.type = 'TX' AND s.event = 'enq: TX - row lock contention'
       AND s.row_wait_obj# > 0 THEN 'V$SESSION.ROW_WAIT_OBJ#' END AS object_id_source
FROM v$session s
JOIN v$session b ON b.sid = s.blocking_session AND b.con_id = s.con_id
JOIN v$lock w ON w.sid = s.sid AND w.con_id = s.con_id AND w.request > 0
JOIN v$lock h ON h.sid = b.sid AND h.con_id = w.con_id
 AND h.type = w.type AND h.id1 = w.id1 AND h.id2 = w.id2 AND h.lmode > 0
LEFT JOIN all_objects o ON o.object_type IN ('TABLE', 'TABLE PARTITION', 'TABLE SUBPARTITION')
 AND o.object_id =
 CASE WHEN w.type = 'TM' THEN w.id1
      WHEN w.type = 'TX' AND s.event = 'enq: TX - row lock contention'
           AND s.row_wait_obj# > 0 THEN s.row_wait_obj# END
WHERE s.type = 'USER' AND s.blocking_session_status = 'VALID' AND s.state = 'WAITING'
 AND s.blocking_instance = TO_NUMBER(SYS_CONTEXT('USERENV', 'INSTANCE'))
 AND s.con_id = TO_NUMBER(SYS_CONTEXT('USERENV', 'CON_ID'))
