SELECT VERSION() AS server_version, CURRENT_USER() AS monitor_user,
    @@version_comment AS version_comment,
    @@performance_schema AS performance_schema_enabled,
    CONNECTION_ID() AS connection_id,
    consumers.statements_consumer, consumers.waits_consumer, consumers.history_consumer
FROM (
    SELECT COUNT(CASE WHEN name = 'events_statements_current' THEN 1 END) AS statements_consumer,
           COUNT(CASE WHEN name = 'events_waits_current' THEN 1 END) AS waits_consumer,
           COUNT(CASE WHEN name = 'events_statements_history' THEN 1 END) AS history_consumer
    FROM performance_schema.setup_consumers
    WHERE enabled = 'YES'
      AND name IN ('events_statements_current', 'events_waits_current', 'events_statements_history')
) AS consumers;
