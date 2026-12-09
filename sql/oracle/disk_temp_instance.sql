SELECT tablespace_name, tablespace_size AS size_bytes,
 allocated_space AS allocated_bytes, free_space AS free_bytes,
 tablespace_size - free_space AS used_bytes, shared, inst_id
FROM dba_temp_free_space
ORDER BY tablespace_size - free_space DESC, tablespace_name, inst_id
