SELECT privilege, grantable,
 CASE WHEN owner = 'SYS' AND table_name IN
      ('V_$RESOURCE_LIMIT', 'V_$SESSION', 'V_$SESSTAT', 'V_$STATNAME', 'V_$PARAMETER')
      THEN table_name END AS slow_view
FROM user_tab_privs_recd
WHERE ROWNUM <= 500
