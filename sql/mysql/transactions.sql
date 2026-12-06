SELECT x.trx_id, x.trx_state, x.trx_started, x.trx_wait_started,
    x.trx_mysql_thread_id, LEFT(x.trx_query, 16384/*dba_text_chars*/) AS trx_query,
    CHAR_LENGTH(x.trx_query) > 16384/*dba_text_chars*/ AS query_truncated,
    x.trx_tables_locked, x.trx_rows_locked, x.trx_rows_modified,
    CASE WHEN x.trx_started <= NOW(6)
         THEN TIMESTAMPDIFF(SECOND, x.trx_started, NOW(6)) END AS transaction_age_seconds,
    CASE WHEN x.trx_state = 'LOCK WAIT'
              AND x.trx_wait_started BETWEEN x.trx_started AND NOW(6)
         THEN TIMESTAMPDIFF(MICROSECOND, x.trx_wait_started, NOW(6)) DIV 1000
    END AS innodb_lock_wait_ms,
    t.thread_id, t.processlist_command AS command_name,
    t.processlist_user AS user_name, t.processlist_host AS host_raw,
    t.processlist_db AS database_name
FROM information_schema.innodb_trx AS x
LEFT JOIN performance_schema.threads AS t
    ON t.processlist_id = x.trx_mysql_thread_id
ORDER BY x.trx_started;
