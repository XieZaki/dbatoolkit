SELECT * FROM (
    SELECT * FROM (
    SELECT MIN(p.TABLE_SCHEMA) AS schema_name, MIN(p.TABLE_NAME) AS table_name,
           COUNT(*) AS partition_rows, COUNT(t.SPACE) AS mapped_partitions,
           COUNT(DISTINCT t.SPACE) AS distinct_spaces,
           SUM(CASE WHEN t.SPACE > 0 AND t.SPACE_TYPE = 'Single' THEN 1 ELSE 0 END) AS independent_partitions,
           CASE WHEN COUNT(p.DATA_LENGTH) = COUNT(*) THEN SUM(p.DATA_LENGTH) END AS data_bytes,
           CASE WHEN COUNT(p.INDEX_LENGTH) = COUNT(*) THEN SUM(p.INDEX_LENGTH) END AS index_bytes,
           CASE WHEN COUNT(*) = COUNT(t.SPACE) AND COUNT(*) = COUNT(DISTINCT t.SPACE)
                     AND COUNT(*) = COUNT(p.DATA_FREE)
                     AND SUM(CASE WHEN t.SPACE > 0 AND t.SPACE_TYPE = 'Single' THEN 1 ELSE 0 END) = COUNT(*)
                THEN SUM(p.DATA_FREE) END AS data_free_bytes
    FROM information_schema.PARTITIONS p
    JOIN information_schema.TABLES catalog
      ON BINARY catalog.TABLE_SCHEMA = BINARY p.TABLE_SCHEMA
      AND BINARY catalog.TABLE_NAME = BINARY p.TABLE_NAME
      AND catalog.TABLE_TYPE = 'BASE TABLE' AND catalog.ENGINE = 'InnoDB'
    LEFT JOIN information_schema.INNODB_SYS_TABLES t
      ON p.TABLE_SCHEMA REGEXP '^[A-Za-z0-9_]+$' AND p.TABLE_NAME REGEXP '^[A-Za-z0-9_]+$'
      AND (p.PARTITION_NAME IS NULL OR p.PARTITION_NAME REGEXP '^[A-Za-z0-9_]+$')
      AND (p.SUBPARTITION_NAME IS NULL OR p.SUBPARTITION_NAME REGEXP '^[A-Za-z0-9_]+$')
      AND BINARY (CASE WHEN p.PARTITION_NAME IS NULL AND p.SUBPARTITION_NAME IS NULL THEN t.NAME
                       ELSE REPLACE(REPLACE(t.NAME, '#p#', '#P#'), '#sp#', '#SP#') END) = BINARY CONCAT(
          p.TABLE_SCHEMA, '/', p.TABLE_NAME,
          IFNULL(CONCAT('#P#', p.PARTITION_NAME), ''),
          IFNULL(CONCAT('#SP#', p.SUBPARTITION_NAME), ''))
    WHERE p.TABLE_SCHEMA NOT IN ('information_schema', 'performance_schema', 'mysql', 'sys')
    GROUP BY BINARY p.TABLE_SCHEMA, BINARY p.TABLE_NAME
    ) AS table_evidence
    WHERE data_free_bytes IS NOT NULL
    ORDER BY data_free_bytes DESC, schema_name, table_name
    LIMIT 10
) AS ranked
UNION ALL
SELECT * FROM (
    SELECT * FROM (
    SELECT MIN(p.TABLE_SCHEMA) AS schema_name, MIN(p.TABLE_NAME) AS table_name,
           COUNT(*) AS partition_rows, COUNT(t.SPACE) AS mapped_partitions,
           COUNT(DISTINCT t.SPACE) AS distinct_spaces,
           SUM(CASE WHEN t.SPACE > 0 AND t.SPACE_TYPE = 'Single' THEN 1 ELSE 0 END) AS independent_partitions,
           CASE WHEN COUNT(p.DATA_LENGTH) = COUNT(*) THEN SUM(p.DATA_LENGTH) END AS data_bytes,
           CASE WHEN COUNT(p.INDEX_LENGTH) = COUNT(*) THEN SUM(p.INDEX_LENGTH) END AS index_bytes,
           CASE WHEN COUNT(*) = COUNT(t.SPACE) AND COUNT(*) = COUNT(DISTINCT t.SPACE)
                     AND COUNT(*) = COUNT(p.DATA_FREE)
                     AND SUM(CASE WHEN t.SPACE > 0 AND t.SPACE_TYPE = 'Single' THEN 1 ELSE 0 END) = COUNT(*)
                THEN SUM(p.DATA_FREE) END AS data_free_bytes
    FROM information_schema.PARTITIONS p
    JOIN information_schema.TABLES catalog
      ON BINARY catalog.TABLE_SCHEMA = BINARY p.TABLE_SCHEMA
      AND BINARY catalog.TABLE_NAME = BINARY p.TABLE_NAME
      AND catalog.TABLE_TYPE = 'BASE TABLE' AND catalog.ENGINE = 'InnoDB'
    LEFT JOIN information_schema.INNODB_SYS_TABLES t
      ON p.TABLE_SCHEMA REGEXP '^[A-Za-z0-9_]+$' AND p.TABLE_NAME REGEXP '^[A-Za-z0-9_]+$'
      AND (p.PARTITION_NAME IS NULL OR p.PARTITION_NAME REGEXP '^[A-Za-z0-9_]+$')
      AND (p.SUBPARTITION_NAME IS NULL OR p.SUBPARTITION_NAME REGEXP '^[A-Za-z0-9_]+$')
      AND BINARY (CASE WHEN p.PARTITION_NAME IS NULL AND p.SUBPARTITION_NAME IS NULL THEN t.NAME
                       ELSE REPLACE(REPLACE(t.NAME, '#p#', '#P#'), '#sp#', '#SP#') END) = BINARY CONCAT(
          p.TABLE_SCHEMA, '/', p.TABLE_NAME,
          IFNULL(CONCAT('#P#', p.PARTITION_NAME), ''),
          IFNULL(CONCAT('#SP#', p.SUBPARTITION_NAME), ''))
    WHERE p.TABLE_SCHEMA NOT IN ('information_schema', 'performance_schema', 'mysql', 'sys')
    GROUP BY BINARY p.TABLE_SCHEMA, BINARY p.TABLE_NAME
    ) AS table_evidence
    WHERE data_free_bytes IS NULL AND (mapped_partitions < partition_rows OR independent_partitions > 0)
    ORDER BY schema_name, table_name
    LIMIT 11
) AS unresolved
ORDER BY data_free_bytes DESC, schema_name, table_name
