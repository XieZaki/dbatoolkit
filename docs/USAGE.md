# CLI Usage

Run `dba -h` for advanced commands. Daily use keeps to these scenario commands; defaults are human-readable and `--json` enables automation output.

```powershell
dba list
dba check <database_id>
dba status <database_id>
dba diagnose <database_id> slow
dba diagnose <database_id> disk-growth
dba diagnose <database_id> replication
dba diagnose <sqlserver_database_id> memory-grant
dba diagnose <database_id> slow --verbose
```

`dba check` reports the selected runtime, credential lookup, connection and detected database version; it does not assess feature permissions. `dba status` combines the existing lightweight collectors into a current snapshot. It is not a deep analyzer and does not replace scenario diagnosis.

`dba diagnose <database_id> replication` reports the selected instance's role, observed topology members, transport and apply/replay state, supported lag metrics, backlog, vendor errors, data completeness and reference DBA guidance. Use `--verbose` for additional bounded member and lag rows or `--json` for structured evidence. It never follows peer addresses or executes administrative actions. Prepare monitor grants before first use using [Database Permissions](DATABASE_PERMISSIONS.md); access denials retain the database error and point to that guide.

`dba diagnose <sqlserver_database_id> memory-grant` takes one bounded SQL Server snapshot for waiting grants and a separate bounded snapshot for granted requests. Each reviewed read-only query associates `sys.dm_exec_query_memory_grants` to `sys.dm_exec_requests` by `(session_id, request_id)` within that query. Missing request context does not discard the grant row; handle conflicts and incomplete identity lower completeness. The two samples are sequential, not atomic. KB fields retain their source units. No SQL text, Showplan, cumulative Top SQL, polling, or remediation is used. A successful empty sample means only that no waiter was observed in that sample; Memory Grant-only output does not assess overall database health. Prepare the version-appropriate access before use as described in [Database Permissions](DATABASE_PERMISSIONS.md).

Database authorization is deployment preparation, not a per-feature runtime check. The current grants and version notes are maintained in [Database Permissions](DATABASE_PERMISSIONS.md). Toolkit runs the selected reviewed read-only diagnostic; when the database rejects access, it preserves the vendor error and directs the operator to review the guide. It never runs GRANT or REVOKE.

For MySQL, the account safety check examines structured `SHOW GRANTS` evidence for known administrative, write-capable, grant-option and unresolved role risks. It does not determine whether an individual diagnostic has its required grants. Collector queries report their own database access errors, with the deployment guide as the operator reference.

```powershell
dba check <database_id> --json
dba status <database_id> --json
dba diagnose <database_id> slow --json
```

`doctor` reads Inventory to identify required database runtimes. An uninstalled driver for a type not in Inventory is shown as `NOT_INSTALLED` and does not make Overall `MISSING`. A missing driver for a configured database type does. Use repeatable `--database` to inspect explicit types, for example `dba doctor --database sqlserver --database oracle`. Driver 17 fallback reports `READY_WITH_WARNING`.

`diagnose` defaults to a compact incident-response summary: current impact, duration, wait, root-cause candidate, source and safe next action. It writes a bounded, self-contained offline HTML DBA report; `--json` returns the machine-readable report data and `incident_summary`. Runtime logs remain JSONL. HTML prioritizes Immediate Recovery, root blockers and related evidence; tables use reviewed fixed fields and report any omitted rows. `--verbose` adds secondary signal counts and collector quality without dumping SQL or every session. Reference Kill/Cancel/Terminate text is shown only when a complete, untruncated snapshot confirms a root blocker affecting other sessions. Every such command is text only, includes rollback risk, and requires DBA approval; Toolkit never executes it.

MySQL `disk-growth` reports visible data and index allocation estimates, current Binlog inventory, configuration, replication channel and relay file evidence, and long InnoDB transactions. The CLI, HTML and JSON use the same sample. Missing, denied, timed-out, empty and truncated sources retain separate states. Use the same-name JSON for exact bytes and complete collected rows.

For MySQL disk-growth, configure `diagnostics.disk_growth.mysql.binlog_warning_bytes` (default 10737418240)
and `diagnostics.disk_growth.mysql.long_transaction_seconds` (default 3600). Both use the normal diagnostic
settings and Inventory precedence. The report shows the chosen value and source. These are review
thresholds for a single snapshot. At the row or byte cap, Binlog counts and bytes are observed lower
bounds, and the complete total stays unknown. The tables and InnoDB files views each cover at most
200 visible rows. The collector conservatively marks equality with the cap as truncated. Report times
are UTC, while time-zone-free transaction start times retain the MySQL server value with unknown offset.

