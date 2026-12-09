SELECT TO_NUMBER(SYS_CONTEXT('USERENV', 'INSTANCE')) AS inst_id, dest_id, status, destination, type, database_mode, recovery_mode, error,
 archived_thread# AS archived_thread, archived_seq# AS archived_sequence,
 applied_thread# AS applied_thread, applied_seq# AS applied_sequence
FROM v$archive_dest_status WHERE status <> 'INACTIVE'
ORDER BY dest_id
