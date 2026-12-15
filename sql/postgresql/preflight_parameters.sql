WITH members AS MATERIALIZED (
    SELECT r.oid FROM pg_catalog.pg_roles r
    WHERE r.rolname = current_user OR pg_catalog.pg_has_role(r.oid, 'MEMBER')
)
SELECT DISTINCT a.privilege_type, a.is_grantable, s.context,
       CASE WHEN a.grantee = 0 THEN 'PUBLIC'
            WHEN a.grantee = me.oid THEN 'DIRECT'
            ELSE 'MEMBER' END AS grant_source
FROM pg_catalog.pg_parameter_acl p
CROSS JOIN LATERAL pg_catalog.aclexplode(p.paracl) a
JOIN pg_catalog.pg_roles me ON me.rolname = current_user
LEFT JOIN pg_catalog.pg_settings s ON lower(s.name) = lower(p.parname)
WHERE a.grantee = 0 OR a.grantee IN (SELECT oid FROM members);
