WITH resources AS (
    SELECT node.value('(@type)[1]', 'nvarchar(30)') AS resource_type,
        node.value('(@id)[1]', 'bigint') AS associated_entity_id
    FROM (SELECT CAST(? AS xml) AS payload) AS input
    CROSS APPLY input.payload.nodes('/resources/resource') AS parsed(node)
)
SELECT r.resource_type, r.associated_entity_id,
    DB_ID(?) AS metadata_database_id,
    o.object_id AS resolved_object_id, s.name AS schema_name,
    o.name AS object_name, o.type_desc AS object_type_desc, o.is_ms_shipped,
    COALESCE(hp.index_id, ap.index_id) AS index_id,
    i.name AS index_name, i.type_desc AS index_type_desc,
    COALESCE(hp.partition_number, ap.partition_number) AS partition_number,
    au.type AS allocation_unit_type
FROM resources AS r
LEFT JOIN [__LOCK_DATABASE__].sys.partitions AS hp
    ON r.resource_type IN ('KEY', 'PAGE', 'RID', 'HOBT', 'OIB')
    AND r.associated_entity_id > 0 AND hp.hobt_id = r.associated_entity_id
LEFT JOIN [__LOCK_DATABASE__].sys.allocation_units AS au
    ON r.resource_type = 'ALLOCATION_UNIT' AND au.allocation_unit_id = r.associated_entity_id
LEFT JOIN [__LOCK_DATABASE__].sys.partitions AS ap
    ON (au.type IN (1, 3) AND ap.hobt_id = au.container_id)
    OR (au.type = 2 AND ap.partition_id = au.container_id)
LEFT JOIN [__LOCK_DATABASE__].sys.objects AS o
    ON o.object_id = CASE WHEN r.resource_type = 'OBJECT' THEN r.associated_entity_id
                         ELSE COALESCE(hp.object_id, ap.object_id) END
LEFT JOIN [__LOCK_DATABASE__].sys.schemas AS s ON s.schema_id = o.schema_id
LEFT JOIN [__LOCK_DATABASE__].sys.indexes AS i
    ON i.object_id = o.object_id AND i.index_id = COALESCE(hp.index_id, ap.index_id)
WHERE DB_ID(?) = ?;
