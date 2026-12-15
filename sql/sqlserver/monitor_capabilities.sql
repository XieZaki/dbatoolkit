SELECT IS_SRVROLEMEMBER('sysadmin') AS is_sysadmin,
    IS_SRVROLEMEMBER('securityadmin') AS is_securityadmin,
    IS_SRVROLEMEMBER('serveradmin') AS is_serveradmin,
    IS_MEMBER('db_owner') AS is_db_owner,
    COALESCE((
        SELECT TOP (1) t.name FROM sys.login_token AS t
        WHERE t.type = 'SERVER ROLE' AND t.[usage] NOT IN ('DENY ONLY', 'AUTHENTICATOR')
          AND t.name IN ('sysadmin','securityadmin','serveradmin','processadmin','setupadmin','diskadmin','dbcreator','bulkadmin',
                         '##MS_ServerStateManager##','##MS_LoginManager##','##MS_DatabaseManager##')
        ORDER BY t.name
    ), N'') AS unsafe_server_role,
    COALESCE((
        SELECT TOP (1) t.name FROM sys.user_token AS t
        WHERE t.type = 'DATABASE ROLE' AND t.[usage] NOT IN ('DENY ONLY', 'AUTHENTICATOR')
          AND t.name IN ('db_owner','db_accessadmin','db_securityadmin','db_ddladmin',
                         'db_backupoperator','db_datawriter')
        ORDER BY t.name
    ), N'') AS unsafe_database_role,
    CASE WHEN EXISTS (
        SELECT 1 FROM sys.databases AS d
        WHERE d.database_id = DB_ID() AND d.owner_sid = SUSER_SID()
    ) THEN 1 ELSE 0 END AS is_database_owner,
    CONVERT(int, PARSENAME(CONVERT(nvarchar(128), SERVERPROPERTY('ProductVersion')), 4)) AS major_version,
    CASE WHEN EXISTS (SELECT 1 FROM sys.all_columns
        WHERE object_id = OBJECT_ID('sys.dm_exec_sessions') AND name = 'database_id')
        THEN 1 ELSE 0 END AS sessions_database_id,
    CASE WHEN EXISTS (SELECT 1 FROM sys.all_columns
        WHERE object_id = OBJECT_ID('sys.dm_exec_sessions') AND name = 'open_transaction_count')
        THEN 1 ELSE 0 END AS sessions_open_transaction_count;
