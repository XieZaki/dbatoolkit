SELECT m.tablespace_name, m.used_space * t.block_size AS used_bytes,
 f.allocated_bytes, f.file_limit_bytes,
 m.tablespace_size * t.block_size AS effective_limit_bytes,
 GREATEST(0, m.tablespace_size * t.block_size - f.allocated_bytes) AS effective_extendable_bytes,
 m.used_percent, t.contents, t.status AS tablespace_status, t.retention
FROM dba_tablespace_usage_metrics m
JOIN dba_tablespaces t ON t.tablespace_name = m.tablespace_name
LEFT JOIN (
 SELECT tablespace_name, SUM(bytes) AS allocated_bytes,
        SUM(CASE WHEN autoextensible = 'YES' THEN GREATEST(bytes, maxbytes) ELSE bytes END) AS file_limit_bytes
 FROM dba_data_files GROUP BY tablespace_name
) f ON f.tablespace_name = m.tablespace_name
WHERE t.contents <> 'TEMPORARY'
ORDER BY m.used_percent DESC, m.tablespace_name
