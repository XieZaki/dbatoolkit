SELECT TOP (4097) v.database_id, v.file_id, v.vlf_begin_offset, v.vlf_size_mb,
 v.vlf_sequence_number, v.vlf_active, v.vlf_status, v.vlf_parity,
 v.vlf_first_lsn, v.vlf_create_lsn,
 CONVERT(varchar(36), f.file_guid) AS file_guid, f.name AS file_name,
 f.type_desc AS file_type, f.state_desc AS file_state, CAST(f.size AS bigint) * 8192 AS file_size_bytes,
 COUNT_BIG(*) OVER () AS visible_vlf_count
FROM sys.dm_db_log_info(DB_ID()) AS v
LEFT JOIN sys.database_files AS f ON v.database_id = DB_ID() AND f.file_id = v.file_id
ORDER BY v.database_id, v.file_id, v.vlf_begin_offset
