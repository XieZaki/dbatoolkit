WITH grants AS MATERIALIZED (
    SELECT p.parname, a.grantee, a.privilege_type, a.is_grantable
    FROM pg_catalog.pg_parameter_acl p
    CROSS JOIN LATERAL pg_catalog.aclexplode(p.paracl) a
), recipients AS MATERIALIZED (
    SELECT r.oid, r.rolname
    FROM (SELECT DISTINCT grantee FROM grants WHERE grantee <> 0) holders
    JOIN pg_catalog.pg_roles r ON r.oid = holders.grantee
), members AS MATERIALIZED (
    SELECT r.oid FROM recipients r
    WHERE r.rolname = current_user OR pg_catalog.pg_has_role(r.oid, 'MEMBER')
)
SELECT DISTINCT a.privilege_type, a.is_grantable, s.context,
       CASE WHEN a.grantee = 0 THEN 'PUBLIC'
            WHEN a.grantee = me.oid THEN 'DIRECT'
            ELSE 'MEMBER' END AS grant_source
FROM grants a
JOIN pg_catalog.pg_roles me ON me.rolname = current_user
LEFT JOIN pg_catalog.pg_settings s ON lower(s.name) = lower(a.parname)
WHERE a.grantee = 0 OR a.grantee IN (SELECT oid FROM members);
