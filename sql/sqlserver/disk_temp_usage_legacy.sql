SELECT u.file_id, CAST(f.size AS bigint) AS total_pages,
 u.unallocated_extent_page_count AS free_pages,
 u.user_object_reserved_page_count AS user_object_pages,
 u.internal_object_reserved_page_count AS internal_object_pages,
 u.version_store_reserved_page_count AS version_store_pages
FROM tempdb.sys.dm_db_file_space_usage AS u
JOIN tempdb.sys.database_files AS f ON f.file_id = u.file_id AND f.type = 0
ORDER BY u.file_id
