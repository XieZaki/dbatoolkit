SELECT owner, segment_name, partition_name, segment_type, tablespace_name, bytes AS allocated_bytes
FROM dba_segments
ORDER BY bytes DESC, owner, segment_name, segment_type, partition_name, tablespace_name
