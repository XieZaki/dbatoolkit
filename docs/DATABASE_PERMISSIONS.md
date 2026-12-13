# Database Permissions

## Disk-Growth 空间回收分析 P1

- Oracle：逐文件区段来自当前容器的 `DBA_DATA_FILES`、`DBA_TABLESPACES`、`DBA_EXTENTS` 和 `DBA_FREE_SPACE`。现有直接只读授权不足时，保留原生错误及既有容量报告。若需新授对 `DBA_EXTENTS` 或 `DBA_FREE_SPACE` 的访问，先按目标容器和现有 Grant 核对，在变更审批中使用对象级权限，例如 `GRANT SELECT ON SYS.DBA_EXTENTS TO <monitor>`。用 `SELECT 1 FROM SYS.DBA_EXTENTS WHERE ROWNUM = 1` 验证，按经批准的清单使用 `REVOKE SELECT ON SYS.DBA_EXTENTS FROM <monitor>` 撤销。对 `SYS.DBA_FREE_SPACE` 使用同一对象级流程。本次未发放权限。
- MySQL：使用 `INFORMATION_SCHEMA.PARTITIONS`、`FILES` 和对应版本的 InnoDB 目录。只能使用已核准权限。元数据不可见或编码标识无法核对时展示限制。Toolkit 不自动申请或授予 `PROCESS`。
- PostgreSQL：估算读取 `pg_class`、`pg_attribute`、`pg_stats` 与 `pg_stat_all_tables`。沿用已有视图可见性，不访问受限的 `pg_statistic`，不安装扩展。统计不可见或失效时展示未知。
- SQL Server 的 `sys.database_files`、`sys.filegroups` 与 `FILEPROPERTY` 限于 Inventory 选择的目标库，兼容 2008 R2。日志已用量按数据库采集。逐文件 VLF 仅适用于 2016 SP2、2017、2019 和 2022，权限要求见下文。

Oracle P2 尾部段定位沿用 P1 已有的 `DBA_EXTENTS`、`DBA_DATA_FILES` 和 `DBA_TABLESPACES` 只读权限。11gR2 使用非 CDB 路由，12c 及后续已支持版本仅查询当前连接容器。P1 因视图不可见而无法核验文件高水位时，段定位保留上游原生错误并标记未知。

Before first use, ask a database administrator to apply the block for the target engine and version to the dedicated monitoring account. The examples use `dba_monitor`; replace that account name with the actual monitoring principal. Review target scope and local policy before execution. DBA Toolkit does not inspect feature grants, generate grant scripts, or execute `GRANT`/`REVOKE`; a denied read remains a database query error. Review this document when that happens.

These grants are based on the current reviewed read-only SQL Registry and implemented diagnostics. They do not make every optional source available, and they are not proof that a server has enabled a feature or retained data. Do not grant `sysadmin`, `CONTROL SERVER`, `SUPER`, `SUPERUSER`, `SYSDBA`, `DBA`, `SELECT ANY DICTIONARY`, `ALL PRIVILEGES`, or a write role to the monitoring account.

## SQL Server

Run the block matching the server major version. It covers current slow/active request, cached plan, Top SQL (`sys.dm_exec_query_stats`), Memory Grant (`sys.dm_exec_query_memory_grants`), disk-growth, and supported Availability Group replication reads. SQL Server 2008 R2 has no Availability Groups; the replication scenario is supported from SQL Server 2012. Do not combine both version blocks unless the account intentionally monitors different server versions.

The instance/database summary also reads catalog visibility. Apply this shared grant once:

```sql
GRANT VIEW ANY DATABASE TO [dba_monitor];
```

SQL Server 2008 R2 through 2019:

```sql
GRANT VIEW SERVER STATE TO [dba_monitor];
```

SQL Server 2022 and later:

```sql
GRANT VIEW SERVER PERFORMANCE STATE TO [dba_monitor];
```

