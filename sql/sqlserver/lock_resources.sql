SELECT l.request_session_id AS session_id, l.request_request_id AS request_id,
    l.request_exec_context_id AS exec_context_id, l.request_owner_type,
    l.request_mode, l.request_status, l.request_type,
    l.resource_type, l.resource_subtype, l.resource_database_id,
    DB_NAME(l.resource_database_id) AS resource_database_name,
    DB_ID() AS connection_database_id,
    l.resource_associated_entity_id,
    RTRIM(l.resource_description) AS resource_description,
    l.resource_lock_partition,
    CONVERT(varchar(34), l.lock_owner_address, 1) AS lock_owner_address,
    CONVERT(varchar(34), wt.resource_address, 1) AS waiting_task_resource_address,
    wt.session_id AS waiting_task_session_id,
    wt.exec_context_id AS waiting_task_exec_context_id,
    wt.blocking_session_id AS waiting_task_blocker,
    wt.wait_type AS waiting_task_wait_type
FROM sys.dm_tran_locks AS l
LEFT JOIN sys.dm_os_waiting_tasks AS wt ON wt.resource_address = l.lock_owner_address
WHERE l.request_session_id <> @@SPID
    AND EXISTS (
        SELECT 1 FROM sys.dm_exec_requests AS r
        WHERE r.session_id <> @@SPID
          AND (r.blocking_session_id = l.request_session_id
               OR (r.session_id = l.request_session_id AND r.wait_type LIKE 'LCK_M_%'))
    )
ORDER BY l.resource_database_id, l.resource_type, l.resource_associated_entity_id,
    l.resource_description, l.resource_lock_partition, l.request_status, l.request_session_id;
