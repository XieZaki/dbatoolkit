SELECT DISTINCT waiter.processlist_id AS blocked_pid,
    holder.processlist_id AS blocker_pid,
    w.requesting_thread_id AS blocked_thread_id,
    w.blocking_thread_id AS blocker_thread_id,
    w.requesting_engine_transaction_id AS blocked_transaction_id,
    w.blocking_engine_transaction_id AS blocker_transaction_id,
    w.engine AS lock_engine, w.requesting_engine_lock_id AS requested_lock_id,
    w.blocking_engine_lock_id AS held_lock_id,
    requested.lock_type AS requested_lock_type,
    requested.lock_mode AS requested_lock_mode,
    requested.lock_status AS requested_lock_status,
    requested.object_schema AS requested_object_schema,
    requested.object_name AS requested_object_name,
    requested.partition_name AS requested_partition_name,
    requested.index_name AS requested_index_name,
    held.lock_type AS held_lock_type,
    held.lock_mode AS held_lock_mode,
    held.lock_status AS held_lock_status,
    held.object_schema AS held_object_schema,
    held.object_name AS held_object_name,
    held.partition_name AS held_partition_name,
    held.index_name AS held_index_name
FROM performance_schema.data_lock_waits AS w
LEFT JOIN performance_schema.data_locks AS requested
    ON requested.engine = w.engine AND requested.engine_lock_id = w.requesting_engine_lock_id
LEFT JOIN performance_schema.data_locks AS held
    ON held.engine = w.engine AND held.engine_lock_id = w.blocking_engine_lock_id
LEFT JOIN performance_schema.threads AS waiter
    ON waiter.thread_id = w.requesting_thread_id
LEFT JOIN performance_schema.threads AS holder
    ON holder.thread_id = w.blocking_thread_id
ORDER BY blocked_pid, blocker_pid, lock_engine, requested_lock_id, held_lock_id;
