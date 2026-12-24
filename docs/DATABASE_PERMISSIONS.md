# DBA Toolkit 0.9.1 监控账号权限核查

以 Inventory 中的目标库、实际登录身份和已启用场景为准。先由 DBA 保存变更前的账号映射、直授、角色及继承来源、拒绝项和有效权限，再由监控账号在同一连接范围核验。下列授权和回撤是**互斥的变更模板**。替换示例名后逐条审查，只补获批且确实缺少的权限。回退只撤销本次新增且没有其他使用方的直授或角色成员关系，不撤销既有权限、继承权限或公共角色。变更后重新连接复查。

- 禁授（Do not grant）`sysadmin`、`CONTROL SERVER`、`SYSDBA`、`DBA`、`SELECT ANY DICTIONARY`、`SUPER`、`SUPERUSER`、`ALL PRIVILEGES` 和写入角色。
- 版本或安全预检失败时，先核对身份和原生错误。预检通过不保证每个模块都能读取。可选源失败时按采集明细区分权限拒绝、对象不存在、配置关闭、超时和空结果。读探针成功只证明该语句可执行，不证明跨账号、跨容器或历史数据完整。
- 源码仓库 `docs/PERMISSION_MATRIX.csv` 按 `sql/<数据库>/<脚本>.sql` 列出 153 对 SQL/YAML、采集入口、SQL Profile、触发条件和摘要。默认指所选场景中的默认路径，可选项可能自动尝试，显式可选项须单独指定。对象列含函数及动态占位符，不能直接生成授权。“只读覆盖路径”列用于确定先查哪一层，不代表账号已经具备权限。

### 统一变更流程

每库按版本和所选功能确认权限用途与影响。先保存原始授权，检查现有角色和实际可见范围。DBA 单独审批并补授缺项后，监控账号重新连接，重复对应的只读验证，核对返回对象、范围和原生错误。需回撤时，先对照变更前快照和审批记录，确认没有新依赖，再选择独立的回撤块。模板中的多项权限须逐项选取，不能整段批量回撤。回撤后重复原验证。各库均不允许通过试写完成核对。

### 只读授权选择

**表和视图的最小授权单位是整个对象。** 仅授予诊断所需的整表、整视图读取权限，不提供按列授权方案。已有局部读取能力不能证明整表可读。只读探针能执行也不能代替授权范围核对。不要为满足这一要求授予整库业务数据读取权限。

**新增授权只满足只读诊断。** 工具及配套诊断、核查脚本只执行只读操作。除连接和必要的只读监控权限外，不要求授予数据写入、对象变更、序列推进、参数修改、管理或转授权限。不得通过角色或例程间接取得这些能力，不试写。

**数据库默认权限沿用现状。** 按实际引擎、版本、对象身份及初始授权核对来源。已确认的原生默认权限不单独阻断准入，无需为工具撤销公共权限，也无需恢复已收紧的默认权限。保留默认权限不代表工具会使用其中的写能力。

**单独核查追加授权。** 核对直授、角色继承、公共授权、可切换身份和间接授权。后续追加的写入、管理或转授权限仍拒绝。权限授予了内置角色或早已存在，都不足以证明它是出厂默认值。风险来源不明时保留证据，交 DBA 复核。

连接、目录访问、状态查看和只读监控函数按场景核对。优先复用有效且范围已获批的监控角色，单独确认角色没有附带写入或管理能力。

先按版本和功能筛选矩阵，已确认只读且覆盖所需对象时跳过补权。角色、监控库级授权和逐对象授权是备选路径，不要依次执行。下文变更语句仅供 DBA 审批，监控账号只运行核验查询。

| 数据库 | 优先复用 | 仍需单独核对 |
|---|---|---|
| PostgreSQL | 已生效且范围获批的 `pg_monitor`，仅需跨会话统计时优先核对 `pg_read_all_stats` | 数据库连接、扩展安装位置、模式、视图及函数的有效权限 |
| MySQL | 多场景且获准查看整个监控库时，仅授 Performance Schema 的 SELECT | 跨账号可见性、复制状态、采集开关，验收观察账号单列 |
| SQL Server | 2022 已有 `##MS_ServerPerformanceStateReader##`，旧版核对服务器状态权限 | 目标库映射、VLF、锁资源库、msdb |
| Oracle | 当前容器中已有、有效且不可转授的对象读取权限 | 工具拒绝角色，按启用场景补缺少的 SYS 视图 |

**审查边界**。自动预检只覆盖已采集的风险信号。下列人工反查使用获批的目标库和身份，按对象核对所有权、授权链及例程副作用。禁止锁表、终止业务会话、重置统计或修改参数。不能通过向全实例、全部业务库或全部函数批量授权解决缺权。

## SQL Server

### 实例和版本

以监控登录连接。`monitor_capabilities` 和 `monitor_permissions` 检查高风险角色、所有权及服务器和当前库的有效权限。预检不能代替逐库核对。Slow、活动 SQL、Top SQL、缓存计划、`sys.dm_exec_query_memory_grants`、日志与 TempDB 的 DMV 按版本检查。Always On 从 2012 起按场景使用。SQL Server 2025 暂无受支持路由。

