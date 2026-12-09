SELECT st.session_id, a.transaction_id, a.name AS transaction_name, a.transaction_begin_time,
 a.transaction_type, a.transaction_state, s.login_time, s.login_name, s.host_name, s.program_name,
 s.status AS session_status, DB_ID() AS database_id,
 db.database_transaction_log_bytes_used AS transaction_log_used_bytes,
 db.database_transaction_log_bytes_reserved AS transaction_log_reserved_bytes,
 CAST(DATEDIFF(DAY, a.transaction_begin_time, q.sampled_at) AS bigint) * 86400
 + DATEDIFF(SECOND, DATEADD(DAY, DATEDIFF(DAY, a.transaction_begin_time, q.sampled_at),
     a.transaction_begin_time), q.sampled_at) AS transaction_age_seconds
FROM sys.dm_tran_session_transactions AS st
JOIN sys.dm_tran_active_transactions AS a ON a.transaction_id = st.transaction_id
JOIN sys.dm_tran_database_transactions AS db ON db.transaction_id = a.transaction_id AND db.database_id = DB_ID()
JOIN sys.dm_exec_sessions AS s ON s.session_id = st.session_id
CROSS JOIN (SELECT GETDATE() AS sampled_at) q
WHERE s.is_user_process = 1 AND st.session_id <> @@SPID
ORDER BY a.transaction_begin_time, st.session_id, a.transaction_id
