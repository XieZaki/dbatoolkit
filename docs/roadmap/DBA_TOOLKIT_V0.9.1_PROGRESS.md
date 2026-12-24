# DBA Toolkit V0.9.1 Progress Pointer

交接及历史证据复核入口：[验收证据归档指南](../EVIDENCE_ARCHIVE.md)。

## Current position

```text
CURRENT_PHASE: V0.9.1 发行后 Oracle Slow 整改
CURRENT_TASK: V091-ORACLE-LOCK-OBJECT-001
PREVIOUS_TASK: V091-PG-SSL-SYNCREP-001
CURRENT_TASK_STATUS_SOURCE: docs/roadmap/DBA_TOOLKIT_V0.9.1_BACKLOG.md
LAST_VERIFIED_BUG: RC6-P0-06-FIX2 / P2-1 and P2-2 — scoped acceptance recorded in §179.
CURRENT_VERSION: 0.9.1
BASE_HEAD_FOR_CURRENT_CHECKPOINT: 5888ca3ae16173a3ffe7dea5329e7bb4883f9e56（2026-12-24 快进合入 main）
CURRENT_TASK_DELIVERY: O04 与 HTML 文案整理已推送 main 并发布 local-oracle-a40ba25d0a6b，见 §§252–254。O 系列与本次发行见 §251。
NEXT_READY_TASK: 用户以已发布版本 local-oracle-a40ba25d0a6b 生成 Oracle 报告，现场验收 O04、O07–O09 及 HTML 文案。V091-PG-SSL-SYNCREP-001 等待前置条件，见 Backlog。
PREVIOUS_TASK_DELIVERY: V091-PG-SSL-SYNCREP-001 离线门禁见 §§244–247。所有权移交中断，单文件恢复待批，冻结基线须重建。
LAST_COMPLETED_TASK: V091-P5-WORKBENCH-001 — §157 按限定范围关闭。后续发行见 §§208、226、236、251。
PREVIOUS_CURRENT_SUBTASK_DELIVERY: SQL Server 2022 实验室固定短 WAITFOR 的 ODBC Execute 机制对照，36 项定向离线用例。
PREVIOUS_NEXT_READY_TASK: 等待网页版独立复审。真实 SQL Server 实验另行审批，真实网络 Fetch 暂缓。
PREVIOUS_WAITING_FOR_USER_REVIEW: 核对 §242 的独立实验室边界、执行与清理时序、身份限制及错误归因。权限专项独立保留。
PREVIOUS_WAITING_FOR_USER_ACTION: 保留独立权限证据、未覆盖版本与大目录开销缺口，以及 Oracle 生产证据、PostgreSQL 正例、独立物理断网等历史限制。
FOLLOWING_ORDER: Keep Backlog as the status authority. SQL-TIMEOUT-CANCEL-VERIFY-009 remains E2E_PENDING. Phase 5 closed within the scope recorded in §157. Oracle Net recovery remains optional research. OFFLINE-RUNTIME-001 and PORTABLE-UPDATE-001 retain their separate acceptance gaps.
```

## 2026-12-24 台账更正与 Oracle O04 交接

补登记 Oracle O 系列及 `7b68bbc0ae17` 发行，更正 PostgreSQL 专项的阻塞原因。同次发行还包含 2026-12-20 至 12-22 的超时整改三批和权限预检两批，证据索引见 §251，所属任务状态未变。发行代码 `5888ca3` 已快进合入 main。O04 现场报告审核发现根阻塞行候选标记易误读，已修正并提交 `a932bdf`，见 §253。

## 2026-12-17 SQL Server 固定短等待对照交接

用户确认 §241 独立审核通过并批准 E2 对照的工具开发及离线测试。见 reports/sql-cancel-009-waitfor-20261217/。固定等待不进入产品或测试 Registry。仅模拟 ODBC 驱动和观测行，未证明真实驱动发送 Attention 或服务器停止。正式产品 SQL 超时验收不能由独立机制对照替代。

## 2026-12-17 SQL Server 取消观测交接

用户确认 §240 网页版独立审核通过并批准四库补验方案。§241 仅覆盖 SQL Server 测试工具和离线执行，两行对照不制造慢 SQL。原件位于 reports/sql-cancel-009-sqlserver-20261217/。保留历史三库限制与 009 实机缺口。未连接数据库或执行会话处置。

## 2026-12-17 超时跨模块测试交接

用户确认 §239 独立审核通过。§240 仅增加 tests/test_sql_timeout_recovery.py，父项 712 项核对一致。对照矩阵与最终原始结果见 reports/sql-tests-008-20261217/coverage.md、recovery.xml。关闭抛错只能说明处置状态未知。未运行历史专项、全量回归或真实数据库验证。

## 2026-12-17 超时报告交接

用户已确认 §238 独立复审通过。§239 仅在冻结父项之上补齐超时报告，不更改 SQL、预算、重连或取消行为。本地增量见 reports/sql-report-007-20261217/source.patch，应用前先核对父项清单。真实数据库未执行。

## 2026-12-17 故障隔离交接

正式目录 `D:\DBA\DBAToolKit` 已同步 02c2abf，710 项文件核验见本机 `reports/workspace-audit-20261216/`。首轮及时出报，补采复用已有结果，恢复时不重放原 SQL。重连或预检失败后保留已采样结果并停止。增量清单和独立复核方法见 §238。当前未提交工作区差异，未推送或构建。

## 2026-12-16 开发交接

后续开发从 GitHub main 的干净副本开始。先核对提交和本地修改，再按获准范围工作。不要将旧工作区、历史夹具包或已封存候选整目录覆盖到当前分支。离线样本生成器保留在独立分支 codex/offline-samples-b3079ec24faf。

## 历史交接记录

下文的待审批、阻断、待执行和版本号对应各批次。最近的统一发行见 §§226、236，按任务查 Backlog 与后续验收记录。

### V091-P0-ORACLE-VERSION-001 — Oracle 12c P0 与候选固化 — 2026-12-08

Oracle Registry 语句终止符与版本路由异常已修复。最终候选 `dg-p0-0c47d9911882` 的完整离线回归及此前 15 项失败归因见 §199。四库实机、Oracle 12c 原环境独立复验及浏览器检查等待获准宿主和明确测试资产。既有 Disk-Growth 功能冻结。

### V091-DISK-GROWTH-COMMON-001 — 最终收尾与功能冻结 — 2026-12-08

MySQL 列名归一化、四库报告精简和默认 CLI 容量摘要已完成。四库归档重放和定向验证记录见 §197。集中验收以冻结清单为基准，顺序为完整离线回归、获准 Windows 主机的四库实机与浏览器核对。

### V091-DISK-GROWTH-COMMON-001 — 四库最终集中整改 — 2026-12-07

在原独立检出完成 SQL Server 旧版 TempDB、日志与事务身份修复、Oracle TEMP 细分和四库公共呈现。补齐 CLI 输入错误、可操作提示和关键指标缺失降级。四库保持 CODE_COMPLETE。全量回归、实机及浏览器继续等待集中审核，未改变历史基线。

### V091-DISK-GROWTH-SQLSERVER-001 — SQL Server 当前空间与日志 — 2026-12-07

在原独立检出完成 SQL Server 定向开发及合成验证。目标库日志、VLF、TempDB 文件和会话、目标库事务及 Always On 按原生范围报告。完成 Oracle 收尾并保留其验收状态。公共展示、CLI 错误和完整回归留给四库集中轮次。

### V091-DISK-GROWTH-ORACLE-001 — Oracle 当前空间与日志 — 2026-12-07

完成 Oracle 专项实现及定向验证。覆盖容量口径、12.2+ TEMP 实例身份、归档去重、FRA、UNDO、大段、事务与 Data Guard。沿用现有权限；Oracle 实机及浏览器未执行。用户已确认 PostgreSQL 源码及三端报告，剩余非阻断展示和 CLI 状态筛选已登记到公共任务。

### V091-DISK-GROWTH-POSTGRESQL-001 — 集中审核整改 — 2026-12-07

§192 登记同一次采集的最终样本、源码差异和定向回归。Inventory 人类可读错误登记为 `V091-INVENTORY-CLI-ERROR-001`，四库完成后处理。

### V091-DISK-GROWTH-POSTGRESQL-001 — PostgreSQL 当前空间与 WAL — 2026-12-07

PostgreSQL 在同一独立检出完成定向开发。§191 对照版本、来源及同次 HTML、JSON 和 CLI。合成证据已归档，实机与浏览器验收仍待授权安排。

### V091-DISK-GROWTH-MYSQL-001 — MySQL 独立复审收尾 — 2026-12-07

用户确认第二轮源码和报告主体通过。部分复制证据状态和公共复制模板定向回归见 §190。实机及浏览器验收缺口保留。

### V091-DISK-GROWTH-MYSQL-001 — 第二轮定向整改 — 2026-12-06

复制线程停止优先显示。阈值进配置管理，截断保留观测下界与后续独立证据。新样本、25 项定向通过及首次合成采集失败记录见 Acceptance §189。

### V091-DISK-GROWTH-MYSQL-001 — MySQL 当前空间与日志 — 2026-12-06

以独立检出保留原工作区和历史交付。四库基线审核及 MySQL 定向实现已完成，证据见 Acceptance §188。用户确认后可优先复核 MySQL 有通道、无通道及权限降级的实机口径。

### RC6-P0-06 — V0.9.1 最终公开交付补齐 — 2026-12-06

