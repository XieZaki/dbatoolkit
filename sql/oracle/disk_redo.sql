SELECT d.log_mode, d.dbid, d.name AS db_name, d.db_unique_name, d.database_role,
 d.open_mode, d.flashback_on, i.instance_number AS inst_id, i.instance_name,
 i.thread# AS redo_thread, i.parallel AS cluster_mode,
 TO_CHAR(SYSTIMESTAMP, 'YYYY-MM-DD"T"HH24:MI:SSTZH:TZM') AS database_sampled_at
FROM v$database d CROSS JOIN v$instance i