Slow diagnosis also reads `sys.dm_tran_locks` for lock resources that have a waiting or converting request. Reading that DMV is covered by the version-specific server-state permission above. That permission and `VIEW ANY DATABASE` do not by themselves grant access to a user database or visibility of all its object metadata. Table, index and partition names come from catalog metadata (`sys.partitions`, `sys.allocation_units`, `sys.objects`, `sys.indexes`, `OBJECT_NAME`/`OBJECT_SCHEMA_NAME`). The database-level prerequisites below apply separately.

### Target database access and lock-object metadata

SQL Server diagnosis remains instance-scoped with Inventory connected to `master`.
For each resource database actually encountered on that selected instance, distinguish:

- **Instance DMV access:** retain the version blocks above: `VIEW SERVER STATE` for SQL Server 2008 R2 through 2019, and `VIEW SERVER PERFORMANCE STATE` for SQL Server 2022 and later. Permission syntax for later versions is not a claim that an undeclared Toolkit version route is supported.
- **Database access:** the existing monitoring login needs an appropriate database user mapping and effective database `CONNECT`. `CONNECT` can already be inherited through `public` or another approved role; check effective access rather than requiring a redundant direct grant. Missing access can produce error 916 even when instance DMV queries succeed.
- **Database metadata:** grant database-scoped `VIEW DEFINITION` when the account lacks the metadata visibility needed to resolve lock resources to tables, indexes and partitions. Apply only to each approved target database, not automatically to every database on the instance. This scope can expose object definitions and must be reviewed accordingly.

`VIEW DEFINITION` does not grant business-table `SELECT`. This lock-resolution
prerequisite needs neither `db_owner` nor `VIEW ANY DEFINITION`, and does not
require business-table `INSERT`, `UPDATE` or `DELETE`. Do not enable guest access,
`TRUSTWORTHY`, or cross-database ownership chaining as a workaround for error 916.

Metadata invisibility must preserve the raw lock resource and an explicit
unresolvable/limited result; it must not invalidate the entire blocking diagnosis.
Lack of access to the selected connection database can instead prevent the
connection or collection itself, and must be reported as that access failure.
The 2026-11-19 instance-diagnosis revision resolves HoBT and allocation-unit
metadata in each encountered resource database through fixed three-part catalog
identifiers, without changing the master connection context. Database names
come from the native lock database ID mapping, are quoted, and are checked
against that ID when the bounded catalog query runs. No USE, arbitrary dynamic
SQL or automatic permission change is introduced. Database errors remain local
to their enrichment batch; already collected raw locks and other databases
survive. A failed driver connection is discarded; continuing requires a fresh
connection with full Preflight. Historical connection-only limitations in the
earlier acceptance remain historical, not the current product contract.

#### Inspect mapping and effective permissions

The examples below use the lab database `AdventureWorks2022`. Before running
any block, a database administrator must confirm that it is the exact
approved resource database on the Inventory-selected instance, replace names
as needed, and review existing grants, roles and DENYs. The USE below is for
manual DBA administration/verification only; keep Toolkit Inventory on master.
Never run these single-database blocks across all databases. Production user
creation and permission changes require the normal change approval; none is a
Toolkit startup action.

As an authorized DBA, inspect the existing login/user SID mapping in that target:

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

No login row means the assumed login has not been established; do not create a
new login or guess credentials from this example. A differently named mapped
user or a same-name user with a different SID needs DBA review before granting.
Do not overwrite an existing mapping automatically.

Using the **actual monitoring login**, first check access from an already
accessible database such as `master`:

```sql
SELECT HAS_DBACCESS(N'AdventureWorks2022') AS has_database_access;
```

`1` means accessible; `0` may also indicate an offline/suspect or unavailable
single-user database, not just missing permissions. `NULL` needs investigation,
not an automatic grant. If accessible, connect to the target as the monitoring
login and inspect its effective permissions (not those of a DBA/sysadmin):

```sql
USE [AdventureWorks2022];
SELECT DB_NAME() AS database_name,
       USER_NAME() AS database_user,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'CONNECT') AS has_connect,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DEFINITION') AS has_view_definition;
```

