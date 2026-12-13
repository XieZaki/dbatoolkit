SELECT TO_NUMBER(SYS_CONTEXT('USERENV', 'INSTANCE')) AS inst_id,
 resource_name, current_utilization, limit_value
FROM v$resource_limit
WHERE resource_name = 'sessions'
