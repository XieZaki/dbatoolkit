-- Oracle Slow. Run as the dedicated monitor in the target service.
-- Returns review text only. Never pipe this output to a SQL interpreter.
-- Verify the service, principal and existing effective rights before applying any row.
SELECT SYS_CONTEXT('USERENV','SERVICE_NAME') AS service_name,
       SYS_CONTEXT('USERENV','SESSION_USER') AS monitor_user,
       v.view_name,
       'GRANT SELECT ON SYS.' || v.view_name || ' TO "' ||
       SYS_CONTEXT('USERENV','SESSION_USER') || '";' AS grant_for_review,
       'REVOKE SELECT ON SYS.' || v.view_name || ' FROM "' ||
       SYS_CONTEXT('USERENV','SESSION_USER') || '";' AS undo_new_grant_only
FROM (
    SELECT 'V_$RESOURCE_LIMIT' AS view_name FROM dual
    UNION ALL SELECT 'V_$SESSION' FROM dual
    UNION ALL SELECT 'V_$SESSTAT' FROM dual
    UNION ALL SELECT 'V_$STATNAME' FROM dual
) v
WHERE REGEXP_LIKE(SYS_CONTEXT('USERENV','SESSION_USER'), '^[A-Z][A-Z0-9_$#]{0,127}$', 'c')
  AND SYS_CONTEXT('USERENV','SESSION_USER') NOT IN ('SYS','SYSTEM','PUBLIC')
  AND NOT EXISTS (
      SELECT 1 FROM user_tab_privs_recd g
      WHERE g.owner = 'SYS' AND g.table_name = v.view_name
        AND g.privilege IN ('READ', 'SELECT')
  )
ORDER BY v.view_name;

-- Check each view separately. A failure does not identify missing rights on any other view.
SELECT current_utilization, limit_value FROM SYS.V_$RESOURCE_LIMIT WHERE resource_name = 'sessions' AND ROWNUM <= 1;
SELECT sid, serial# FROM SYS.V_$SESSION WHERE ROWNUM <= 1;
SELECT sid, statistic#, value FROM SYS.V_$SESSTAT WHERE ROWNUM <= 1;
SELECT statistic#, name FROM SYS.V_$STATNAME WHERE ROWNUM <= 1;

-- Optional PDB limit fallback (12c+). Review separately in the target PDB.
-- No automatic grant or parameter read. Existing direct READ or SELECT suffices.
-- SELECT privilege, grantable FROM user_tab_privs_recd
-- WHERE owner = 'SYS' AND table_name = 'V_$PARAMETER' AND ROWNUM <= 2;
-- See DATABASE_PERMISSIONS.md for view exposure, approval, verification and revocation.
