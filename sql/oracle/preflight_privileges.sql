SELECT 'ROLE' AS kind, granted_role AS privilege_name FROM user_role_privs
UNION ALL
SELECT 'SYSTEM' AS kind, privilege AS privilege_name FROM session_privs
UNION ALL
SELECT 'DELEGATION', privilege FROM user_sys_privs WHERE admin_option = 'YES'
UNION ALL
SELECT 'OBJECT_RISK', 'PARTIAL_WRITE_OR_DELEGATION' FROM dual
WHERE EXISTS (
    SELECT 1 FROM user_col_privs_recd
    WHERE privilege NOT IN ('READ', 'SELECT') OR grantable = 'YES'
)
UNION ALL
SELECT 'OBJECT_RISK', 'SEQUENCE_ACCESS' FROM dual
WHERE EXISTS (
    SELECT 1 FROM user_tab_privs_recd p
    JOIN all_sequences s ON s.sequence_owner = p.owner AND s.sequence_name = p.table_name
    WHERE p.privilege = 'SELECT'
)
