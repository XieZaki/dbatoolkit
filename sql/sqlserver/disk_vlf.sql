SELECT recovery_model, total_vlf_count, active_vlf_count, total_log_size_mb, active_log_size_mb,
 log_truncation_holdup_reason, log_backup_time
FROM sys.dm_db_log_stats(DB_ID())