PostgreSQL disk-growth separates current sizes of ordinary files reported by `pg_ls_waldir()` and `pg_ls_tmpdir()`
from WAL generation counters (`pg_stat_wal`, 14+) and current-database temporary-write counters. The current temporary
file sample covers `pg_default` only. Both file queries return at most 1,000 size entries. Truncated results keep an
observed lower bound and leave the complete size unknown. These catalog functions use the existing `pg_monitor`
deployment permissions and remain optional. Each slot LSN distance is independent and can overlap other slots.
No rate is inferred from a snapshot. Read-only relation ranking covers at most 200 visible objects in the selected database.
The PostgreSQL long transaction threshold is `diagnostics.disk_growth.postgresql.long_transaction_seconds` (default 3600).

Oracle Disk-Growth reports current-container dictionary space, separately labeling allocated bytes, used
bytes, file configuration limits and the Oracle effective limit. The current service and connected
instance define coverage. 12.2 and later report the native TEMP instance and sharing type. FRA quota,
usage and reclaimable estimates are distinct from filesystem measures. Archive volume is a
deduplicated control-file observation, and standby lag is reported with its source arrival time.
The shared `diagnostics.disk_growth.usage_warning_percent` setting defaults to 85 and accepts
integers from 1 to 100. It applies to the reported Oracle and SQL Server capacity comparisons.
The Oracle long-transaction threshold is `diagnostics.disk_growth.oracle.long_transaction_seconds`
(default 3600). Use `--verbose` for the CLI tables, or the HTML report and its paired JSON.
Optional UNDO interval and segment evidence depends on view access already granted to the monitor.

SQL Server Disk-Growth reports target database file allocation, log utilization and native log reuse wait.
VLF counts use `sys.dm_db_log_stats` on 2016 SP2 and supported newer versions. The TempDB session report
keeps completed-task and current-task allocation-minus-deallocation counters separate; these counters
do not represent full file occupancy. Target database transaction log consumption and visible Always On
replicas are scoped separately. Queue sizes do not establish lag duration. SQL Server 2008 R2 obtains the TempDB file page count from its file catalog. Long-transaction
rows show the matching session's status, current statement and recent connection batch where identity
is verified. The batch is session context, and transaction-start SQL is unknown. Log byte figures
are presented once per target-database transaction. Access limitations are recorded per collector.
Use `--verbose` for CLI details.

Slow and Disk-Growth now print a Simplified Chinese emergency summary after their core evidence stage, then continue with supplemental evidence and write the Chinese HTML report. Already collected results are reused. Missing supplemental evidence is shown as deferred/partial, not failed. Use `--json` to suppress human output and receive one JSON object after the full run. Every capture is serial `BEST_EFFORT`, not an atomic snapshot; Disk-Growth does not infer growth rates or session causality from one sample. See [P0 emergency diagnosis](EMERGENCY_DIAGNOSIS.md) for the identity recheck and manual-action warnings.

Each `diagnose` scenario saves HTML and BOM-free UTF-8 JSON from the same diagnostic run. The files share the stem `<database_id>_<scenario>_<YYYYMMDD_HHMMSS>` in `reports/`, with `_02`, `_03`, and so on for collisions. Report names use the machine's local timezone. Pass `--report path/to/report.html` to choose the HTML path and the adjacent default JSON path. A non-HTML suffix is replaced with `.html`. Reports contain no external assets and do not open a browser automatically. SQL Server plan diagnosis writes an additional `.sqlplan` only when ShowPlan XML is available. Treat all diagnostic files as sensitive. Human report budgets default to 2 MiB soft / 8 MiB hard. At limits the report reduces low-priority evidence, names displayed/omitted counts, and preserves Summary, Recovery, Root Cause, critical blocking evidence and Collection Quality.

Use `--json-report path/to/report.json` to replace the default JSON destination. `--json` still controls terminal output. JSON files are validated before publication and avoid native stdout decoding in Windows PowerShell 5.1. A diagnostic that reaches connection or collection can record a failed or partial result. If the HTML cannot be generated, the CLI retains the error and writes the available JSON evidence when possible.

PostgreSQL Slow JSON can declare `report.details.pg_blocking_evidence.reference_encoding` as `pg-evidence-index-v1`. A `pg_lock_ref` is a zero-based index in that section's `locks` array. A shared native edge containing `pg_edge_ref` combines the referenced `native_edges` row with the matching `edges` row as `lock_evidence`. The two indexes preserve the individual observations and lock matches. For code that reads either form, `dba.postgresql_blocking.expand_postgresql_evidence` restores the embedded representation.