These effective checks include inherited permissions; an absent direct grant
alone is not proof of missing access. If `USE` returns 916, have the DBA inspect
the mapping and database state before retrying this target-level check.

#### Minimal DBA-only changes, only if missing and approved

If the existing login is confirmed and no database user is mapped to it, a DBA
may create the target database user. This example refuses conflicting mappings:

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

After mapping, recheck effective access as the monitor. Run the following
**separate change only if `CONNECT` is actually missing**; skip it when access is
already inherited. An explicit DENY can override a GRANT: investigate it through
the approved change process rather than automatically removing it or escalating
the account. Do not continue to later grant blocks after a mapping error.

```sql
USE [AdventureWorks2022];
GRANT CONNECT TO [dba_monitor];
```

If the approved lock-object diagnosis requires database metadata and effective
`VIEW DEFINITION` is missing, the DBA can grant only that database permission:

```sql
USE [AdventureWorks2022];
GRANT VIEW DEFINITION TO [dba_monitor];
```

Reconnect as the monitoring login and repeat the effective-permission query.
Keep the pre-change results and exact grants applied. Revocation examples for a
DBA withdrawing **only direct grants added by this change** are:

```sql
USE [AdventureWorks2022];
REVOKE VIEW DEFINITION FROM [dba_monitor];
-- Run only if this change added a direct CONNECT grant and withdrawal is approved:
REVOKE CONNECT FROM [dba_monitor];
```

`REVOKE` removes the direct grant; inherited access may remain. Do not use DENY
as rollback, revoke pre-existing grants, drop a pre-existing user, or modify
`public`. Removing metadata visibility can degrade lock-name resolution;
removing effective access can prevent diagnosis of this database. Record any
newly created user separately; these examples do not automatically drop users.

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

### SQL Server 全库批量生成授权脚本

This is a **manual DBA planning aid**, separate from Toolkit runtime and the
single-database change blocks above. It generates candidate statements for all
eligible user databases; eligibility is not authorization to grant access.
The DBA must review the output, retain only databases approved for diagnosis
on the selected instance, and then execute approved statements
manually. Production changes still require normal approval. Toolkit does not
enumerate or connect to these databases as part of diagnosis.

