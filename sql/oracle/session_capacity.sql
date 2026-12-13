SELECT TO_NUMBER(SYS_CONTEXT('USERENV', 'INSTANCE')) AS inst_id,
 TO_NUMBER(SYS_CONTEXT('USERENV', 'CON_ID')) AS current_con_id,
 SYS_CONTEXT('USERENV', 'CON_NAME') AS current_con_name,
 con_id, resource_name, current_utilization, limit_value
FROM v$resource_limit
WHERE resource_name = 'sessions'
 AND con_id IN (0, TO_NUMBER(SYS_CONTEXT('USERENV', 'CON_ID')))
