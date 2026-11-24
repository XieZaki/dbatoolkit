SELECT c.session_id, c.connection_id, c.parent_connection_id, c.client_net_address,
    c.client_tcp_port, c.connect_time, s.login_time AS session_login_time,
    c.protocol_type, c.net_transport, bounded_text.last_sql,
    CASE WHEN DATALENGTH(t.text) > 32768
      OR DATALENGTH(original_text.last_sql) > DATALENGTH(bounded_text.last_sql)
      THEN 1 ELSE 0 END AS last_sql_truncated
FROM sys.dm_exec_connections AS c
JOIN sys.dm_exec_sessions AS s ON s.session_id = c.session_id
OUTER APPLY sys.dm_exec_sql_text(c.most_recent_sql_handle) AS t
CROSS APPLY (SELECT CAST(0/*dba_text_bytes*/ AS int) AS max_bytes) AS text_policy
CROSS APPLY (SELECT LEFT(t.text, 16384) AS last_sql) AS original_text
CROSS APPLY (SELECT CONVERT(varbinary(max), original_text.last_sql) AS last_sql) AS text_bytes
CROSS APPLY (
    SELECT CASE WHEN DATALENGTH(text_bytes.last_sql) < text_policy.max_bytes
           THEN DATALENGTH(text_bytes.last_sql) ELSE text_policy.max_bytes END AS last_sql
) AS text_ends
CROSS APPLY (
    SELECT CASE WHEN text_policy.max_bytes = 0 THEN original_text.last_sql
           ELSE CONVERT(nvarchar(max), SUBSTRING(text_bytes.last_sql, 1,
                CASE WHEN text_ends.last_sql > 0
                     AND SUBSTRING(text_bytes.last_sql, text_ends.last_sql, 1) BETWEEN 0xD8 AND 0xDB
                     THEN text_ends.last_sql - 2 ELSE text_ends.last_sql END)) END AS last_sql
) AS bounded_text
WHERE s.is_user_process = 1 AND c.session_id <> @@SPID
ORDER BY c.session_id, c.connect_time DESC;