#### Generate candidate grants without executing them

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
ORDER BY name;
```

The `N` strings retain Unicode; `NCHAR(13) + NCHAR(10)` produces CRLF.
`QUOTENAME(name)` handles spaces, Unicode, reserved words and embedded closing
brackets: a database named `Lab]DB` becomes `[Lab]]DB]`. Do not replace this
with manual bracket concatenation or concatenate an unquoted database name.
Review the complete output; do not pipe it to an execution command or use an
automatic execute loop for these generated grants.

- The generator checks that the server login exists; it does not create a
  server login. Each generated batch rechecks that login, creates the same-name
  database user only if absent, and rejects an existing NULL or mismatched SID
  with RAISERROR and RETURN before either GRANT. It never repairs or overwrites
  a mapping. Creating a database user maps an existing login, not a new login.
  DBA approval must cover any generated CREATE USER as well as the grants.
  If user creation fails (including an existing differently named mapping),
  TRY/CATCH reports the error and skips the grants; it does not retry or repair.
- Execute reviewed output only in a client supporting `GO` (for example SSMS
  or sqlcmd). GO separates each database batch; RETURN stops that batch, not
  every later database batch. Keep all guards and grants for one database in
  the same batch. Review each failure and do not claim an all-database success.
  This is not an all-or-nothing transaction: earlier successful changes remain
  if a later statement fails. Retain the change log and single-database rollback
  instructions. Do not execute the generated text automatically.
- Skip generated `GRANT CONNECT` when effective CONNECT already comes from
  `public`, an approved role or another existing permission. Similarly, avoid
  needless metadata grants when effective VIEW DEFINITION already suffices.
  The generator intentionally emits candidates, not a permission assessment.
- VIEW DEFINITION is database-scoped metadata visibility; it grants neither
  business-data SELECT nor INSERT/UPDATE/DELETE. It does not require `db_owner`
  or server-wide `VIEW ANY DEFINITION`. Review exposure of object definitions.
- System databases, offline databases, read-only databases and database
  snapshots are excluded. Read-only databases needing access require separate
  DBA evaluation; do not change database state or enable writes merely to run
  this bulk procedure. Restricted access, availability-replica conditions or a
  state change after enumeration can still prevent access to an eligible row.
- A DBA sees only database names visible to that DBA. Enumeration does not
  prove every instance database was visible. The server DMV version matrix,
  resource-database resolution boundary and single-database rollback
  instructions remain unchanged.

#### DBA-only read-only audit across the same eligible databases

The following **separate audit block executes read-only queries** when manually
run by an authorized DBA; it does not execute the generated grants. It checks
the same database filter, database-user presence, SID equality and effective
CONNECT / VIEW DEFINITION. It requires the DBA's existing catalog visibility
and ability to impersonate the existing monitoring login. Do not grant
IMPERSONATE or administrative rights to the monitoring account for this audit.
For a subset approval, narrow the cursor's SELECT to that approved database
list before running it.

Mapping is read under the DBA context; effective permissions are read under
`dba_monitor` using the scoped `EXECUTE (...) AS LOGIN` clause. That clause
restores the caller context when its dynamic batch ends, including an error;
it is not a persistent `EXECUTE AS LOGIN` session switch. No password is needed.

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

The block returns one result set per database. `user_exists=0` means the named
database user is missing; `sid_matches=0` means it does not map to the expected
login. A NULL SID result is not a successful match. Effective login/user fields
help detect access through another mapping (for example, a differently named
user); do not infer a correct named-user mapping from successful access alone.

For effective permissions, `1` means present, `0` means absent, and `NULL` means
unverified/error and needs investigation. `HAS_PERMS_BY_NAME` accounts for
direct, inherited and implied permissions and applicable DENYs. It does not
identify which grant supplied the permission. To investigate the source, the
DBA can inspect database grants, role membership and `public`, but must not use
those records alone as a substitute for the effective checks. Error 916 or an
impersonation/read failure keeps the real error and NULL permission fields;
it is not reported as zero permissions or a successful check.

These new bulk-generation and audit examples are **NOT_EXECUTED** in this
documentation turn. No database was contacted, no authorization applied and
no additional real-E2E or P5 completion claim is made. The preceding single-
database grant/revoke examples and lab evidence remain intact.

References: [QUOTENAME identifier escaping](https://learn.microsoft.com/en-us/sql/t-sql/functions/quotename-transact-sql), [effective permission checks](https://learn.microsoft.com/en-us/sql/t-sql/functions/has-perms-by-name-transact-sql), and [scoped EXECUTE AS LOGIN](https://learn.microsoft.com/en-us/sql/t-sql/language-elements/execute-transact-sql?view=sql-server-ver16). These are DBA-run SQL Server examples, not new Toolkit Registry scripts or Azure SQL Database support.

SQL Server Disk-Growth 通过现有查询读取目标库日志已用量、TempDB 分配及 Always On 证据。
VLF 尾部分析在 2016 SP2、2017、2019 和 2022 使用一次目标库 `sys.dm_db_log_info` 只读采样。
2016 SP2 至 2019 使用既有 `VIEW SERVER STATE`，2022 需要目标库的
`VIEW DATABASE PERFORMANCE STATE`。在目标库的既有监控身份下核验权限和视图可见性：

```sql
SELECT HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DATABASE PERFORMANCE STATE');
SELECT TOP (1) database_id, file_id, vlf_begin_offset FROM sys.dm_db_log_info(DB_ID());
```

权限不足时，报告保留数据库原生错误和其余日志证据。此开发轮次无授权变更。
旧版本保留日志容量诊断，暂未采用 `DBCC LOGINFO`，其逐文件身份、状态与结果形态需另行验证。
[Microsoft Learn 的 VLF 字段和权限](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-objects/sys-dm-db-log-info-transact-sql)。

Optional disk-growth backup-history evidence can be enabled by granting read access to `msdb.dbo.backupset`. The principal must already be mapped to a database user in `msdb`:

```sql
USE [msdb];
GRANT SELECT ON OBJECT::[dbo].[backupset] TO [dba_monitor];
```

This optional grant is not needed for core disk/database/log-space evidence. SQL Server 2025 routing is not currently declared supported; do not infer support from the version-specific grant syntax.

## Oracle

Use a dedicated non-`SYS`/non-`SYSTEM` account and direct object grants. The common block covers session identity, slow/request evidence, Top SQL, and the Oracle cached-plan MVP:

```sql
GRANT CREATE SESSION TO dba_monitor;
GRANT SELECT ON SYS.V_$INSTANCE TO dba_monitor;
GRANT SELECT ON SYS.V_$VERSION TO dba_monitor;
GRANT SELECT ON SYS.V_$DATABASE TO dba_monitor;
GRANT SELECT ON SYS.V_$SESSION TO dba_monitor;
GRANT SELECT ON SYS.V_$SQL TO dba_monitor;
GRANT SELECT ON SYS.V_$TRANSACTION TO dba_monitor;
GRANT SELECT ON SYS.V_$SQL_PLAN TO dba_monitor;
```

### Oracle Slow 会话容量与资源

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

由监控账号在同一连接范围验证。三项应分别可见 `SELECT` 且 `GRANTABLE=NO`。查询成功但没有行只说明未观察到记录。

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

### Oracle 其他采集权限

Disk-growth requires these dictionary views:

```sql
GRANT SELECT ON SYS.DBA_TABLESPACE_USAGE_METRICS TO dba_monitor;
GRANT SELECT ON SYS.DBA_TABLESPACES TO dba_monitor;
GRANT SELECT ON SYS.DBA_DATA_FILES TO dba_monitor;
GRANT SELECT ON SYS.DBA_TEMP_FREE_SPACE TO dba_monitor;
```

Slow/blocking lock evidence requires both direct object grants when the current
reviewed `oracle/blocking.sql` collector runs. That SQL references both views even
when no blocking rows are returned. A Slow profile requiring this collector
reports an incomplete snapshot if either object is inaccessible:

```sql
GRANT SELECT ON SYS.V_$LOCK TO dba_monitor;
GRANT SELECT ON SYS.V_$LOCKED_OBJECT TO dba_monitor;
```

Apply only the missing grant in the Inventory-selected PDB, using the actual
monitoring principal in place of the example name. These are object-level SELECT
permissions; they add no write, session-cancellation or administrative capability.
They are separate grants, so SELECT on `SYS.V_$LOCK` does not authorize
`SYS.V_$LOCKED_OBJECT`.

Validate as the monitoring account in that same PDB:

```sql
SELECT SYS_CONTEXT('USERENV', 'CON_NAME') AS con_name FROM dual;
SELECT owner, table_name, privilege, grantable
FROM user_tab_privs_recd
WHERE owner = 'SYS'
  AND table_name IN ('V_$LOCK', 'V_$LOCKED_OBJECT')
