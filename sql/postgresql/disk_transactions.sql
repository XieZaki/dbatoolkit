SELECT a.pid, a.datid, a.backend_start, a.state, a.xact_start,
    statement_timestamp() AS transaction_sampled_at,
    EXTRACT(EPOCH FROM (statement_timestamp() - a.xact_start))::bigint AS transaction_age_seconds,
    a.query_start, a.wait_event_type, a.wait_event,
    a.backend_xid::text AS backend_xid, a.backend_xmin::text AS backend_xmin,
    LEFT(a.query, 16384/*dba_text_chars*/) AS query,
    length(a.query) > 16384/*dba_text_chars*/ AS query_truncated,
    'pg_stat_activity.query' AS source_text_view,
    'track_activity_query_size' AS source_text_setting,
    pg_size_bytes(current_setting('track_activity_query_size')) AS source_text_limit_bytes,
    current_setting('server_encoding') AS source_text_encoding,
    octet_length(a.query) AS source_text_bytes,
    a.usename, a.datname, a.application_name,
    a.client_addr::text AS client_addr, a.client_hostname, a.client_port
FROM pg_stat_activity AS a
WHERE a.pid <> pg_backend_pid() AND a.backend_type = 'client backend'
    AND a.xact_start IS NOT NULL
ORDER BY a.xact_start, a.pid;
