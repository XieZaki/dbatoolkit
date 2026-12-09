SELECT tablespace_name, file_id, relative_fno, file_name, bytes AS size_bytes, user_bytes,
 COUNT(*) OVER () AS visible_file_count,
 autoextensible, maxbytes, status AS file_status, online_status,
 CASE WHEN autoextensible = 'YES' THEN GREATEST(0, maxbytes - bytes) ELSE 0 END AS configured_extendable_bytes
FROM dba_data_files ORDER BY bytes DESC, file_id