ORDER BY table_name, privilege;
SELECT COUNT(*) AS visible_rows FROM SYS.V_$LOCK WHERE ROWNUM <= 1;
SELECT COUNT(*) AS visible_rows FROM SYS.V_$LOCKED_OBJECT WHERE ROWNUM <= 1;
```

Corresponding DBA rollback statements, only if the respective grant is being
withdrawn under the approved change:

```sql
REVOKE SELECT ON SYS.V_$LOCK FROM dba_monitor;
REVOKE SELECT ON SYS.V_$LOCKED_OBJECT FROM dba_monitor;
```

Revocation removes the corresponding blocking evidence capability. Toolkit does
not execute these grant, rollback or deployment-validation examples.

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

Optional FRA/archive/redo evidence:

```sql
GRANT SELECT ON SYS.V_$RECOVERY_FILE_DEST TO dba_monitor;
GRANT SELECT ON SYS.V_$RECOVERY_AREA_USAGE TO dba_monitor;
GRANT SELECT ON SYS.V_$ARCHIVE_DEST_STATUS TO dba_monitor;
GRANT SELECT ON SYS.V_$ARCHIVED_LOG TO dba_monitor;
GRANT SELECT ON SYS.V_$LOG_HISTORY TO dba_monitor;
```

Oracle Disk-Growth may also read `DBA_SEGMENTS`, `V$UNDOSTAT` and `V$TEMPSEG_USAGE` if the dedicated account
already has access. These views are optional. Any denied or unavailable query is reflected in the
collector diagnostics, with other evidence retained. This delivery does not change the grant set.
Disk-Growth reuses `V_$DATAGUARD_STATS` on standby databases where the existing replication grant is available.

For Data Guard replication evidence, grant the following shared statistics view once, plus the version-appropriate process view. The optional `V_$ARCHIVE_DEST_STATUS` and common `V_$DATABASE` grants above are reused where the selected diagnostic requires them.

```sql
GRANT SELECT ON SYS.V_$DATAGUARD_STATS TO dba_monitor;
```

Oracle 11gR2 through 12.1:

```sql
GRANT SELECT ON SYS.V_$MANAGED_STANDBY TO dba_monitor;
```

Oracle 12.2 and later:

```sql
GRANT SELECT ON SYS.V_$DATAGUARD_PROCESS TO dba_monitor;
```

Do not substitute `SELECT_CATALOG_ROLE`, `DBA`, `SELECT ANY DICTIONARY`, or `SYSDBA` for these direct grants. Oracle 26ai and versions other than those exercised by the project still require target-version DBA review.

## MySQL

The account host component must match the exact Toolkit client host permitted by local policy. Replace `<toolkit_client_host>` with that approved host pattern; avoid `%` unless the DBA has explicitly approved that scope. The account name example is `dba_monitor`.

```sql
GRANT PROCESS ON *.* TO 'dba_monitor'@'<toolkit_client_host>';
GRANT SELECT ON performance_schema.* TO 'dba_monitor'@'<toolkit_client_host>';
GRANT REPLICATION CLIENT ON *.* TO 'dba_monitor'@'<toolkit_client_host>';
```

`PROCESS` supports cross-account process/slow/blocking visibility; `SELECT` on Performance Schema supports statement, wait, digest, lock, and related read paths; `REPLICATION CLIENT` supports replication status and binary-log inventory. If only a subset of features is used, the DBA may omit grants for the unused feature after reviewing its Registry SQL. `REPLICATION CLIENT` is optional when both replication status and binary-log inventory are out of scope. No grant enables Performance Schema instruments or consumers; server configuration and runtime state are separate.

MySQL disk-growth reuses `REPLICATION CLIENT` for `SHOW BINARY LOGS` and the version-routed replica status query. It reads retention variables through the existing SELECT on Performance Schema and InnoDB FILES/INNODB_TRX evidence where visible to the monitor. FILES and INNODB_TRX may require PROCESS. No new grant is introduced. Inventory scope and table privileges still limit which schema and table statistics can appear.

For MySQL 5.7 and 8.x, these privilege names are shared. The Registry routes the replica status statement by version (legacy `SHOW SLAVE STATUS` versus `SHOW REPLICA STATUS` from MySQL 8.0.22). Do not grant `SUPER`, `SYSTEM_USER`, `FILE`, `RELOAD`, `BINLOG_ADMIN`, or `ALL PRIVILEGES` for monitoring.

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

### MySQL diagnostic SQL timeout and `KILL QUERY` self-cancel (C-13)

MYSQL-005 implements the SELECT limit. Automated SHOW cancellation is withheld because MySQL provides no atomic check of both the connection ID and the identity of the thread being cancelled. Real database verification remains `NOT_EXECUTED` under `SQL-TIMEOUT-CANCEL-VERIFY-009`.

**Purpose.** PyMySQL's socket timeout can leave the server executing a query.

- Reviewed read-only SELECTs use the fixed adapter statement `SET SESSION max_execution_time = %s` on recognized MySQL 5.7.8+, 8.0 and 8.4. The positive integer is derived from the remaining client Deadline. Setting this specific session variable requires no extra grant. Older 5.7 releases and unrecognized products do not receive SET. MariaDB is outside the adapter's reviewed scope.
- The four SHOW scripts (`disk_binlogs`, `monitor_grants`, `replication_status`, `replication_status_legacy`) use the client Deadline. A timeout closes the target connection with server stop unconfirmed. MySQL resolves a KILL target by numeric ID when it processes the command. The ID may be reused after disconnect, including between a separate identity check and the KILL. Binding a prior CONNECTION_ID to the local connection object cannot close that race.

**Scope limits.**

- Only the `CONNECTION_ID()` that Toolkit read from its own target connection before running the diagnostic SQL in the same run, never an ID found by listing processes or matching user, host or SQL text.
- Only `KILL QUERY`. `KILL CONNECTION` and bare `KILL` are prohibited.
- If the target identity cannot be confirmed, no cancel is sent. If cancel fails or cannot be confirmed, the target connection is closed and the real status is reported.
- Business sessions, manual sessions and other Toolkit runs are never targeted. This is not a general KILL capability; the plain-text Slow `KILL` reference command remains a manual DBA reference that Toolkit never executes.

**Required privilege.** No additional grant for the implemented SESSION variable. For any future lab self-cancel test, MySQL 5.7 permits users without SUPER to kill their own threads. MySQL 8.0 and 8.4 permit this without CONNECTION_ADMIN or SUPER. This permission can also cover other sessions using the same account, so it does not establish this Toolkit run's ownership. Actual behavior remains to be verified per version.

**Grant SQL.** None. Do not grant `CONNECTION_ADMIN`, `SUPER` or `SYSTEM_USER` to enable cancellation. Toolkit's MySQL account safety check already rejects accounts holding them.

**Verification SQL** (run by a DBA, or by the lab test harness with the monitoring account; never against business sessions):

```sql
-- Identity of the monitoring session; the ID is what Toolkit records before a diagnostic query.
SELECT CURRENT_USER(), CONNECTION_ID();
-- Must not list CONNECTION_ADMIN, SUPER, SYSTEM_USER or ALL PRIVILEGES.
SHOW GRANTS FOR CURRENT_USER();
-- 5.7.8+ / 8.x: session variable exists and is settable without a grant.
SELECT @@SESSION.max_execution_time;
-- Disposable lab session only. Verify the positive value and then disconnect.
SET SESSION max_execution_time = 250;
SELECT @@SESSION.max_execution_time;
```

In the lab only, with two monitoring-account connections A and B: start a bounded test query on A, run `KILL QUERY <A's CONNECTION_ID()>` on B, and expect A to fail with error 1317 (query interrupted) while A's connection stays open. Running `KILL QUERY` on B against a thread of a different account is expected to fail with error 1095 (not owner of thread); use only a lab session created for this test.

