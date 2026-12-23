SELECT TOP (2) s.session_id, s.login_time, DB_ID() AS database_id,
       CONVERT(char(36), r.connection_id) AS connection_id,
       CONVERT(char(64), HASHBYTES('SHA2_256', s.original_security_id), 2) AS principal_hash,
       CONVERT(int, SERVERPROPERTY('ProductMajorVersion')) AS major_version,
       @@TRANCOUNT AS transaction_count
FROM sys.dm_exec_sessions AS s
JOIN sys.dm_exec_requests AS r ON r.session_id = s.session_id
WHERE s.session_id = @@SPID AND s.is_user_process = 1
  AND s.security_id = s.original_security_id
