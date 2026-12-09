SELECT recovery_model_desc, log_reuse_wait_desc, is_cdc_enabled
FROM sys.databases WHERE database_id = DB_ID()
