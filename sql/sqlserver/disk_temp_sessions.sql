WITH active_task AS (
 SELECT session_id,
    SUM(user_objects_alloc_page_count - user_objects_dealloc_page_count) AS active_user_pages,
    SUM(internal_objects_alloc_page_count - internal_objects_dealloc_page_count) AS active_internal_pages
 FROM tempdb.sys.dm_db_task_space_usage
 GROUP BY session_id
), consumers AS (
SELECT s.session_id, s.login_time, s.login_name, s.host_name, s.program_name,
 (d.user_objects_alloc_page_count - d.user_objects_dealloc_page_count) * CAST(8192 AS bigint) AS completed_user_bytes,
 (d.internal_objects_alloc_page_count - d.internal_objects_dealloc_page_count) * CAST(8192 AS bigint) AS completed_internal_bytes,
 a.active_user_pages * CAST(8192 AS bigint) AS active_user_bytes,
 a.active_internal_pages * CAST(8192 AS bigint) AS active_internal_bytes
FROM tempdb.sys.dm_db_session_space_usage AS d
JOIN sys.dm_exec_sessions AS s ON s.session_id = d.session_id
LEFT JOIN active_task AS a ON a.session_id = d.session_id
WHERE s.is_user_process = 1 AND s.session_id <> @@SPID
 AND (d.user_objects_alloc_page_count <> d.user_objects_dealloc_page_count
      OR d.internal_objects_alloc_page_count <> d.internal_objects_dealloc_page_count
      OR a.active_user_pages <> 0 OR a.active_internal_pages <> 0)
), ranked AS (
 SELECT *, ROW_NUMBER() OVER (
     ORDER BY completed_user_bytes + completed_internal_bytes DESC, session_id
 ) AS completed_rank,
 ROW_NUMBER() OVER (
     ORDER BY COALESCE(active_user_bytes + active_internal_bytes, 0) DESC, session_id
 ) AS active_rank,
 COUNT_BIG(*) OVER () AS eligible_session_count
 FROM consumers
)
SELECT session_id, login_time, login_name, host_name, program_name, completed_user_bytes, completed_internal_bytes,
 active_user_bytes, active_internal_bytes, completed_rank, active_rank, eligible_session_count
FROM ranked
WHERE completed_rank <= 50 OR active_rank <= 50
ORDER BY CASE WHEN completed_rank < active_rank THEN completed_rank ELSE active_rank END, session_id
