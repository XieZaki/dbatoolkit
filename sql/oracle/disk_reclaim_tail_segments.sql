WITH eligible_files AS (
    SELECT f.file_id, f.relative_fno, f.tablespace_name, f.file_name, f.bytes
    FROM dba_data_files f JOIN dba_tablespaces t ON t.tablespace_name = f.tablespace_name
    WHERE f.online_status IN ('ONLINE', 'SYSTEM') AND t.status IN ('ONLINE', 'READ ONLY')
),
ranked_extents AS (
    SELECT e.file_id, e.relative_fno, e.tablespace_name, e.owner, e.segment_name, e.segment_type,
           e.partition_name, e.block_id, e.blocks, e.bytes AS extent_bytes,
           e.block_id + e.blocks AS end_block_exclusive,
           ROW_NUMBER() OVER (
               PARTITION BY e.file_id, e.relative_fno, e.tablespace_name, e.owner,
                            e.segment_name, e.segment_type, e.partition_name
               ORDER BY e.block_id + e.blocks DESC, e.block_id DESC, e.extent_id DESC
           ) AS extent_rank
    FROM dba_extents e
    JOIN eligible_files f ON f.file_id = e.file_id AND f.relative_fno = e.relative_fno
        AND f.tablespace_name = e.tablespace_name
),
ranked_segments AS (
    SELECT e.*, COUNT(*) OVER (PARTITION BY file_id, relative_fno, tablespace_name) AS segment_count,
           ROW_NUMBER() OVER (
               PARTITION BY file_id, relative_fno, tablespace_name
               ORDER BY end_block_exclusive DESC, owner, segment_name, segment_type, partition_name
           ) AS segment_rank
    FROM ranked_extents e
    WHERE extent_rank = 1
)
SELECT * FROM (
    SELECT s.file_id, s.relative_fno, s.tablespace_name, f.file_name, f.bytes AS size_bytes,
           TO_NUMBER(SYS_CONTEXT('USERENV', 'CON_ID')) AS con_id, SYS_CONTEXT('USERENV', 'CON_NAME') AS con_name,
           SYS_CONTEXT('USERENV', 'DB_NAME') AS database_name,
           s.owner, s.segment_name, s.segment_type, s.partition_name,
           s.block_id, s.blocks, s.extent_bytes, s.end_block_exclusive, s.segment_count, s.segment_rank
    FROM ranked_segments s
    JOIN eligible_files f ON f.file_id = s.file_id AND f.relative_fno = s.relative_fno
        AND f.tablespace_name = s.tablespace_name
    WHERE s.segment_rank <= 10
    ORDER BY s.file_id, s.relative_fno, s.tablespace_name, s.segment_rank
)
WHERE ROWNUM <= 2001
