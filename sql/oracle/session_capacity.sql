SELECT TO_NUMBER(SYS_CONTEXT('USERENV', 'INSTANCE')) AS inst_id,
 TO_NUMBER(SYS_CONTEXT('USERENV', 'CON_ID')) AS current_con_id,
 SYS_CONTEXT('USERENV', 'CON_NAME') AS current_con_name,
 r.con_id, r.resource_name, r.current_utilization, r.limit_value,
 CASE WHEN r.resource_name IS NULL THEN 0 ELSE 1 END AS resource_visible
FROM dual d
LEFT JOIN v$resource_limit r ON r.resource_name = 'sessions'
 AND r.con_id IN (0, TO_NUMBER(SYS_CONTEXT('USERENV', 'CON_ID')))
