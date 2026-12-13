SELECT a.pid, a.datid, a.datname, a.usename, a.application_name,
    current_setting('max_connections')::integer AS session_limit,
    a.client_addr::text AS client_addr, a.client_hostname, a.client_port,
    a.backend_start, a.xact_start, a.query_start, a.state_change,
    a.wait_event_type, a.wait_event, a.state,
    a.backend_xid::text AS backend_xid, a.backend_xmin::text AS backend_xmin,
    LEFT(a.query, 16384/*dba_text_chars*/) AS query, length(a.query) > 16384/*dba_text_chars*/ AS query_truncated,
    'pg_stat_activity.query' AS source_text_view,
    'track_activity_query_size' AS source_text_setting,
    pg_size_bytes(current_setting('track_activity_query_size')) AS source_text_limit_bytes,
    current_setting('server_encoding') AS source_text_encoding,
    octet_length(a.query) AS source_text_bytes,
    a.datname = current_database() AS source_same_database,
    CASE WHEN a.state = 'active' AND a.query_start IS NOT NULL
         THEN (EXTRACT(EPOCH FROM (clock_timestamp() - a.query_start)) * 1000)::bigint
         ELSE NULL END AS duration_ms,
    CASE WHEN a.xact_start IS NOT NULL
         THEN EXTRACT(EPOCH FROM (clock_timestamp() - a.xact_start))::bigint
         ELSE NULL END AS transaction_age_seconds
FROM pg_stat_activity AS a
WHERE a.pid <> pg_backend_pid() AND a.backend_type = 'client backend'
ORDER BY a.pid;