Advanced maintenance commands remain available: `show`, `validate`, `driver-info`, `runtime-info`, `credentials`, `test-connection`, and `collect`. Running `dba` or `dba help` shows common tasks.

`doctor` and `runtime-info` are local-only: they never request passwords or connect to a database. Connection, permission inspection, collection, and diagnosis commands verify their database driver before invoking the Credential Provider. Structured SQL audit events are written to `logs/dba.jsonl` with bounded rotation (5 MB, three backups), not mixed into interactive output; logs are excluded from version control. See [DEPLOYMENT.md](DEPLOYMENT.md) for Windows/Linux bootstrap, offline wheelhouse, ODBC fallback, and upgrades.

## Connection Profiles and Credentials

Per-instance `connection` contains only non-sensitive parameters supported by that database type. The effective value is merged as `instance.connection` > database runtime settings > secure code defaults. `dba show <database_id>` shows those resolved parameters; `test-connection` reports the selected driver, target database and effective TLS/SSL/timeouts. No credentials or connection strings are included.

```yaml
# SQL Server Docker test instance
connection:
  encrypt: false
  trust_server_certificate: true
  connect_timeout: 5
  query_timeout: 10

# SQL Server production (certificate validation remains enabled)
connection:
  encrypt: true
  trust_server_certificate: false
  connect_timeout: 5
  query_timeout: 15

# PostgreSQL: sslmode is disable, allow, prefer, require, verify-ca, or verify-full
connection:
  sslmode: verify-full
  connect_timeout: 5
  query_timeout: 15

# MySQL: only supported PyMySQL SSL and timeout options are accepted
connection:
  ssl_disabled: false
  ssl_verify_cert: true
  ssl_verify_identity: true
  connect_timeout: 5
  query_timeout: 15

# Oracle uses python-oracledb Thin Mode
connection:
  connect_timeout: 5
  query_timeout: 15
```

### Diagnostic SQL timeout

Every diagnostic SQL uses `effective timeout = min(reviewed script timeout_seconds, diagnostic_sql_timeout_seconds)`. The global value defaults to 30 seconds, accepts integers 1..60, and is set only in the shared `diagnostics` section of the `--settings` YAML; engine sections and Inventory cannot redefine it. It is a ceiling: shorter per-script limits are never extended.

```yaml
diagnostics:
  diagnostic_sql_timeout_seconds: 30
```