新交付 Tag `v0.9.1-delivery` 绑定冻结基线 `rc6-ab1cf3017128`。六项资产的远端 SHA-256 已核对，新增的两份旁车与发布清单及中文手册均完成公开下载核验。Acceptance §187 登记本轮证据，剩余验收以 Backlog 为准。[GitHub Release](https://github.com/XieZaki/dbatoolkit/releases/tag/v0.9.1-delivery)

### RC6-P0-06 — V0.9.1 正式发布 — 2026-12-06

`rc6-ab1cf3017128` 已通过交付一致性核验并正式发布。新 Tag `v0.9.1-final` 绑定冻结源码提交 `a66b194ba6db2690af3f0f91f451f27491c05978`，四项发布资产已从 GitHub 下载并校验。Acceptance §186 登记证据和仍待人工验收的项目。[GitHub Release](https://github.com/XieZaki/dbatoolkit/releases/tag/v0.9.1-final)

### RC6-P0-06 — RC6 最终构建收口 — 2026-12-06

Acceptance §185 登记 `rc6-ab1cf3017128` 的归档重放、发布离线门禁与本机制品自检。制品和验收工具包位于 `reports/rc6-release-final-closeout-20261206/`。MySQL 既有行数上限登记为已知采集限制。新包等待人工验收和发布审批。任务状态以 Backlog 为准。

### RC6-P0-06 — 两库并发阻塞定点复验 — 2026-12-06

Acceptance §184 登记两库预算修复、PostgreSQL 降级状态和本轮单次并发复验。原始实机 CLI、HTML、JSON、回滚记录及复审 ZIP 位于 `reports/rc6-real-report-targeted-20261205/final-budget-live-20261206/`。MySQL 已触达既有边数上限，PostgreSQL 在该采样内完整。等待人工审核，再决定候选处理。

### RC6-P0-06 — 四库定向整改后最终交付候选 — 2026-12-06

Acceptance §183 登记 `rc6-fd79e5b4740b` 的发布级离线回归、三个原失败节点的复验、候选源码及 Full／Update 交付。归档在 `reports/rc6-release-final-20261206/`。配套工具包已完成本机自检，等待独立 Windows 断网／升级回滚、浏览器和一次 MySQL 并发定点验收，再提交正式发布审批。Stage 2 覆盖边界沿用 Backlog。

### RC6-P0-06 — 发布级离线门禁复验 — 2026-12-05

Acceptance §182 登记 65 项原失败节点归因和复验，以及一次发布级离线回归通过。候选源码及制品证据从 reports/rc6-release-gate-recheck-20261205/ 定位。浏览器、数据库及独立断网宿主待验范围以 Backlog 为准。

### RC6-P0-06 — 默认双报告与构建准入 — 2026-12-05

Acceptance §181 登记七种场景双报告、定向回归、完整离线回归的实际失败和 Oracle TM 存量归因。本地候选源码清单及构建门禁记录位于 reports/rc6-release-admission-20261205/。待审核项以 Backlog 为准。

### RC6-P0-06 — Workbench 静态复审与发布收口 — 2026-12-05

Acceptance §180 已登记四库静态复审、合成报告、三个 CLI 补验节点与实际浏览器限制。发布候选源码清单及复现方案位于 `reports/rc6-release-candidate-audit-20261205/`。待审核项以 Backlog 为准。

### RC6-P0-06-FIX2 — Stage 2 两项 P2 定向验收 — 2026-12-03

用户批准登记 SQL 完整性门禁（P2-1）及 PostgreSQL 主动等待证据投影与 CLI 多请求展示（P2-2）。Acceptance §179 记录独立复审、P2-1 的历史回放和定向回归、P2-2 的 123 项 JUnit 及受控批次摘要。Stage 2 仍为 PARTIAL，P0-06 为 CODE_COMPLETE，P0-07 为 NOT_STARTED。剩余实机与浏览器验收及单独待审的 `pg_sleep` 分类问题见 Backlog。

### PORTABLE-UPDATE-001 — RC6 便携版 Windows PowerShell 5.1 x64 定向验收 — 2026-12-02

普通、非管理员 Windows Terminal 中的 PS5.1 x64 定向验收为 **VERIFIED**（4 项通过）。已完成 JUnit 原件核对、测试前后 Git 和 111 个文件哈希的审计，以及受控副本归档。环境、四项用例和哈希见 Acceptance §178。Codex 隔离会话的注册表访问限制仍作为环境差异记录。正式发布包在独立、无系统 Python、物理断网主机上的验收仍待完成。

### PORTABLE-UPDATE-001 — RC6 便携版 C 类 PowerShell 7 定向验收 — 2026-12-01

在已核验的 Windows 用户 TEMP 目录完成三种升级转换、自动回滚和手动回滚。5 个定向用例通过，用户文件及纳入校验的自定义驱动证据一致。验收口径、路径和采样体积见 Acceptance §177，原件仍留在 TEMP。PS5.1 策略读取及独立发布环境的余项仍待核验。

### RC6-P0-06-FIX2 第十轮审查缺陷整改 — 2026-11-29

§176 记录版本芯片、请求标题和 KEY 重复的展示整改。剪贴板写入在嵌入式浏览器中未能验证。当时为 CODE_COMPLETE，等待第十一轮独立审查。该轮后续结论为 FAIL，见 `reports/rc6-p0-06-fix2-independent-review.md`。P0-06 未登记 VERIFIED。P0-07 未启动。

### RC6-P0-06-FIX1 HTML 展示整改 — 2026-11-29

§175 记录第九轮审查 FAIL 之后的展示层整改。状态为 CODE_COMPLETE，等待第十轮独立审查。P0-06 未登记 VERIFIED。P0-07 未启动。

### RC6-P0-06 HTML 诊断工作台 — 2026-11-29

§174 记录四库 Slow HTML 使用共享阻塞树和锁资源板。第九轮独立审查 FAIL。

### RC6-P0-05-FIX7 第七轮审查缺陷整改 — 2026-11-29

§173 记录 MySQL Slow 阶段报告在消费者生成前绑定历史 SQL，重复 EVENT_ID 不再任选文本。第八轮独立审查 PASS。

### RC6-P0-05-FIX6 第六轮审查缺陷整改 — 2026-11-29

§172 记录 Oracle 详情只展示已核验事务，以及 MySQL 历史 SQL 由分析层写入根对象后供各渠道读取。第七轮独立审查 FAIL。P0-06 继续暂停。

### RC6-P0-05-FIX5 第五轮审查缺陷整改 — 2026-11-29

§171 记录 Oracle 候选根不再按 SID 借用其他会话身份，以及 MySQL 根卡片展示已核验历史 SQL。第六轮独立审查 FAIL。P0-06 继续暂停。

### RC6-P0-05-FIX4 第四轮审查缺陷整改 — 2026-11-29

§170 记录连接记录缺失、MySQL SQL 归属、Oracle 原生身份、HTML 角色、PID 0 分类和 CP950 子进程解码的离线整改。第五轮独立审查 FAIL。P0-06 继续暂停。

### RC6-P0-05-FIX3 共享阻塞身份归属与统计 — 2026-11-29

§169 记录 SQL Server、MySQL、Oracle 的身份整改和 SQL Server 部分图、PostgreSQL PID 0 的离线核验。等待第四轮独立审查。

### RC6-P0-05-FIX2 共享图消费者与阻塞证据完整性 — 2026-11-28

§168 记录二轮审查发现的三项整改和同次报告验证。全局采集执行与阻塞归因证据分开表达。等待第三轮独立复审。

### RC6-P0-05-FIX 共享阻塞证据整改 — 2026-11-28

§167 记录身份冲突、共享拓扑输出、人工处置门禁及资产隔离整改和离线证据。SQL Server 双重构图保留 P2 性能跟踪。待独立复审。

### RC6-P0-05 四库共享阻塞关系模型 — 2026-11-28

[模型设计](../design/rc6-p0-05-shared-blocking-model.md) 和 §166 记录共享计算、四库接入、验收夹具、质量门禁及受控归档。旧实机证据按原节次保留。现停在人工审阅，后续阶段须单独授权。

### RC6-P0-04 Oracle 阻塞诊断 — 2026-11-28

[四库阻塞诊断交付范围](../PROJECT_RULES.md#四库阻塞诊断交付范围) 已确立。§165 记录 Oracle Free 26ai 的 TX 多等待者、TM 原生模式、空闲事务上一条 SQL、表名不可见降级、同次报告及逐场清理。§164 继续保留初始审计。11gR2、12.2 SE2、RAC 及跨容器未执行实机。本轮停在人工审阅。

### RC4 诊断证据修正

本轮沿用 PORTABLE-UPDATE-001 / OFFLINE-RUNTIME-001，保留 P5 关闭决定。差异化主表、两项独立证据缺陷、Oracle 来源字段及回放范围见 Acceptance §160。保留独立无系统 Python、物理断网及该环境真实升级验收。MySQL 客户端端口原生采集、连接属性、结算后的 CPU_TIME、Oracle 会话累计和区间增量、三库锁对象及锁模式继续留待后续设计。

Acceptance §112 records the completed source closeout and Windows offline regression (1892 passed, 3 skipped). Earlier live results, including scoped SQL Server evidence in §63 and Oracle timeout/recovery in §§103 and 109, remain historical evidence for those runs. They do not complete the P5 scenarios at this GitHub baseline. The Oracle server-stop flag remains false.

### PostgreSQL regular diagnostic readiness — 2026-11-24

P5 work paused for `BUG-P5-PG-PREFLIGHT-BUDGET-001`. Acceptance §156 records reuse of the startup statement timeout for the common Registry budget, a single bounded adjustment when required, two deterministic regressions, final offline gates, and one Windows-local PostgreSQL 16.15 preflight and nonempty Slow sample. The report retained the request, transaction, wait and final triage evidence across JSON, HTML and CLI. The workload exited naturally. The retained scopes are the PostgreSQL A/B/C/D limit matrix, other regular diagnostic scenarios and latency/older-version coverage. Resume task and bug status are recorded in Backlog.

### Accepted configuration and publication checkpoint — 2026-11-18

Acceptance §122 records human CONFIG-003 closure and the current offline gates: 2143 passed / 3 skipped full, 589 focused passed, Ruff, Strict MyPy (88 sources), Registry/example validation and all 20 PowerShell syntax checks. All prior source changes are retained. The explicit publication set is 25 files, including normalization of one pre-existing Fake Driver credential literal to a scanner-approved test placeholder; no security check is weakened. Local raw reports, Inventory, credentials, environments and old MySQL review-package inputs remain outside the commit. No new live acceptance was performed.

### Oracle observer scheduling and crossing-sample attribution

The direct host report `oracle-timeout-observe-fulltext-20261116-205137-866` had an approximately 0.905 ms Execute. The first poll after READY straddled Execute and target completion and still showed the PREV baseline. The next three samples agreed on the new PREV identity and matched full cursor text. The archived verdict remains UNKNOWN.

The worker now waits for Execute start and gives the target up to 10 ms to finish before polling. Target completion wakes the first poll immediately. A crossing or tied sample remains UNKNOWN and cannot prove either attribution. Adverse observations still block attribution. At least two later, nonoverlapping samples must show the same fresh complete PREV key and exact unique cursor for COMPLETED_BEFORE_SAMPLE. The offline replay isolates the three post-call samples. See Acceptance §108.

### Oracle observer exact full-text and window correction

The archived direct host report `oracle-timeout-observe-timing-20261116-200214-789` passed READY and normal collection. Its target SQL_FULLTEXT fingerprint matched driver_strip, while SQL_TEXT replaced the LF of an internal CRLF with a space at byte 28. The pre-fix comparison still rejected the cursor. The 0.805 ms Execute lay entirely inside an observer sample that started about 2.205 ms before Execute and finished 21.770 ms after its start, so that sample cannot establish ACTIVE or an unambiguous lifecycle.

The observer uses a complete exact SQL_FULLTEXT value when available and verifies CLOB size against the bounded read, even when the short SQL_TEXT already matches. Truncated, failed and over-limit reads remain unverified. Exact SQL_ID, child, container, uniqueness and session/execution matching still apply. See Acceptance §107 for the initial full-text and boundary correction and §108 for the later attribution rules.

### Oracle observer timing and previous execution

The host report `oracle-timeout-observe-direct-20261116-193624-410` completed the 101-row control in about 3.361 ms and recorded the only ACTIVE sample, Execute, and completion in the same monotonic tick. Current child and execution fields were missing. The subsequent PREV execution was visible but its child number and actual cursor text were unrecorded. The diagnostic report `reports/oracle-observer-timing-diagnosis-20261116.md` documents these limits.

The observer now orders all its own events with perf_counter_ns and a sequence counter, and publishes declared and measured clock resolution information. The worker polls before target Execute and releases the READY barrier only after a valid, tagged baseline. A unavailable observer blocks the opt-in target probe. ACTIVE_VERIFIED requires the entire sample window strictly within actual Execute. COMPLETED_BEFORE_SAMPLE requires successful probe completion, the unchanged tagged identity and a new, stable PREV execution key including PREV_CHILD_NUMBER, with a unique exact cursor and no intervening SQL evidence. The two verdicts do not establish service-side cancellation.

The observer reports Registry, driver-stripped and server text fingerprints with UTF-8 byte offsets and escaped whitespace around differences. Other characters are masked. CLOB text is fetched only for a relevant child under a bounded read; a truncated prefix cannot establish equality without complete exact full text. This checkpoint is offline. Repeat the authorized-host direct normal probe first.

### Automatic Oracle session and cursor correlation

Each observed probe sets a unique CLIENT_IDENTIFIER through the Thin driver property. The existing reviewed target identity query publishes the tag on a round trip before observation starts. Initial lookup uses the tag and confirms the target instance, SID and AUDSID, then pins the serial number, container and service. Later samples include the pinned SID as an independent arm to detect a replaced or retagged session. A tag is cleared on a surviving target connection and a discarded connection is not reused.

The independent query returns candidate children for the current SQL_ID in one sample, up to a safety bound of 128 candidates plus an overflow row. The report shows child, container, plan hash and exact SQL comparison outcomes. SQL comparison mirrors python-oracledb 3.4.2 outer whitespace stripping and retains internal CRLF. SID reuse, a tag mismatch, a changed execution, or ambiguous candidates produce UNKNOWN with a reason. SQL text stays out of the report. The view permissions are unchanged and the corrected matching has not been verified on the database.

### Oracle V$SESSION prototype

The opt-in observer obtains a direct connection using the verified test Inventory and the existing credential provider. A worker binds the target SID and checks its audit session and instance before fixing the serial number, PDB and service. It polls every 150 ms, with a 7-second sampling deadline and a 500 ms driver call timeout on the observer. The thread owns connection cleanup. A bounded wait records UNKNOWN if the worker has not exited. The driver call timeout applies to round trips, so it is not a hard wall-clock bound on a stuck native call. Observer failures are carried separately from the target result.

The report stores a sequence and monotonic start/completion timestamps per sample, the target/session execution fields, stage markers, and state transitions. A sample that straddles the driver exception cannot establish activity after the exception. The observer corroborates the current cursor against the exact reviewed statement through V$SQL and requires a fresh full execution key, then refuses to attach a different execution or a replacement session to that lifecycle. Only the match flag is returned. The SQL bind and raw exception messages do not enter the observation report. The existing permissions guide lists both views. ORA-00942/01031 triggers separate bounded read probes to identify whether either documented object is unavailable. The deployed grants and the actual view columns remain unverified in this checkpoint. No SQL Monitor access is used.

Long-workload candidates, for review only:

- A fixed, small, serial SELECT over DUAL with bounded iterations and one aggregate result is low impact and can exercise a normal completion control. Its elapsed time is hardware dependent. If a pre-agreed small iteration limit does not produce observable activity across the timeout window, record the gap rather than scale up substantially.
- Oracle documents DBMS_SESSION.SLEEP as a bounded session wait with little CPU demand. It is a PL/SQL procedure, not a plain SELECT, and observing the wait would not establish the behavior of a long-running SELECT or a Fetch. It is outside the approved prototype. Consider it only as a separately reviewed lab control with verified existing access and a fixed wait.
- If neither candidate satisfies the time and resource constraints, leave the long-SQL experiment pending. Preserve the normal control, and use a separate timeout run with one target, one observer, the same reviewed workload, independent correlation and explicit wake-up/cleanup bounds. V$SESSION state is lifecycle evidence without a terminal cancellation cause.

See [Oracle DBMS_SESSION.SLEEP](https://docs.oracle.com/en/database/oracle/oracle-database/26/arpls/DBMS_SESSION.html) and [V$SESSION](https://docs.oracle.com/en/database/oracle/oracle-database/26/refrn/V-SESSION.html).

### Prior Oracle server-side stop design

- Use a direct, independent, read-only connection to the same test instance and PDB. Confirm instance/container scope and bind the target session using instance, CON_ID, SID, SERIAL# and AUDSID before the test. Match the reviewed statement and a fresh execution by SQL_ID, SQL_EXEC_ID and SQL_EXEC_START. Retain the same execution key through Execute and Fetch. A unique, approved test-only SQL marker may disambiguate the statement. Reused SID, missing keys, competing candidates and cross-container ambiguity render the association UNKNOWN.
- Sample only the bound target with a bounded polling window before, during and after the timeout/recovery interval. Record observation time, current/previous execution keys and wait state. Matching current execution is evidence of presence, with client-idle waits distinguished from server work. The same key moving to PREV_* is evidence of a transition, without terminal cause. A missing session after a visibility check is SESSION_GONE, and denied, unavailable or ambiguous observations remain UNKNOWN. Keep these observations separate from the server terminal status and cause.
- Prefer V$SESSION for correlation. Consider V$SQL_MONITOR only after checking edition, feature availability, licensing and effective access. Match its terminal row by the execution key and SID/SESSION_SERIAL# in the same instance/container. Successful completion or an early-fetch terminal row does not establish timeout-driven cancellation. For a cancellation claim require an explicit server-side cancellation outcome (for example DONE (ERROR) with ORA-01013) on the correlated execution, timing consistent with the tested cancellation, and no competing cancel source. Missing rows, a generic error, or a timeout after the server already produced the response do not qualify. Use a normal-completion control and review a bounded workload that is independently observable while active before implementing a cancellation experiment. The current response-delay fixture alone may finish server work before the client times out.
- Permission difference: the guide already calls for direct SELECT on SYS.V_$SESSION and SYS.V_$SQL. Existing Preflight establishes the account safety classification, and the supplied observer reports establish a direct independent session. The archived outputs do not list the actual direct grants or demonstrate either monitoring-view query. After review, on the authorized host, inspect only the relevant USER_TAB_PRIVS_RECD rows and run scoped SELECT probes on the same PDB, including a known test-session visibility control. V_$SQL_MONITOR is absent from the documented Oracle baseline. If its read is denied and it is both available and necessary, submit a separate object-level SELECT proposal for that view only. No new permission is proposed for execution in this checkpoint. No implementation or database probe was performed.

Oracle references: [V$SESSION](https://docs.oracle.com/en/database/oracle/oracle-database/26/refrn/V-SESSION.html), [V$SQL_MONITOR](https://docs.oracle.com/en/database/oracle/oracle-database/26/refrn/V-SQL_MONITOR.html), [monitoring eligibility](https://docs.oracle.com/en/database/oracle/oracle-database/26/tgsql/monitoring-database-operations.html), and [edition and licensing](https://docs.oracle.com/en/database/oracle/oracle-database/26/dblic/Licensing-Information.html).

### Oracle Thin proxy timeout recovery and controlled-release follow-up — 2026-11-15

Reviewed the supplied `oracle-timeout-proxy-20261115-202942-639` report. Both cases returned structured DPY-4011 / CONNECTION_LOST, not a confirmed call timeout; the proxy held 462 Execute and 96 Fetch response bytes and released them in discard mode after the driver operation error. Each case also observed 11 client-to-server bytes around the 2-second call-timeout boundary. Fetch evidence recorded successful Execute, 100 returned rows, Fetch call 101, and nonzero client/server wire bytes. The byte content was not decoded, so its Oracle Net meaning remains unknown. Both cases separately passed adapter detach/close, new-session full Preflight, independent SELECT, baseline retention and four-format parity. Server stop remains unconfirmed.

Added an opt-in controlled release that forwards the held response after at least one post-hold client byte and a 2.1-second minimum, with a 3.5-second maximum gate lifetime. It only counts bytes and does not infer a cancel request. The new response-release outcome has offline coverage. `ISOLATED_OFFLINE_TEST`: 113 targeted passed; full pytest 1789 passed / 3 skipped with process-local Temp under `.tmp`; Ruff, Strict MyPy (82 source files), validate (4 assets / 119 SQL scripts), and diff check passed.

The current execution shell is PowerShell Core 7.6.9 from the Codex runtime package, not authorized Windows PowerShell Desktop, so the controlled-release `WINDOWS_LOCAL_REAL_E2E` is `NOT_EXECUTED`. Task remains E2E_PENDING and the checkpoint stays PARTIAL.

### Oracle Thin TCP-delay acceptance infrastructure — 2026-11-15

Added the standard-library loopback proxy and the opt-in `--tcp-delay-proxy` verifier path. The gate is disarmed during authentication, Preflight and baseline collection; Execute and Fetch have separate gate plans. Fetch requires successful Execute, 100 consumed one-row results and gate arming immediately before Fetch call 101, plus observed client/server bytes, a held response and a structured driver call-timeout result. The local 100 ms quiescence window is recorded as proxy-socket evidence only; it does not prove no future response or server work. Proxy timeouts never set `SERVER_QUERY_STOP_CONFIRMED`.

`ISOLATED_OFFLINE_TEST`: 109 targeted tests passed; full pytest 1785 passed / 3 skipped after placing process-local temp files under `.tmp`; Ruff, Strict MyPy (82 source files), `dba validate` (4 assets / 119 scripts) and `git diff --check` passed. The initial full run had one sandbox-temp permission failure in an unrelated SQL Server acceptance test; the rerun passed without changing that test. Oracle `WINDOWS_LOCAL_REAL_E2E` remains `NOT_EXECUTED`. Backlog task state remains E2E_PENDING; stop for human review.

### Oracle Thin timeout error classification correction — 2026-11-15

The Oracle normalizer now classifies the python-oracledb 3.4.2 structured DPY-4024 / DPY-4011 fields and direct DPI-1067 / DPI-1080 code aliases. `is_session_dead=true` produces connection loss; call timeout remains `DRIVER_REPORTED`, not server cancellation. The accepted Adapter cleanup still discards the connection after query errors and clears incomplete rows. The Adapter, Inventory, runtime configuration and SQL were not changed.

`ISOLATED_OFFLINE_TEST`: focused Oracle/timeout suites **94 passed**; full pytest **1770 passed, 3 skipped**. The final run used project-local Temp and basetemp after an initial run exposed a sandbox Temp permission failure and a real-clock-sensitive timeout assertion. Ruff, Strict MyPy (81 source files), `dba validate` (4 assets / 119 SQL scripts) and `git diff --check` passed. Oracle `WINDOWS_LOCAL_REAL_E2E` remains `NOT_EXECUTED`; timeout probes remain BLOCKED as recorded in Acceptance §98. Backlog states are unchanged.

### SQL-TIMEOUT-CANCEL-VERIFY-009 — MySQL SESSION/HINT evidence and Fetch tooling — 2026-11-14

The user-provided later real run recorded SESSION `max_execution_time=500 ms` under a 1,000 ms client deadline: native 3024 at 500 ms in Execute, 500 ms remaining, one SELECT, cancelled-confirmed, old connection discarded/socket closed, new connection ID 15 fully preflighted, independent query passed, previous data retained and all four outputs consistent. The 600 ms hint control returned 3024 at 610 ms, discarded the old connection, passed recovery on ID 16, and matched across four outputs. These user-provided results are subcase evidence, not a new live run in this coding turn.

The Adapter retains its finite setup/response-margin policy; 250 ms is a race reduction, not a guarantee under arbitrary network delay. The independent observer in both supplied runs reported `CONNECTION_DISAPPEARED`, not `ENDED`, with null END_EVENT_ID; database-side session disappearance remains NOT_EXECUTED. Native 3024 and observer lifecycle evidence remain separate.

The observer distinguishes `RUNNING`, `ENDED`, `CONNECTION_DISAPPEARED`, `CONNECTION_ID_REBOUND`, `HISTORY_NOT_VISIBLE` and `INSUFFICIENT`; absence from `events_statements_current` alone never means the query stopped. Same-event `END_EVENT_ID` is retained as observer lifecycle evidence. Native MySQL 3024 is recorded separately as direct server timeout evidence.

Fetch now has a separate reviewed fixture and `enable_fetch_fixture_streaming()` adds only that exact fixture to the target Adapter instance's stream-name set after Registry authorization. It does not modify the formal Adapter default or any business Collector. Per-fetch trace records cursor type, same-deadline evidence, rows received and safe error class; incomplete failed results are expected to be empty. Fake Driver tests cover a partial row followed by Fetch-phase 3024 versus client socket timeout, connection discard, preserved earlier result, fresh Preflight and a follow-up read. This is `ISOLATED_OFFLINE_TEST`, not live Fetch verification.

No new read permission was identified and `DATABASE_PERMISSIONS.md` was not changed. No live database, permission operation or KILL was used. Run the combined SESSION/HINT/Fetch acceptance from the authorized Windows PowerShell Desktop host only after human review. See Acceptance §92.

### SQL-TIMEOUT-CANCEL-VERIFY-009 — post-run lifecycle and cleanup review — 2026-11-14

The user supplied a later real MySQL 8.4.11 run: SESSION 500 ms and hint 610 ms returned native 3024; `SSCursor.execute` completed, one row was fetched, and a subsequent Fetch returned 3024. The incomplete result was discarded, the Adapter detached and Driver Socket closed, new Preflight passed, and JSON/JSONL/HTML/CLI agreed. These results are recorded as MySQL case evidence in Acceptance §93; they were not rerun during this review.

The SESSION adapter budget formula and post-SET check match the supplied 500 ms result. The fixed 250 ms setup and response guards do not bound arbitrary network latency; no code change was needed. PyMySQL 2.2.8 source review confirms a server 3024 error packet clears the unbuffered-result active flag. The Adapter then closes the physical connection before closing SSCursor; its connection reference/readiness are cleared, and it has no pool from which to reuse the old connection. The new fetch regression explicitly confirms `PreflightRequired` on the stale Adapter before reconnecting.

The observer reports `CONNECTION_DISAPPEARED` because the Adapter closes the target client session after 3024; MySQL discards per-thread `events_statements_history` rows when a thread ends, so the event's final ID may no longer be readable. A null END_EVENT_ID is retained as insufficient lifecycle evidence and does not override direct 3024. The old report's `database_session_disappearance=NOT_EXECUTED` was a hard-coded verifier field, although the observer did read `threads`; the verifier now performs a distinct post-result read-only `threads` probe and records absent/present/rebound/unknown while always setting `query_stop_confirmed=false` for that probe. No additional permission is requested. The new probe has offline controlled tests but has not been rerun on the authorized host. Keep the task open and stop for human review; no KILL, DB connection, commit or push occurred.

`ISOLATED_OFFLINE_TEST`: focused MySQL Adapter/acceptance suite 125 passed; full pytest 1740 passed / 3 skipped; Ruff passed; strict MyPy passed for 81 source files; `dba validate` passed for 4 assets and 119 SQL scripts; `git diff --check` passed. These offline results do not validate the newly added observer against the live MySQL asset.

### SQL-TIMEOUT-DEADLINE-004 — absolute Execute+Fetch deadline — 2026-11-13

The four adapters now use one `SqlDeadline` for each diagnostic SQL from Execute through all Fetch calls. The implementation preserves CONFIG-002 effective-timeout calculation, script-specific policy, and the PostgreSQL/MySQL conservative connection-level caps. SQL Server applies the statement query timeout before opening its cursor and checks the same absolute deadline around Fetch; Oracle recomputes `call_timeout` before each round trip; PostgreSQL caps synchronous driver network waits and keeps server `statement_timeout` at or below the SQL deadline without sending a protocol CancelRequest; MySQL bounds client socket reads/writes and makes no claim that a server query stopped. Timeout paths use the accepted shared `database_error` classification and close/discard the uncertain connection. Existing collectors were not refactored, and MYSQL-005, ISOLATION-006, REPORT-007 were not started.

`ISOLATED_OFFLINE_TEST`: controlled fake-clock and fake-driver tests cover Execute consuming part/all of the budget, repeated and batched Fetch calls sharing the same deadline, deadline exhaustion, each driver’s remaining-time mechanism and connection discard, retained pre-timeout evidence, and HTML/JSON/CLI/JSONL error output. Full pytest: 1663 passed, 3 skipped. Ruff passed; Strict MyPy passed for 80 source files; `dba validate` passed for 4 assets/119 SQL scripts; `git diff --check` passed. The full suite needed workspace-local `TEMP`/`TMP` because an existing SQL Server acceptance test writes a temporary file outside pytest's `--basetemp`; rerun passed after scoping these variables. Real database execution, database-side stop observation, and cancellation verification are `NOT_EXECUTED`. No Inventory, KILL, GRANT, REVOKE, commit, push, or release action occurred. See Acceptance §86. Stop for human acceptance.

### SQL-TIMEOUT-CONFIG-002 — formal user acceptance — 2026-11-13

The user formally accepted CONFIG-002 on 2026-11-13. Backlog status is `DONE`; Acceptance §84 retains the original historical offline evidence (full pytest 1604 passed, 3 skipped) and records that the tests were not rerun during the acceptance decision. The accepted rules include the 30-second global default, the minimum-based effective timeout, SQL Server/Oracle Top SQL at 15 seconds, and retaining PostgreSQL/MySQL's 5-second limits. No further CONFIG-002 implementation is authorized or needed.

### SQL-TIMEOUT-CLASSIFY-003 — four-engine error classification — 2026-11-13

CLASSIFY-003 was formally accepted by the user on 2026-11-13 and is `DONE` in Backlog. The accepted CONFIG-002 files and all unrelated existing worktree changes remain preserved. The existing `database_error` model carries a canonical `error_category` and nested Execute/Fetch, applied/effective/script timeout, elapsed time, cancellation, connection-disposition and script-path evidence. The final audit confirms SQL Server query HYT00 versus connection HYT01; PostgreSQL 57014 requires server-message evidence to identify `statement_timeout`, otherwise cancellation cause remains unknown; MySQL 3024/1317/2013 with unknown cancellation source where applicable; and Oracle DPY-4024/DPY-4011/DPY-1001/ORA-01013. Four-engine permission denial, sanitized source errors and consistent HTML, JSON, CLI and JSONL output are covered. Historical `ISOLATED_OFFLINE_TEST` evidence in Acceptance §85: full pytest 1650 passed, 3 skipped; Ruff passed; Strict MyPy passed for 80 source files; `dba validate` passed for 4 assets/119 SQL scripts; `git diff --check` passed. These tests were not rerun as part of the user's acceptance decision. Real database cancellation verification is `NOT_EXECUTED`; these results do not prove database-side stop. DEADLINE-004 is recorded separately in this Progress pointer and Acceptance §86. No database, GRANT/REVOKE, KILL, commit, push or release. Stop for human acceptance of the current task.

### SQL-TIMEOUT-CONFIG-002 — global timeout configuration — 2026-11-13

User approved `C-11`–`C-13` and phase-2 development. Rules, design §7/§9 and the MySQL `KILL QUERY` permission entry are synced. `diagnostics.diagnostic_sql_timeout_seconds` (default 30, 1..60) is now the ceiling. Effective timeout is min(script, global[, optional query_timeout/call_timeout cap]), computed in `dba/sql_timeout.py`. `SqlDeadline` exists but is not yet wired into fetch. SQL Server and Oracle apply the effective value per script. PostgreSQL and MySQL keep a connection-wide value, still 5 s, and their audit logs record both enforced and effective values. `config/runtime.yaml` no longer sets 10 s. Offline: 86 new tests, full pytest 1604 passed / 3 skipped (Acceptance §84). No database connected. Next in dependency order, after user acceptance: `SQL-TIMEOUT-CLASSIFY-003`.

### Global diagnostic SQL timeout — rules and architecture review — 2026-11-12

Umbrella task `SQL-TIMEOUT-001` and children `CONFIG-002` through `CANCEL-VERIFY-009` are registered in Backlog as TODO. Conflicts `C-11`–`C-13` are recorded in Backlog §6 as pending user decision. AGENTS.md (items 16–20) and PROJECT_RULES (design principles 16–22) were extended; the user's existing timeout section was kept. Design and test plan: `docs/design/diagnostic-sql-timeout-and-fault-isolation-v0.9.1.md`. Static review findings: MySQL `read_timeout` only closes the client socket and its 2013 error is reported as a generic failure; Oracle `DPY-4024` is also reported as a generic failure; PostgreSQL has no client network wait bound; no engine has one Execute+Fetch deadline; reports have no query-timeout label. No code, SQL, Inventory or permission changed; no database connected; no Acceptance entry because no test was executed. Implementation waits for the user's decisions and authorization. The P5 pointer above is unchanged.

### Phase 5 SQL Server lock-object resolution — 2026-11-12

Child task `V091-P5-LOCK-OBJECT-SQLSERVER-001` is registered in Backlog. One reviewed read-only Registry script, `lock_resources`, reads `sys.dm_tran_locks` for contended resources only. It is routed as the last optional SQL Server Slow collector. Objects resolve by native identity: OBJECT through database-aware `OBJECT_NAME`, and HoBT or allocation units through catalog views, but only when the lock is in the connection database. There is no database switching, no dynamic SQL and no new grant. Holder and waiter modes and statuses are shown separately in HTML and CLI from the same `details.lock_resources`. Lock evidence failure does not change blocking, transaction, root or completeness conclusions. Offline: 40 new tests and full pytest 1518 passed. Synthetic samples are in `reports/offline-samples/slow_lock_object_*`. Real SQL Server 2022 E2E is `NOT_EXECUTED`. The approved asset's connection database (`master`, per §75) differs from the lab workload database (`AdventureWorks2022`), so the lab KEY locks would degrade to "other database" unless the user changes the asset scope. See Acceptance §83.

### Phase 5 SQL Server request status and concurrency/blocking dedup — 2026-11-12

SQL Server request status is normalised from the `status` column only. Missing or unrecognised values stay UNKNOWN, and nothing is inferred from `wait_type`. `details.concurrency` adds separate status and wait-type tallies, each summing to the request count, and the HTML reads the same counts. HIGH_CONCURRENCY is not emitted only when the activity sample is complete, the blocking graph has no anomalies, every active request is in the graph, and the existing threshold is reached. Incomplete or partial graphs keep the finding. Finding IDs, WAITFOR rules, root-credibility rules and other engines are unchanged. Offline: 18 new tests and full pytest 1478 passed. Synthetic HTML/JSON samples are in `reports/offline-samples/slow_status_fix_*`. Real SQL Server 2022 re-collection remains `NOT_EXECUTED`. See Acceptance §82.

### Local concurrent transaction-blocking workload

The four local blocking scripts now accept `--sessions` and `--duration`, and can run holder and waiter roles from separate terminals. The scripts read the adjacent `local_config.py` without requiring Toolkit configuration. Acceptance §81 records four dry runs and 40 passing targeted offline tests. Real blocking verification remains `NOT_EXECUTED`. The authorized Windows host retest remains the next Phase 5 step.

### Phase 5 Slow HTML six-page V1 Demo regression — 2026-11-12

The Slow template, Presenter and Renderer now render the six V1 Demo pages from collected evidence only. Previous SQL comes only from session-bound sources. Lock object and mode, interval deltas, and embedded plans and runtime statistics show 待开发. The resource page shows only database-internal evidence: CPU scheduling, memory-grant and I/O waits, plus concurrency. Host CPU, MEM and IO are outside Toolkit scope and are not shown as 待开发 (Acceptance §80). Engine signals keep only entries that have real values or an existing command. No Collector, Registry SQL, rule, JSON contract or Backlog status changed. The acceptance-script DOM dependencies were checked statically but not run on the host. Open items: the follow-up capabilities registered in `docs/TODO.md`, the §75 host retest, and user review of the samples. See Acceptance §§79–80.

### Phase 5 Slow workbench prototype adaptation — 2026-11-12

The Slow HTML template, Presenter and shared Renderer were adapted to `docs/design/DBAToolkit_Incident_Workbench_V1_Final_Prototype.html`. No Collector, Registry SQL or JSON field changed. Each metric now states its scope. SQL Server counters are labelled as cumulative since the request started. Oracle child-cursor totals are removed from current-request cards. Plans and client ports that Slow did not collect are shown as 未获取/未采集 with reasons. Existing anchors and IDs used by the Windows acceptance script are kept, but that script has not yet been run against the new template. Open limits: no interval-delta sampling (V091-P2-TOPSQL-DELTA-001 stays in Backlog), no plans inside Slow, no SQL Server/Oracle client port, and no instance or host resource evidence. The prototype file is still untracked. See Acceptance §78.

### Phase 5 SQL Server request status and report timing — 2026-11-12

The SQL Server request status display uses one translation map. The Slow appendix and JSON share measured timings with explicit capture, diagnostic assembly and HTML write boundaries. Focused pytest 298 passed. Full pytest 1458 passed, 3 skipped. Ruff, Strict MyPy, `dba validate`, and `git diff --check` passed. The reference SQL Server 2022 HTML and JSON files are byte-identical to their pre-change copies. See Acceptance §77. New live verification is `NOT_EXECUTED`. Review the offline evidence, then verify with the approved SQL Server 2022 asset.

### Phase 5 local transaction-blocking fixtures — 2026-11-12

`ISOLATED_OFFLINE_TEST`: four two-session lab fixtures and the Windows PowerShell runbook are available in `DBAToolkit-LoadTest`. All four dry runs and 34 targeted tests passed. See Acceptance §76 for the tested scope. The next live step remains SQL Server 2022 §75 A–D on the approved Windows host. The §76 SQL Server fixture can supply the root and downstream sessions for the mixed-blocking capture. Real runs remain `NOT_EXECUTED`.

### BUG-WINDOWS-CI-FAILURES-001 — code-complete local acceptance — 2026-11-03

The failed Actions run at `6ff0fba0f7b629b5fb347c6c5fdad515b618b471` was classified into five causes: 170 database Fake Driver failures from CRLF-preserving Registry text versus newline-normalizing fixture keys; 21 SQLite Credential Store initialization failures because a Runner admin/service token could leave Administrators as Owner after the private DACL was set; 5 Portable Update failures because Windows PowerShell 5.1 inherited a module path where `Get-FileHash` was unavailable; one missing-IANA-data failure; and one test dependency on ignored local `config/inventory.yaml`.

Fixtures now decode SQL bytes exactly; a synthetic CRLF checkout regression covers SQL Server, MySQL, and PostgreSQL. SQLite initialization explicitly sets current-user Owner plus the existing private current-user/SYSTEM DACL, then runs the unchanged strict validation. Update hashing uses .NET SHA256 under Windows PowerShell 5.1 and PowerShell 7. `tzdata` is a base/offline dependency, and the runtime test uses committed example Inventory. The workflow will emit Runner SID and temp Owner/DACL trustee SIDs on the next run.

Final Windows-local `ISOLATED_OFFLINE_TEST`: 1211 passed, 3 skipped, 0 failed. Focused database 485/1, credential 44/1, Portable Update 18/0, and independent timezone/Inventory/CRLF 6/0 checks passed. Ruff, strict MyPy, all 15 deployment PowerShell parses, `dba validate`, diff check and secret scans passed. Exact evidence and boundaries are in Acceptance §47. No database, Docker, real Inventory, real Credential Store, credential, commit, push, tag, Release, or version change occurred. Remote GitHub Actions is `NOT_EXECUTED` until the user approves commit/push; Bug status is `CODE_COMPLETE`, not VERIFIED.

### Final targeted acceptance follow-up — 2026-11-04

`ISOLATED_OFFLINE_TEST`: the focused Credential Store ACL, Portable Update and timezone selection passed **29 tests**; the runtime lock/timezone supplement passed **2 tests** (timezone repeated). PowerShell 5.1 and 7 both rejected SHA256 mismatches, restored a failed update, completed manual rollback, and passed all three version transitions. The existing Full ZIP's bundled runtime resolved `Asia/Shanghai` with system TZPATH cleared, confirming the packaged tzdata. Targeted Ruff and `git diff --check` passed. Full pytest was not rerun. Backlog status remains `CODE_COMPLETE`; remote GitHub Actions remains pending user-approved Commit and Push.

### Windows Actions pytest temporary-directory fix — 2026-11-03

Root cause was `pyproject.toml` pinning pytest to repository-relative `.tmp/pytest`; clean CI checkouts lack the `.tmp` parent, and tests using `tmp_path` failed during fixture setup. The Windows workflow now provisions separate pytest and process temp directories under `RUNNER_TEMP`, sets `TEMP`/`TMP` for pytest and child processes, and passes the prepared pytest directory as `--basetemp`. Focused tests: 18 passed. Full Windows pytest: 1204 passed, 3 skipped. Ruff, strict MyPy (77 files), and PowerShell parsing passed. Fix Commit `ac813ab8f0c4c6639cb9a881de514a3735ded318` was pushed to `origin/main`; GitHub Actions status could not be retrieved because the GitHub API request returned EOF, so no remote workflow result is claimed. Details are recorded in Acceptance §46. `OFFLINE-RUNTIME-001` and `PORTABLE-UPDATE-001` remain `E2E_PENDING`; no status or Roadmap order changed.

### PORTABLE-UPDATE-001 — package and manual validation — 2026-11-02

Full and Update ZIPs plus the standalone Chinese quick-start manual are verified in `dist/portable-release-20261102-r3/`; archive hashes, package smoke, manuals, and quality evidence are recorded in Acceptance §44. Backlog status is `E2E_PENDING`. `OFFLINE-RUNTIME-001` also remains `E2E_PENDING` for a genuinely Python-absent Windows host and physically disconnected-network evidence. No GitHub Release or tag was created; Roadmap order is unchanged.

### PORTABLE-UPDATE-001 — final package acceptance follow-up — 2026-11-02

r3 Full package checks passed, but the actual r3 Update failed before replacement because staged validation lacked an Inventory. Fixed `apply-update.ps1` to use a temporary empty synthetic Inventory, added an updater regression, rebuilt r4, and verified r4 Full/Update hashes. The disposable r2-to-r4 same-version transition and manual/file-lock rollback preserved all synthetic user data; r4 package driver replacement/rollback was checked with a synthetic driver. Current Windows full pytest: 1203 passed, 3 skipped; Ruff, strict MyPy, `dba validate`, PowerShell parsing and `git diff --check` passed. Secret Scanner was unavailable. Both tasks remain E2E_PENDING: no truly Python-free host, disconnected-network test, or formal cross-version Update was available. No release/tag or next Backlog task started.

### OFFLINE-RUNTIME-001 initial implementation checkpoint — 2026-11-02 (superseded by final package evidence below)

The Windows x64 portable runtime and independent driver manager are under implementation. Final offline full pytest passed **1186 passed, 3 skipped**; targeted driver/SQL Server tests passed **102**; Ruff, strict MyPy (76 source files), example-Inventory `dba validate`, PowerShell parser checks, and diff-check passed. The portable build reached driver bundling but safely rejected PyMySQL because wheel metadata (`1.1.3`) and module version (`2.2.8`) disagree; no distributable ZIP was produced. This is tracked separately as `MYSQL-DRIVER-PROVENANCE-001`; `OFFLINE-RUNTIME-001` remains `IN_PROGRESS`. See Acceptance §42 for scope and limits.

### OFFLINE-RUNTIME-001 final package evidence — 2026-11-02

Acceptance §43 records the release-identity fix, final ZIP hash, Windows package smoke, independent driver replacement/rollback, synthetic user-data preservation, current full-suite and quality results. Backlog is `E2E_PENDING`: the launcher succeeded with `PATH` restricted to System32 and the bundled CPython 3.13 runtime, but the host still has Python installed and no genuinely Python-absent Windows environment was available. No database, Docker, Inventory, Credential Store or real credential was accessed. No Roadmap ordering or other task status changed; no commit/push occurred.

### INVENTORY-CONNECTION-001 first-phase implementation — 2026-10-31

The approved first phase prevents invalid `version_family` input from being echoed by validation errors. Targeted Inventory/Versioning tests passed (86 passed); Ruff, strict MyPy for `dba/versioning.py`, diff check, indexed Secret Scanner, and a scoped worktree scan passed. Details and limits are in Acceptance §36. At that implementation checkpoint the Backlog was `IN_PROGRESS`; the later approval and canonical status are recorded below.

### INVENTORY-CONNECTION-001 lightweight policy implementation — 2026-10-31

Directory Inventory loading now prunes symbolic-link directories and skips symbolic-link YAML files with a concise warning; direct single-file loading remains unchanged. Connection-oriented CLI actions reject `enabled: false` immediately after asset lookup and before Resolver construction or credential reads; `list`/`show` remain available. Existing top-level and nested connection sensitive/unknown-field validation is covered by regression tests. Inventory/connection targeted tests passed (99 passed, 1 skipped); Windows full pytest passed (1231 passed, 3 skipped). The real symlink creation test skipped because this process token lacks Windows symlink privilege; a deterministic simulated-link traversal test passed. Ruff, strict MyPy for the two changed source files, synthetic-Inventory `dba validate`, diff check, indexed Secret Scanner, and a scoped worktree scan passed. Details are in Acceptance §37. At this implementation checkpoint Backlog was `IN_PROGRESS`; the formal conditional closure and current status are recorded below. No subsequent task has started.

### INVENTORY-CONNECTION-001 formal conditional closure — 2026-10-31

The user formally approved conditional closure; Backlog status is `DONE`. Acceptance §38 records approval and preserves the native Windows symlink validation limitation. At this 2026-10-31 checkpoint, `PERMISSION-PREFLIGHT-001` remained `BACKLOG` and had not started; it was separately approved on 2026-11-01, with implementation and conditional closure recorded below.

### PERMISSION-PREFLIGHT-001 implementation and offline validation checkpoint — 2026-11-01

The approved four-engine deployment guide and README entry are present. Runtime per-feature permission readiness, missing-grant calculation, and GRANT generation were removed; account-safety checks, version detection, reviewed read-only SQL enforcement, and sanitized database denial evidence remain. Final offline full pytest passed **1154 tests with 3 skips**; Ruff, strict MyPy, example-Inventory `dba validate` (11 example assets, 118 SQL scripts), Git-index Secret Scanner, and `git diff --check` passed. See Acceptance §39 and the integration report for scope and limitations. At the implementation evidence checkpoint Backlog was `IN_PROGRESS` pending user acceptance; the later conditional closure is recorded below. No database, Docker, Credential Store, or production asset was accessed.

### PERMISSION-PREFLIGHT-001 formal conditional closure — 2026-11-01

The user approved conditional closure. Backlog is the canonical status source and now records `DONE`. Acceptance §39 contains the previously collected validation evidence; this documentation-only closeout did not rerun tests or scanners. Authorization SQL was checked against source and version routing but was not executed on every supported database version. `SQL-REGISTRY-SAFETY-001` is the next Backlog task, remains `BACKLOG`, and has not started pending separate user approval. Roadmap order is unchanged.

This file is a recovery pointer, not a second task status ledger. Consult the Backlog for canonical task state and Acceptance for evidence.

## Completed milestones and current task results

- PLAN-PD-PG-001 and PLAN-QS-001 assessment closeout (2026-10-25): Acceptance §§24–25 record the PG CONDITIONAL GO limited to pre-existing identity-bound evidence and the SQL Server Query Store CONDITIONAL GO limited to an already-enabled/populated user database. PostgreSQL and SQL Server local checks did not reach their databases because credential-session access was unavailable; SQL Server's known local asset targets `master`, which cannot enable Query Store. Backlog holds canonical task states. No Collector, SQL Registry, permission, database, or source-code change was made.

- PLAN-PD-MYSQL-001 local MySQL 8.4.11 feasibility closure (2026-10-25): the earlier live check confirmed stable Performance Schema event identity and same-account `EXPLAIN FORMAT=TRADITIONAL FOR CONNECTION`; cross-username EXPLAIN returned 1045 with the monitor's observed PROCESS and global SELECT. A pinned 8.4.11 source review identified the additional `GLOBAL_ACLS & ~GRANT_ACL` check and the user-identity restriction; satisfying the complete static ACL mask would require write/admin rights. The general cross-username route is NO-GO and the task is DONE, not VERIFIED. No grant, configuration, or product code changed. Details and exact scope are in Acceptance §23.
- PLAN-PC-001 final acceptance: Backlog is `VERIFIED` for the user-reported Oracle Free 26ai FREEPDB1 positive plan and wrong-Plan-Hash rejection only. Exact scope, consistency, limitations, and a non-blocking current-hash display follow-up are recorded in Acceptance §22. No tests or database were run during this documentation-only closeout.
- PLAN-PC-001 offline correction (before final E2E closeout): Oracle's valid root `POSITION=NULL` no longer makes the cache plan ambiguous; IDs and parent-child relationships remain validated. Oracle Plan suggestions are incremental when missing permissions are known, while default profile rendering still provides the complete initialization set. Offline tests and quality checks are recorded in Acceptance §22. The task was `E2E_PENDING` at that point; this historical status note is superseded by the final acceptance above.

The dated milestone entries below preserve prior-session facts. Any earlier statement that Oracle-002 or FOURDB-004 was blocked/pending is superseded by the latest result in Acceptance §10 and the canonical states in Backlog.

- Oracle Top SQL HTML identity rendering regression was completed and its prior offline verification is recorded in Acceptance §21. User-provided Oracle Free 26ai E2E now verifies cpu_time and buffer_gets with same-collection JSON/HTML identity and value parity; Backlog marks the task VERIFIED for these named scenarios only. The remaining Oracle metrics and versions are not promoted.
- Recorded the formal targets: MySQL 5.7/8.0+, Oracle 11gR2+, PostgreSQL 14+, SQL Server 2008 R2+, MongoDB 4.0+, and Redis 4.0+.
- Distinguished product/capability states `TARGET`, `IMPLEMENTED`, `E2E_VERIFIED`, `UNVERIFIED`, and `UNSUPPORTED`; the Backlog's task lifecycle statuses remain a separate vocabulary.
- Resolved `PG12-SCOPE-001`: PG12/13 are outside the current target; existing PG13 compatibility code remains untouched and is not promoted to formal support.
- Kept the four relational databases as the current mainline and MongoDB/Redis 4.0+ as long-term Backlog targets with no diagnostic implementation claim.
- Recorded older README/design/Profile wording as historical scope rather than deleting code or rewriting historical evidence.
- Added explicit scope notices to the version-aware Profile, emergency UX, execution-plan, and performance-triage design snapshots; appended a decision addendum to the reconciliation audit so its original C-02 finding remains historically intact but no longer appears undecided.
- Clarified the README's Oracle 12c+ sentence as a V0.7 historical summary, not the current minimum-version target.
- Preserved version 0.9.0 and did not modify business code, SQL Registry, Adapter, Profiles, Inventory, or database state.
- Closed the Phase 0 planning baseline after checking the four document roles, all 14 imported historical TODO groups, duplicate mappings, conflict register, and complete Phase 0–5 sequence (including Phase 2 Top SQL and Phase 3 deep SQL/Plan).
- Prepared the gated Oracle P0.2 isolated E2E runbook in Acceptance §9. It remains a plan only; `V091-P0-ORACLE-002` is now `BLOCKED` in Backlog pending a live, confirmed isolated endpoint and exact scope.
- No pytest or Oracle/database E2E was run during the earlier documentation-only baseline closeout. In the current task, only the offline Oracle test module was run; no database was accessed.
- `V091-P1-TRIAGE-001` implementation and offline regression were completed at working tree based on Git HEAD `f840cdc15f91648dc2bc683b5ea8eb5a8d08b74e`; full pytest: 763 passed, 2 skipped; `ruff check .` and `mypy dba` passed. The earlier Docker access failure was sandbox-scoped; the later same-user read-only Docker check succeeded. Current-HEAD database evidence and remaining gaps are recorded in Acceptance §13.
- Latest recovery run (2026-10-21, Asia/Shanghai; commit HEAD remains `469083a3cf0680ad24aaad7aa496740722e5b45a`): all four approved loopback ports were reachable and each selected Inventory target was identity/version checked through its existing monitor alias. SQL Server 2022 `16.0.4305.5` empty-baseline UNKNOWN was consistent across CLI/JSON/offline HTML. PostgreSQL 16 compute-only SELECT ran 77 seconds, but Toolkit did not observe a long-running candidate in the sampled snapshots; fixture rows and zero lab sessions were verified afterward. MySQL 8.4.11 compute-only SELECT was observed with distinct PROCESSLIST_ID/THREAD_ID; PARTIAL data visibility correctly withheld `INDEPENDENT_SLOW_SQL` after a minimal classifier fix. Oracle Free 26ai P0/PDB checks passed; a temporary ordinary actor produced two blocking edges and Victim/Intermediate/Long Transaction labels, while Root remained UNKNOWN because optional `V_$LOCK` and `V_$LOCKED_OBJECT` permissions are absent. The actor account/sessions were confirmed removed; Toolkit remained read-only. Final pytest: 770 passed, 2 skipped; Ruff/Mypy passed. See Acceptance §13.3.
- Earlier recovery note (superseded by Acceptance §13.3): the authorized local Docker lab was reachable in a read-only context, and the four relational targets matched their approved test identities. Monitoring aliases were available from the OS credential provider; the encrypted store remained locked and untouched. SQL Server 2022 triage was verified for root+long transaction, intermediate dual role, victim, and independent slow SQL with CLI/JSON/offline HTML agreement. PostgreSQL 16 and MySQL 8.4 verified active blocking-role/long-transaction labels; synthetic sleep was not counted as independent slow SQL. MySQL triage/data visibility was PARTIAL. Oracle Free identity and a read-only baseline were verified, but its independent test driver failed with ORA-28009; no alternate authentication mode or account was tried. Oracle JSON/HTML reported UNKNOWN/PARTIAL while human CLI omitted these states; Bug `BUG-P1-TRIAGE-CLI-STATUS-001` is registered TODO. Toolkit database writes: none. The SQL Server test fixture was removed and verified absent; pre-existing PostgreSQL/MySQL fixtures were retained; tested simulator sessions exited. No source code, SQL Registry, Inventory, package version, or Docker settings changed. See Acceptance §13.
- On 2026-10-20, `tests/test_oracle.py` passed offline on the project venv (Python 3.12.14): 47 passed. The default `python` WindowsApps launcher could not start, so the project venv interpreter was used.
- Historical state before the later Docker-lab authorization: Oracle real E2E was blocked because Docker Desktop's Linux engine pipe was unavailable and target/workload authorization was not yet confirmed. This was superseded by the current-HEAD evidence in Acceptance §10.
- User cancelled Python 3.8 compatibility work: `RUNTIME-WIN-OFFLINE-PY38-001` is `CANCELLED` in Backlog, with its history retained. Project support remains Python `>=3.11,<3.14`.
- Windows fully offline deployment acceptance remains open under `OFFLINE-RUNTIME-001`; validate after the test environment is upgraded to supported Python. No install, dependency change, or network test was made.
- Historical scheduling note: Oracle was independently blocked and did not globally block Phase 0. The later authorized sequence and completed states are recorded in Backlog and Acceptance §10.
- Historical Stage A record (credential-unlock interpretation superseded by the current locked-session OS credential-provider verification below): the approved local SQL Server 2022 lab target passed a read-only `check`, `server-info`, Plan permission preflight, session enumeration, and current Plan Registry query. Live identity was SQL Server Developer 2022, product version `16.0.4305.5`; client was Python 3.12.14 / pyodbc 5.3.0 / ODBC Driver 17. Plan profile and permission route were verified (`sqlserver_plan_shared`, `sqlserver_plan_2022`, `VIEW SERVER PERFORMANCE STATE`, READY).
- Only one non-Toolkit service session was visible, sleeping with no open transaction; no active user request was observed. The current-request Plan Registry returned no row and the cached-plan Registry returned one candidate, but no reusable Showplan XML; the result was `PLAN_NOT_AVAILABLE`, `plan_available=false`, `metrics_scope=cached_last_execution`, zero operators. Do not call this a representative cache hit or a Plan bug.
- Human CLI summary, JSON, and the generated offline HTML all indicated unavailable Plan evidence; HTML had no external resource references. No `.sqlplan` was emitted. Generated reports remain ignored local artifacts and are treated as sensitive. No captured SQL was executed and no DB object/state was changed. No tests were run in this E2E turn.
- Limitations recorded: permission preflight for Plan was READY but account-security classification was UNKNOWN; the then-effective lab connection used `Encrypt=no` / `TrustServerCertificate=yes` with ODBC Driver 17. Lab network exposure and mount details remain in the local operational record, not this recovery pointer. No further live DB calls until SQL Server TLS meets PROJECT_RULES (`Encrypt=yes`, certificate validation); no unencrypted exception is accepted by the current task.
- Historical Stage A outcome before Stage B (superseded for Plan-003 overall by the current-HEAD evidence below): `E2E_PARTIAL`; representative plan retrieval, permission-denied degradation, and current-request plan were then unverified. Stage A cache-miss behavior remains a valid scoped result; the task is now `VERIFIED` in Backlog for the specifically recorded SQL Server 2022 lab scope.
- Static TLS audit located a per-instance override in ignored local Inventory, which superseded secure runtime defaults. `dba/connection.py` resolves per-asset options over runtime settings; `dba/sqlserver.py` serializes them as the ODBC `Encrypt` and `TrustServerCertificate` keywords. No config was changed and no database was contacted during this audit. Future DB access requires a trusted server certificate, client trust chain/name match, and effective `Encrypt=yes;TrustServerCertificate=no`.
- README still describes an isolated `Encrypt=no` exception and says the Docker test entry can connect directly; this is not authorization under the current TLS decision. Flagged in Acceptance for later documentation reconciliation; not edited in this static-only task.
- Static Stage B proposal uses a dedicated, pre-provisioned `DBAToolkitPlanTest` database, never `master`, with schema `[dba_toolkit_plan_test]` and table `[dba_toolkit_plan_test].[PlanFixture]`. Proposed operator SQL covers clustered scan, hash join and sort; a bounded concurrent read attempts the current-request path, then the persistent workload session tests cached-last-execution. Cleanup drops only the exact table after worker sessions close. No SQL was executed and no fixture was created.
- Existing V0.4 Plan script/fixture are reference-only, not reusable unchanged: fixed lab target and `master`, privileged setup account, server login/user/table/index creation, broad `VIEW ANY DEFINITION`, `TrustServerCertificate=yes`, and plaintext secret fields accepted over JSON stdin. It also validates post-completion cached plans, not a live current-request sample. No test script was run.
- 2026-10-20 user superseded the earlier TLS/workload gate: confirmed local Docker databases and the reviewed simulator directory are authorized bounded test resources; the confirmed SQL Server lab may retain its instance-level `Encrypt=no` / `TrustServerCertificate=yes` exception temporarily. This does not change production defaults or the Toolkit read-only/least-privilege monitor boundary. Added the concise lab rule to AGENTS/PROJECT_RULES and registered the separate lab TLS hardening task.
- Latest Stage B attempt (superseded by successful recovery below): read-only lab metadata was checked; the existing simulator was not a Plan E2E driver and the V0.4 Plan fixture was not safe to run unchanged. Toolkit `check` stopped before connection because the configured credential route required interactive encrypted-store unlock in that execution context. The prompt was cancelled without entering a secret. No administrator credential was used by Toolkit; no database connection, query, write, report, or SQLPLAN was produced.
- Historical blocker note (superseded): Plan-003 was once recorded `BLOCKED` pending an assumed encrypted-store unlock. Locked-session tests later proved the aliases are available from Windows Credential Manager in the authorized same-user context; no unlock was required, and Plan-003 is now `VERIFIED` for the documented scope.
- After the gate check, `.venv\Scripts\python.exe -m pytest tests/test_execution_plan.py -q` passed: 26 passed. This is offline automated evidence only and does not verify real Plan retrieval or change the task blocker.
- Latest credential routing check while `credentials status` reported `LOCKED`: the configured OS credential provider returned `READY` for the approved monitoring aliases. `dba check` succeeded against the authorized SQL Server 2022 lab and detected version `16.0.4305.5`, `sqlserver_plan_shared`, `sqlserver_plan_2022`, and Plan Preflight `READY`. The earlier restricted-process access failure did not reproduce in the authorized local process context. Code review confirms `CredentialResolver(auto)` returns an OS-store hit before querying the encrypted store. No code fix was needed; Encrypted Local Store remained locked and untouched.
- Stage B current-HEAD real E2E completed on the approved SQL Server 2022 lab using ODBC Driver 17 and existing `AdventureWorks2022` sample data. An independent driver issued only a bounded SELECT join/sort over SalesOrderHeader, SalesOrderDetail and Product; no DDL/DML or objects. Cached-plan and active-request paths returned `PLAN_AVAILABLE`; repeated bounded sampling caught three active requests. The active/cached records for the same driver session matched `session_id`, `sql_handle`, `plan_handle`, `query_hash`, `query_plan_hash`, and statement offsets (raw values were compared in process and not recorded). Eight plan nodes parsed; CLI/JSON/offline HTML and `.sqlplan` artifacts passed checks. No raw Showplan XML in HTML, tested driver password absent from artifacts, and Toolkit session count was zero after completion. The independent test driver used an elevated lab-only principal; that identity was never used by Toolkit. Account-security classification for the monitor remains `UNKNOWN`, with no high-risk roles/permissions reported; this does not establish a complete permission audit.
- Current targeted offline evidence: `.venv\Scripts\python.exe -m pytest tests/test_encrypted_credentials.py tests/test_connection_credentials.py tests/test_credential_session.py -q` — 73 passed, 1 skipped. The Plan regression module at this same HEAD passed 26 tests in the immediately preceding run. No credentials, source code, Registry, Adapter, Inventory, or package version changed.
- `V091-P0-PLAN-003` is `VERIFIED` in Backlog for the stated SQL Server 2022 lab scope. The earlier Stage B credential blocker is superseded by successful default-provider retrieval with the credential session locked. A lab network exposure risk remains tracked separately and was not changed.

## Active Bug stack

```text
PAUSED_MAIN_TASK: V091-P1-TRIAGE-001 (E2E acceptance gaps)
RESOLVED_BUG: BUG-P1-TRIAGE-CLI-STATUS-001 (automated presentation regression verified; parent E2E remains open)
RESUME_TASK: V091-P1-TRIAGE-001
```

New Bugs must be registered in the Backlog with `bug_id`, `parent_task_id`, `phase`, `priority`, `description`, `impact`, `status`, `verification`, and `resume_task_id`. A fixed Bug resumes the paused task; it does not choose a new roadmap direction.

## Current blockers and pending decisions

- Historical blocker note for `V091-P0-ORACLE-002` is superseded by the 2026-10-20 current-HEAD Oracle Free 26ai P0.2 E2E in Acceptance §10; Backlog is the authority for current state. Optional Oracle Slow/Disk permissions remain a separate PARTIAL limitation.
- `V091-P0-PLAN-003` is `VERIFIED` in Backlog for SQL Server 2022 `16.0.4305.5` and the recorded Plan path. Credential session may remain `LOCKED`; the approved OS credential provider supplied the monitor identity without unlocking the encrypted store. A lab network exposure risk remains separate.
- 2026-10-20: `V091-P0-FOURDB-004` completed its approved serial E2E at HEAD `f840cdc15f91648dc2bc683b5ea8eb5a8d08b74e`. SQL Server 2022, PostgreSQL 16, MySQL 8.4, and Oracle Free were identity-checked and exercised with separate read-only Toolkit monitor identities. Per-database results, outputs, test-driver writes, Toolkit write boundary, and cleanup are in Acceptance §10. SQL Server and PostgreSQL scenarios are verified; MySQL and Oracle breadth retain explicit partial qualifications. No cross-version claim follows.
- The same Oracle run satisfies `V091-P0-ORACLE-002` for Oracle Free 26ai P0.2; its previous BLOCKED state is superseded in Backlog. Optional Oracle Slow/Disk permissions remain absent and were not granted.
- Automated regression run for FOURDB-004: the targeted suite passed 349 tests; see Acceptance §10. This is recorded separately from live E2E.
- MySQL runtime provenance discrepancy (imported module reports 2.2.8; distribution metadata reports 1.1.3) is retained as `MYSQL-DRIVER-PROVENANCE-001`; no install or code modification was made.
- `V091-P0-DOCS-005` is complete in Backlog. README and Version Profiles now distinguish formal targets, implemented Version-Aware routes, and exact current-HEAD E2E scope; Backlog records MySQL driver provenance, lab credential-output safety automation, and delayed lab SQL Server TLS hardening as separate work. Acceptance §11 records this documentation-only reconciliation; no DB or pytest E2E was repeated.
- On 2026-10-20, read-only container metadata confirmed the previously authorized SQL Server 2022 test instance. The user authorized local-only diagnostic reads; persistent data and backup mounts were not accessed or changed. Local Inventory remains outside Git.
- The approved SQL Server monitoring identity is currently available through the OS credential provider. No credential value was displayed or recorded. Do not modify credential state or ask the user to share a secret.
- Local driver inspection: Python 3.12.14, pyodbc 5.3.0, ODBC Driver 17 selected (Driver 18 absent). This verifies the local client only, not a database connection.
- Historical records identify SQL Server `16.0.4305.5`, pyodbc 5.3.0, ODBC Driver 17 fallback and Plan permission readiness (`VIEW SERVER PERFORMANCE STATE`); these are historical, not refreshed current-instance facts. The V0.4 Plan fixture was a separate disposable SQL Server `16.0.4295.3` environment, not proof that the current local endpoint is the same disposable instance.
- Historical pointer before the latest user review: `V091-P0-FOURDB-004` and `V091-P0-DOCS-005` were complete for their recorded scopes and Phase 0 closeout was awaiting review. This scheduling note is superseded by the user's 2026-10-20 Phase 0 closeout and Phase 1 entry approval above.
- `RUNTIME-WIN-OFFLINE-PY38-001` is `CANCELLED` by explicit user decision. Windows fully offline deployment remains a separate acceptance objective under `OFFLINE-RUNTIME-001`, to be tested on supported Python after the environment upgrade.
- The existing V0.7.1 Oracle integration wrapper is not approved for direct reuse: it selects a fixed lab target, uses privileged setup, and installs a driver from the Internet. Acceptance §9 records the safe adaptation gates.
- Oracle Free 26ai P0.2 is verified for its recorded isolated-lab scope. Optional Slow/Disk view permissions remain a partial limitation; old Oracle target versions and RAC remain unverified. Toolkit monitor remains read-only and does not execute KILL.
- Phase 2 first database remains deliberately undecided; Phase 1 is now VERIFIED, and this design adds a shared contract task without selecting an engine.
- MongoDB, Redis, `pt-query-digest`, and `pgBadger` remain long-term Backlog items.
- Representative old-version, Linux, and native-driver compatibility environments are not currently established by this baseline.
- Historical matrices still retain their contemporaneous version families as implementation/evidence records; scope notices direct readers to the Roadmap and Acceptance for current product targets.
- User formally approved Phase 0 closeout and Phase 1 entry. No Phase 0 VERIFIED task was reopened; scoped MySQL, Oracle optional-permission, lab TLS, credential-output, and old-version follow-ups remain in Backlog.
- Phase 1 baseline review (2026-10-20, HEAD `f840cdc15f91648dc2bc683b5ea8eb5a8d08b74e`) found reusable per-database Slow/Blocking graphs, root/blocking-victim evidence, transaction/wait/session context, version-routed existing collectors, and shared CLI/JSON/HTML presentation. No DB or tests were run for this baseline.
- Historical baseline-only note (2026-10-20, superseded): before implementation, `V091-P1-TRIAGE-001` was `TODO` and the planned delta was an incremental evidence-backed multi-label triage contract. The current implementation and E2E evidence are recorded above and in Acceptance §13; Backlog remains the only task-status source.

## Resume procedure for the next Codex session

1. Read root `AGENTS.md` and `docs/PROJECT_RULES.md` completely.
2. Read `docs/PROJECT_PLAN.md`, `docs/PROJECT_MEMORY.md`, and `docs/TODO.md` for product intent, durable context, and the concise action index.
3. Read Roadmap, Backlog, this Progress file, and Acceptance. Backlog is the sole task-status source; Progress is the current handoff pointer; Acceptance is the evidence ledger.
4. Run `git status --short`, `git branch --show-current`, and `git log -1 --oneline`; preserve user files and record any HEAD drift.
5. Resume only the task explicitly approved by the user. Oracle and SQL Server evidence is scoped to exact lab/version cells in Acceptance; open optional permissions and old-version gaps do not block unrelated work.
6. `V091-P0-PLAN-003` is verified for its recorded SQL Server lab scope. The approved OS credential provider works without unlocking the encrypted store. Do not use the administrator test-driver identity in Toolkit. Phase 0 is closed; do not modify lab infrastructure without need and scope.
7. Phase 1 triage, Phase 2 design/contract tasks, and the four Phase 2 Top SQL engine collectors are VERIFIED in Backlog for their documented scopes. `V091-P2-TOPSQL-INTEGRATION-001` is DONE for its user-accepted scope in Acceptance §63; do not repeat it or infer wider version support. The current Phase 5 task is `V091-P5-WORKBENCH-001`; follow the current position above and do not start Top SQL Delta.
8. Update task status only in Backlog, add actual evidence only to Acceptance, update this pointer, and refresh the TODO summary. Report the next action and stop.

## Historical task summary

The entries below are chronological evidence. Current task state is maintained only in Backlog and the pointer at the top of this file.

- `PLAN-PC-001` offline Oracle cached-plan MVP (2026-10-25; HEAD unchanged): added version-routed 11gR2 and 12c+ `V$SQL` identity / `V$SQL_PLAN` node queries, dedicated validated bind methods, strict child/instance/container/plan-hash association, a 500-operator complete-tree limit, Oracle CLI/JSON/HTML reporting, and a direct `V_$SQL_PLAN` permission requirement. Focused tests: 86 passed; full pytest: 1011 passed, 2 skipped; Ruff, strict MyPy, `dba validate` (119 SQL scripts), and `git diff --check` passed. No database or Docker was accessed. `PLAN-PC-001` remains `E2E_PENDING`; see Acceptance §22. Next task is separately authorized Oracle Free 26ai E2E.

- `V091-P2-TOPSQL-POSTGRESQL-001` implementation-stage record (2026-10-24; HEAD unchanged): added PostgreSQL 14–18 Top SQL Registry/Profile routes and a `pg_stat_statements` collector using the shared result and identity contracts. The extension remained optional; no extension/configuration change occurred. Offline tests at that stage were 201 focused passed and 927 passed/2 skipped full suite. This entry predates the real E2E closeout below; see Acceptance §19 for the later PG16.15 evidence and scoped verification state.
- `V091-P2-TOPSQL-POSTGRESQL-001` real E2E closeout (user-provided): PostgreSQL 16.15 / `pg_stat_statements` 1.10 verified for CLI `total_exec_time` and same-collection JSON/HTML `wal_bytes` Top 10 parity. The `wal_bytes` result had `dealloc=0` and no limitations. Five metrics and PG14/15/17/18 were not individually live-tested. Backlog status is `VERIFIED` for these named PG16.15 scenarios only. Offline full pytest 927/2-skipped and the later dealloc-fix focused run 41 passed were separate runs. No test or E2E was rerun for that documentation closeout. At that point MySQL was the proposed next task pending approval; that pointer is superseded by the current-task record above.

- Diagnosis-subcommand option placement correction (2026-10-22; HEAD unchanged): `--credential-backend` is registered on the `diagnose` argparse subparser, but the helper had put it before `diagnose`. A local parser-only check with `--help` returned exit 2 for the old ordering and 0 for the corrected ordering. The helper now places explicit OS backend selection after `diagnose <database_id> top-sql`; the executable, `--json` placement, working directory, 90-second timeout, captured output and inherited environment remain appropriate. A regression checks the exact argument list and absence of a custom child environment. No database was accessed. Await user rerun; task remains `E2E_PENDING`.

- Toolkit JSON failure localization (2026-10-22; HEAD unchanged): the reported `toolkit_json` line 305 maps to the `RuntimeError` raised after `json.loads(completed.stdout)` fails. This proves non-parseable CLI stdout at that point, not a DMV mismatch; the old output cannot tell empty output from syntax noise or encoding. Added fixed child-exit/JSON-parse/contract check IDs and failure-reason enums with only numeric JSON line/column diagnostics. Collection, permission, visibility, completeness, row-limit, ordering, identity, average, renderer parity, and raw-DMV mismatch now have separate result failure checks. Before/after DMV sample timestamps and bounded native cache identity/counter differences flag a possible dynamic-stat race but never convert an unmatched comparison into PASS. Mock regression covers the exact parse error and classifications; 30 targeted tests, Ruff, MyPy, and `git diff --check` pass. No DB connection or product code modification. Keep task `E2E_PENDING`; the user must rerun the helper to learn the actual stdout category.

- Raw DMV helper repair (2026-10-22; HEAD unchanged): the reported `raw_dmv` line 200 was `cursor.timeout = 10`. pyodbc 5.3.0 introspection confirmed `Connection.timeout` exists and `Cursor.timeout` does not; the Toolkit Adapter follows the same connection-level property convention. The helper now sets the timeout on the Connection before creating the cursor. Tuple result handling and raw DMV comparison remain intact. Strict-object Mock regression plus Top SQL SQL Server tests: 25 passed; Ruff, MyPy, and `git diff --check` passed. No DB was accessed. Canonical task status stays `E2E_PENDING` until the user reruns the helper.

- Acceptance helper diagnostic hardening (2026-10-22; HEAD unchanged): the earlier `BLOCKED/AttributeError` JSON lacked traceback/location, so the exact original runtime line cannot be inferred from that output. Static review confirmed current Inventory, OS credential-store, settings, and Top SQL interfaces; it found and guarded a concrete latent mismatch path where non-object CLI JSON could be accessed via `.get()` before shape validation. The helper now reports a fixed stage, basename, script line and allow-listed error summary without raw messages, and adds validation for nested result/item identity shapes. Mock tests cover OS alias lookup, CLI result parsing, malformed envelope and sanitized exception handling. Ten tests, Ruff, MyPy, and `git diff --check` passed at that point. No DB connection or E2E was attempted. Keep the SQL Server task `E2E_PENDING`; rerun the helper in the normal PowerShell credential context and review sanitized output before any status change.

- SQL Server Top SQL attempt (2026-10-21, base HEAD `469083a3cf0680ad24aaad7a496740722e5b45a`): implementation and automated checks completed. Docker CLI returned permission denied for the Docker Desktop Linux Engine named pipe; local `127.0.0.1:1433` did not accept TCP and no listener was present. No SQL Server connection or E2E was attempted. `V091-P2-TOPSQL-SQLSERVER-001` remains `E2E_PENDING` in Backlog; Acceptance §17 records implementation and resume condition.
- SQL Server Top SQL lab recheck (2026-10-21, HEAD unchanged): `Test-NetConnection 127.0.0.1 -Port 1433` returned `TcpTestSucceeded=False`; no local listening socket was found. Docker CLI status was not used as a proxy for database availability. No credential lookup, connection, test workload, Toolkit query, or database write occurred. `E2E_PENDING` remains canonical in Backlog. Static SQL review indicates the cache population is instance-wide; the output's `metric_scope=SQL_STATEMENT` describes row granularity, not collection population, and no live report was available to verify how that distinction is presented.
- SQL Server Top SQL scope correction (2026-10-21; HEAD `469083a3cf0680ad24aaad7a496740722e5b45a`): added a backward-compatible `collection_scope` contract field. SQL Server results now identify `INSTANCE` collection population separately from `SQL_STATEMENT` item scope and preserve each record's native `database_id` as context. CLI/JSON/HTML show the collection scope; legacy result objects default to `UNKNOWN`. Focused tests: 61 passed; full suite: 813 passed, 2 skipped; Ruff and MyPy passed; `git diff --check` passed with existing line-ending normalization notices. No database was accessed; E2E stays pending. User decision: finish all four collectors before separately approving comprehensive-diagnosis integration.
- SQL Server Top SQL E2E resume attempt (2026-10-21; HEAD unchanged): existing Inventory identifies `sqlserver2022`, loopback host, `master`, declared family 2022, and alias `sqlserver-test-monitor`. The current process reports Windows Credential Manager unavailable; direct lookup of that alias failed, and `dba credentials test` would fall back to the locked Encrypted Local Store requiring an interactive unlock. No unlock/password input was attempted. Therefore no DB connection, identity/version query, Permission Preflight, Toolkit query, test-driver workload, or DB write occurred. This does not contradict the user's statement that the lab is running; the E2E is blocked on credential access in this execution context. Focused/full pytest passed when rerun serially; the first concurrent invocation raced shared pytest temp cleanup and is not counted as a test result.

- SQL Server Top SQL final acceptance resume (2026-10-22; HEAD unchanged): the user reports that a normal Windows PowerShell run of `dba.exe diagnose sqlserver2022 top-sql --metric cpu_time --top 10` returned SQL Server 2022 `16.0.4305.5`, Profile `sqlserver_top_sql_shared`, Collection `COLLECTED`, Permission/Visibility/Completeness `READY/COMPLETE/COMPLETE`, `collection_scope=INSTANCE`, `metric_scope=SQL_STATEMENT`, and descending cumulative CPU Top 10. This is recorded as user-reported smoke evidence, not independently inspected raw DMV or saved output evidence. The current Codex process retried `.venv\\Scripts\\dba.exe ... --json --report` and received `CredentialUnavailable` before connection; no unlock/password input, database query, or write occurred. A no-password user-run helper now exercises requested metrics, Top 3, direct read-only DMV comparison, JSON/CLI/offline-HTML parity, and plan identities; it has not been run against the database in this context. `V091-P2-TOPSQL-SQLSERVER-001` remains `E2E_PENDING`; provide the helper's sanitized JSON for final review. Automated evidence this turn: focused Top SQL tests 41 passed; unique-temp full pytest 813 passed, 2 skipped; MyPy passed for 64 source files; script syntax/Ruff and final diff checks are recorded in Acceptance §17. No next database Collector or comprehensive-diagnosis integration started.

- SQL Server Top SQL PARTIAL-result helper analysis (2026-10-22; static only): user-reported counts were 7 CLI/HTML, 4 raw-DMV, 2 average-formula, and 1 human-CLI parity failures. Static review found localized HTML headers were not recognized by the helper; JSON and HTML are generated from the same Toolkit invocation. Human CLI is a separate snapshot and raw DMV samples now bracket both output collection and human CLI, classifying changing-cache comparisons as `INCONCLUSIVE`, not forced PASS or arbitrary-tolerance match. Average validation now joins complete statement/plan identity and uses the SQL decimal scale/formula; permission probing now matches Registry `HAS_PERMS_BY_NAME(NULL,NULL,...)` semantics and preserves NULL as unknown. Only the acceptance helper/tests changed for this finding; no Collector/Registry/Product bug is established by available aggregate output. Focused tests: 26 passed; Ruff, MyPy (`tests` and `dba`), and `git diff --check` passed. No DB connection/query/permission/workload was made. Task remains `E2E_PENDING`; awaiting rerun's sanitized per-metric JSON to distinguish stable mismatch from DMV race.

- Follow-up to latest SQL Server Top SQL PARTIAL (2026-10-22; static/automated): the remaining HTML parity issue is now identified as the helper comparing full JSON SQL identity against the HTML's intended bounded SQL-identity display projection (per-field 100-character cap); HTML does not render plan identity, which remains validated in JSON. The helper mirrors the UI projection and reports specific parser/row/identity/value failure reasons; no Presenter defect is evidenced. Average ranking values use decimal(38,4), distinct from the raw DMV division precision; those are now checked separately with exact arithmetic and no tolerance. Counter reset detection excludes derived averages; declining averages are tagged `NORMAL_AVERAGE_CHANGE`, while only cumulative counter decreases are reset candidates. Human CLI cross-snapshot parity remains explicitly `INCONCLUSIVE` if both outputs match their own adjacent DMV samples but cache values changed. Focused tests 33 passed; full pytest 846 passed, 2 skipped; Ruff, MyPy (acceptance tests and 64 `dba` files), and `git diff --check` passed. No DB access or product code change. Await sanitized live rerun; task remains `E2E_PENDING`.

- Final targeted helper follow-up (2026-10-22): precise HTML failure diagnostics now distinguish parser, missing row, displayed SQL-identity, and numeric-value mismatches; the long SQL handle display cap is modeled as UI projection, while full SQL/plan identity stays a JSON contract. Average formula verifies raw division precision separately from decimal(38,4) rank values. Only true cumulative counters can signal decrease/reset; average movement is separately `NORMAL_AVERAGE_CHANGE`. Fixed-schema average checks return stable failure reasons or retain `INCONCLUSIVE` for changing cache snapshots; no error tolerance was introduced. Focused 33 tests and full suite 846 passed/2 skipped; Ruff, MyPy, and diff check pass. No DB access. Current task remains `E2E_PENDING` pending the user's sanitized helper rerun.

- Latest SQL Server Top SQL PARTIAL follow-up (2026-10-22): source and fixed-sample tests prove the seven HTML and shared CLI identity mismatches came from acceptance helper shape loss. `_json_rows()` discarded `sql_identity`/`plan_identity`; expected-value code read nested identities and produced the 20-character fallback, matching the user's expected length and empty field list. The helper now preserves the nested contracts, and a fixed JSON sample reproduces the old failure then verifies expected HTML through `_top_sql_section` and CLI through `render_top_sql_human()`. Focused tests: 37 passed; full pytest 850 passed, 2 skipped; Ruff, MyPy (65 files), and `git diff --check` passed. No DB access. The average-elapsed mismatch, other remaining failed check(s) in the reported 10, and one inconclusive result are not adjudicated by this identity fix; status remains `E2E_PENDING`. Prefer existing sanitized check details before any live rerun.

Previous live-helper recovery pointer superseded by final E2E evidence in Acceptance §17 (2026-10-24): `V091-P2-TOPSQL-SQLSERVER-001` is VERIFIED for SQL Server 2022 only; do not request or repeat its completed E2E. The next collector is PostgreSQL, awaiting user approval.

## Earlier targeted E2E and parity update (2026-10-21; superseded by Acceptance §13.5)

- `V091-P1-TRIAGE-001` remains the current task; only Backlog owns its status. PostgreSQL 16 Independent Slow SQL and Oracle 26ai Root Blocker are now confirmed for the scoped lab cases; MySQL positive independence and live malformed-evidence injection remain open. See Acceptance §13.4.
- The SQL Server final-summary parity defect was fixed and verified by current working-tree A→B→C E2E. `BUG-P1-TRIAGE-CLI-FINAL-PARITY-001` is recorded as VERIFIED in Backlog. No next feature task is ready; do not start Phase 2.
- Oracle monitor grants `SELECT ON SYS.V_$LOCK` and `SELECT ON SYS.V_$LOCKED_OBJECT` were absent before the test, temporarily added only in `FREEPDB1`, then revoked; final state matched the initial state and no temporary user/session remained.
- Python subprocess text decoding in the integration wrapper is explicitly UTF-8 and has a simulated CP936/Chinese-Windows regression test. No Collector, Adapter, Registry SQL, Inventory, runtime setting, or production security policy changed.
- Current Git commit HEAD remains `469083a3cf0680ad24aaad7aa496740722e5b45a`; worktree is intentionally uncommitted. Software version remains `0.9.0`.

## Historical recovery update (superseded by Acceptance §13.3)

At source HEAD `469083a3cf0680ad24aaad7aa496740722e5b45a`, the user authorized a narrow edit to the external Oracle lab simulator. The Oracle-only driver now rejects ordinary `SYS` connections, limits its explicit SYSDBA helper to local `127.0.0.1`/`FREEPDB1`, verifies the PDB/version and existing `CHINOOK.TRACK` sample rows before provisioning, grants a disposable low-privilege actor only session plus SELECT/UPDATE on that fixture, runs the bounded transaction chain as that actor, and drops the actor only after confirming no sessions remain. A user-provided existing password/config file was not changed or copied. Four credential-free Mock tests, static AST parsing, the relevant Toolkit suite (61 passed), and `git diff --check` pass. Oracle 1521 was closed and Docker Desktop/Engine unavailable; no database connection or SQL ran. TRIAGE-001 remains E2E_PENDING; resume live four-database checks only after the existing lab is restored and the separate Oracle monitor credential can be resolved safely.

## Historical task attempt before lab port recovery (superseded by Acceptance §13.3)

At HEAD `469083a3cf0680ad24aaad7aa496740722e5b45a`, the shared CLI Presenter now prints the existing triage status, permission readiness, data visibility, and bounded uncertainty reasons. `tests/test_performance_triage.py` passed 14 tests, full pytest passed 765 with 2 skipped, Ruff passed, and MyPy passed for 60 source files. The Bug is verified by automated presentation regressions; parent task status remains `E2E_PENDING` in Backlog.

No database connection or workload was made. Read-only checks found the `desktop-linux` Docker API unavailable, Docker Desktop not running, and the approved local ports 1433/5432/3306/1521 closed. Windows Credential Manager returned READY for the existing SQL Server, PostgreSQL, and MySQL monitor aliases; no Oracle monitor alias was identified. The Encrypted Local Store was not unlocked or modified. Static review confirmed the external Oracle simulator uses the configured `SYS` identity for ordinary driver connections and has no separate actor credential; its Oracle workload/schema adaptation is not yet applied. PostgreSQL/MySQL independent compute-query samples, real UNKNOWN/PARTIAL database evidence, and SQL Server current-HEAD Presenter E2E regression remain pending. No Phase 2 work is authorized or started.

### Credential stabilization experiment — 2026-10-29

Disposable isolated IPC and a test-only SQLite encrypted-payload transaction prototype passed 59 focused tests, with one Windows-inapplicable POSIX permission test skipped. Evidence and compatibility proposal: docs/design/credential-sqlite-transaction-prototype.md; Acceptance records the scoped run. This does not implement a production SAVE provider or migrate any user Store. RC remains blocked pending an approved implementation/migration and full security/regression gates. Existing task statuses and Memory Grant/WAL deferred acceptance remain unchanged.

### SQLite integration verification — 2026-10-30

Current credential stabilization work uses existing CRED-MAINT-001 (IN_PROGRESS in Backlog). The opt-in Windows SQLite Provider, bound protocol-2 Session routing and explicit authenticated/quarantined migration tool are implemented and tested only against temporary Stores. Final normal-Windows full pytest: 1157 passed, 2 skipped, 0 failed; Ruff, strict MyPy (74 sources), validate (122 SQL), diff check and scoped scanner gates passed. Acceptance and docs/VERIFICATION_V0_9_1_INTEGRATION.md record exact evidence, skips and scan coverage. No real user Store or database E2E was used. The legacy write-path risk remains, so RC stays blocked pending its release-policy decision and review of unverified safety boundaries. Memory Grant/WAL deferred items are unchanged. Next authorized development is not inferred from these results.

### Credential SQLite release-policy stabilization — 2026-10-30 (supersedes prior credential status above)

Backlog task `CRED-MAINT-001` remains `IN_PROGRESS`. Old JSON Encrypted Provider mutation is rejected at Provider, Session-server and CLI boundaries; SQLite remains explicit opt-in and is not selected by `auto`. Migration remains a verified copy only and never changes the selected Provider. SQLite DELETE journal plus per-connection `synchronous=EXTRA` is implemented; ordinary process-crash recovery is covered, while physical power loss and underlying storage guarantees remain unverified.

Final credential/IPC focused regression: **165 passed, 1 skipped**. Windows-host automated full pytest: **1175 passed, 2 skipped, 0 failed**; skips are POSIX permission-bit behavior unavailable on Windows and the opt-in real database system test (not enabled). Ruff, strict MyPy (74 source files), `dba validate` (4 configured instances, 122 SQL scripts), `git diff --check` and Secret Scanner gates passed. The indexed scanner checks the Git index; a separate supplemental scan checked 21 credential implementation, test, security and status files in the worktree and found no findings. This does not claim every unrelated untracked file was scanned.

All credential tests used disposable Stores and isolated IPC; no real user Store, `new-alias`, database or database credential was opened, migrated, changed or tested. No database E2E, commit or push occurred. The work is eligible for **SQLite-scoped RC acceptance review only**; this is not V0.9.1 production approval. Same-user malicious file/process access, parent-directory replacement, authenticated rollback, downgrade to an older writable Toolkit, power loss, storage-sync failure, network filesystems and non-Windows SQLite remain unverified or unsupported. SQL Server Memory Grant and PostgreSQL WAL deferred acceptance records are unchanged. Stop for the user’s RC decision; do not infer another development task.

### SQLite-scoped RC review — 2026-10-30

RC audit used only disposable legacy JSON/SQLite Stores and isolated Session IPC. No real user Store, `new-alias`, local high-privilege test configuration or database was accessed. Legacy write protection, explicit SQLite-only selection, no automatic provider switch, same alias across separate Stores, migration validation/failure, post-migration explicit SQLite reads, destination overwrite refusal, and actual Windows ACL checks for the parent/main/journal paths are covered by targeted tests. Credential/IPC RC tests: **152 passed, 1 skipped**.

Current-tree Windows offline full pytest: **1181 passed, 2 skipped, 0 failed** in 50.66 seconds after redirecting TEMP/TMP to `.tmp/pytest-temp-rc`; the first run hit sandbox Temp cleanup WinError 5 and was rerun successfully. The skips are POSIX permission bits unavailable on Windows and the opt-in real database system test, which was not enabled. This does not constitute DB E2E. Earlier authorized Windows-host full regression after product integration remains 1175 passed / 2 skipped.

Ruff, strict MyPy (74 source files), `dba validate` (4 instances/122 SQL scripts), `git diff --check`, indexed Secret Scanner, and a 21-file supplemental worktree scan all passed. No scanner exception was broadened. Four database diagnostic evidence was reviewed, not rerun; SQLite credential to live-DB integration remains unverified because no authorized disposable monitor credentials were available. Existing Memory Grant and WAL real-E2E deferrals remain unchanged.

No confirmed P0/P1 product defect remains in the approved RC scope. A **conditional close recommendation** for `CRED-MAINT-001` is recorded in Acceptance §30. Backlog remains `IN_PROGRESS` pending the user’s final acceptance decision. Explicit manual use of a stale legacy source remains an operator risk after SQLite writes; there is no automatic rollback, and operators must reconcile both Stores. Next step: user final decision on this conditional RC close; do not start another feature or mark the task DONE before approval.
### CRED-MAINT-001 formal conditional closure — 2026-10-30

User approval received: Backlog status is `DONE`, limited to the Windows-local, explicitly selected SQLite Provider and authenticated read-only legacy JSON compatibility. No real user Store migration or provider switch is approved; SQLite-to-live-database credential integration remains unverified. Acceptance §31 records the decision and retained threat limits. The Memory Grant and PostgreSQL WAL deferred acceptance lists and Roadmap ordering are unchanged.

No next task has been started. Await the user's selection from the existing Backlog; production release remains a separate decision.
### LAB-CREDENTIAL-OUTPUT-001 intake — 2026-10-31

Set the task pointer to LAB-CREDENTIAL-OUTPUT-001; Backlog is IN_PROGRESS. Static review found generic redaction and Secret Scanner/credential-CLI tests, but no local Python-config consumer, schema or allowlist reader. No real configuration or credentials were accessed. Implementation is waiting for a synthetic structural schema and consumer contract so fields are not guessed. Acceptance §32 records scope and exact limitation. No source/tests, DB, Docker or Credential Store were changed; INVENTORY-CONNECTION-001 has not started.

### LAB-CREDENTIAL-OUTPUT-001 implementation update — 2026-10-31

Added `dba/lab_config.py`: fixed four-engine AST allowlist, static-literal-only parser, sanitized structured errors, ordinary non-secret `LabDatabaseConfig`, and a dedicated redacted `Secret`/connection callback path. Public fields and the connection secret are read from one parsed snapshot. Adapted the authorized external `incident_lab.py` and `oracle_lab.py` paths; neither imports the local config module. No source config value was read, executed, copied or modified in this implementation turn.

Synthetic validation: **38 targeted pytest passed** across the lab-config and repository-safety tests. Synthetic CLI/connection-callback and Oracle driver-argument smoke checks passed without database access. Ruff passed for the new package/test files and import/unused-import checks passed for the two external consumers; strict MyPy passed for all 75 `dba` sources. The task remains `IN_PROGRESS` pending user acceptance and final gates. No database, Docker, Credential Store, Inventory or real configuration was accessed.


### LAB-CREDENTIAL-OUTPUT-001 final validation — 2026-10-31

Final targeted project tests: **39 passed** (`tests/test_lab_config.py`, `tests/test_repository_safety.py`). External consumer Fake Driver tests: **14 passed** for MySQL, PostgreSQL, SQL Server, Oracle regular connection, Oracle SYSDBA, and Oracle disposable-actor DDL error handling. Tests use only synthetic temporary Python configuration and Fake Drivers. Exact consumer review found only the four approved lab scripts consuming the config; no additional `local_config` import or direct `DATABASES` consumer was found. Production `Secret.reveal_for_connection()` is called only from `connect_with_lab_secret`; other occurrences are tests.

Windows-local project full pytest: **1203 passed, 2 skipped, 0 failed** (1205 collected). Skips are the existing POSIX permission-bit test not applicable on Windows and the opt-in database system test not enabled. Main repository Ruff passed. Strict MyPy passed for 75 `dba` files. `dba validate` passed (4 instances, 122 SQL scripts). External consumer `I,F401` Ruff passed; full Ruff on the four external scripts still reports 15 pre-existing E701 compact-statement findings, with no unrelated formatting changes.

Official Secret Scanner: **PASS**, Git-index paths/content only. Supplemental scanner: **0 findings in 10 named task files** (new reader/test, project rules, Backlog/Acceptance/Progress, and four external consumer/test files). It did not scan unrelated untracked worktree files or the real `local_config.py`. `git diff --check`: **PASS**, with Git's existing LF-to-CRLF advisory notices.

The lab scripts have no JSON/HTML report generation path. Public configuration JSON serialization and HTML-escaped projection are tested; these are not claimed as full report integration. A nested expected-failure pytest run confirmed the generic driver error does not emit the synthetic secret. Oracle normal/SYSDBA driver errors, DDL errors containing generated temporary credentials, stdout/stderr/logging and formatted traceback are covered by synthetic checks; sanitized exceptions no longer retain raw driver/parser exceptions in `__context__`.

No database, Docker, Credential Store, Inventory, real `local_config.py` value, or real credential was accessed. Version remains `0.9.0`; no commit/push or subsequent task. Backlog remains `IN_PROGRESS` pending formal user acceptance.

### LAB-CREDENTIAL-OUTPUT-001 formal conditional closure — 2026-10-31

The user formally approved conditional closure. Backlog status is `DONE`; the approval and acceptance boundary are recorded in Acceptance §35. The task used synthetic configuration and Fake Drivers only; it does not claim real database connection E2E. The external lab scripts have no JSON/HTML report-generation path (`NOT_APPLICABLE`). The real `local_config.py` was not read, executed, copied, modified, or scanned. Secret Scanner coverage was Git Index plus exactly the 10 named worktree files recorded in Acceptance §34; unrelated files are not covered by that supplemental scan. The 15 pre-existing external-script Ruff E701 findings remain untouched. Roadmap phase/order is unchanged. `INVENTORY-CONNECTION-001` is next by Backlog order but has not started and requires separate approval. No tests or external systems were rerun for this documentation-only status update; no commit or push occurred.

### Oracle Slow Collector error-preservation regression — 2026-11-06

Added a report-context snapshot before Oracle Slow Collector execution so the normal and staged paths can render a report after a failed Collector closes the adapter. Four Fake Driver regressions cover required/optional failures in both paths and verify the original `QueryDenied` and `ORA-01031` details survive; the targeted Oracle/report suite passed **157 tests**. Ruff and strict MyPy passed, as did `git diff --check`. Evidence is `ISOLATED_OFFLINE_TEST` only; no database or credentials were accessed. `V091-P2-TOPSQL-INTEGRATION-001` remains `BLOCKED` in Backlog pending authorized Windows real E2E.

### V091-P5-WORKBENCH-001 — inline interaction regression checkpoint — 2026-11-06

Added `tests/test_slow_report_interactions.py`, which executes the actual inline script from `dba/reporting/templates/slow_report.html` with Node's built-in VM and a minimal synthetic DOM. It covers session search/no-results, expand/collapse state, temporary full expansion for print and restoration afterward, and clipboard fallback text-only behavior. This adds no Python or browser dependency and changes no product template behavior.

`ISOLATED_OFFLINE_TEST`: the new interaction test plus `tests/test_html_reports.py` passed **50 tests**. Ruff passed for the new test; strict MyPy passed for all 78 `dba` sources and the new test; `git diff --check` passed with existing LF-to-CRLF advisories. The first pytest invocation failed during setup because the sandbox-managed Windows Temp path was inaccessible; rerunning with `.tmp/pytest-temp-p5-workbench-20261106` passed. A managed-browser attempt to inspect the template at 320px/414px was blocked by local-file access policy (`ERR_BLOCKED_BY_ADMINISTRATOR`), so no narrow-width visual result is claimed. No database, Docker, Credential Session, Inventory, Credential Store, or credential was accessed. Backlog status remains `IN_PROGRESS`; review Acceptance §55 before further P5 work.

### Root-cause and resource-attribution planning supplement — 2026-11-07

A documentation-only planning update is recorded in Roadmap Phase 2/3/5, Backlog, and docs/design/performance-triage-and-sql-analysis-v0.9.1.md §18. V091-P2-ROOT-CAUSE-DESIGN-001 is VERIFIED for static design/document scope; V091-P2-RESOURCE-CONTEXT-CONTRACT-001 remains BACKLOG and requires separate authorization before implementation. No Collector, Registry SQL, Adapter, Profile, permission, database, Credential Store, Inventory, host probe, test workload, or telemetry was changed or accessed. The canonical Top SQL integration state remains BLOCKED; the current PORTABLE-UPDATE-001 pointer and Phase 5 workbench status are unchanged.

### V091-P2-TOPSQL-INTEGRATION-001 formal closure — 2026-11-08

The user accepted the integration task as `DONE` based on the SQL Server 2022 Docker E2E report in Acceptance §63. Evidence is limited to version `16.0.4305.5`, asset `sqlserver2022`, and `environment=test`; other server versions and databases are not promoted. The 121 offline regression tests, Ruff, and Strict MyPy remain separate evidence. No manual HTML visual inspection was performed. `PORTABLE-UPDATE-001` remains `E2E_PENDING`; `V091-P5-WORKBENCH-001` remains `IN_PROGRESS`. No other task status changed and no new task was started.

### V091-P5-WORKBENCH-001 — Slow current-request presentation checkpoint — 2026-11-08

The shared Slow report now presents every bounded active request as its own HTML record, grouping current statement SQL, exact session source, and request-level runtime/wait/block data. SQL Server active statement extraction uses DMV byte offsets and preserves the batch text and native fields in JSON. Session-source enrichment uses only a unique exact `session_id` match. No database Collector outside SQL Server was changed; no historical Top SQL or diagnostic conclusion logic was changed.

`ISOLATED_OFFLINE_TEST`: 221 focused tests passed. Targeted Ruff and Strict MyPy for 78 `dba` source files passed. Full pytest reported 1346 passed, 3 skipped, and 9 failures in existing Top SQL HTML identity presentation tests. Real E2E is `NOT_EXECUTED`: the PowerShell process ran from the Codex-managed runtime and did not pass the authorized Windows host gate. No database, Docker, Inventory, Credential Store, or credential was accessed. The P5 status remains `IN_PROGRESS`; four-database real reports/parity remain pending.


### P5 report optimization offline checkpoint — 2026-11-19

Acceptance §126 records 44 new regressions, 483 focused passes and the final
2222-pass / 3-skip full run, plus Ruff, Strict MyPy (89 sources), Registry and
example validation. Retain the one earlier concurrent SQLite-store child failure
and its passing isolated/full reruns; exact intermittent cause remains unknown.
No safety check was changed. The prior lock/Adapter/SQL/acceptance baseline was
preserved. Await review; new report real E2E is pending and no Git publication
or database action occurred. P5 remains governed by the existing Backlog row.


### Sleeping transaction root and rollback release — 2026-11-20

Acceptance section 130 records the authorized Windows Desktop real run with
master/dba_monitor and the existing sa ProductCategory fixture. The root was
client-idle (no WAITFOR), transaction identity was uniquely confirmed, and both
owners rolled back normally. Existing snapshot and D verification passed;
395 scoped offline regressions, Ruff, Strict MyPy (89 files), Registry validate
and diff checks passed. A cleanup observer reused SPID 51; the original failing
coordinator record is preserved and full-identity follow-up proves no residual
fixture session/transaction/lock. No product change or full pytest rerun.
All state authority stays in Backlog. This completes only the Sleeping subcase,
not the entire mixed-blocking scenario or P5. Stop for human review.


### D snapshot HTML handoff — 2026-11-20

Acceptance section 131 documents the presentation mapping defects and scoped
fixes. Main overview candidates come only from existing priority_candidates;
complete HEALTHY is worded as current-snapshot activity, with no domain status
or diagnosis rule change. D and blocked source snapshots replay into independent
HTML with unchanged JSON, unique IDs and valid session-detail targets. Historical
856 report hashes match. Focused 183 and full 2255 tests passed (3 skips), as did
Ruff, Strict MyPy (89 files), Registry and diff checks. Browser human review is
pending. Section 130 VERIFIED evidence and its SPID reuse/coordinator failure
remain intact. No database connection, credential access, Git publication or
next-task execution. Parent state remains governed by Backlog.


### External Chromium record and fresh Baseline failure — 2026-11-20

Section 132 separates user-provided external Chromium review from Windows local
Chrome and real database evidence. Core browser interactions passed; repeated
severity wording remains an existing UI note. Original validation/quality flags
stay unchanged. Windows Desktop 5.1.26100.9818 and project Python were verified;
the existing sqlserver2022 test/master/dba_monitor Preflight was READY. Only one
no-load Baseline ran. Complete JSON/HTML were saved, but the embedded comparator
still expects the old HEALTHY wording and exited 1. No verification.json exists.
The formal Baseline remains FAILED and must pass before advancing. No source,
permission, configuration or workload changes, no later scenarios or Git writes.
Await review of the minimal comparator-contract correction; Backlog remains the
state authority and Sleeping/rollback evidence remains VERIFIED.


### Minimal comparator correction and formal Baseline pass — 2026-11-20

Acceptance section 133 completes the section 114 gate: 149 focused tests,
PowerShell syntax, full offline replay, then READY Preflight and one genuine
no-load Baseline with PASSED verification.json. COMPLETE and BEST_EFFORT are
kept distinct. JSON/HTML/verification identities, paths and single-invocation
time provenance match. Script status mapping and tests alone changed; all
product/permission/configuration behavior and failed history remain intact.
Await human review before any further P5 scenario; parent state stays in Backlog.


### Slow HTML localization handoff — 2026-11-20

Section 134 records shared configuration labels/units/provenance, advanced raw
keys, corrected visible table/detail/brand/search labels and product-only lock
resolution state translation. Native names, SQL, JSON, original metadata and
all diagnosis/configuration behavior remain intact. Final 575 focused and
2318 full tests passed (3 skipped), plus Ruff, Strict MyPy (89 files), Registry
and diff checks. Independent Baseline/blocked HTML and audit are archived;
real browser/mobile/PDF visual review is NOT_EXECUTED. Section 133 original
formal Baseline remains VERIFIED. No live database action or Git publication;
stop for human review without advancing P5.

### Windows desktop Slow report and SQL Server source-port handoff — 2026-11-21

Acceptance section 135 records the four desktop changes on the authorized dirty
workspace baseline. The offline Blocked replay gives session 51 blocking, 55
blocked and 56 idle. Windows Chrome confirmed all five filter controls, search,
the session drawers and TOP 3. Replayed JSON is byte-identical to its source.
The read-only sqlserver2022 capture resolved idle session 55 to DMV port 49804
in the raw connection, exported JSON and the HTML drawer. Windows saw port
14535 for the probe process before and after capture, so independent port
verification remains NOT_VERIFIED. Artifacts are under
`D:\DBA\DBAToolKit\reports\slow-desktop-20261121-4e677ccf`.
Sections 133 and 134 and their original artifacts are preserved. Await human review.

### Summary clipboard and Docker Desktop TCP path handoff — 2026-11-21

Section 136 records 403 focused passes and eight complete Windows Chrome
clipboard reads, including the duplicate-label correction in the Blocked replay.
The one new sqlserver2022 probe identified its own request and physical connection
through the same ODBC handle. Windows client port 14669 reached the Docker Desktop
backend, and the container socket and SQL Server independently agreed on its
peer port 39400. The new probe path is verified. The section 135 port pair and
historical verification result are preserved. Artifacts are under
`D:\DBA\DBAToolKit\reports\slow-summary-20261121-7a4f09e2`.
Await human review before further P5 work.

## V091-DISK-RECLAIM-P1-001 第二轮交接 — 2026-12-09

四库回收展示、SQL Server 文件引用、MySQL 和 PostgreSQL 排行证据已更新。Windows Docker 采样后发现的 MySQL 目录列兼容问题已修复，保留原始失败实机报告及修正后的单条复验。审核候选、定向 JUnit、实机限制与受控压缩包见 Acceptance §204。等待网页版独立审核。

## V091-DISK-RECLAIM-P1-001 最终交接 — 2026-12-09

Oracle 文件覆盖与部分汇总、SQL Server 空闲合计及四库展示收口完成。MySQL 最终候选实机前十与候选样本、PostgreSQL `pagila` 未知统计、Chrome 交互及未覆盖正例见 Acceptance §205。源码和证据已形成集中审核包，等待网页版独立审核。

## V091-DISK-RECLAIM-P1-001 发布门禁交接 — 2026-12-09

独立源码与报告复审通过。冻结候选完成一次完整 Windows 离线门禁，源码与本地锁定构建输入已封存，构建及制品验收方案随证据提交审批。原正式发布基线、旧候选和历史记录保留。实机覆盖限制见 Acceptance §205–206。

## V091-DISK-RECLAIM-P1-001 Windows x64 制品交接 — 2026-12-09

从封存输入构建 Full／Update，中文手册及版本变更说明已补齐。两条历史版本升级回滚、合成凭据解密及用户文件与 ACL 保全全部通过。制品与证据见 Acceptance §207，等待正式发布审批。

## 上一批四库 Disk-Growth 发布交接

V0.9.1 已发布为 [`dbatoolkit-0.9.1-dg-reclaim-final-66fb38198527`](https://github.com/XieZaki/dbatoolkit/releases/tag/dbatoolkit-0.9.1-dg-reclaim-final-66fb38198527)。冻结源码提交 `da9ed000ea3465847bb19c84b618cfa482d94f1c`；本记录仅补充发布文档，不变更产品。远端七项资产大小和 SHA-256 核对通过。未执行的覆盖验证见 Acceptance §208。