**Revoke SQL.** Nothing needs revoking for this capability. If a management privilege was ever granted to the monitoring account, remove it:

```sql
REVOKE CONNECTION_ADMIN ON *.* FROM 'dba_monitor'@'<toolkit_client_host>';  -- MySQL 8.x
REVOKE SUPER ON *.* FROM 'dba_monitor'@'<toolkit_client_host>';
```

## PostgreSQL

### Disk-Growth 表堆精细检测

`dba diagnose <database_id> disk-growth --pg-heap-precision` 适用于项目已支持的 PostgreSQL 14–18。仅使用当前库已安装的 `pgstattuple` 扩展。工具从目录确认扩展模式及现有 `pgstattuple_approx(regclass)` 的成员身份，检查监控账号在扩展模式的 `USAGE` 和函数的 `EXECUTE`。缺少扩展、函数或权限时保留目录估算，交由 DBA 按现有授权流程确认。

一次最多检查目录排行前两项，每项主堆不超过 32 MiB。原生检测 SQL 的 Registry 上限为 2 秒，目录校验查询为 1 秒，均服从更短的现有配置。整个附加阶段为 9 秒。可见性映射覆盖较低时，近似函数仍可能在预算内读遍该小表。报告中的内部空闲和死亡元组不能用于确定可归还磁盘容量。