`query_timeout` (in Inventory `connection` or an engine section; Oracle's engine section calls it `call_timeout`) is optional and can only shorten the effective timeout further. It has no default. Each diagnostic SQL statement now shares one absolute deadline from Execute through all Fetch calls; Fetch does not receive a fresh timeout. SQL Server applies the statement query timeout before creating its cursor, Oracle updates `call_timeout` before each Adapter-controlled Execute or Fetch call; the driver applies it per network round trip, PostgreSQL bounds synchronous network waits and keeps server `statement_timeout` inside the current statement deadline. MySQL bounds client socket reads with the current statement deadline after connecting. Each engine applies Preflight's short Registry budget only to the Preflight statements. Audit records distinguish the current Registry budget, effective client deadline, and server timer. DEADLINE-004 was accepted with PARTIAL coverage. Oracle enforces the limit per round trip, and pyodbc sets its timeout at cursor creation. The driver can return after the shared deadline, and physical ODBC disposal is unverified if pooling was already initialized. PostgreSQL uses a bounded client network wait without protocol CancelRequest. MYSQL-005 sets a session `max_execution_time` for reviewed SELECTs on recognized MySQL 5.7.8+, 8.0 and 8.4. Automated SHOW cancellation remains BLOCKED because the target identity cannot be checked atomically when sending KILL QUERY. MySQL SELECT and PostgreSQL reserve setup and server-response time inside the shared client budget. They withhold the diagnostic SELECT if setup leaves insufficient time for the configured server limit and response margin. Client timeout leaves server stop unconfirmed. On a timeout, the adapter closes the connection and drops its reference. Oracle Net relay experiments are optional acceptance tools and do not participate in the product execution path.

MongoDB and Redis currently have no database Adapter, so no instance connection options are accepted yet. Runtime defaults remain available for batch defaults and old Inventory entries without `connection`.

Run a database command directly after configuring its Inventory `credential_alias`. If the alias is missing from available secure stores, Toolkit prompts for the username and hidden database password, then asks whether to save it securely (default Yes). No uses it for the current command only. If no persistent backend is available, Toolkit continues ephemerally and never initializes a store automatically. An existing encrypted store that fails to unlock or validate stops with an error rather than prompting for replacement credentials.

For headless or offline machines, explicitly initialize the writable SQLite encrypted store. Legacy JSON stores remain readable but are read-only:

```powershell
dba credentials set sqlserver-monitor-example
dba credentials list
dba credentials show sqlserver-monitor-example
dba credentials test sqlserver-monitor-example
dba credentials delete sqlserver-monitor-example
dba credentials backend
dba credentials init --backend sqlite
dba credentials set sqlserver-monitor-example --backend sqlite
dba credentials rekey --backend sqlite
dba credentials unlock --backend sqlite --ttl 30m
dba credentials status
dba credentials lock
```

`set` remains available for advanced provisioning and rotation in the selected writable backend; updates and deletes require confirmation. `init` requires an explicit backend and hidden 12+ character master passphrase. The legacy JSON Store remains available only for authenticated reads and migration; writes are rejected with a migration hint. Database commands use the OS store under `auto`; SQLite must be explicitly selected with `--credential-backend sqlite` and is never automatically chosen. An existing encrypted Store that fails to unlock fails closed. `credential_alias` remains unchanged in Inventory. See [CREDENTIAL_SECURITY.md](CREDENTIAL_SECURITY.md) for provider selection, migration and limitations.

For repeated encrypted-store use, `dba credentials unlock` prompts once and opens a current-user session with a 30-minute absolute TTL. Use `--ttl 5m` through `--ttl 8h` to choose a bounded lifetime; `--renew` requires the master passphrase again and replaces the session. `dba credentials status` reports `LOCKED` or the expiry; `dba credentials lock` clears the in-memory payload. Database commands still prefer a working OS credential store, then use the active encrypted session, and only prompt to unlock the encrypted file when no session is active. A JIT save through an active encrypted session writes the encrypted store and invalidates that session; the current command continues with its in-memory credential. Windows uses a current-SID Named Pipe, Linux a private Unix Socket with peer UID checks. See [CREDENTIAL_SECURITY.md](CREDENTIAL_SECURITY.md) for the threat model.

## Opt-in encrypted SQLite credentials (Windows)

The existing credential commands accept `--backend sqlite` and optional `--store-path <private-directory>/credentials.db`. SQLite is never selected by `auto`. Database commands select it explicitly with `--credential-backend sqlite` and optional `--credential-store-path <path>`. Explicit migration uses `dba credentials migrate --source <old-file> --destination <new-private-directory>/credentials.db`; it verifies a copy and never switches Providers or changes the source. Do not run this against real credentials without separate operational approval. See [SQLite Provider and migration](design/credential-sqlite-provider.md) for commands, quarantine/recovery, rollback after new writes, Windows-only support and security limits. Legacy JSON writes are rejected in this release.

## Unified diagnostic policies

See [Diagnostic configuration](DIAGNOSTIC_CONFIGURATION.md) for CONFIG-003
defaults, bounds, legacy field mappings and source evidence. Use
examples/diagnostics.settings.yaml as a settings template. Inventory diagnostics
belong beside connection, with per-field defaults and instance overrides.
Main diagnosis does not acquire plans. Automatic collection/count options are excluded
from the formal configuration. SQL Server independent Plan Analyzer settings remain supported.


## PostgreSQL SSL 与 Slow 报告字段

实例 connection.sslmode 优先于 --settings 的 postgresql.sslmode，工具默认 verify-full。支持 disable（明文）、allow（优先明文）、prefer（优先 SSL）、require（要求 SSL，存在根证书时可能验证 CA）、verify-ca（验证信任链）、verify-full（同时校验主机身份）。工具不在失败后降级重连。原生协商由 libpq 处理，详见 [连接参数](https://www.postgresql.org/docs/16/libpq-connect.html)。

失败文档的 effective_connection、成功 Slow 的 report.details.effective_connection、test-connection 的 connection 及 check 的 effective_connection 使用相同证据。configured_sslmode 为优先级最高的显式配置，未设置时为空。sslmode_source 为 inventory、settings 或 default。sslmode 是解析值，driver_sslmode 是本次调用传值，ssl_in_use 是驱动报告的布尔结果，未知为 null。失败文档保留 ssl 字段展示 PostgreSQL 模式。成功协商不保证业务查询成功。

Slow 的 report.details.sync_rep 仅在识别等待时出现。waiters 的 pid 关联同一报告中的 sessions，可取得用户、客户端、SQL、transaction_age_seconds。duration_ms 表示 SQL 运行时间，wait_ms 与 target_synchronous_commit 未知为 null。affected_pids 是确认的下游 PID 并集，lock_complete 为假时仅作已观测下限。settings、senders、status、complete、observation 分别给出配置、发送端、专项结果、完整性和解释。原始错误见 samples。历史 JSON 缺少新增字段时保留原有展示，不补造协商或复制证据。