[有效权限](https://learn.microsoft.com/zh-cn/sql/relational-databases/system-functions/sys-fn-my-permissions-transact-sql?view=sql-server-ver16)出现明确写入、控制、接管所有权、备份、停机或执行外部脚本等能力时，预检拒绝连接。优先报告已知直授或继承来源。仅有 `EFFECTIVE` 时来源未知，不能据此推定具体角色。`VIEW` 类监控权限、`CONNECT`、`SELECT` 不触发此项拒绝。

非 public 的库级或架构级 `EXECUTE` 会被拒绝。对象级执行权限按模块和来源判断。仅有汇总 `EXECUTE`、public 继承或系统例程可见性不足以判定操作能力。由 DBA 核对可执行模块、调用身份和其他库内授权，参见 [SQL Server 权限层级](https://learn.microsoft.com/zh-cn/sql/relational-databases/security/permissions-database-engine?view=sql-server-ver16)。

```sql
SELECT SERVERPROPERTY('ProductVersion') AS version, ORIGINAL_LOGIN() AS login_name,
       DB_NAME() AS database_name, USER_NAME() AS database_user;
SELECT * FROM sys.fn_my_permissions(NULL, 'SERVER');
SELECT * FROM sys.fn_my_permissions(NULL, 'DATABASE');
SELECT HAS_PERMS_BY_NAME(NULL, NULL, 'VIEW ANY DATABASE') AS can_list_databases;
```

`monitor_capabilities` 通过登录令牌和当前库用户令牌检查高风险固定角色，忽略仅用于拒绝或身份验证的令牌项。`monitor_permissions` 空清单、权限名、范围或来源缺失时停止预检。在目标库及实际访问的资源库内分别核对[数据库角色](https://learn.microsoft.com/zh-cn/sql/relational-databases/security/authentication-access/database-level-roles?view=sql-server-ver16)。固定角色的能力不能只靠直授记录判断。以下结果出现风险角色，或有效权限包括 DML、DDL、控制、备份等能力时停止准入。逐库核对业务架构、用户对象、public 授权及模块执行身份。仅允许获批监控对象的整表或整视图读取，例如 msdb 的 `dbo.backupset`。

**master 的内置 guest**。部分监控登录在 master 中使用共享的 [guest 身份](https://learn.microsoft.com/zh-cn/sql/relational-databases/security/authentication-access/principals-database-engine?view=sql-server-ver16)。预检仅在内置 guest 拥有同名内置架构、目录未见该架构下的对象、类型或 XML 架构集合、确认数据库级有效 `CONNECT`、无 `CREATE TABLE` 权限且角色核验明确时，接受该架构因所有权产生的有效 `INSERT`、`UPDATE`、`DELETE`、`ALTER`、`CONTROL`、`TAKE OWNERSHIP` 和 `CREATE SEQUENCE`。其他库、其他架构、对象权限以及直接或继承的写入和管理授权仍按原规则检查。

**风险提示**　[架构级 ALTER 隐含 CREATE SEQUENCE](https://learn.microsoft.com/zh-cn/sql/t-sql/statements/grant-schema-permissions-transact-sql?view=sql-server-ver16)，即使不能建表也可能创建持久序列。工具不执行这些操作。命中例外时命令行向标准错误输出警告，`check` 和 `test-connection` 的 JSON 在 `account_security` 中保留警告与例外权限。此时 `NON_PRIVILEGED` 只表示符合当前准入规则，不保证账号没有写能力。不同登录可共享同一个 guest 身份。空架构只反映预检时的可见目录，后续放入该架构的永久对象可能被其他 guest 会话操作。请保持该架构为空，并在对象或权限变化后重新预检。无需为此新增授权。

```sql
SELECT name FROM sys.login_token
WHERE type = 'SERVER ROLE'
  AND name IN ('sysadmin','serveradmin','securityadmin','processadmin',
               'setupadmin','diskadmin','dbcreator','bulkadmin',
               '##MS_ServerStateManager##','##MS_LoginManager##','##MS_DatabaseManager##');
SELECT name FROM sys.user_token
WHERE type = 'DATABASE ROLE'
  AND name IN ('db_owner','db_accessadmin','db_securityadmin','db_ddladmin',
               'db_backupoperator','db_datawriter');
SELECT TOP (20) s.name AS schema_name, o.name AS object_name, p.permission_name
FROM sys.objects AS o JOIN sys.schemas AS s ON s.schema_id = o.schema_id
CROSS APPLY sys.fn_my_permissions(QUOTENAME(s.name)+'.'+QUOTENAME(o.name),'OBJECT') AS p
WHERE o.is_ms_shipped = 0
  AND p.permission_name IN ('INSERT','UPDATE','DELETE','ALTER','CONTROL','TAKE OWNERSHIP');
```

仅在需要跨库目录且现有可见性不足时，由 DBA 评估 `VIEW ANY DATABASE`。它不授予进入资源库的权限。

仅由 DBA 补授已确认缺少的项目。

```sql
GRANT VIEW ANY DATABASE TO [dba_monitor];
```

重新连接，用监控账号只读验证。

```sql
SELECT HAS_PERMS_BY_NAME(NULL, NULL, 'VIEW ANY DATABASE') AS can_list_databases;
```

独立回撤前核对原始授权和现有依赖，仅撤销本次新增项。

```sql
REVOKE VIEW ANY DATABASE FROM [dba_monitor];
```

#### SQL Server 2008 R2 至 2019（2008 R2 through 2019）

实例 DMV 使用 `VIEW SERVER STATE`。2016 SP2（13.0.5026 起）、2017 和 2019 的目标库 VLF 也核对此权限。2008 R2、2012、2014 和 2016 低于 SP2 的版本跳过 `disk_vlf`，保留日志容量采集，不调用旧式 VLF 命令。

仅由 DBA 补授已确认缺少的项目。

```sql
GRANT VIEW SERVER STATE TO [dba_monitor];
```

重新连接，用监控账号只读验证。

```sql
SELECT HAS_PERMS_BY_NAME(NULL, NULL, 'VIEW SERVER STATE') AS server_state;
```

独立回撤前核对原始授权和现有依赖，仅撤销本次新增项。

```sql
REVOKE VIEW SERVER STATE FROM [dba_monitor];
```

#### SQL Server 2022（SQL Server 2022 and later 权限名称，本版仅支持至 2022）

先查现有[固定服务器角色](https://learn.microsoft.com/en-us/sql/relational-databases/security/authentication-access/server-level-roles?view=sql-server-ver16)。`##MS_ServerPerformanceStateReader##` 覆盖实例性能状态，并向已有用户映射的库传递数据库性能状态权限。核对所有映射库的授权范围，按有效权限决定是否跳过直授。不要以 `##MS_ServerStateManager##`、`##MS_DatabaseConnector##`、`db_datareader` 或管理员角色代替。

实例 DMV 核对 `VIEW SERVER PERFORMANCE STATE`。`disk_vlf` 单独在 Inventory **目标库**核对 `VIEW DATABASE PERFORMANCE STATE`。此处的数据库用户必须与登录 SID 相符。旧版本不要运行本节权限探针。实例权限不代替目标库有效权限核验。

```sql
SELECT IS_SRVROLEMEMBER('##MS_ServerPerformanceStateReader##') AS performance_reader;
SELECT HAS_PERMS_BY_NAME(NULL, NULL, 'VIEW SERVER PERFORMANCE STATE') AS server_performance;
USE [AdventureWorks2022];
SELECT DB_NAME(), USER_NAME(),
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DATABASE PERFORMANCE STATE') AS database_performance;
```

成员探针仅供追溯，两个有效权限探针均为 1 时跳过以下全部直授。NULL 先查版本与可见性。若只有目标库 VLF 缺权，先排除映射错误或 DENY，再只评估该库的一项授权。已有实例级可见性不意味着能读取其他业务库的对象定义或备份历史。

仅由 DBA 补授已确认缺少的项目。

```sql
GRANT VIEW SERVER PERFORMANCE STATE TO [dba_monitor];
USE [AdventureWorks2022];
GRANT VIEW DATABASE PERFORMANCE STATE TO [dba_monitor];
```

重新连接，用监控账号只读验证。

```sql
USE [AdventureWorks2022];
SELECT HAS_PERMS_BY_NAME(NULL, NULL, 'VIEW SERVER PERFORMANCE STATE') AS server_performance,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DATABASE PERFORMANCE STATE') AS database_performance;
```

独立回撤前核对原始授权和现有依赖，仅撤销本次新增项。

```sql
USE [AdventureWorks2022];
REVOKE VIEW DATABASE PERFORMANCE STATE FROM [dba_monitor];
REVOKE VIEW SERVER PERFORMANCE STATE FROM [dba_monitor];
```

仅在上述受支持的 VLF 版本，由监控账号在目标库验证 [sys.dm_db_log_info](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-objects/sys-dm-db-log-info-transact-sql)。读失败保留原生错误，逐文件尾部估算未知。`sys.database_files`、`sys.filegroups` 和 `FILEPROPERTY` 使用目标库上下文。日志已用量按库统计，不能分摊到单文件。

```sql
SELECT TOP (1) database_id, file_id, vlf_begin_offset FROM sys.dm_db_log_info(DB_ID());
```

### 锁资源库映射

`dba/sqlserver.py` 在 `execute_lock_metadata` 路径替换 `[__LOCK_DATABASE__]`。锁所属库可能与连接库不同。无法读取资源库目录会限制对象名解析，不能据此否定已采集的锁关系。以下用 `AdventureWorks2022` 代表**已批准的单个资源库**。先由 DBA 查登录、同名用户和 SID，再查角色、服务器和数据库权限中的显式 `DENY`。如 SID 冲突、映射已有其他名称、拒绝项或来源不清，停止变更。不得用提权覆盖拒绝。监控账号在当前库的有效权限可用 sys.fn_my_permissions 复核。

```sql
USE [AdventureWorks2022];
SELECT DB_NAME() AS database_name,
       sp.name AS login_name,
       dp.name AS database_user,
       dp.type_desc AS database_user_type,
       CASE WHEN dp.sid = sp.sid THEN 1 ELSE 0 END AS sid_matches
FROM sys.server_principals AS sp
LEFT JOIN sys.database_principals AS dp
  ON dp.sid = sp.sid OR dp.name = N'dba_monitor'
WHERE sp.name = N'dba_monitor';
```

由监控登录先在可连接库检查 `HAS_DBACCESS`，结果为 1 后才进入该库。0 表示不可访问，NULL 需核对库名和可见性。916 可能涉及映射、权限或库状态。进入后核对有效权限，名称仅对可见对象解析。

```sql
SELECT HAS_DBACCESS(N'AdventureWorks2022') AS has_database_access;
```

```sql
USE [AdventureWorks2022];
SELECT DB_NAME() AS database_name,
       USER_NAME() AS database_user,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'CONNECT') AS has_connect,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DEFINITION') AS has_view_definition;
```

确需创建映射时仅由 DBA 在获批库执行。用户删除另行评估依赖及所有权，不在本模板自动处理。

```sql
USE [AdventureWorks2022];
IF SUSER_ID(N'dba_monitor') IS NULL
    RAISERROR('Expected monitoring login is missing; stop for DBA review.', 16, 1);
ELSE IF EXISTS (
    SELECT 1 FROM sys.database_principals
    WHERE (name = N'dba_monitor' AND (sid IS NULL OR sid <> SUSER_SID(N'dba_monitor')))
       OR (sid = SUSER_SID(N'dba_monitor') AND name <> N'dba_monitor')
)
    RAISERROR('Existing database user mapping differs; stop for DBA review.', 16, 1);
ELSE IF DATABASE_PRINCIPAL_ID(N'dba_monitor') IS NULL
    CREATE USER [dba_monitor] FOR LOGIN [dba_monitor];
```

按需补 `CONNECT`。仅当对象级可见性不足且已批准整个库元数据范围时再评估 `VIEW DEFINITION`。无需读取业务表数据。

```sql
USE [AdventureWorks2022];
GRANT CONNECT TO [dba_monitor];
```

```sql
USE [AdventureWorks2022];
GRANT VIEW DEFINITION TO [dba_monitor];
```

回撤前确认现有角色、其他诊断及应用不依赖相应权限。

```sql
USE [AdventureWorks2022];
REVOKE VIEW DEFINITION FROM [dba_monitor];
-- Run only if this change added a direct CONNECT grant and withdrawal is approved:
REVOKE CONNECT FROM [dba_monitor];
```

<details>
<summary>DBA 批量审查模板，仅限点名批准的资源库</summary>

两段分别限制 `name IN (...)`，保留在线、可写、非快照的用户库。修改前逐库批准并同步两处名单。第一段只产生候选文本，不检查全部有效权限或 DENY，不能直接批量执行。第二段由具有合法模拟权限的 DBA 审计映射和有效权限。不得为监控账号授予模拟权限。两段都不涵盖实例 DMV、VLF 和 msdb。

```sql
-- Only generates text; CREATE USER and GRANT below remain inside string literals.
IF SUSER_ID(N'dba_monitor') IS NULL
BEGIN
    RAISERROR('Expected server login dba_monitor is missing; no scripts generated.', 16, 1);
    RETURN;
END;

SELECT
    CAST(N'USE ' + QUOTENAME(name) + N';' AS nvarchar(max))
    + NCHAR(13) + NCHAR(10)
    + N'DECLARE @login_sid varbinary(85) = SUSER_SID(N''dba_monitor'');'
    + NCHAR(13) + NCHAR(10)
    + N'IF @login_sid IS NULL'
    + NCHAR(13) + NCHAR(10)
    + N'BEGIN'
    + NCHAR(13) + NCHAR(10)
    + N'    RAISERROR(''Expected server login dba_monitor is missing; stop.'', 16, 1);'
    + NCHAR(13) + NCHAR(10)
    + N'    RETURN;'
    + NCHAR(13) + NCHAR(10)
    + N'END;'
    + NCHAR(13) + NCHAR(10)
    + N'IF EXISTS (SELECT 1 FROM sys.database_principals'
    + NCHAR(13) + NCHAR(10)
    + N'    WHERE name = N''dba_monitor'' AND (sid IS NULL OR sid <> @login_sid))'
    + NCHAR(13) + NCHAR(10)
    + N'BEGIN'
    + NCHAR(13) + NCHAR(10)
    + N'    RAISERROR(''Database user SID differs from server login; no grants applied.'', 16, 1);'
    + NCHAR(13) + NCHAR(10)
    + N'    RETURN;'
    + NCHAR(13) + NCHAR(10)
    + N'END;'
    + NCHAR(13) + NCHAR(10)
    + N'BEGIN TRY'
    + NCHAR(13) + NCHAR(10)
    + N'    IF DATABASE_PRINCIPAL_ID(N''dba_monitor'') IS NULL'
    + NCHAR(13) + NCHAR(10)
    + N'        CREATE USER [dba_monitor] FOR LOGIN [dba_monitor];'
    + NCHAR(13) + NCHAR(10)
    + N'    GRANT CONNECT TO [dba_monitor];'
    + NCHAR(13) + NCHAR(10)
    + N'    GRANT VIEW DEFINITION TO [dba_monitor];'
    + NCHAR(13) + NCHAR(10)
    + N'END TRY'
    + NCHAR(13) + NCHAR(10)
    + N'BEGIN CATCH'
    + NCHAR(13) + NCHAR(10)
    + N'    DECLARE @error_message nvarchar(4000) = ERROR_MESSAGE();'
    + NCHAR(13) + NCHAR(10)
    + N'    RAISERROR(N''Database initialization failed: %s'', 16, 1, @error_message);'
    + NCHAR(13) + NCHAR(10)
    + N'    RETURN;'
    + NCHAR(13) + NCHAR(10)
    + N'END CATCH;'
    + NCHAR(13) + NCHAR(10)
    + N'GO'
    + NCHAR(13) + NCHAR(10) AS grant_script
FROM sys.databases
WHERE database_id > 4
  AND state_desc = N'ONLINE'
  AND is_read_only = 0
  AND source_database_id IS NULL
  AND name IN (N'AdventureWorks2022')  -- 仅填已批准的资源库
ORDER BY name;
```

```sql
USE [master];
DECLARE @login_sid varbinary(85) = SUSER_SID(N'dba_monitor');
IF @login_sid IS NULL
BEGIN
    RAISERROR('Expected monitoring login is missing; stop for DBA review.', 16, 1);
    RETURN;
END;

DECLARE @database sysname, @sql nvarchar(max);
DECLARE @user_exists bit, @sid_matches bit;
DECLARE databases_to_check CURSOR LOCAL FAST_FORWARD FOR
    SELECT name
    FROM sys.databases
    WHERE database_id > 4
      AND state_desc = N'ONLINE'
      AND is_read_only = 0
      AND source_database_id IS NULL
  AND name IN (N'AdventureWorks2022')  -- 仅填已批准的资源库
    ORDER BY name;

OPEN databases_to_check;
FETCH NEXT FROM databases_to_check INTO @database;
WHILE @@FETCH_STATUS = 0
BEGIN
    SET @user_exists = NULL;
    SET @sid_matches = NULL;
    BEGIN TRY
        SET @sql = N'USE ' + QUOTENAME(@database) + N';
            SELECT @exists = CASE WHEN EXISTS (
                SELECT 1 FROM sys.database_principals WHERE name = N''dba_monitor''
            ) THEN 1 ELSE 0 END;
            SELECT @matches = CASE WHEN sid = @sid THEN 1 ELSE 0 END
            FROM sys.database_principals WHERE name = N''dba_monitor'';';
        EXEC sys.sp_executesql @sql,
            N'@sid varbinary(85), @exists bit OUTPUT, @matches bit OUTPUT',
            @sid = @login_sid, @exists = @user_exists OUTPUT,
            @matches = @sid_matches OUTPUT;

        SET @sql = N'USE ' + QUOTENAME(@database) + N';
            SELECT DB_NAME() AS database_name,
                SUSER_SNAME() AS effective_login,
                USER_NAME() AS effective_database_user,
                ' + CONVERT(nvarchar(1), @user_exists) + N' AS user_exists,
                ' + COALESCE(CONVERT(nvarchar(1), @sid_matches), N'NULL') + N' AS sid_matches,
                HAS_PERMS_BY_NAME(DB_NAME(), ''DATABASE'', ''CONNECT'') AS has_connect,
                HAS_PERMS_BY_NAME(DB_NAME(), ''DATABASE'', ''VIEW DEFINITION'') AS has_view_definition,
                CAST(NULL AS int) AS error_number,
                CAST(NULL AS nvarchar(4000)) AS error_message;';
        EXECUTE (@sql) AS LOGIN = N'dba_monitor';
    END TRY
    BEGIN CATCH
        SELECT @database AS database_name,
            N'dba_monitor' AS attempted_login,
            CAST(NULL AS nvarchar(128)) AS effective_database_user,
            @user_exists AS user_exists, @sid_matches AS sid_matches,
            CAST(NULL AS int) AS has_connect,
            CAST(NULL AS int) AS has_view_definition,
            ERROR_NUMBER() AS error_number, ERROR_MESSAGE() AS error_message;
    END CATCH;
    FETCH NEXT FROM databases_to_check INTO @database;
END;
CLOSE databases_to_check;
DEALLOCATE databases_to_check;
```

</details>

### 备份历史

`disk_log_backup` 单独读取 `msdb.dbo.backupset`。先按上述步骤核验 msdb 用户映射和 CONNECT。监控用户验证，失败时仅将备份历史视为不可用。

```sql
USE [msdb];
SELECT HAS_PERMS_BY_NAME('dbo.backupset','OBJECT','SELECT') AS can_read_history;
SELECT TOP (0) database_name FROM dbo.backupset;
```

仅由 DBA 补授已确认缺少的项目。

```sql
USE [msdb];
GRANT SELECT ON OBJECT::[dbo].[backupset] TO [dba_monitor];
```

重新连接，用监控账号只读验证。

```sql
USE [msdb];
SELECT TOP (0) database_name FROM dbo.backupset;
```

独立回撤前核对原始授权和现有依赖，仅撤销本次新增项。

```sql
USE [msdb];
REVOKE SELECT ON OBJECT::[dbo].[backupset] FROM [dba_monitor];
```

## Oracle

### 登录、版本与会话

当前 `OracleAdapter._preflight` 发现任何已授角色都会拒绝连接，禁用默认角色也不能替代核查。[SELECT_CATALOG_ROLE](https://docs.oracle.com/en/database/oracle/oracle-database/19/dbseg/managing-system-privileges.html) 的目录范围超出当前对象清单，不作为替代方案。仅检查所选功能需要的视图，已有有效的 `READ` 或 `SELECT` 且 `GRANTABLE=NO`、探针通过时跳过该项。[READ 和 SELECT 的锁权限有差别](https://docs.oracle.com/en/database/oracle/oracle-database/19/dbseg/managing-object-privileges.html)，不得因已有 READ 再叠加 SELECT。下文 SELECT 示例仅限所列监控视图，若实际对象支持锁定或其他操作且无法满足只读约束，保留受限状态，不授予该项。

专用账号不得为 SYS 或 SYSTEM。预检核对 `USER_ROLE_PRIVS`、`SESSION_PRIVS`、`USER_TAB_PRIVS_RECD` 和 `USER_OBJECTS`，拒绝角色、CREATE SESSION 以外的系统权限、可转授或非只读对象权限及自有对象。实际使用目标服务登录，先核对身份。11gR2 不使用 CON_ID，12c 起另核对 `SYS_CONTEXT('USERENV','CON_ID')` 和 `CON_NAME`，RAC 按本实例核对。

`preflight_privileges` 同时检查系统权限的 ADMIN OPTION、局部写入或转授，以及当前账号直接获授的可见序列。角色或系统权限清单缺失时停止预检。对象授权结果未提供完整对象类型。核对 `SELECT` 的对象确为所需视图，排除业务表的锁定能力及可通过 [NEXTVAL](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/Sequence-Pseudocolumns.html) 推进的序列。仅按当前容器内的整视图核对对象读取。下列反查只识别已有风险，不申请局部权限。另由 DBA 核对 PUBLIC、代理身份和特权例程。

```sql
SELECT SYS_CONTEXT('USERENV','SESSION_USER'), SYS_CONTEXT('USERENV','INSTANCE') FROM dual;
SELECT * FROM session_privs;
SELECT granted_role FROM user_role_privs;
SELECT owner, table_name, privilege, grantable FROM user_tab_privs_recd ORDER BY owner, table_name;
SELECT COUNT(*) FROM user_objects;
SELECT privilege FROM user_sys_privs WHERE admin_option = 'YES';
SELECT COUNT(*) AS unsafe_local_grants FROM user_col_privs_recd
WHERE privilege IN ('INSERT','UPDATE','REFERENCES') OR grantable = 'YES';
SELECT p.owner, p.table_name FROM user_tab_privs_recd p
JOIN all_sequences s ON s.sequence_owner = p.owner AND s.sequence_name = p.table_name
WHERE p.privilege = 'SELECT' AND ROWNUM <= 20;
```

[转授权](https://docs.oracle.com/en/database/oracle/oracle-database/19/refrn/USER_SYS_PRIVS.html)查询有行、局部写入或转授计数大于零、存在序列读取授权时停止准入。目录不可见时由 DBA 复核，不调用 NEXTVAL 试写。

缺少登录能力时先由 DBA 核对账号状态与服务。仅新建监控身份确有需要时评估登录授权，撤销将阻断登录。

仅由 DBA 补授已确认缺少的项目。

```sql
GRANT CREATE SESSION TO dba_monitor;
```

重新连接，用监控账号只读验证。

```sql
SELECT privilege FROM session_privs WHERE privilege = 'CREATE SESSION';
```

独立回撤前核对原始授权和现有依赖，仅撤销本次新增项。

```sql
REVOKE CREATE SESSION FROM dba_monitor;
```

`V_$INSTANCE` 和 `V_$VERSION` 分别用于预检与版本识别。`V_$DATABASE` 用于库状态、Redo 和复制角色。`V_$SESSION`、`V_$SQL`、`V_$TRANSACTION` 分别提供会话、游标及事务证据。Top SQL 依赖 `V_$SQL`。`V_$SQL_PLAN` 只用于单独选择的缓存计划读路径。以下按需核对，不因使用 Slow 一次授齐。

监控账号最小读探针

```sql
SELECT 1 FROM SYS.V_$INSTANCE WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.V_$VERSION WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.V_$DATABASE WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.V_$SESSION WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.V_$SQL WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.V_$TRANSACTION WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.V_$SQL_PLAN WHERE ROWNUM <= 1;
```

DBA 按缺项选择直授

```sql
GRANT SELECT ON SYS.V_$INSTANCE TO dba_monitor;
GRANT SELECT ON SYS.V_$VERSION TO dba_monitor;
GRANT SELECT ON SYS.V_$DATABASE TO dba_monitor;
GRANT SELECT ON SYS.V_$SESSION TO dba_monitor;
GRANT SELECT ON SYS.V_$SQL TO dba_monitor;
GRANT SELECT ON SYS.V_$TRANSACTION TO dba_monitor;
GRANT SELECT ON SYS.V_$SQL_PLAN TO dba_monitor;
```

DBA 按变更记录选择回撤

```sql
REVOKE SELECT ON SYS.V_$INSTANCE FROM dba_monitor;
REVOKE SELECT ON SYS.V_$VERSION FROM dba_monitor;
REVOKE SELECT ON SYS.V_$DATABASE FROM dba_monitor;
REVOKE SELECT ON SYS.V_$SESSION FROM dba_monitor;
REVOKE SELECT ON SYS.V_$SQL FROM dba_monitor;
REVOKE SELECT ON SYS.V_$TRANSACTION FROM dba_monitor;
REVOKE SELECT ON SYS.V_$SQL_PLAN FROM dba_monitor;
```

### 阻塞关系与锁对象

- 11gR2、12.1、12.2 和现代 Slow Profile 的 `BlockingCollector` 均以 `blocking_basic.sql` 读 `V$SESSION`。11gR2 到此为止。
- 12c 起基础边查询成功且非空时，`BlockingLocksCollector` 才以 `blocking.sql` 补查 `V$SESSION`、`V$LOCK` 和 `ALL_OBJECTS`。锁查询失败时保留基础边和脱敏错误，锁模式与资源明细受限。预检里的 `lock_evidence` 仅表示来源路由，不能证明授权。
- [ALL_OBJECTS](https://docs.oracle.com/en/database/oracle/oracle-database/19/refrn/ALL_OBJECTS.html) 只列出当前账号可见对象。左连接匹配 `TABLE`、`TABLE PARTITION` 和 `TABLE SUBPARTITION`。名称为空可能来自对象不可见、类型不在上述范围或采样期间对象变化。保留已采集的对象 ID 和来源，不据此排除阻塞，不默认授予 DBA_OBJECTS 或业务表 SELECT。

```sql
SELECT object_id, object_name FROM all_objects
 WHERE object_type IN ('TABLE', 'TABLE PARTITION', 'TABLE SUBPARTITION') AND ROWNUM <= 1;
```

监控账号最小读探针

```sql
SELECT 1 FROM SYS.V_$LOCK WHERE ROWNUM <= 1;
```

DBA 按缺项选择直授

```sql
GRANT SELECT ON SYS.V_$LOCK TO dba_monitor;
```

DBA 按变更记录选择回撤

```sql
REVOKE SELECT ON SYS.V_$LOCK FROM dba_monitor;
```

ORA-00942 既可能是对象不存在，也可能涉及名称解析、容器或可见性。仅当错误明确点名当前监控对象时按相应版本检查对象、同义词和有效权限。无对象名时保留原始错误，不推断具体缺权。ORA-01031 则按实际操作核对被拒绝的权限。

### Slow 升级核对清单 · 会话容量与资源

**PDB 容量与用户会话**　Oracle 12c 及以上版本按实例和连接容器核对资源记录。返回的上下文行只标识容器，资源行缺失时不充当容量记录。报告单列已观测用户会话数，复用 V$SESSION 的 USER 样本并排除采集连接，截断时只展示下限。该数字不用于计算资源使用率。

Oracle 12c 及以上版本的预检复用当前连接的对象授权清单。查看 `account_security.pdb_parameter_direct` 和 `slow_unobserved_direct_grants.pdb_session_limit`。未见直授仅表示本次清单没有这项证据，不影响账号准入，也不会尝试读取参数。

用户会话数来自已有 V$SESSION 样本，包含非活跃用户，排除采集连接，截断时仅显示下界。该数值不能替代 V$RESOURCE_LIMIT 的 CURRENT_UTILIZATION。上限补采成功只填补缺失的上限，保留原生用量和原始记录。

确认连接到目标 PDB、原生 sessions 行缺失或上限为空或无效，且已确认 SYS.V_$PARAMETER 有直接 READ 或 SELECT 时，才允许额外查询一次当前 PDB 的 sessions 参数。仅取实例与容器身份、参数值，最多两行。只接受单条可核验结果。全局容量另列，不将其当作 PDB 上限。缺失当前资源使用量时保留 PARTIAL。参数视图可以暴露其他初始化参数，未直授时跳过，默认授权脚本不增加此项。

最小范围为目标 PDB 内专用监控账号对 SYS.V_$PARAMETER 的单视图直接只读权限，无转授权。已有有效 READ 或 SELECT 任一项即可，无需重复授予。此权限覆盖整个视图，不能限定为 sessions 一行。无需全库目录权限、角色或业务表权限。由监控账号在同一 PDB 核对直授，变更后重新连接，检查参数值与 Slow 中的 `pdb_maximum`、容器和来源。以下仅供独立变更审查，当前任务不申请或执行授权。若确需变更，由 DBA 在目标 PDB 审核账号及范围，撤销仅限新增项。

```sql
SELECT SYS_CONTEXT('USERENV','CON_NAME') AS container_name FROM dual;
SELECT privilege, grantable FROM user_tab_privs_recd
 WHERE owner = 'SYS' AND table_name = 'V_$PARAMETER' AND ROWNUM <= 2;
/* 另行审批，禁止作为安装步骤执行
GRANT SELECT ON SYS.V_$PARAMETER TO dba_monitor;
REVOKE SELECT ON SYS.V_$PARAMETER FROM dba_monitor;
*/
SELECT con_id, value FROM SYS.V_$PARAMETER WHERE name = 'sessions' AND ROWNUM <= 2;
```

**Oracle Slow 缺项核对**
连接预检复用最多 500 行的对象授权清单。达到上限仍拒绝准入。可选模块按当前容器记录未观察到直授的视图，见 `account_security.slow_unobserved_direct_grants`。未观察到直授不等同于查询失败，最终以实际查询为准。ORA-00942 可能涉及对象不存在、名称解析或容器可见性。确认当前服务和会话身份后，以专用监控账号逐条运行 [只读核对及授权建议脚本](../scripts/oracle_slow_grants.sql)。脚本仅生成待审文本并分别试读四个视图。仅为普通大写账号生成建议，引号账号或无输出时需人工核查。由 DBA 在同一目标容器只执行经确认缺少且已批准的语句。留存变更前清单，只撤销本次新增的授权。重新连接后检查 Slow 的两项实际采样及容器范围。

阻塞对象按当前容器的 ALL_OBJECTS.OBJECT_ID 匹配表、表分区或子分区，单列 DATA_OBJECT_ID，不按该值反向猜测。字典未命中时，仅对可关联的 TX 行锁等待，从完整的单表限定名 SQL 提取候选。候选可能指向同义词或视图，不作为已核验锁对象。报告分别统计字典已解析、等待 SQL 候选（未核验）、对象不可见或未匹配、无可靠对象 ID，JSON 的 `object_schema` 和 `object_name` 只保存字典原值。可由 DBA 在同一容器按单个对象 ID 核对，例如 `SELECT owner, object_name, subobject_name, object_type, data_object_id FROM dba_objects WHERE object_id = :object_id`。无需给监控账号增加业务表或 DBA_OBJECTS 访问权。

适用于 11gR2、12.1、12.2、18c、19c、21c、23ai 和 26ai 的可选采集。仅在 Inventory 指定的数据库或容器中，按需由 DBA 直授专用监控账号。以下为变更审查用 SQL，Toolkit 不执行。保留已有的 `SYS.V_$SESSION` 查询权限，不授予角色、系统级字典权限或转授权，不扩大跨容器可见范围。

| 采集项 | 必需的补充对象 | 可核对的事实 |
| --- | --- | --- |
| `session_capacity` | [SYS.V_$RESOURCE_LIMIT](https://docs.oracle.com/en/database/oracle/oracle-database/19/refrn/V-RESOURCE_LIMIT.html) | 本实例 `sessions` 的当前使用量 `CURRENT_UTILIZATION` 与配置上限 `LIMIT_VALUE`。`MAX_UTILIZATION` 是启动以来峰值。 |
| `session_metrics` | [SYS.V_$SESSTAT](https://docs.oracle.com/en/database/oracle/oracle-database/19/refrn/V-SESSTAT.html)、[SYS.V_$STATNAME](https://docs.oracle.com/en/database/oracle/oracle-database/19/refrn/V-STATNAME.html) | 按统计名称关联会话累计 CPU、物理读和逻辑读，以及采样时 PGA。仅对实例、SID、SERIAL# 和登录时间相符的会话展示。 |

[11gR2](https://docs.oracle.com/cd/E11882_01/server.112/e40402.pdf#page=1046) 走 `session_capacity_11g.sql`，只查非 CDB 本实例。[12.1 起](https://docs.oracle.com/database/121/REFRN/GUID-AC182B2E-8D26-43D7-A356-BE1F15BDF152.htm) 走 `session_capacity.sql`，按当前连接容器和资源行的 `CON_ID` 分开核对。0 指整个 CDB 或非 CDB，1 指根容器，其他值指对应容器。只返回 0 时不把全库值作为 PDB 限额。仅有本实例证据，不汇总 RAC。

获批后只执行缺少的[直授](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/GRANT.html)。将示例账号替换为已经核验的监控账号。

```sql
GRANT SELECT ON SYS.V_$RESOURCE_LIMIT TO dba_monitor;
GRANT SELECT ON SYS.V_$SESSTAT TO dba_monitor;
GRANT SELECT ON SYS.V_$STATNAME TO dba_monitor;
```

由监控账号在同一连接范围验证。三项分别核对有效的 `SELECT` 或已满足读取的 `READ`，直授应为 `GRANTABLE=NO`。查询成功但没有行只说明未观察到记录。

```sql
SELECT owner, table_name, privilege, grantable
FROM user_tab_privs_recd
WHERE owner = 'SYS' AND table_name IN ('V_$RESOURCE_LIMIT', 'V_$SESSTAT', 'V_$STATNAME')
ORDER BY table_name, privilege;
SELECT sid, statistic#, value FROM SYS.V_$SESSTAT WHERE ROWNUM <= 1;
SELECT statistic#, name FROM SYS.V_$STATNAME WHERE ROWNUM <= 1;

-- 11gR2
SELECT SYS_CONTEXT('USERENV', 'INSTANCE') AS inst_id, current_utilization, limit_value
FROM SYS.V_$RESOURCE_LIMIT WHERE resource_name = 'sessions';

-- 12.1 及以后
SELECT SYS_CONTEXT('USERENV', 'INSTANCE') AS inst_id,
       SYS_CONTEXT('USERENV', 'CON_ID') AS current_con_id,
       con_id, current_utilization, limit_value
FROM SYS.V_$RESOURCE_LIMIT
WHERE resource_name = 'sessions'
  AND con_id IN (0, TO_NUMBER(SYS_CONTEXT('USERENV', 'CON_ID')));
```

权限拒绝显示“功能受限”并保留脱敏的原生错误。遇到 ORA-00942 先核实对象及容器可见性。采集失败、无行、截断或身份冲突时不计算完整容量，不用用户会话样本行数代替总量。可选采集失败不抹去其他已取得的证据。后续独立采集仍须通过连接及预检。

由 DBA 在原授权范围[撤销](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/REVOKE.html)本次新增且批准回退的权限，保留其他功能正在使用的既有权限。

```sql
REVOKE SELECT ON SYS.V_$RESOURCE_LIMIT FROM dba_monitor;
REVOKE SELECT ON SYS.V_$SESSTAT FROM dba_monitor;
REVOKE SELECT ON SYS.V_$STATNAME FROM dba_monitor;
```

### 表空间、数据文件和空间回收

| 范围 | 目标容器内的对象 | 证据不足的影响 |
|---|---|---|
| 表空间和数据文件 | SYS.DBA_TABLESPACE_USAGE_METRICS、SYS.DBA_TABLESPACES、SYS.DBA_DATA_FILES | 使用率、块大小或文件清单受限 |
| TEMP 汇总 | SYS.DBA_TEMP_FREE_SPACE | 11gR2 和 12.1 使用 disk_temp，12.2 起 disk_temp_instance 区分实例 |
| 文件回收 P1 | 复用表空间和文件，补 SYS.DBA_EXTENTS、SYS.DBA_FREE_SPACE | 高水位、尾部连续空闲或文件覆盖不足，不能当作零 |
| 尾部段 P2 | 复用 DBA_EXTENTS、DBA_DATA_FILES、DBA_TABLESPACES | P1 失败或无文件时不发起。11gR2 非 CDB，其余只看当前容器 |

监控账号最小读探针

```sql
SELECT 1 FROM SYS.DBA_TABLESPACE_USAGE_METRICS WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.DBA_TABLESPACES WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.DBA_DATA_FILES WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.DBA_TEMP_FREE_SPACE WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.DBA_EXTENTS WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.DBA_FREE_SPACE WHERE ROWNUM <= 1;
```

DBA 按缺项选择直授

```sql
GRANT SELECT ON SYS.DBA_TABLESPACE_USAGE_METRICS TO dba_monitor;
GRANT SELECT ON SYS.DBA_TABLESPACES TO dba_monitor;
GRANT SELECT ON SYS.DBA_DATA_FILES TO dba_monitor;
GRANT SELECT ON SYS.DBA_TEMP_FREE_SPACE TO dba_monitor;
GRANT SELECT ON SYS.DBA_EXTENTS TO dba_monitor;
GRANT SELECT ON SYS.DBA_FREE_SPACE TO dba_monitor;
```

DBA 按变更记录选择回撤

```sql
REVOKE SELECT ON SYS.DBA_TABLESPACE_USAGE_METRICS FROM dba_monitor;
REVOKE SELECT ON SYS.DBA_TABLESPACES FROM dba_monitor;
REVOKE SELECT ON SYS.DBA_DATA_FILES FROM dba_monitor;
REVOKE SELECT ON SYS.DBA_TEMP_FREE_SPACE FROM dba_monitor;
REVOKE SELECT ON SYS.DBA_EXTENTS FROM dba_monitor;
REVOKE SELECT ON SYS.DBA_FREE_SPACE FROM dba_monitor;
```

### 可选对象

| 采集项 | 补充直授 | 缺失时 |
|---|---|---|
| 大段排行 | SYS.DBA_SEGMENTS | 无法列出大段 |
| UNDO 统计 | SYS.V_$UNDOSTAT | 无法核验窗口内的 UNDO 使用 |
| TEMP 会话 | SYS.V_$TEMPSEG_USAGE，复用 V_$SESSION 和 DBA_TABLESPACES | 无法归因到具体会话，仍可保留汇总 |

监控账号最小读探针

```sql
SELECT 1 FROM SYS.DBA_SEGMENTS WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.V_$UNDOSTAT WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.V_$TEMPSEG_USAGE WHERE ROWNUM <= 1;
```

DBA 按缺项选择直授

```sql
GRANT SELECT ON SYS.DBA_SEGMENTS TO dba_monitor;
GRANT SELECT ON SYS.V_$UNDOSTAT TO dba_monitor;
GRANT SELECT ON SYS.V_$TEMPSEG_USAGE TO dba_monitor;
```

DBA 按变更记录选择回撤

```sql
REVOKE SELECT ON SYS.DBA_SEGMENTS FROM dba_monitor;
REVOKE SELECT ON SYS.V_$UNDOSTAT FROM dba_monitor;
REVOKE SELECT ON SYS.V_$TEMPSEG_USAGE FROM dba_monitor;
```

最小探针不能证明真实覆盖。还需在获准场景按容器、表空间、文件 ID 和完整身份核对清单、在线状态、区段及截断，部分小计不可外推。

### FRA、归档和 Data Guard

FRA 核对前两项，归档目标使用第三项，归档记录与日志切换使用后两项。空行需核对角色、配置和历史保留范围。

监控账号最小读探针

```sql
SELECT 1 FROM SYS.V_$RECOVERY_FILE_DEST WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.V_$RECOVERY_AREA_USAGE WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.V_$ARCHIVE_DEST_STATUS WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.V_$ARCHIVED_LOG WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.V_$LOG_HISTORY WHERE ROWNUM <= 1;
```

DBA 按缺项选择直授

```sql
GRANT SELECT ON SYS.V_$RECOVERY_FILE_DEST TO dba_monitor;
GRANT SELECT ON SYS.V_$RECOVERY_AREA_USAGE TO dba_monitor;
GRANT SELECT ON SYS.V_$ARCHIVE_DEST_STATUS TO dba_monitor;
GRANT SELECT ON SYS.V_$ARCHIVED_LOG TO dba_monitor;
GRANT SELECT ON SYS.V_$LOG_HISTORY TO dba_monitor;
```

DBA 按变更记录选择回撤

```sql
REVOKE SELECT ON SYS.V_$RECOVERY_FILE_DEST FROM dba_monitor;
REVOKE SELECT ON SYS.V_$RECOVERY_AREA_USAGE FROM dba_monitor;
REVOKE SELECT ON SYS.V_$ARCHIVE_DEST_STATUS FROM dba_monitor;
REVOKE SELECT ON SYS.V_$ARCHIVED_LOG FROM dba_monitor;
REVOKE SELECT ON SYS.V_$LOG_HISTORY FROM dba_monitor;
```

复制场景复用 V_$DATABASE、V_$ARCHIVE_DEST_STATUS，并核对 V_$DATAGUARD_STATS。备库延迟不可见时保留未知。进程视图按版本二选一，11gR2 至 12.1（11gR2 through 12.1）使用 V_$MANAGED_STANDBY，12.2 起（12.2 and later）使用 V_$DATAGUARD_PROCESS。

监控账号最小读探针

```sql
SELECT 1 FROM SYS.V_$DATAGUARD_STATS WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.V_$MANAGED_STANDBY WHERE ROWNUM <= 1;
SELECT 1 FROM SYS.V_$DATAGUARD_PROCESS WHERE ROWNUM <= 1;
```

DBA 按缺项选择直授

```sql
GRANT SELECT ON SYS.V_$DATAGUARD_STATS TO dba_monitor;
GRANT SELECT ON SYS.V_$MANAGED_STANDBY TO dba_monitor;
GRANT SELECT ON SYS.V_$DATAGUARD_PROCESS TO dba_monitor;
```

DBA 按变更记录选择回撤

```sql
REVOKE SELECT ON SYS.V_$DATAGUARD_STATS FROM dba_monitor;
REVOKE SELECT ON SYS.V_$MANAGED_STANDBY FROM dba_monitor;
REVOKE SELECT ON SYS.V_$DATAGUARD_PROCESS FROM dba_monitor;
```

## MySQL

### 版本、身份与采集条件

MySQL 5.7 和 8.x（MySQL 5.7 and 8.x）在本版覆盖 5.7、8.0 和 8.4。使用实际客户端来源，不能默认使用通配主机。先以监控账号核对匹配的账号、版本、现有直授和角色。8.x 另查 `CURRENT_ROLE()`。授权快照截断、角色权限无法判定或预检发现高危或写权限时会停止。预检采用风险清单，不能把 NON_PRIVILEGED 单独用作只读证明。额外权限须逐条审查，不接受未知管理权限或可转授选项。

[MySQL 权限表](https://dev.mysql.com/doc/refman/8.4/en/privileges-provided.html)中的 `LOCK TABLES` 在全局或库级均会触发高危拒绝，即使同时持有 `SELECT`。按错误中的权限名和范围核对 `SHOW GRANTS`。安全预检通过只说明未命中已检查风险。整表读取还需核对实际授权范围，诊断功能完整性还取决于所有依赖、可见性及采集开关。保留只读监控所需的 `PROCESS`、`REPLICATION CLIENT` 和 Performance Schema 查询权限，勿授予复制通道、锁表或管理权限。

- `CREATE VIEW`、任何范围的 `INSERT` / `UPDATE` 按写入能力拒绝。`PROXY`、角色与表空间管理、`REPLICATION SLAVE`、`FLUSH_TABLES` 等按操作风险拒绝。
- [SHOW GRANTS](https://dev.mysql.com/doc/refman/8.4/en/show-grants.html) 中未知权限、无法解析的记录或缺少正向授权证据时停止预检，交 DBA 查明来源。局部撤销不抵消其他库的全局写权限。仅对照整表或获批的监控库读取授权，不将局部读取视为整表覆盖。

```sql
SELECT VERSION(), CURRENT_USER(), USER(), @@performance_schema;
SHOW GRANTS FOR CURRENT_USER();
SELECT NAME, ENABLED FROM performance_schema.setup_consumers
WHERE NAME IN ('events_statements_current','events_waits_current','events_statements_history','statements_digest');
SELECT NAME, ENABLED, TIMED FROM performance_schema.setup_instruments WHERE NAME = 'statement/sql/select';
```

| 功能 | 最小核查范围 | 受限时 |
|---|---|---|
| 连接预检 | Performance Schema 已启用，setup_consumers 可读 | 预检失败会阻止后续采集 |
| 跨账号进程、InnoDB 事务和文件 | 按实际视图核对全局 PROCESS，另查账号可见的数据库对象 | 可能缺少其他用户、FILES 或 INNODB_TRX 证据。PROCESS 不补齐业务对象元数据 |
| 语句、等待、锁和摘要 | 按下表核对具体表 SELECT、消费者与检测项 | threads 可能显示其他账号线程。8.x 当前语句或等待消费者关闭时走降级脚本。空记录不能证明无负载 |
| Binlog 与复制 | REPLICATION CLIENT 用于 SHOW BINARY LOGS、5.7 和 8.0.22 前的 SHOW SLAVE STATUS、8.0.22 起的 SHOW REPLICA STATUS | 拒绝读取时状态未知。读取 replication_connection_status 需有效 SELECT，可由库级权限覆盖 |
| 空间回收 | INFORMATION_SCHEMA.TABLES、PARTITIONS、FILES 及版本对应的 InnoDB 目录 | 不可见或表空间身份不明时限制统计，DATA_FREE 不代表可归还磁盘量 |

两项全局权限分别审批。可用 `SELECT 1 FROM information_schema.innodb_trx LIMIT 0` 和 `SELECT 1 FROM information_schema.files LIMIT 0` 做最小探针。复制按版本在授权范围内核验相应 SHOW，注意输出可能包含连接信息。无需复制及日志清单时不为此补权。参见 [MySQL 权限范围](https://dev.mysql.com/doc/refman/8.4/en/privileges-provided.html)。

仅由 DBA 补授已确认缺少的项目。

```sql
GRANT PROCESS ON *.* TO 'dba_monitor'@'<toolkit_client_host>';
GRANT REPLICATION CLIENT ON *.* TO 'dba_monitor'@'<toolkit_client_host>';
```

重新连接，用监控账号只读验证。

```sql
SHOW GRANTS FOR CURRENT_USER();
```

独立回撤前核对原始授权和现有依赖，仅撤销本次新增项。

```sql
REVOKE PROCESS ON *.* FROM 'dba_monitor'@'<toolkit_client_host>';
REVOKE REPLICATION CLIENT ON *.* FROM 'dba_monitor'@'<toolkit_client_host>';
```

### 多场景共用 Performance Schema

当前 Registry 有 18 个脚本读取 12 张 Performance Schema 表。`MySQLAdapter` 对已授角色或无法核实的活动角色按 UNKNOWN 停止预检。不要改用自建角色绕过核验。以下方案二选一，均要求账号与来源主机已存在且匹配。

1. 多场景监控且整个 `performance_schema.*` 可见范围已获批，可用**单库 SELECT**。覆盖所选表后跳过所有单表授权。全库范围还包括其他可见表和将来新增的表，可能暴露其他账号的语句、变量和连接信息。
2. 仅使用部分场景、只批准指定表或不允许额外可见性时，采用下节表级清单。验收观察账号保留独立五表范围。

[数据库级授权](https://dev.mysql.com/doc/refman/8.4/en/grant.html)中的下划线可能匹配其他字符，反引号本身不能消除通配含义。下面按字面库名转义下划线。5.7 同样遵循[数据库名转义规则](https://dev.mysql.com/doc/refman/5.7/en/grant.html)。8.x 可用 `SHOW GLOBAL VARIABLES WHERE Variable_name = 'partial_revokes'` 核对当前设置，空结果时核对版本和实际授权结果，不更改服务器设置。已有未转义或重叠授权时先由 DBA 查清匹配范围，不重复授予。

```sql
GRANT SELECT ON `performance\_schema`.* TO 'dba_monitor'@'<toolkit_client_host>';
```

重新连接后以监控账号检查实际命中的身份和授权。以下探针仅验证公共入口，再按矩阵选择适用的表验证。库级 SELECT 不包含 PROCESS 或 REPLICATION CLIENT，也不允许修改采集开关。对另需管理权限的表（如 [log_status](https://dev.mysql.com/doc/refman/8.4/en/performance-schema-log-status-table.html)）不补管理授权。

```sql
SELECT CURRENT_USER(), USER(), @@performance_schema;
SHOW GRANTS FOR CURRENT_USER();
SELECT NAME, ENABLED FROM performance_schema.setup_consumers LIMIT 0;
SELECT THREAD_ID FROM performance_schema.threads LIMIT 0;
```

仅在本次新增了上述单库授权且获准回退时使用，保留既有表级授权。

```sql
REVOKE SELECT ON `performance\_schema`.* FROM 'dba_monitor'@'<toolkit_client_host>';
```

### Registry 表级清单

以下为各版本并集，按矩阵过滤版本和所选功能。5.7 锁关系走 InnoDB 旧目录，8.x 才使用 data_locks 和 data_lock_waits。表级 SELECT 不会开启消费者或检测项。参见 [Performance Schema 表权限](https://dev.mysql.com/doc/refman/8.4/en/performance-schema-table-characteristics.html)。

| performance_schema 表 | 读取脚本 |
|---|---|
| `data_lock_waits` | blocking |
| `data_locks` | blocking |
| `events_statements_current` | active_requests、active_requests_legacy、active_requests_no_waits、active_sessions、active_sessions_legacy |
| `events_statements_history` | recent_statements |
| `events_statements_summary_by_digest` | top_sql、top_sql_info |
| `events_waits_current` | active_requests |
| `global_status` | server_info、top_sql_info |
| `global_variables` | disk_innodb |
| `replication_connection_status` | disk_replica |
| `setup_consumers` | preflight、top_sql_source |
| `setup_instruments` | top_sql_source |
| `threads` | active_requests、active_requests_basic、active_requests_legacy、active_requests_no_waits、active_sessions、active_sessions_legacy、blocking、blocking_legacy、disk_transactions、recent_statements、transactions |

<details>
<summary>按已选脚本逐表验证、授权与回撤</summary>

```sql
SELECT 1 FROM performance_schema.data_lock_waits LIMIT 0;
SELECT 1 FROM performance_schema.data_locks LIMIT 0;
SELECT 1 FROM performance_schema.events_statements_current LIMIT 0;
SELECT 1 FROM performance_schema.events_statements_history LIMIT 0;
SELECT 1 FROM performance_schema.events_statements_summary_by_digest LIMIT 0;
SELECT 1 FROM performance_schema.events_waits_current LIMIT 0;
SELECT 1 FROM performance_schema.global_status LIMIT 0;
SELECT 1 FROM performance_schema.global_variables LIMIT 0;
SELECT 1 FROM performance_schema.replication_connection_status LIMIT 0;
SELECT 1 FROM performance_schema.setup_consumers LIMIT 0;
SELECT 1 FROM performance_schema.setup_instruments LIMIT 0;
SELECT 1 FROM performance_schema.threads LIMIT 0;
```

```sql
GRANT SELECT ON performance_schema.data_lock_waits TO 'dba_monitor'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.data_locks TO 'dba_monitor'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.events_statements_current TO 'dba_monitor'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.events_statements_history TO 'dba_monitor'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.events_statements_summary_by_digest TO 'dba_monitor'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.events_waits_current TO 'dba_monitor'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.global_status TO 'dba_monitor'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.global_variables TO 'dba_monitor'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.replication_connection_status TO 'dba_monitor'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.setup_consumers TO 'dba_monitor'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.setup_instruments TO 'dba_monitor'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.threads TO 'dba_monitor'@'<toolkit_client_host>';
```

```sql
REVOKE SELECT ON performance_schema.data_lock_waits FROM 'dba_monitor'@'<toolkit_client_host>';
REVOKE SELECT ON performance_schema.data_locks FROM 'dba_monitor'@'<toolkit_client_host>';
REVOKE SELECT ON performance_schema.events_statements_current FROM 'dba_monitor'@'<toolkit_client_host>';
REVOKE SELECT ON performance_schema.events_statements_history FROM 'dba_monitor'@'<toolkit_client_host>';
REVOKE SELECT ON performance_schema.events_statements_summary_by_digest FROM 'dba_monitor'@'<toolkit_client_host>';
REVOKE SELECT ON performance_schema.events_waits_current FROM 'dba_monitor'@'<toolkit_client_host>';
REVOKE SELECT ON performance_schema.global_status FROM 'dba_monitor'@'<toolkit_client_host>';
REVOKE SELECT ON performance_schema.global_variables FROM 'dba_monitor'@'<toolkit_client_host>';
REVOKE SELECT ON performance_schema.replication_connection_status FROM 'dba_monitor'@'<toolkit_client_host>';
REVOKE SELECT ON performance_schema.setup_consumers FROM 'dba_monitor'@'<toolkit_client_host>';
REVOKE SELECT ON performance_schema.setup_instruments FROM 'dba_monitor'@'<toolkit_client_host>';
REVOKE SELECT ON performance_schema.threads FROM 'dba_monitor'@'<toolkit_client_host>';
```

</details>

### MySQL 8.4 SELECT 超时验收观察账号

仅适用于 `scripts/acceptance/verify_mysql_timeout.py` 的独立只读观察连接。先核对 `SHOW GRANTS FOR CURRENT_USER()`。已有可见性时无需重复授权。由 DBA 按变更审批替换示例账号与来源主机，只补缺少的表级 SELECT。`threads` 可见跨账号线程，须限定授权对象。

```sql
GRANT SELECT ON performance_schema.threads TO '<monitor_user>'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.events_statements_current TO '<monitor_user>'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.events_statements_history TO '<monitor_user>'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.setup_consumers TO '<monitor_user>'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.setup_instruments TO '<monitor_user>'@'<toolkit_client_host>';
```

由观察账号验证可读性和原生采集条件。

```sql
SELECT 1 FROM performance_schema.threads LIMIT 0;
SELECT 1 FROM performance_schema.events_statements_current LIMIT 0;
SELECT 1 FROM performance_schema.events_statements_history LIMIT 0;
SELECT 1 FROM performance_schema.setup_consumers LIMIT 0;
SELECT 1 FROM performance_schema.setup_instruments LIMIT 0;
SELECT NAME, ENABLED FROM performance_schema.setup_consumers
WHERE NAME IN ('global_instrumentation', 'thread_instrumentation',
               'events_statements_current', 'events_statements_history');
SELECT NAME, ENABLED, TIMED FROM performance_schema.setup_instruments
WHERE NAME = 'statement/sql/select';
```

目标线程需启用 INSTRUMENTED 和 HISTORY。核对消费者、SELECT 仪器及已完成探针的线程历史。目标事件须先观察到活动，再以同一 THREAD_ID 和 EVENT_ID 确认结束。事件消失或客户端超时无法证明服务端已停止。全局 events_statements_history_long 仅在可用时补证。条件不足时保留受限状态，不自动修改配置或授权。

验收结束后仅撤销本次新增的授权，既有授权保留。

```sql
REVOKE SELECT ON performance_schema.threads FROM '<monitor_user>'@'<toolkit_client_host>';
REVOKE SELECT ON performance_schema.events_statements_current FROM '<monitor_user>'@'<toolkit_client_host>';
REVOKE SELECT ON performance_schema.events_statements_history FROM '<monitor_user>'@'<toolkit_client_host>';
REVOKE SELECT ON performance_schema.setup_consumers FROM '<monitor_user>'@'<toolkit_client_host>';
REVOKE SELECT ON performance_schema.setup_instruments FROM '<monitor_user>'@'<toolkit_client_host>';
```

这组五表授权模板仅用于验收观察连接。`events_statements_history_long` 为可选旁证，不是第六项必授权限。此节已在 main 补录，原发行 Full 的内置说明未包含此节，下次发行再同步。

### 会话超时与取消边界

识别为 MySQL 5.7.8 及以上受支持版本的只读 SELECT 使用剩余预算设置会话上限，无需额外授权。较旧的 5.7 和未识别产品不套用该设置。MariaDB 不在本版范围。SHOW 走客户端截止时间。连接关闭、事件消失均不能证明服务器执行已停止。连接 ID 可能被复用，单独核对 ID 不能保证取消目标仍是原线程。仅执行 SELECT 限时控制。原自取消设想限同次运行、同一工具连接，未启用 SHOW 自动取消，不授予 CONNECTION_ADMIN、SUPER 或 SYSTEM_USER。禁止 KILL CONNECTION、干预业务会话或向监控账号授予处置权限。

## PostgreSQL

### 连接、统计与目录

最低版本为 PostgreSQL 14，当前支持 14–18。预检要求当前事务及默认事务均只读，拒绝超级用户及建库、建角色、复制或绕过 RLS 等属性。连接成功不代表每个版本支持全部场景。先由 DBA 核对目标库 CONNECT 和角色继承，登录后用实际监控身份检查有效权限。

**系统视图的默认权限。** [pg_settings](https://www.postgresql.org/docs/16/view-pg-settings.html) 的原生更新入口对应会话级参数设置。工具不调用该入口。预检只对 `pg_catalog.pg_settings` 视图核对[初始化授权](https://www.postgresql.org/docs/16/catalog-pg-init-privs.html)和两条更新规则的名称、启用状态及替代标志。仅接受与 initdb 记录同一对象、同一所有者授权给 `PUBLIC` 且不可转授的默认 `UPDATE`。缺少匹配证据时仍按风险处理。另查所有权、账号和角色写授权、其他对象及参数权限。无需撤销公共授权或补授写权限。

工具只读系统目录，不建表，不建视图，不创建临时对象，也不通过试写验证权限。`preflight` 按当前库的目录记录核查登录身份、成员关系、公共授权、所有权和访问控制列表。保留 `pg_monitor` 等已核准的监控角色。高风险结果按以下顺序报告第一项，后续风险仍须核对。

| 预检结果 | DBA 核对范围 |
|---|---|
| `ROLE_RISK`、`ROLE_DELEGATION` | 高风险角色、管理属性或角色转授。按直接及间接成员关系保守检查，16 起成员身份不等于当前已继承或能切换 |
| `DATABASE_RISK` | 当前库所有权、建模式、显式给账号或成员角色的临时对象权限、转授 |
| `SCHEMA_RISK` | 模式所有权、可建持久对象或转授，包括旧库可能由 PUBLIC 继承的 public 模式建对象权限 |
| `RELATION_RISK` | 表、视图、物化视图、外部表或序列的所有权、非 SELECT 或转授权限 |
| `PARTIAL_WRITE_OR_DELEGATION` | 局部非只读或转授权限 |

`MEMBER` 检查直接和间接成员，`USAGE` 表示当前可用。14–15 以 MEMBER 核对切换能力，16–18 使用 [SET 权限询问](https://www.postgresql.org/docs/16/functions-info.html)，不执行角色切换。高风险成员即使暂不可用也须复核。首个风险角色的 direct_member、inherited_now、can_switch 分别记录直接成员、继承及可切换证据，不据此推定已使用权限。

- 14 起排除全局写、服务器文件读写、执行外部程序及进程控制角色。15 起包括 `pg_checkpoint`，16 起包括 `pg_create_subscription` 和保留连接能力 `pg_use_reserved_connections`，17 起包括 `pg_maintain`，18 起包括 `pg_signal_autovacuum_worker`。只匹配当前目录实际存在的角色。`pg_database_owner` 通过当前库所有权核查。
- `pg_read_all_data` 可读取大范围业务数据，不作为默认授权。发现其成员关系会记录 `broad_read_member`，须另核数据范围及审批。不要为获取统计指标补授业务数据权限。
- 仅 15–18 追加 [参数授权核查](https://www.postgresql.org/docs/15/catalog-pg-parameter-acl.html)。核查当前账号、成员角色及公共授权。拒绝持久配置权限 ALTER SYSTEM 和任何参数转授。对 SET，仅当 [pg_settings.context](https://www.postgresql.org/docs/15/view-pg-settings.html) 为 `user` 且不可转授时视为普通会话能力。上下文缺失、受保护参数或权限无法识别时停止。检查只读目录，不试改参数。

`PUBLIC` 是所有账号共有的授权主体，`public` 是模式名。返回的 `public_temp` 仅记录公共临时表权限，不代表可以写入业务表或在 public 建持久对象。该标志不单独阻断采集，也不能据此认证账号没有任何临时写入能力。若部署要求连临时写入也禁止，须由 DBA 核实隔离条件后再准入。工具不修改公共权限。

基础预检返回一行，参数核查按权限类型、来源和上下文去重。每条沿用 5 秒脚本上限和更严格的全局上限，不读取业务数据。大库目录扫描可能超时，失败时停止连接。例程副作用、其他库、默认权限及未来新增对象需另审。以下语句供 DBA 按版本核对已存在的角色。

```sql
SELECT rolname, pg_has_role(current_user, oid, 'USAGE') AS inherited_now,
       pg_has_role(current_user, oid, CASE WHEN current_setting('server_version_num')::int >= 160000
                      THEN 'SET' ELSE 'MEMBER' END) AS can_switch
FROM pg_catalog.pg_roles
WHERE rolname IN ('pg_write_all_data', 'pg_read_server_files', 'pg_write_server_files',
                  'pg_execute_server_program','pg_use_reserved_connections','pg_signal_autovacuum_worker',
                  'pg_signal_backend', 'pg_checkpoint', 'pg_maintain', 'pg_create_subscription')
  AND pg_has_role(current_user, oid, 'MEMBER');
```

```sql
SELECT current_database(), session_user, current_user,
       has_database_privilege(current_user,current_database(),'CONNECT') AS can_connect,
       pg_has_role(current_user,'pg_monitor','MEMBER') AS member,
       pg_has_role(current_user,'pg_monitor','USAGE') AS effective,
       pg_has_role(current_user,'pg_read_all_settings','USAGE') AS read_settings,
       pg_has_role(current_user,'pg_read_all_stats','USAGE') AS read_stats,
       pg_has_role(current_user,'pg_stat_scan_tables','USAGE') AS scan_tables;
SHOW default_transaction_read_only;
SHOW transaction_read_only;
SELECT has_function_privilege('pg_catalog.pg_ls_waldir()', 'EXECUTE'),
       has_function_privilege('pg_catalog.pg_ls_tmpdir()', 'EXECUTE');
```

- [pg_monitor](https://www.postgresql.org/docs/18/predefined-roles.html) 覆盖 `pg_read_all_stats`、`pg_read_all_settings`、`pg_stat_scan_tables`。实际监控身份的 `USAGE` 为真且读探针通过时，无需为已覆盖的系统视图、统计或函数逐项授权。`MEMBER` 为真不保证当前会话已继承，不自动 SET ROLE。只有跨账号统计需求时，优先核实现有 `pg_read_all_stats`，不为此补齐整个角色。
- 角色作用于集群。`pg_stat_scan_tables` 允许调用可能持有较长时间 ACCESS SHARE 锁的监控函数。不能接受该范围时不授予整个 `pg_monitor`。参见 [PostgreSQL 14 预定义角色](https://www.postgresql.org/docs/14/predefined-roles.html) 和 [PostgreSQL 16 预定义角色](https://www.postgresql.org/docs/16/predefined-roles.html)。
- Slow 使用 `pg_stat_activity`、`pg_locks` 和目录映射。跨库仅保留数据库及关系 OID，不二次连接。名称缺失可能与可见性或对象变化有关。目录估算使用 `pg_class`、`pg_attribute`、`pg_stats` 和 `pg_stat_all_tables`。统计不足时保留未知，不读取受限的 pg_statistic。
- [WAL 和临时目录](https://www.postgresql.org/docs/16/functions-admin.html)按实际无参重载核对，依赖 `pg_ls_waldir()`、`pg_ls_tmpdir()`，拒绝访问时容量未知。不授予 pg_read_all_data、pg_write_all_data、pg_signal_backend 或文件管理权限。

**只读反查**。数据库可能通过 [PUBLIC 默认权限](https://www.postgresql.org/docs/18/ddl-priv.html)允许创建临时表或调用函数。[旧库或升级库](https://www.postgresql.org/docs/18/ddl-schemas.html)还可能允许在 public 建对象。应分别看待数据库临时权限和持久化建对象权限。另由 DBA 核对可执行的特权函数、统计重置和可切换角色。不得在此流程中统一撤销 PUBLIC 权限。

```sql
SELECT has_database_privilege(current_user,current_database(),'CREATE') AS can_create_schema,
       has_database_privilege(current_user,current_database(),'TEMPORARY') AS can_create_temp;
SELECT nspname FROM pg_catalog.pg_namespace
WHERE has_schema_privilege(current_user,oid,'CREATE') ORDER BY nspname;
```

另查当前库的表、视图及序列。[权限函数](https://www.postgresql.org/docs/16/functions-info.html)按当前身份判断有效能力。只检查目录，不读取业务行。以下结果用于定位风险，最多列出 20 个对象。还须由 DBA 核对所有权、可切换身份、特权函数、后续对象默认权限及版本特有的维护权限。

```sql
SELECT n.nspname, c.relname, c.relkind
FROM pg_catalog.pg_class c
JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
WHERE CASE
  WHEN c.relkind = 'S' THEN has_sequence_privilege(c.oid, 'UPDATE,USAGE')
  WHEN c.relkind IN ('r','p','v','f','m') THEN
    has_table_privilege(c.oid, 'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER')
    OR has_any_column_privilege(c.oid, 'INSERT,UPDATE')
  ELSE false END
LIMIT 20;
```

有结果时暂停准入。核对所需读取能力使用 `has_table_privilege(对象OID,'SELECT')`，不要用局部读取或部分字段查询代替。禁止给监控账号补授任何写入或建对象权限。

连接权限按库核对。仅当缺少 CONNECT 且该库获批时补齐。

```sql
GRANT CONNECT ON DATABASE <database_name> TO dba_monitor;
```

监控角色按实际需求**二选一**，已有等效权限时两项都跳过。禁止授予 ADMIN OPTION。

只需跨账号统计且集群范围获批时选用较窄的统计角色。

```sql
GRANT pg_read_all_stats TO dba_monitor;
```

确需多场景监控，且设置、统计和监控函数均获准时，改选以下角色。

```sql
GRANT pg_monitor TO dba_monitor;
```

只回撤本次变更新增的成员关系和连接权限。已存在的成员关系即使未生效也不得撤销。

```sql
REVOKE pg_monitor FROM dba_monitor;
REVOKE pg_read_all_stats FROM dba_monitor;
REVOKE CONNECT ON DATABASE <database_name> FROM dba_monitor;
```

### Top SQL · PostgreSQL 14–18

`top_sql_source.sql` 核对当前数据库扩展、预加载、跟踪配置和 public 视图。`top_sql.sql` 及 `top_sql_info.sql` 固定读取 public。先用扩展和目录 OID 核验，避免因为模式不可访问而把对象误判为未安装。

```sql
SELECT current_database(), current_setting('shared_preload_libraries', true),
       current_setting('pg_stat_statements.track', true), current_setting('compute_query_id', true);
SELECT e.extversion, n.nspname, has_schema_privilege(n.oid,'USAGE') AS schema_usage,
       v.name, c.oid, has_table_privilege(c.oid,'SELECT') AS can_select,
       m.objid IS NOT NULL AS extension_member
FROM pg_catalog.pg_extension e JOIN pg_catalog.pg_namespace n ON n.oid=e.extnamespace
CROSS JOIN (VALUES ('pg_stat_statements'),('pg_stat_statements_info')) v(name)
LEFT JOIN pg_catalog.pg_class c ON c.relnamespace=n.oid AND c.relname=v.name AND c.relkind='v'
LEFT JOIN pg_catalog.pg_depend m ON m.classid='pg_class'::regclass AND m.objid=c.oid
 AND m.refclassid='pg_extension'::regclass AND m.refobjid=e.oid AND m.deptype='e'
WHERE e.extname='pg_stat_statements';
```

| 观察结果 | 判断与处理 |
|---|---|
| 成功查询扩展无行 | 目标库未安装，不能仅据其他数据库状态判断 |
| 已安装，未预加载或 track 为 none | 未配置采集。另查 query ID、重置时间与采样窗口。有效配置下零行也不能断言没有负载 |
| 扩展在其他模式 | 当前固定路径不匹配，追加授权不能修正。不得自动迁移或创建同名视图 |
| OID 为空或非扩展成员 | 检查版本、扩展对象和名称冲突。统计主视图缺失时来源不可用，info 缺失时重置等证据受限 |
| 模式 USAGE 为假 | 无法通过该模式解析对象，先核查继承 |
| 视图 SELECT 为假 | 仅为确认属于扩展的所需视图评估补权。跨用户统计标识还受统计可见性限制，本路径不采集 SQL 文本 |

当前报告可能合并为 `SOURCE_NOT_CONFIGURED` 或 `SOURCE_UNAVAILABLE`，也可能直接保留底层查询错误。上述分项供 DBA 排查。仅对安装在 public 的正确对象逐条验证。模式 USAGE 和两个视图 SELECT 均有效时不再授权。下述直授只供收紧过默认访问的环境按确切缺项选择，不授予 `pg_stat_statements_reset`。

仅由 DBA 补授已确认缺少的项目。

```sql
GRANT USAGE ON SCHEMA public TO dba_monitor;
GRANT SELECT ON public.pg_stat_statements TO dba_monitor;
GRANT SELECT ON public.pg_stat_statements_info TO dba_monitor;
```

重新连接，用监控账号只读验证。

```sql
SELECT 1 FROM public.pg_stat_statements LIMIT 0;
SELECT 1 FROM public.pg_stat_statements_info LIMIT 0;
```

独立回撤前核对原始授权和现有依赖，仅撤销本次新增项。

```sql
REVOKE SELECT ON public.pg_stat_statements_info FROM dba_monitor;
REVOKE SELECT ON public.pg_stat_statements FROM dba_monitor;
REVOKE USAGE ON SCHEMA public FROM dba_monitor;
```

### Disk-Growth 表堆精细检测

`dba diagnose <database_id> disk-growth --pg-heap-precision` 适用于项目已支持的 PostgreSQL 14–18。仅使用当前库已安装的 `pgstattuple` 扩展。工具从目录确认扩展模式及现有 `pgstattuple_approx(regclass)` 的成员身份，检查监控账号在扩展模式的 `USAGE` 和函数的 `EXECUTE`。缺少扩展、函数或权限时保留目录估算，交由 DBA 按现有授权流程确认。

一次最多检查目录排行前两项，每项主堆不超过 32 MiB。原生检测 SQL 的 Registry 上限为 2 秒，目录校验查询为 1 秒，均服从更短的现有配置。整个附加阶段为 9 秒。可见性映射覆盖较低时，近似函数仍可能在预算内读遍该小表。报告中的内部空闲和死亡元组不能用于确定可归还磁盘容量。

[PostgreSQL 14 pgstattuple 文档](https://www.postgresql.org/docs/14/pgstattuple.html) · [PostgreSQL 18 pgstattuple 文档](https://www.postgresql.org/docs/18/pgstattuple.html)

以下为 `disk_heap_capability.sql` 的人工只读核验，使用监控账号，不扫描表。扩展存在且函数 OID、模式 USAGE、函数 EXECUTE 全部有效才可进入对象核对。先检查现有角色继承和直接权限。无扩展行、函数缺失、不可执行分别保留限制，不因功能缺失自动安装扩展。

```sql
SELECT e.extversion AS extension_version, n.nspname AS extension_schema, p.oid AS function_oid,
       pg_catalog.has_schema_privilege(n.oid, 'USAGE') AS schema_usage,
       pg_catalog.has_function_privilege(p.oid, 'EXECUTE') AS function_execute
FROM pg_catalog.pg_extension e
JOIN pg_catalog.pg_namespace n ON n.oid = e.extnamespace
LEFT JOIN pg_catalog.pg_proc p ON p.pronamespace = n.oid AND p.proname = 'pgstattuple_approx'
    AND p.pronargs = 1 AND p.proargtypes[0] = 'pg_catalog.regclass'::pg_catalog.regtype
    AND p.prokind = 'f' AND p.prorettype = 'pg_catalog.record'::pg_catalog.regtype
    AND EXISTS (SELECT 1 FROM pg_catalog.pg_depend m
                WHERE m.classid = 'pg_catalog.pg_proc'::pg_catalog.regclass AND m.objid = p.oid
                  AND m.refclassid = 'pg_catalog.pg_extension'::pg_catalog.regclass
                  AND m.refobjid = e.oid AND m.deptype = 'e')
WHERE e.extname = 'pgstattuple';
```

[pgstattuple 默认权限](https://www.postgresql.org/docs/18/pgstattuple.html)通常已允许 `pg_stat_scan_tables` 执行检测。通过 `pg_monitor` 继承且探针返回有效函数 OID、schema_usage 和 function_execute 均为真时，跳过以下直授。只有模式不可访问时，只评估 USAGE。若权限策略禁止额外函数执行，保留目录估算。

仅当函数为该扩展成员且来源可信时，由 DBA 将 `"实际扩展模式"` 换为上一步返回的精确标识符。只选择缺项，不授予模式 CREATE、全部函数或业务表访问权。与 Top SQL 共用模式时不得重复授权或提前回撤。

仅由 DBA 补授已确认缺少的项目。

```sql
GRANT USAGE ON SCHEMA "实际扩展模式" TO dba_monitor;
GRANT EXECUTE ON FUNCTION "实际扩展模式".pgstattuple_approx(regclass) TO dba_monitor;
```

重新连接，用监控账号只读验证。

```sql
SELECT has_function_privilege(current_user, '"实际扩展模式".pgstattuple_approx(regclass)', 'EXECUTE');
```

独立回撤前核对原始授权和现有依赖，仅撤销本次新增项。

```sql
REVOKE EXECUTE ON FUNCTION "实际扩展模式".pgstattuple_approx(regclass) FROM dba_monitor;
REVOKE USAGE ON SCHEMA "实际扩展模式" FROM dba_monitor;
```

## Registry 以外的执行边界

| 类型 | 入口与实际行为 | 权限边界 |
|---|---|---|
| 版本核验 | `dba/versioning.py` 的 `detect_database_version` 调用各库 version_detect，SQL Server version_probe 仅供离线夹具 | 不绕过未核验或不支持的版本 |
| 会话设置 | `dba/mysql.py` 执行 `SET SESSION max_execution_time = %s`，`dba/postgresql.py` 执行 `SELECT pg_catalog.set_config('statement_timeout', %s, false)` | 仅当前连接，不改变全局配置 |
| SQL Server 动态资源库 | `dba/sqlserver.py` 按已核验的库名替换锁目录标识符 | 只核对相关库元数据 |
| PostgreSQL 动态模式 | `dba/postgresql.py` 对已核对的扩展模式做标识符引用，`disk_heap_approx` 复核物理对象身份 | 仅显式精细检测，不自动安装扩展 |
| MySQL 验收专用 | `scripts/acceptance/verify_mysql_timeout.py` 读取上述观察表 | 不属于生产诊断 Profile |
| 仅展示 | `dba/reporting/presenters.py` 的 `_native_plan_guidance` 提供当前 TOP 5 的参考语句 | 主报告不执行计划命令或处置命令 |
| 仅展示 | 各库 Slow 处置参考中的会话终止、取消与身份复核语句 | 仅供授权 DBA 人工复核，不属于诊断权限，也不会自动执行 |

SQL Server 参考使用 `sys.dm_exec_requests` 和 `sys.dm_exec_query_plan`。Oracle 参考使用 `DBMS_XPLAN.DISPLAY_CURSOR`，人工执行前另核对包及 V$SQL_PLAN、V$SESSION、V$SQL 和 V$SQL_PLAN_STATISTICS_ALL。MySQL 和 PostgreSQL 的 EXPLAIN 估算参考需另核对原库对象、参数及函数，不附加 ANALYZE。不得据展示语句扩大监控账号权限。已有独立计划采集脚本在矩阵中单列。

### PostgreSQL 14–18 Slow 条件采集 sync_rep

复用已获批监控身份。检测到 IPC · SyncRep 时通过 Registry 只读访问 pg_settings 和 pg_stat_replication，调用 pg_is_in_recovery、pg_current_wal_lsn、pg_wal_lsn_diff。核实当前身份的 pg_monitor 有效性与上述对象可见性，在隔离主从环境对照发送端 PID、角色、位置和反馈。空结果或空字段不能证明权限完备。未新增授权或撤销操作，实机验证见 §243。

## 历史验收原文

以下记录仅适用于所列日期的旧版查询和实验环境，不作为本版授权或撤销依据。原文中的相对引用和进度描述均以当时为准。

<details>
<summary>Oracle · 2026-11-18 CONFIG-003 旧版阻塞查询，Acceptance §119、§120</summary>

On 2026-11-18 the user reported applying the missing Oracle lab permission.
The `oraclefree` / `freepdb1` retry verified a direct `SELECT` grant on
`SYS.V_$LOCK` with `GRANTABLE=NO` through the existing reviewed
`preflight_object_grants` Registry query. That complete, untruncated grant snapshot
contained no direct grant for `SYS.V_$LOCKED_OBJECT`. The three Slow retries
returned ORA-00942 naming `SYS.V_$LOCKED_OBJECT`; their prior error had named
`SYS.V_$LOCK`. At that checkpoint the remaining minimum permission was the existing
`GRANT SELECT ON SYS.V_$LOCKED_OBJECT TO dba_monitor` example above, subject to DBA
confirmation that the view exists in the selected PDB and that the principal is
correct. That snapshot did not verify the second grant; the subsequent retry is
recorded below.
No exact administrator grant execution time or command transcript was collected.
Evidence is retained in
`reports/config003-oracle-regrant-20261118-194715-180952/oracle_direct_grants.json`
and Acceptance section 119. This is scoped Oracle lab evidence; it does not
certify every Oracle release or production deployment.

The user then confirmed applying the second grant. A new Windows-local retry on
2026-11-18 verified both direct object permissions in `freepdb1` through the same
reviewed `user_tab_privs_recd` query, with an untruncated result:

- `SYS.V_$LOCK`: `SELECT`, `GRANTABLE=NO`.
- `SYS.V_$LOCKED_OBJECT`: `SELECT`, `GRANTABLE=NO`.

The monitoring account remained `NON_PRIVILEGED`. All three CONFIG-003 Slow
diagnoses and all three Top SQL diagnoses succeeded; the former blocking-query
ORA-00942 was resolved in this lab. Six JSON/HTML/CLI configuration comparisons
passed. Actual Top SQL counts remained 10/4/2 for default/global/instance policy.
The grants were applied by the user, and Toolkit performed readonly verification
only. The grant and revoke examples above remain deployment guidance; none was
executed by Toolkit. Evidence is retained in
`reports/config003-oracle-regrant2-20261118-195344-421055/oracle_direct_grants.json`
and Acceptance section 120. Nonempty threshold-trigger tests remain a separate
acceptance boundary.

</details>

<details>
<summary>SQL Server · 2026-11-19 旧版锁验证，Acceptance §124</summary>

#### SQL Server 2022 lab evidence supplied by the user — recorded 2026-11-19

`WINDOWS_LOCAL_REAL_E2E` (user-provided evidence, not rerun in this documentation
turn): instance `sqlserver2022`, target `AdventureWorks2022`, monitor
`dba_monitor`. Before the lab change, database access failed with SQL Server
error **916**, reporting that the server principal could not access the target
under its current security context. After the user-applied lab authorization,
the verification returned `database_name=AdventureWorks2022`,
`database_user=dba_monitor`, and `has_view_definition=1`; database access succeeded.

This verifies target access and effective metadata permission for that lab
account/database. The supplied result does not separately record `has_connect`,
the exact direct grant versus inherited CONNECT path, the SID-mapping output,
administrator commands/times, or a tested revocation. Do not infer those details.
It also does not verify every lock-resource type, other databases/versions,
cross-database resolution, or complete P5 acceptance. P5 remains IN_PROGRESS.
All SQL examples above are `NOT_EXECUTED` in this turn: no database connection,
user creation, GRANT or REVOKE was performed, and no project task state changed.

References: Microsoft documents the [DMV version-specific permission](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-tran-locks-transact-sql?view=sql-server-ver16), [metadata visibility](https://learn.microsoft.com/en-us/sql/relational-databases/security/metadata-visibility-configuration?view=sql-server-ver16), [error 916](https://learn.microsoft.com/en-us/sql/relational-databases/errors-events/mssqlserver-916-database-engine-error?view=sql-server-ver16), and [HAS_DBACCESS return values](https://learn.microsoft.com/en-us/sql/t-sql/functions/has-dbaccess-transact-sql?view=sql-server-ver16).

The two 2026-11-19 lock-acceptance runs additionally rechecked the actual monitor
against the existing approved AdventureWorks2022 database: database_user
dba_monitor, effective CONNECT=1 and VIEW DEFINITION=1. These were independent
readonly permission probes; the product diagnosis retained the unchanged master
Inventory. No grants were added. See Acceptance section 124 for exact scope.

</details>
