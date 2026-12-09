WITH target_files AS (
    SELECT f.file_id, f.relative_fno, f.tablespace_name, f.file_name, f.bytes AS size_bytes,
           f.blocks AS file_blocks, f.user_blocks, f.autoextensible, f.maxbytes, f.online_status,
           t.block_size, t.min_extlen, t.contents, t.status AS tablespace_status,
           COUNT(*) OVER () AS visible_file_count
    FROM dba_data_files f JOIN dba_tablespaces t ON t.tablespace_name = f.tablespace_name
),
used_extents AS (
    SELECT e.file_id, e.relative_fno, e.tablespace_name,
           COUNT(*) AS used_extent_count, MAX(e.block_id + e.blocks) AS hwm_end_block
    FROM dba_extents e JOIN target_files f ON f.file_id = e.file_id
         AND f.relative_fno = e.relative_fno AND f.tablespace_name = e.tablespace_name
    WHERE f.online_status IN ('ONLINE', 'SYSTEM') AND f.tablespace_status IN ('ONLINE', 'READ ONLY')
    GROUP BY e.file_id, e.relative_fno, e.tablespace_name
),
free_order AS (
    SELECT s.file_id, s.relative_fno, s.tablespace_name, s.block_id, s.blocks,
           LAG(s.block_id + s.blocks) OVER (
               PARTITION BY s.file_id, s.relative_fno, s.tablespace_name ORDER BY s.block_id
           ) AS previous_end
    FROM dba_free_space s JOIN target_files f ON f.file_id = s.file_id
         AND f.relative_fno = s.relative_fno AND f.tablespace_name = s.tablespace_name
    WHERE f.online_status IN ('ONLINE', 'SYSTEM') AND f.tablespace_status IN ('ONLINE', 'READ ONLY')
),
free_groups AS (
    SELECT o.*, SUM(CASE WHEN previous_end = block_id THEN 0 ELSE 1 END) OVER (
               PARTITION BY file_id, relative_fno, tablespace_name ORDER BY block_id
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
           ) AS chunk_id
    FROM free_order o
),
free_runs AS (
    SELECT file_id, relative_fno, tablespace_name, MIN(block_id) AS start_block,
           MAX(block_id + blocks) AS end_block, SUM(blocks) AS free_blocks,
           SUM(CASE WHEN previous_end > block_id OR blocks <= 0 THEN 1 ELSE 0 END) AS invalid_extents
    FROM free_groups
    GROUP BY file_id, relative_fno, tablespace_name, chunk_id
),
free_files AS (
    SELECT f.file_id, f.relative_fno, f.tablespace_name,
           SUM(r.free_blocks) AS free_blocks, SUM(r.invalid_extents) AS invalid_extents,
           MAX(r.end_block) AS highest_free_end,
           MAX(CASE WHEN r.end_block = f.file_blocks THEN r.start_block END) AS tail_start_block
    FROM target_files f JOIN free_runs r ON r.file_id = f.file_id
         AND r.relative_fno = f.relative_fno AND r.tablespace_name = f.tablespace_name
    GROUP BY f.file_id, f.relative_fno, f.tablespace_name
)
SELECT f.*, TO_NUMBER(SYS_CONTEXT('USERENV', 'CON_ID')) AS con_id, SYS_CONTEXT('USERENV', 'CON_NAME') AS con_name,
       SYS_CONTEXT('USERENV', 'DB_NAME') AS database_name,
       u.used_extent_count, u.hwm_end_block, s.free_blocks, s.invalid_extents,
       s.highest_free_end, s.tail_start_block
FROM target_files f
LEFT JOIN used_extents u ON u.file_id = f.file_id AND u.relative_fno = f.relative_fno
     AND u.tablespace_name = f.tablespace_name
LEFT JOIN free_files s ON s.file_id = f.file_id AND s.relative_fno = f.relative_fno
     AND s.tablespace_name = f.tablespace_name
ORDER BY f.file_id
