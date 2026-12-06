SELECT 'THREADS' AS client_host_source, t.processlist_id, t.thread_id, t.processlist_user AS user_name,
    t.processlist_host AS host_raw, t.processlist_db AS database_name,
    t.processlist_command AS command_name, t.processlist_state AS state_name,
    LEFT(e.sql_text, 16384/*dba_text_chars*/) AS sql_text,
    CHAR_LENGTH(e.sql_text) > 16384/*dba_text_chars*/ AS sql_text_truncated,
    'performance_schema.events_statements_current.SQL_TEXT' AS source_text_view,
    'performance_schema_max_sql_text_length' AS source_text_setting,
    @@GLOBAL.performance_schema_max_sql_text_length AS source_text_limit_bytes,
    OCTET_LENGTH(e.sql_text) AS source_text_bytes,
    GREATEST(COALESCE(CAST(e.timer_wait / 1000000000 AS UNSIGNED), 0),
             COALESCE(t.processlist_time * 1000, 0)) AS duration_ms,
    e.rows_examined, e.rows_affected,
    w.event_name AS current_wait,
    CASE WHEN w.nesting_event_type = 'STATEMENT' AND w.nesting_event_id = e.event_id
         THEN 1 ELSE 0 END AS wait_matches_statement
FROM performance_schema.threads AS t
JOIN performance_schema.events_statements_current AS e
    ON e.thread_id = t.thread_id AND e.end_event_id IS NULL
LEFT JOIN performance_schema.events_waits_current AS w
    ON w.thread_id = t.thread_id AND w.end_event_id IS NULL
WHERE t.type = 'FOREGROUND' AND t.processlist_id IS NOT NULL
    AND t.processlist_id <> CONNECTION_ID() AND e.sql_text IS NOT NULL
ORDER BY duration_ms DESC;
