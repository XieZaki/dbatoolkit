SELECT TOP (8192) DB_NAME() AS database_name, DB_ID() AS database_id, f.file_id, f.name AS file_name,
 CONVERT(varchar(36), f.file_guid) AS file_guid,
 f.physical_name AS physical_path, fg.name AS filegroup_name, f.data_space_id,
 f.type_desc AS file_type, f.state_desc AS file_state, CAST(f.size AS bigint) * 8192 AS size_bytes,
 u.used_pages, u.used_pages * 8192 AS used_bytes,
 (CAST(f.size AS bigint) - u.used_pages) * 8192 AS free_bytes,
 f.max_size, f.growth, f.is_percent_growth,
 (SELECT COUNT(*) FROM sys.database_files) AS visible_file_count
FROM sys.database_files AS f
LEFT JOIN sys.filegroups AS fg ON fg.data_space_id = f.data_space_id
CROSS APPLY (SELECT CASE WHEN f.type = 0 AND f.state = 0
    THEN CAST(FILEPROPERTY(f.name, 'SpaceUsed') AS bigint) END AS used_pages) AS u
WHERE f.file_id > ?
ORDER BY f.file_id
