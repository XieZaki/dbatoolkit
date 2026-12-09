SELECT drs.database_id, DB_NAME(drs.database_id) AS database_name,
 CONVERT(varchar(36), drs.replica_id) AS replica_id, ag.name AS group_name,
 ar.replica_server_name, drs.is_local, ars.role_desc, drs.synchronization_state_desc,
 drs.synchronization_health_desc, drs.is_suspended, drs.suspend_reason_desc,
 drs.log_send_queue_size, drs.redo_queue_size
FROM sys.dm_hadr_database_replica_states AS drs
LEFT JOIN sys.availability_replicas AS ar ON ar.replica_id = drs.replica_id AND ar.group_id = drs.group_id
LEFT JOIN sys.availability_groups AS ag ON ag.group_id = drs.group_id
LEFT JOIN sys.dm_hadr_availability_replica_states AS ars ON ars.group_id = drs.group_id AND ars.replica_id = drs.replica_id
WHERE drs.database_id = DB_ID()
ORDER BY drs.is_local DESC, ar.replica_server_name, drs.replica_id
