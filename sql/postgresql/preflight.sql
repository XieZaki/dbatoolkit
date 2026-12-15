WITH identities AS MATERIALIZED (
    SELECT r.oid, r.rolname, r.rolsuper, r.rolcreatedb, r.rolcreaterole,
           r.rolreplication, r.rolbypassrls
    FROM pg_catalog.pg_roles AS r
    WHERE r.rolname = current_user OR pg_catalog.pg_has_role(r.oid, 'MEMBER')
), risky_role AS (
    SELECT r.oid,
           EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members m
                   WHERE m.member = me.oid AND m.roleid = r.oid) AS direct_member,
           pg_catalog.pg_has_role(r.oid, 'USAGE') AS inherited_now,
           pg_catalog.pg_has_role(r.oid, CASE
               WHEN current_setting('server_version_num')::integer >= 160000 THEN %s::text
               ELSE 'MEMBER' END) AS can_switch
    FROM identities r CROSS JOIN identities me
    WHERE me.rolname = current_user
      AND (r.rolsuper OR r.rolcreatedb OR r.rolcreaterole OR r.rolreplication OR r.rolbypassrls
           OR r.rolname IN ('pg_write_all_data', 'pg_read_server_files', 'pg_write_server_files',
                            'pg_execute_server_program', 'pg_signal_backend',
                            'pg_signal_autovacuum_worker', 'pg_checkpoint', 'pg_maintain',
                            'pg_create_subscription', 'pg_use_reserved_connections'))
    ORDER BY r.oid LIMIT 1
), settings_default AS MATERIALIZED (
    SELECT c.oid, a.grantor, a.privilege_type
    FROM pg_catalog.pg_class c
    JOIN pg_catalog.pg_init_privs i ON i.objoid = c.oid
        AND i.classoid = 'pg_catalog.pg_class'::pg_catalog.regclass
        AND i.objsubid = 0 AND i.privtype = 'i'
    CROSS JOIN LATERAL pg_catalog.aclexplode(i.initprivs) a
    WHERE c.oid = 'pg_catalog.pg_settings'::pg_catalog.regclass AND c.relkind = 'v'
      AND a.grantee = 0 AND a.grantor = c.relowner
      AND a.privilege_type = %s::text AND NOT a.is_grantable
      AND EXISTS (
          SELECT 1 FROM pg_catalog.pg_rewrite w
          WHERE w.ev_class = c.oid AND w.ev_type = '2'
          HAVING count(*) = 2 AND bool_and(w.ev_enabled = 'O')
             AND bool_or(w.rulename = 'pg_settings_n' AND w.is_instead)
             AND bool_or(w.rulename = 'pg_settings_u' AND NOT w.is_instead)
      )
), grantees AS (
    SELECT oid FROM identities
    UNION ALL SELECT 0::oid
), db AS (
    SELECT datdba, COALESCE(datacl, pg_catalog.acldefault('d', datdba)) AS acl
    FROM pg_catalog.pg_database WHERE datname = current_database()
), db_rights AS (
    SELECT a.* FROM db CROSS JOIN LATERAL pg_catalog.aclexplode(db.acl) AS a
    WHERE a.grantee IN (SELECT oid FROM grantees)
)
SELECT current_setting('server_version_num')::integer AS server_version_num,
    current_setting('default_transaction_read_only') AS default_transaction_read_only,
    current_setting('transaction_read_only') AS transaction_read_only,
    current_user AS monitor_user,
    r.rolsuper, r.rolcreatedb, r.rolcreaterole, r.rolreplication, r.rolbypassrls,
    EXISTS (SELECT 1 FROM db_rights WHERE grantee = 0 AND privilege_type = 'TEMPORARY')
        AS public_temp,
    EXISTS (SELECT 1 FROM identities WHERE rolname = 'pg_read_all_data') AS broad_read_member,
    risk.direct_member, risk.inherited_now, risk.can_switch,
    CASE
        WHEN risk.oid IS NOT NULL THEN 'ROLE_RISK'
        WHEN EXISTS (
            SELECT 1 FROM pg_catalog.pg_auth_members
            WHERE admin_option AND member IN (SELECT oid FROM identities)
        ) THEN 'ROLE_DELEGATION'
        WHEN db.datdba IN (SELECT oid FROM identities) OR EXISTS (
            SELECT 1 FROM db_rights WHERE is_grantable
               OR privilege_type NOT IN ('CONNECT', 'TEMPORARY')
               OR (privilege_type = 'TEMPORARY' AND grantee <> 0)
        ) THEN 'DATABASE_RISK'
        WHEN EXISTS (
            SELECT 1 FROM pg_catalog.pg_namespace n
            WHERE n.nspowner IN (SELECT oid FROM identities)
               OR EXISTS (
                   SELECT 1 FROM pg_catalog.aclexplode(n.nspacl) a
                   WHERE a.grantee IN (SELECT oid FROM grantees)
                     AND (a.privilege_type <> 'USAGE' OR a.is_grantable)
               )
        ) THEN 'SCHEMA_RISK'
        WHEN EXISTS (
            SELECT 1 FROM pg_catalog.pg_class c
            WHERE c.relkind IN ('r','p','v','m','f','S')
              AND (c.relowner IN (SELECT oid FROM identities)
                   OR (c.relacl IS NOT NULL AND EXISTS (
                       SELECT 1 FROM pg_catalog.aclexplode(c.relacl) a
                       WHERE a.grantee IN (SELECT oid FROM grantees)
                         AND (a.privilege_type <> 'SELECT' OR a.is_grantable)
                         AND NOT EXISTS (
                             SELECT 1 FROM settings_default d
                             WHERE d.oid = c.oid AND d.grantor = a.grantor
                               AND a.grantee = 0 AND NOT a.is_grantable
                               AND a.privilege_type = d.privilege_type
                         )
                   )))
        ) THEN 'RELATION_RISK'
        WHEN EXISTS (
            SELECT 1 FROM pg_catalog.pg_attribute t
            WHERE t.attacl IS NOT NULL AND NOT t.attisdropped
              AND EXISTS (
                  SELECT 1 FROM pg_catalog.aclexplode(t.attacl) a
                  WHERE a.grantee IN (SELECT oid FROM grantees)
                    AND (a.privilege_type <> 'SELECT' OR a.is_grantable)
              )
        ) THEN 'PARTIAL_WRITE_OR_DELEGATION'
        ELSE 'NONE'
    END AS unsafe_capability
FROM identities AS r CROSS JOIN db LEFT JOIN risky_role risk ON true
WHERE r.rolname = current_user;
