SELECT TOP (2) @@SPID AS observer_id, s.session_id, s.login_time, s.database_id,
       CONVERT(char(36), c.connection_id) AS connection_id,
       s.status AS session_status, s.last_request_start_time, s.last_request_end_time,
       CONVERT(varchar(128), c.most_recent_sql_handle, 2) AS recent_handle,
       r.request_id, r.database_id AS request_database_id, r.start_time,
       CONVERT(varchar(128), r.sql_handle, 2) AS sql_handle,
       r.statement_start_offset, r.statement_end_offset,
       CONVERT(char(64), HASHBYTES('SHA2_256', txt.text), 2) AS batch_sha256
FROM sys.dm_exec_sessions AS s
JOIN sys.dm_exec_connections AS c ON c.session_id = s.session_id
LEFT JOIN sys.dm_exec_requests AS r ON r.connection_id = c.connection_id
                                  AND r.session_id = s.session_id
OUTER APPLY sys.dm_exec_sql_text(r.sql_handle) AS txt
WHERE s.session_id = ? AND c.connection_id = CONVERT(uniqueidentifier, ?)
  AND s.session_id <> @@SPID AND s.is_user_process = 1