[PostgreSQL 14 pgstattuple 文档](https://www.postgresql.org/docs/14/pgstattuple.html) · [PostgreSQL 18 pgstattuple 文档](https://www.postgresql.org/docs/18/pgstattuple.html)

The optional PostgreSQL disk-growth sizes from `pg_catalog.pg_ls_waldir()` and `pg_catalog.pg_ls_tmpdir()` use the existing `pg_monitor` role. A denied call leaves the corresponding size unknown and does not request or grant additional privileges.

For current slow, disk-growth/WAL, and replication diagnostics, grant connection access in each target database and the built-in monitoring role:

```sql
GRANT CONNECT ON DATABASE <database_name> TO dba_monitor;
GRANT pg_monitor TO dba_monitor;
```

Run the `CONNECT` statement for each database the account must inspect. `pg_monitor` includes visibility roles used by the implemented cross-session/statistics and settings reads. It also includes `pg_stat_scan_tables`; review that built-in role's documented capabilities for your policy. PostgreSQL Top SQL additionally requires the `pg_stat_statements` extension to be installed and collecting; this is a database/configuration prerequisite, not a grant, and Toolkit does not install or enable it.

PostgreSQL 13 uses the historical term “default roles”; later documentation calls them “predefined roles”. The current Slow profiles cover PostgreSQL 14–18 with a PostgreSQL 13 compatibility route. PostgreSQL 19 has no verified Slow profile. Do not grant `SUPERUSER`, `pg_read_all_data`, `pg_write_all_data`, or `pg_signal_backend` to the monitoring account.

The optional Slow lock projection reads `pg_locks`, `pg_stat_activity`, `pg_database`, `pg_class`, and `pg_namespace` through the existing connection and grants. It resolves relation names only for the connected database or shared relations. Cross-database results retain their database identity and relation OID. An unavailable directory row can reflect visibility or a concurrent object change. The collector makes no secondary database connection.

## Operational notes

- Apply grants as a DBA through the database's normal change process; Toolkit never applies them.
- These statements cover the current supported read-only collectors. Optional evidence can remain unavailable without implying the database is healthy or unhealthy.
- A successful connection does not prove every collector can read every source. If a diagnostic query returns a vendor access-denied error, retain that error and compare the denied object with the appropriate section above.
- This document does not authorize grants in production. Confirm the target, account, scope, and version before applying any statement.

## References

- [Microsoft: `sys.dm_exec_requests` permissions](https://learn.microsoft.com/sql/relational-databases/system-dynamic-management-views/sys-dm-exec-requests-transact-sql)
- [Microsoft: `sys.dm_exec_query_stats` permissions](https://learn.microsoft.com/sql/relational-databases/system-dynamic-management-views/sys-dm-exec-query-stats-transact-sql)
- [Oracle: `GRANT`](https://docs.oracle.com/en/database/oracle/oracle-database/26/sqlrf/GRANT.html)
- [MySQL 8.4: Privileges Provided by MySQL](https://dev.mysql.com/doc/refman/8.4/en/privileges-provided.html)
- [MySQL 8.4: Performance Schema table privileges](https://dev.mysql.com/doc/refman/8.4/en/performance-schema-table-characteristics.html)
- [PostgreSQL 16: Predefined Roles](https://www.postgresql.org/docs/16/predefined-roles.html)
- [PostgreSQL 13: Default Roles](https://www.postgresql.org/docs/13/default-roles.html)
