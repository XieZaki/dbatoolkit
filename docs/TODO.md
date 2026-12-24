# DBA Toolkit TODO
## 当前待办与行动入口

> 更新日期：2026-12-24
>
> **状态权威来源：** [V0.9.1 Backlog](roadmap/DBA_TOOLKIT_V0.9.1_BACKLOG.md)。本文件是面向日常工作的精简待办视图，不创建第二套任务状态。若本文件与 Backlog 不一致，以 Backlog 为准，并在下次维护时同步。
>
> **当前开发指针：** [Progress](roadmap/DBA_TOOLKIT_V0.9.1_PROGRESS.md)。
> **验收证据：** [Acceptance](roadmap/DBA_TOOLKIT_V0.9.1_ACCEPTANCE.md)。

---

# 1. 当前优先事项

- [0.9.1 当前发行](https://github.com/XieZaki/dbatoolkit/releases/tag/dbatoolkit-0.9.1-oracle-7b68bbc0ae17) 已完成远端下载核验，见 §251。Oracle PDB 总览待用已发布构建现场验证。O04 锁对象解析展示未包含在该发行中，已进入本地构建 local-oracle-26cdbf304f89，待现场验证，见 §§252–253。四库测试资产预检见 §§232–235，保留其他版本、生产和独立物理断网验收缺口。
- 执行计划后续仅展示当前 TOP 5 SQL 的原生计划查询语句，支持实际运行统计时优先提供对应查询语句，交由 DBA 在原生客户端判断与执行。保持现有功能边界，无新增分析器、计划树、自动获取或解析计划。
- 继续使用已同步 main 的原开发目录，基线核对见 §237。本次复核 SQL-TIMEOUT-CANCEL-VERIFY-009 的 §242 离线证据。权限专项独立复审另行保留。大目录性能、跨库与特权例程、其他版本和 PostgreSQL 非 public 模式 Top SQL 仍待评估。
- 四库 Disk-Growth、空间回收 P1/P2 和 Slow Workbench 已交付。后续优先核对缺失场景，不重跑已通过的专项。历史范围见 §§157、201、205–215、218、226。
- Oracle 12c 内网复验、DBA_EXTENTS 可见性与尾部段正例分开记录。PostgreSQL 目录估算与原生精细检测均缺实机正例。MySQL 尚有 11 条表空间身份未核验。
- 浏览器已覆盖部分采样、归档重放和合成报告。§218 的 Chrome 交互、剪贴板及打印仅适用于所列样本。正式交付环境的真实报告操作仍需独立核验。
- 构建可重现性仅登记，保留 Portable Update 历史 WinError 5 根因未知记录。

### RC6 历史边界

Phase 5 按 §157 关闭。RC6-P0-06-FIX2 的 P2-1、P2-2 见 §179。PostgreSQL pg_sleep 三项实机边界与清理在 §180 通过。§184 两库并发定点复验已完成，MySQL 2,000 行上限仍限制完整性。

Stage 2 仍为 PARTIAL，P0-06 保持 CODE_COMPLETE，P0-07 未启动。Oracle TM 原因未知、多层链缺少夹具，SQL Server 长当前语句及 MySQL 5.7 实机覆盖不足。保留 §§162–186 的原始审核及失败记录。

## 已批准延期的验收事项

以下为既有任务的追踪入口。各项的原始证据、支持限制和恢复条件见 [P5 最终交付清单](acceptance/p5-final-delivery-20261124.md)。

- V091-P5-WORKBENCH-001 的完整 §75 C / Scenario B 保持 E2E_PENDING。历史样本缺少的解除、清理及非空阻塞关联仅按同轮证据核对。
- V091-P5-LOCK-OBJECT-SQLSERVER-001 保留 HOBT、ALLOCATION_UNIT 未观测及 CONNECT 拒绝、原生目录错误实机缺口。恢复需合格原生锁或对应受限环境。
- V091-P5-SQL-TEXT-LIMIT-001 已认可离线及限定实机范围。PG A/B/C/D 未执行；MySQL、Oracle 原生极限及缺失来源、SQL Server 多活动会话同帧、阻塞双方与新参数组合及 plan_cached 缺口见 §§145–155。恢复需可绑定身份的有界原生样本。
- VP-OLDVERSIONS-001 按版本追踪，另行选定可用实验环境。SQL-TIMEOUT-CANCEL-VERIFY-009 等独立任务沿用 Backlog。

### 已有证据与边界

- Acceptance §125：AdventureWorks2022 与 AdventureWorksDW2022 同时阻塞，仅从 master 执行一次 Slow，26 条锁/18 个资源及 18 行 JSON/HTML 一致性通过。四个 sa 会话自行 ROLLBACK，残留事务/锁/测试会话均为 0；§124 当时保留的多库缺口已补齐。其他资源与旧版本继续待办。

- §124 记录 master 双会话 KEY 锁实机解析、原生 ID 对照、地址关联及自然回滚。多库同时阻塞已由 §125 补齐。其他资源按 §157 最终清单核对。

- Acceptance §123：脚本 Scenario A 高并发归档（81 请求）的完整离线复验通过，状态为可运行 68、运行中 13、挂起/未知 0。使用 `-Scenario A -ReplayDirectory <归档目录>` 可重放全部 A 断言，无需重跑压测；原始报告不改写，其他场景和清理验收仍保留。

- Acceptance §55：HTML inline interaction 离线回归。
- Acceptance §56：本地 Chrome 窄视口视觉验收。
- Acceptance §57：四数据库合成 JSON/HTML parity。
- Acceptance §66：SQL Server Slow session query 与数据库原始错误传播离线证据。
- Acceptance §§67、69、75、83：已完成 WAITFOR 分类、界面回归、SQL 文本边界和锁对象离线检查。§63 的旧 SQL Server 实机结果只适用于其记录的范围。
- §113–114 历史样本仅说明当时的覆盖。后续范围以 §157 的最终交付清单为准。原始清理及同帧关联缺口继续保留。

### P5 历史操作参考

以下命令仅供回查，执行前须重新核对当前入口、授权及缺失场景。已通过的项目不重复执行。

以下命令供人工审核后在授权 Windows 宿主机执行。使用 PowerShell Desktop 和项目 `.venv`；核验实际 HEAD 后，逐次显式选择一个获批且启用的 `environment=test` 资产。先核对主机、端口、数据库或服务、实际版本、驱动和凭据可用性；监控与负载账号分离。检查失败时保留脱敏原因。报告和日志只存本地。

```powershell
Set-Location -LiteralPath 'D:\DBA\DBAToolKit'
if ($PSVersionTable.PSEdition -ne 'Desktop') { throw 'Use Windows PowerShell Desktop.' }
$head = git rev-parse HEAD
# Record and review $head against the accepted GitHub baseline before collecting evidence.
$dba = (Resolve-Path -LiteralPath '.\.venv\Scripts\dba.exe').Path
$python = (Resolve-Path -LiteralPath '.\.venv\Scripts\python.exe').Path
& $python -E -c 'import sys; assert sys.platform == "win32"; print(sys.executable)'
if ($LASTEXITCODE -ne 0) { throw 'Project Windows Python was not confirmed.' }
```

**1. SQL Server A/B/C/D。** 沿用 Acceptance §75 的 SQL Server 2022 实验室门禁。现有验收脚本要求 `sqlserver2022`、`127.0.0.1:1433`、`master`、构建 `16.0.4305.5` 及获批监控凭据。只在 `-PreflightOnly` 就绪后继续。计划场景名称与脚本参数的对应关系如下。

```powershell
$slowAcceptance = '.\scripts\acceptance\verify_sqlserver_slow_snapshot.ps1'
$labArgs = @{ Inventory = (Resolve-Path -LiteralPath (Read-Host 'Approved SQL Server master test inventory')).Path }
# 如需获批的现有运行时设置，先设置 $labArgs.Settings。
& $slowAcceptance @labArgs -Scenario Baseline -PreflightOnly
$idle = & $slowAcceptance @labArgs -Scenario Baseline
# 在独立终端启动获批负载，稳定时采集 B。
$busy = & $slowAcceptance @labArgs -Scenario A
# C：仅使用获批普通测试会话的实际 SPID。
$longSpid = [int](Read-Host 'Approved long SELECT SPID')
$waitSpid = [int](Read-Host 'Independent WAITFOR SPID')
$long = & $slowAcceptance @labArgs -Scenario B -WorkloadSessionId $longSpid -WaitforSessionId $waitSpid
# D：在同一有界事务夹具仍持锁且等待方可见时采集。
$rootSpid = [int](Read-Host 'Fixture root SPID')
$victimSpid = [int](Read-Host 'Fixture victim SPID')
$blocked = & $slowAcceptance @labArgs -Scenario C -RootSessionId $rootSpid -VictimSessionId $victimSpid
# 负载终止并正常回滚、关闭会话后，复核两类解除证据。
& $slowAcceptance @labArgs -Scenario D -BaselineJson $blocked.Json
& $slowAcceptance @labArgs -Scenario D -BaselineJson $busy.Json
```

- **A（脚本 Baseline）**：未启动负载，保留 JSON、HTML 和 `verification.json`，确认没有残留签名会话或夹具请求。
- **B（脚本 A）**：在另一终端按 §75 核验负载目标 `AdventureWorks2022` 和独立账号，再按批准的并发预算运行 `& $python .\DBAToolkit-LoadTest\run_sqlserver_load.py --sessions 100 --duration 45 --pause-ms 100 --connect-timeout 5 --query-timeout 20`。核对三类 SQL 模板、分组、累计 CPU/逻辑读与 RUNNABLE。DMV 偏移及实际长文本边界只有在原文和采集字段可核对时才记通过。
- **C（脚本 B）**：使用已有获批的、预计超过 10 秒且有查询上限的只读 SELECT，以及另一普通会话的有界 WAITFOR。记录 SPID、采样时间和两类请求各自的 SQL 分类。没有适用 SQL 或未采到预期窗口时记录 `NOT_EXECUTED` 或证据不足。等待两条语句自然结束并关闭测试会话。
- **D（脚本 C 后接 D）**：复用已审阅夹具 `& $python .\DBAToolkit-LoadTest\run_sqlserver_blocking.py --role mixed --sessions 2 --duration 45`。保留根事务、WAITFOR、等待方、原生锁等待和阻塞边；夹具回滚并关闭后，核对原事务、阻塞边及同身份测试会话均已消失。不要额外执行 KILL。

**2. SQL Server 锁对象（Acceptance §83）。** 沿用 D 的已审查夹具。上述 A–D 脚本固定连接 `master`，适用于 `AdventureWorks2022` 锁资源的跨库降级对照。正向解析须使用用户单独核准、已有元数据可见性的 `AdventureWorks2022` 单资产 Inventory，用下方同次采集命令生成报告。检查 `report.details.lock_resources` 和根阻塞者的 `held_lock_resource_ids`，记录数据库、Schema、表、索引、原生模式及持有/等待角色，并核对 HTML 阻塞页。同库元数据不可见时保留原生资源和原因。没有合格资产或权限时保留缺口。清理按 D 执行，不更改资产或授权。

**3–5. MySQL、PostgreSQL、Oracle 真实报告。** 在同一授权宿主机对三库逐个执行下方采集命令，每次只选择一个已批准资产。MySQL 核对 SQL 来源、线程/事件身份及 Performance Schema 可见性；PostgreSQL 核对 PID、事务、等待/阻塞和 PostgreSQL 视图的可见性；Oracle 核对 Thin、PDB、实例/容器、会话/SQL 身份和现有视图权限。§112 记录的 MySQL 8.4.11、PostgreSQL 16.15、Oracle Free 23.26.3.0.0 只是历史实验版本，实际版本以本次 Preflight 为准。Oracle 使用现有只读监控账号。默认采集自然负载，结束后关闭诊断连接；若另行批准受控夹具，应独立记录回滚与会话退出。空基线可证明输出生成，不能覆盖未出现的阻塞或资源场景。

```powershell
$inventory = (Resolve-Path -LiteralPath (Read-Host 'Approved single-asset test Inventory YAML')).Path
$asset = Read-Host 'Approved asset ID from this Inventory'
$opts = @('--inventory', $inventory, '--sql-root', (Resolve-Path -LiteralPath '.\sql').Path)
# 如需获批的现有运行时设置，追加 --settings 和对应路径。
$metaRaw = & $dba @opts show $asset --json
if ($LASTEXITCODE -ne 0) { throw 'Inventory inspection failed.' }
$meta = $metaRaw | ConvertFrom-Json
if (-not $meta.enabled -or $meta.environment -ne 'test') { throw 'Select an enabled test asset.' }
# 此处人工核对 $meta 的引擎、host、port 和连接目标，再运行下面的连接预检。不输出凭据别名。
# 另核对所选现有凭据来源可用。使用加密会话时先用 dba credentials status --json 确认状态。
$probeRaw = & $dba @opts test-connection $asset --json
if ($LASTEXITCODE -ne 0) { throw 'Connection preflight failed.' }
$probe = $probeRaw | ConvertFrom-Json
if (-not $probe.success) { throw 'Connection preflight did not succeed.' }
# 核对实际版本、驱动和账号安全分类；保存必要且脱敏的出站证据。
& $dba @opts check $asset --json
# 核对 Slow 权限及适用版本；如有受限或失败，先记录并确认可验收范围。
$out = Join-Path (Resolve-Path -LiteralPath '.\reports').Path ('p5-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $out | Out-Null
$jsonPath = Join-Path $out 'slow.json'
$htmlPath = Join-Path $out 'slow.html'
& $dba @opts diagnose $asset slow --quiet --report $htmlPath --json-report $jsonPath
$captureExit = $LASTEXITCODE
if ($captureExit -ne 0) { throw "Preserve the collection evidence at $out." }
if (-not (Test-Path -LiteralPath $jsonPath -PathType Leaf)) { throw "JSON report missing at $out." }
if (-not (Test-Path -LiteralPath $htmlPath -PathType Leaf)) { throw "HTML report missing at $out." }
$null = Get-Content -Raw -Encoding UTF8 -LiteralPath $jsonPath | ConvertFrom-Json -ErrorAction Stop
```

**6. 四库 JSON/HTML 一致性。** 使用 A–D 验收脚本或上面单次 `diagnose slow --json-report ... --report ...` 生成的配对文件。逐对执行 `Get-FileHash -Algorithm SHA256 -LiteralPath $jsonPath,$htmlPath`，保留摘要并用本地浏览器打开 HTML。核对同一采样的资产、版本、结论和完整性，以及可见的 SQL、请求/会话、事务、阻塞链、等待、资源指标、错误码和脱敏。确认报告按预算隐藏的行有对应省略说明，缺失权限和未知原因准确展示。为每对记录 HEAD、资产、版本、采样时间、命令、哈希、差异及清理结果。比较阶段仅访问本地证据文件。

---

# 2. 已完成但需保留边界的工作

以下任务不应重复开发；若发现新问题，使用新的 Bug ID 或任务 ID，并保留原任务范围。

| 任务 | Backlog 状态 | 备注 |
|---|---|---|
| V091-P2-TOPSQL-INTEGRATION-001 | DONE | 用户接受的范围见 Acceptance §63；不代表其他数据库/版本全部验证 |
| SQL-REGISTRY-SAFETY-001 | VERIFIED | 静态安全审计及自动化证据见 Acceptance §58；不等于真实数据库 E2E |
| BUG-WINDOWS-CI-FAILURES-001 | VERIFIED | Windows Actions 修复证据见 Acceptance §47、§60 |

---

# 3. 等待真实环境验收的事项

这些任务已有实现或包级验证，但仍有明确的真实环境验收缺口。不要把它们标记为已完成。

## PORTABLE-UPDATE-001 — E2E_PENDING

开发机既有验收见 §§159、177–178、207、224、236。历史 0.9.0 升级、正式 0.9.1 同版本升级与手工回滚均有记录。下列事项限于独立交付环境。


- [x] 在已核验的 Windows 用户 TEMP 目录完成 PS7 C 类三种跨版本升级、自动回滚和手动回滚定向测试，5 项通过。见 Acceptance §177。
- [x] 在普通 Windows Terminal 完成 PS5.1 x64 四项定向复测及受控证据登记。见 Acceptance §178。Codex 隔离会话的策略读取限制另行保留。

- [ ] 仅在独立宿主补齐尚缺的正式升级、回滚和驱动替换证据，沿用已通过的开发机记录。
- [ ] 在独立物理断网主机核对受验包的哈希、离线启动和用户文件保全。
- [ ] 不覆盖真实 Inventory、Credential Store、报告和用户自定义驱动。
- [ ] 验收证据更新到 Acceptance，状态以 Backlog 为准。

## OFFLINE-RUNTIME-001 — E2E_PENDING

- [ ] 在真正未安装 Python 的 Windows 主机验证绿色便携版启动。
- [ ] 在物理断网环境验证离线运行和依赖完整性。
- [ ] 验证不访问互联网、不运行系统包管理器、不覆盖用户配置。
- [ ] 验收证据更新到 Acceptance，状态以 Backlog 为准。

---

# 4. 已登记的后续 Backlog

P5 已关闭，以下任务等待另行安排。具体依赖、进入条件和验收标准见 Backlog/Roadmap。

## Phase 2 / 性能根因分析

- [ ] V091-P2-RESOURCE-CONTEXT-CONTRACT-001 — BACKLOG：建立数据库/实例资源观察和证据分级 Finding 的共享契约；契约/fixture 范围，不含数据库 SQL；需要单独授权。
- [ ] V091-P2-TOPSQL-DELTA-001 — BACKLOG：为已验证的累计统计源增加可选、有界的双快照区间差值；不得变成后台 Agent、定时采样或默认双采样。
- [ ] 资源上下文契约通过并获得后续授权后，才逐个选择数据库资源源；不批量启动四库实现。
- [ ] 不因 Top SQL 集成 DONE 就推导所有资源归因或根因诊断已完成。

## Slow Workbench 已交付范围与保留项

- 四库已有锁对象及关系证据展示。可见性、原生权限、身份匹配和截断决定证据范围，见 §§162–186、217–226。
- 仅在有来源证据时区分当前 SQL、历史语句与最近批处理。缺失历史语句不推断为事务起始 SQL。会话累计 CPU、读取和采样时内存不替代单次执行统计。
- TOP 5 原生查看语句沿用现有边界。旧版原型中的内嵌计划树、自动获取及运行统计解析不列为待开发事项。
- SQL Server 转发链按 §136 已验证的范围保留，§135 原探针仍未核验。其他源端口和单次执行级计数如需扩展，须单独评估。
- 无主导慢 SQL 时的资源归因依赖上方共享契约及可比较指标。

**资源指标边界（2026-11-12 确认）。** Slow 报告只展示数据库内部资源证据，包括 CPU 调度等待、内存授予等待、I/O 等待和并发。主机 CPU、MEM、IO 不在 Toolkit 范围：不开发 Zabbix API、操作系统 Agent 或主机资源采集，报告中也不将其显示为待开发。数据库侧存在明确资源竞争证据时，报告提示 DBA 结合 Zabbix 或主机监控人工核实；证据不足时不给出资源瓶颈结论，也不建议扩容。

## 全局诊断 SQL 超时与模块故障隔离（SQL-TIMEOUT-001）

2026-11-12 完成规则落地与架构审查（只读代码审查，未连接数据库，未改 Collector/驱动）。规则见 AGENTS.md 与 PROJECT_RULES「全局诊断 SQL 执行超时与故障隔离原则」，设计与测试方案见 `docs/design/diagnostic-sql-timeout-and-fault-isolation-v0.9.1.md`。任务状态以 Backlog 为准；每项需单独授权，不随 P5 自动启动。

已验收的 CONFIG-002、CLASSIFY-003 和已接受的 DEADLINE-004 部分交付见 Acceptance §§84–87。已批准的 C-11～C-13 见 Backlog §6。
- [ ] SQL-TIMEOUT-MYSQL-005：§§93–94 已确认 MySQL 8.4.11 SELECT 的原生 3024。SHOW 自动取消仍受目标身份竞态阻断。会话消失不证明服务端取消。
- [x] SQL-TIMEOUT-ISOLATION-006 的 §238 离线证据已通过网页版独立复审，冻结 iso006-d0832484698f。
- [x] SQL-TIMEOUT-REPORT-007 的 §239 离线证据已通过网页版独立复审，冻结 report007-ffaa19d09fbc。
- [x] SQL-TIMEOUT-TESTS-008：§240 的离线增量已通过独立审核，冻结 tests008-dae46e441c2d。全量回归与实机停止观测另列。
- [ ] SQL-TIMEOUT-CANCEL-VERIFY-009：四库历史证据见 §112。§241 已复审冻结。复审 §242 的 SQL Server 实验室 Execute 对照与离线证据。实机另审，真实网络 Fetch 暂缓，任务状态见 Backlog。SQL Server 服务端停止未验证，MySQL SHOW 自动取消和 PostgreSQL 网络 Fetch 保留既有阻塞边界。Oracle 基础客户端超时与连接恢复已在指定实验环境验证，服务端停止仍为 NOT_CONFIRMED。
- [ ] Oracle Net 非阻塞研究：历史 DPY-4011 的驱动分支、A2.2 的后续 PING 错误归因与连接复用、A2.3 恢复再次超时。仅维护 acceptance 实验，不影响 V0.9.1 主线。

## 基础兼容、运行时与实验室

- [ ] VP-E-001 — IN_PROGRESS：剩余迁移、文档对齐和代表性验证；Backlog 仍有该状态，但它不是 Progress 当前开发指针。P5 完成后先核对其实际剩余范围，不要直接并行开工。
- [x] MYSQL-DRIVER-PROVENANCE-001 已核实 1.1.3 的发行身份和 2.2.8 的兼容标识。沿用 2026-11-02 独立运行时证据，见 §237。
- [ ] VP-OLDVERSIONS-001 — BACKLOG：在安全环境存在时逐个补充正式目标旧版本的代表性真实兼容验证。
- [ ] LINUX-DRIVER-COMPAT-001 — BACKLOG：验证 Linux 原生部署/IPC、旧驱动和 TLS/补丁互通。
- [ ] LAB-SQLSERVER-TLS-001 — BACKLOG：为本地 SQL Server Docker 实验室建立可信服务端证书和主机名验证；不得改变生产 TLS 默认值。

## 长期数据库与日志分析扩展

- [ ] RUNTIME-MONGO-001 — BACKLOG：MongoDB 4.0+ 长期诊断目标；当前不宣称已实现。
- [ ] RUNTIME-REDIS-001 — BACKLOG：Redis 4.0+ 长期诊断目标；当前不宣称已实现。
- [ ] OFFLINE-LOG-MYSQL-001 — BACKLOG：评估 pt-query-digest 离线日志分析 PoC；单独审查许可、隐私和打包。
- [ ] OFFLINE-LOG-PG-001 — BACKLOG：评估 pgBadger 离线日志分析 PoC；单独审查许可、隐私和打包。

---

# 5. 暂不启动 / 明确禁止的事项

- P5 已按限定范围关闭。不得据此自行启动 Top SQL Delta 或新阶段。
- [ ] 不重复实现已经 DONE/VERIFIED 的 Top SQL Collector、SQL Registry 安全路径或报告框架。
- [ ] 不把真实 HTML、JSON、SQLPLAN、数据库日志、Inventory、凭据配置或压测输出提交 Git。
- [ ] 不在 Codex 隔离环境尝试真实数据库 E2E；Windows 宿主机上下文无法确认时必须停止。
- [ ] 不用 Toolkit 监控账号执行 DDL/DML，不把实验室高权限测试账号转给 Toolkit。
- [ ] 不自动 KILL、cancel、terminate、GRANT/REVOKE、改参数、建索引、修复、重启或故障切换。
- [ ] 不使用 git add . / git add -A；不覆盖未审查的用户工作区文件。
- [ ] 未经用户明确授权，不提交、push、合并 main、创建 Tag 或发布 Release。

---

# 6. 每次维护 TODO 的规则

1. 先读 Backlog 和 Progress，确认正式任务状态和当前开发指针。
2. 新增任务先检查是否已有 Task ID，避免重复登记。
3. 任务状态只在 Backlog 修改；真实测试证据只在 Acceptance 添加。
4. Progress 只维护当前任务、下一步和等待用户动作。
5. 本文件只保留当前行动和关键后续事项；每次任务状态变更后同步刷新。
6. 完成任务不等于自动启动下一项；必须满足 Roadmap 依赖和用户授权。
7. 发现本文件与 Backlog 冲突时，以 Backlog 为准并修正本文件。

以下为历史交接附录。按原批次阅读，当前待办见第 1–4 节。


## P5 report optimization handoff — 2026-11-19

- Offline report corrections are recorded in Acceptance §126: middle blocker
  influence, unique descendant counts, independent concurrency, recent batch
  context and native plan reference text. No new database capture occurred.
- [x] Acceptance section 127 records the post-change live JSON/HTML check using
  52 bounded sessions and the real native graph; the old 100-request HTML has
  no matching JSON and was not replayed. Await human review; P5 remains open.
- [x] §135 extends reviewed SQL Server collection with nullable client_tcp_port
  and binds request and session ports to physical connection evidence.
- [ ] Archive precise report/identity references for any additional resource-type
  live claims before updating the remaining lock matrix in Backlog.
- Keep the existing P5 scenario, cross-engine report and lock compatibility
  follow-ups above. CONFIG-003 stays closed; no automatic plan collection or
  unified plan visualization work is opened by this handoff.


## P5 permission isolation evidence — 2026-11-20

- [x] Acceptance §128: only local DW2022 VIEW DEFINITION was temporarily denied;
  one master Slow retained both chains, all 28 raw rows and AW2022 object
  resolution, while DW2022 metadata and overall evidence degraded correctly.
  All 21 JSON/HTML resource rows matched. Original grants/roles/SIDs were
  restored exactly; four sessions rolled back, no residual transaction/lock.
- Backlog records this bounded subcase VERIFIED. Await human review; parent P5
  stays IN_PROGRESS and the broader lock child retains other E2E gaps.
- [ ] Retain separate CONNECT-refusal/native query-error isolation and remaining
  resource/version matrices; silent metadata filtering is not those tests.


## P5 lock-resource matrix handoff — 2026-11-20

- [x] Acceptance §129: PAGE and RID have native waiting/holding resource evidence,
  exact object/index/partition/page checks, same-capture JSON/HTML/actual CLI,
  rollback cleanup and unchanged permission snapshots. Do not repeat KEY/OBJECT
  baseline or PAGE workload merely to repair an offline comparator.
- [ ] HOBT and ALLOCATION_UNIT remain NOT_OBSERVED in the safe existing-object
  experiment. Review a safe opportunity before any further real test; do not
  use IDs in catalog/page headers as proof of those native lock types.
- Keep the broader lock child E2E_PENDING and P5 IN_PROGRESS per Backlog. The
  current four-type coverage is PARTIAL; this is not four-engine acceptance.
- Do not automatically start Sleeping-transaction, old-version, structural-change
  or allocation-pressure tests. Await review of the retained original reports.


## P5 Sleeping transaction / rollback evidence — 2026-11-20

- [x] Acceptance §130: real sleeping root SPID 51, unique native transaction
  153272 and matching login_time, no current request, waiter 55 / KEY X WAIT,
  direct and total influence 1. Same-capture JSON/HTML and existing CLI verifier
  passed; separate console replay is explicitly offline. Both owners rolled
  back, D recheck passed and original permissions remain exact.
- [x] Preserve the first cleanup coordinator failure: SPID 51 was reused by a
  new monitor connection. Identity-aware follow-up proves old sessions,
  transactions and locks absent; no product defect or forced cleanup.
- [ ] Await human review; retain the remaining existing §75 A/B/C/D evidence
  gaps, HOBT/ALLOCATION_UNIT NOT_OBSERVED, older versions and cross-engine final
  reports separately. P5 stays IN_PROGRESS. Do not repeat this Sleeping load
  merely to repair an offline checker or automatically start another task.
- This run uses master for cross-database resolution. The earlier §83 paragraph
  about requiring a business-database Inventory is historical, superseded by
  the later instance-level implementation and §§128–130; do not change Inventory.


## P5 D-snapshot HTML presentation handoff — 2026-11-20

- [x] Acceptance §131: TOP 3 is strictly existing triage candidates; empty
  candidates show the explicit empty state without removing ordinary sessions.
  Complete HEALTHY is displayed as current-snapshot activity, not overall health.
- [x] Offline D/blocked replays preserve JSON/statuses, candidate order, impacts,
  unique IDs and valid detail targets. Historical evidence hashes are unchanged.
- [ ] Human-review the new replay HTML. Do not promote offline proof to database
  E2E or close P5. §130 Sleeping/rollback stays VERIFIED; preserve its original
  cleanup failure and later identity-aware confirmation.


## P5 external browser review and true Baseline — 2026-11-20

- [x] Acceptance §132 records user-provided external Chromium review of section
  131 D/Blocked replay HTML at desktop/mobile sizes. Core interactions passed;
  this is neither Windows local Chrome nor a new database E2E. Preserve original
  validation.json and quality_gates.json, including NOT_EXECUTED where present.
- [x] §135 resolves the repeated “严重 · 严重” header under the existing P5 task.
- [x] Acceptance §133: minimal comparator correction and 149 focused passes,
  complete offline replay, then one new formal Baseline with genuine PASSED
  verification.json. §114 gate satisfied. The historical §132 FAILED pair and
  its missing verification.json remain unchanged; P5 is not closed.
- Do not start later scenarios, repeat load or close P5. Retain §130 VERIFIED,
  SPID reuse and cleanup coordinator failure/revalidation history unchanged.


## P5 Slow HTML localization handoff — 2026-11-20

- [x] Acceptance §134: configuration names/units/sources, field labels, workbench
  subtitle, search/accessibility text, lock collector/product states and plan/
  engine hints localized. Native evidence and JSON/metadata keys unchanged.
- [x] Independent Baseline/blocked replay and audit, 575 focused and 2318 full
  tests (3 skips), static/Registry gates pass. §133 original evidence preserved.
- [x] §136 修复复制摘要同值去重，Windows Chrome 实际点击并读取完整剪贴板。
- [x] §136 已获人工认可。§135 原探针保持 NOT_VERIFIED。
- [x] §141 独立正常 WAITFOR 已实机验证，历史人工认可已补录。超阈值 WAITFOR 保留在当前请求中，无异常 WAITING_SQL、慢 SQL、锁阻塞或长事务 Finding。
- [ ] §75 C / Scenario B 长 SQL 与正常 WAITFOR 完整混合场景 E2E_PENDING。§138 保留 NOT_OBSERVED，§139 保留 NOT_EXECUTED。§140 设计审阅已获认可，原 SQL 保留，停止将其用作执行候选。
- §134 的移动端、打印和 PDF 视觉审阅已按用户确认撤销（OUT_OF_SCOPE），从 P5 活动待办排除。


## V091-PG-SSL-SYNCREP-001 · 生产反馈验收

用单一获准的 PostgreSQL 测试资产核对加密、拒绝、证书链、主机名与监控字段。独立实验室覆盖正常同步、断连、持锁、恢复及业务结果核验。离线门禁已由 §§244–247 补齐，剩余前置条件见 Backlog。
