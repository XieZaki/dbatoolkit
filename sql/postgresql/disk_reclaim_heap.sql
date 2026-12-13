WITH heaps AS (
    SELECT c.oid, n.nspname AS schema_name, c.relname AS table_name, c.relpages,
           n.oid AS schema_oid, c.relfilenode AS filenode,
           COALESCE(NULLIF(c.reltablespace, 0), d.dattablespace) AS tablespace_oid,
           d.oid AS database_oid, d.datname AS database_name,
           c.reltuples, c.reltoastrelid, c.relispartition AS is_partition,
           current_setting('block_size')::integer AS block_bytes,
           COALESCE((SELECT option_value::integer FROM pg_catalog.pg_options_to_table(c.reloptions)
                     WHERE option_name = 'fillfactor'), 100) AS fillfactor,
           GREATEST(s.last_analyze, s.last_autoanalyze) AS analyzed_at,
           s.n_mod_since_analyze, s.n_live_tup
    FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
    JOIN pg_catalog.pg_database d ON d.datname = pg_catalog.current_database()
    LEFT JOIN pg_catalog.pg_stat_all_tables s ON s.relid = c.oid
    WHERE c.relkind = 'r' AND c.relpersistence <> 't' AND c.relam =
          (SELECT oid FROM pg_catalog.pg_am WHERE amname = 'heap')
      AND n.nspname NOT IN ('pg_catalog', 'information_schema') AND n.nspname NOT LIKE 'pg_toast%'
),
widths AS (
    SELECT h.oid, COUNT(*) AS columns_total,
           COUNT(CASE WHEN s.null_frac BETWEEN 0 AND 1 AND s.avg_width >= 0 THEN 1 END) AS columns_sampled,
           SUM((1 - s.null_frac) * (s.avg_width + CASE a.attalign WHEN 'd' THEN 7
                    WHEN 'i' THEN 3 WHEN 's' THEN 1 ELSE 0 END)) AS width_upper,
           BOOL_OR(s.null_frac > 0) AS has_nulls, MAX(s.avg_width) AS max_width
    FROM heaps h JOIN pg_catalog.pg_attribute a ON a.attrelid = h.oid AND a.attnum > 0 AND NOT a.attisdropped
    LEFT JOIN pg_catalog.pg_stats s ON s.schemaname = h.schema_name AND s.tablename = h.table_name
         AND s.attname = a.attname AND NOT s.inherited
    GROUP BY h.oid
),
packed AS (
    SELECT h.*, w.columns_total, w.columns_sampled, w.width_upper, w.has_nulls, w.max_width,
           4 + 8 * CEIL((8 * CEIL((23 + CASE WHEN w.has_nulls THEN CEIL(w.columns_total / 8.0)
                                               ELSE 0 END) / 8.0) + w.width_upper) / 8.0) AS tuple_bytes
    FROM heaps h LEFT JOIN widths w ON h.oid = w.oid
),
sized AS (
    SELECT p.*, FLOOR(FLOOR((block_bytes - 24) * fillfactor / 100.0) / NULLIF(tuple_bytes, 0)) AS tuples_per_page,
           CASE WHEN relpages <= 0 OR reltuples <= 0 OR fillfactor NOT BETWEEN 10 AND 100 THEN 'NO_HEAP_ESTIMATE'
                WHEN analyzed_at IS NULL OR n_mod_since_analyze IS NULL OR n_live_tup IS NULL
                  OR n_live_tup <= 0 THEN 'NO_ANALYZE'
                WHEN n_mod_since_analyze > reltuples * 0.1
                  OR ABS(n_live_tup - reltuples) > reltuples * 0.2 THEN 'STALE_STATS'
                WHEN columns_total IS NULL OR columns_total <> columns_sampled THEN 'WIDTH_UNAVAILABLE'
                WHEN reltoastrelid <> 0 AND max_width > 1024 THEN 'WIDE_TOAST_UNCERTAIN'
                ELSE 'ESTIMATED' END AS statistics_status
    FROM packed p
),
estimates AS (
    SELECT s.*,
           CASE WHEN statistics_status = 'ESTIMATED' AND tuples_per_page > 0
                THEN GREATEST(0, relpages - CEIL(reltuples / tuples_per_page))::bigint * block_bytes END AS estimated_bloat_bytes,
           relpages::bigint * block_bytes AS catalog_heap_bytes
    FROM sized s
),
ranked AS (
    SELECT e.*, COUNT(*) OVER () AS visible_heap_count,
           COUNT(estimated_bloat_bytes) OVER () AS estimable_heap_count,
           ROW_NUMBER() OVER (PARTITION BY (estimated_bloat_bytes IS NULL)
               ORDER BY estimated_bloat_bytes DESC NULLS LAST, schema_name, table_name) AS evidence_rank
    FROM estimates e
)
SELECT r.*, visible_heap_count - estimable_heap_count AS unknown_heap_count
FROM ranked r
WHERE evidence_rank <= 10
ORDER BY estimated_bloat_bytes DESC NULLS LAST, schema_name, table_name
