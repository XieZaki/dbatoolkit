SELECT s.session_id, s.login_name, s.original_login_name, s.nt_user_name,
    (SELECT CASE WHEN CONVERT(int, value_in_use) = 0 THEN @@MAX_CONNECTIONS
                 ELSE CONVERT(int, value_in_use) END
     FROM sys.configurations WHERE name = 'user connections') AS session_limit,
    s.host_name, s.program_name, s.host_process_id,
    s.client_interface_name,
    c.client_net_address, DB_NAME(s.database_id) AS database_name,
    s.status, s.login_time, s.last_request_start_time, s.last_request_end_time,
    s.open_transaction_count,
    CASE WHEN c.client_net_address IS NULL
        THEN 'Address unavailable: local transport, missing connection metadata or session changed'
        ELSE NULL END AS client_net_address_unavailable_reason,
    CASE WHEN DB_NAME(s.database_id) IS NULL
        THEN 'Database name unavailable: metadata visibility or session changed'
        ELSE NULL END AS database_name_unavailable_reason,
    CASE WHEN s.client_interface_name IS NULL
        THEN 'Client interface unavailable: session metadata or session changed'
        ELSE NULL END AS client_interface_name_unavailable_reason
FROM sys.dm_exec_sessions AS s
LEFT JOIN sys.dm_exec_connections AS c ON s.session_id = c.session_id
    AND c.parent_connection_id IS NULL
WHERE s.is_user_process = 1 AND s.session_id <> @@SPID
ORDER BY s.session_id;
