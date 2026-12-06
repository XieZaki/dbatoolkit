# RC6-P0-04 Oracle 阻塞诊断审计与整改方案

2026-11-28 · RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-04 · 待人工审阅

本轮依据 Oracle Registry、适配器、Collector、分析器以及报告和分诊实现逐层核对。结论是现有实现能提供本实例的基本阻塞关系和事务线索，仍缺少**可归属到阻塞边的锁资源、贯通三种输出的当前等待时长、以及贯穿多次采样的会话与 SQL 身份**。原始图和辅助视图耦合也会让可选的锁权限缺失影响核心诊断。以下整改均待批准实施。

## 1. 能力与 Registry 字段映射

- **活动会话，已采集，部分展示。** `sql/oracle/active_sessions.sql` 从 `V$SESSION` 投影本地实例号、SID、SERIAL#、LOGON_TIME、SADDR、TADDR、SQL_ID/CHILD、PREV_SQL_ID/CHILD、STATE、EVENT、WAIT_CLASS、SECONDS_IN_WAIT、SQL_EXEC_START、LAST_CALL_ET 和阻塞指针。来源已包括 USERNAME、OSUSER、MACHINE、PROGRAM、MODULE、ACTION、CLIENT_IDENTIFIER、SERVICE_NAME、PORT、PROCESS。根对象未传递 ACTION、PORT、PROCESS，受阻者对象主要保留会话 ID、状态、事件和当前请求采样中的执行时长，中间阻塞者复用这条受阻者路径。全链路没有可用的 CON_ID 会话键。MACHINE 只按原生主机标签展示，PORT 按客户端端口展示，PROCESS 按客户端 OS 进程标识展示。单靠这些字段无法构造可信客户端 IP。
- **当前 SQL 与执行时间，已实现并有历史实机证据。** `active_requests.sql` 从 ACTIVE 用户会话以 SQL_ID、CHILD_NUMBER 关联本地 `V$SQL`，执行年龄首选 SQL_EXEC_START，缺失时回退到活动调用年龄 LAST_CALL_ET。空闲会话缺少当前执行年龄。V$SQL CPU、读数等是子游标累计，保持其原语义。`long_running.sql` 有独立 Registry 投影；Slow 的长 SQL 列表从当前请求结果按阈值派生。§154 已验证这两类 SQL 文本投影在 26ai Free 的限定样本，当前轮无需重复全局限长 A/B/C/D。
- **等待事件和时长，采集和展示均有缺口。** `active_sessions` 有 STATE 与 SECONDS_IN_WAIT，`active_requests` 有 STATE 与 EVENT，`blocking` 和 `blocking_basic` 有 EVENT、WAIT_CLASS 与 SECONDS_IN_WAIT，边缺少 STATE。所有入口缺少 WAIT_TIME_MICRO。活跃会话工作台已有 STATE 判定和两种执行时长提示，根和受阻对象另取原生 EVENT，部分路径未应用同一当前等待判定。纯主动等待的分诊也依赖 SQL 形状与 EVENT，需增加当前 STATE 校验。Oracle 阻塞边的 SECONDS_IN_WAIT 未形成统一的毫秒字段，Incident 最长锁等待及 HTML/CLI 缺少可靠同源值。
- **阻塞关系，已实现并有历史实机证据。** 两条 blocking Registry 路径依据 `V$SESSION.BLOCKING_SESSION_STATUS = 'VALID'` 投影原生等待者与阻塞者的实例和 SID，并在本实例可见时补 blocker SERIAL#。边缺少双方 LOGON_TIME 与容器身份。分析器按 `inst_id:sid` 建图，只保留每个等待者的第一个父关系，冲突进入异常记录，原始行仍可在 `details.blocking_evidence` 追查。已有传递影响去重和直接/间接/总影响计数。历史 99 条边支持基本关系，尚未证实现有实现可以完整表达竞争父关系、截断子图或跨实例锁。
- **锁资源和对象，采集层缺失。** `blocking.sql` 输出等待锁行数和本地阻塞者锁定对象数。没有为双方投影 TYPE、ID1、ID2、LMODE、REQUEST、BLOCK，无法证实两端在竞争同一原生资源。没有采集 ROW_WAIT_OBJ#、ROW_WAIT_FILE#、ROW_WAIT_BLOCK#、ROW_WAIT_ROW#，也没有目录关联。锁计数只保留为辅助证据。权限耦合已经在 §§119–120 观察到，两条视图各需独立权限。当前 profile 将 blocking 映射到 `blocking_basic`，但 `OracleAdapter.blocking_script` 默认 `blocking` 并被运行时路由采用。未找到拒绝访问后自动回落到 basic 的正式路径。
- **未提交事务，已实现且有离线验证，锁因果缺失。** `transactions.sql` 从 `V$TRANSACTION` 以 ADDR 对应 `V$SESSION.TADDR`，取 XID 三元组、START_DATE、START_TIME、USED_UBLK 和 USED_UREC。报告验证 SERIAL#、LOGON_TIME、SADDR、TADDR/ADDR、唯一事务及完整 XID 后确认关联。根对象仍可能挂出未核验事务候选的年龄、Undo 和 XID，对照 `transaction_identity_quality` 才能识别。TX 边没有与事务 XID 作独立对应，无法用事务存在本身断言持锁因果。
- **上一条 SQL，已实现，正式 P0-04 实机未执行。** `previous_sql.sql` 用 PREV_SQL_ID 与 PREV_CHILD_NUMBER 有界查询，输出缺少已选中的 child 和截断标记。根上下文按实例/SID 查找当前与上一条 SQL，再单独检查身份冲突用于人工处置门禁。关联时应先核验身份，冲突的请求和游标不得进入根证据。原有「上一条 SQL 不等于一定是持锁 SQL」应继续展示。基础视图无法为任意真实业务会话证明哪条 SQL 获取了现存锁。
- **人工处置，已有防护测试，需要扩大身份完整性输入。** 当前只有会话、事务、采集和拓扑门禁通过才构造文字参考，RAC 全局快照当前未获支持。应将关联不唯一、失配、缺失容器/实例、候选根及截断输入纳入同一抑制决定，并继续要求执行前由 DBA 重新核验。Toolkit 不执行终止参考。

SQL 和运行链路见 [Oracle Registry](../../sql/oracle)、[Oracle Adapter](../../dba/oracle.py)、[Collectors](../../dba/oracle_collectors.py)、[版本路由](../../dba/slow_profiles.py)、[Slow Analyzer](../../dba/oracle_slow.py)。

## 2. 阻塞链、锁资源和输出契约

当前链路为 Registry SQL → `OracleAdapter.execute_readonly/_run` → `oracle_collectors` / Slow 分阶段采集 → `build_slow_report` → DiagnosticReport → JSON、Presenter/HTML、Incident/CLI 及人工处置参考。适配器已提供只读保护、绑定、行和字节限制、统一截止时间以及异常连接释放。原生锁身份在投影阶段即丢失，Presenter 无法从行数补出锁资源。输出层应消费同一份经校验的等待和身份记录，避免分别计算等待时长或以当前时间重新计算历史证据。现有入口见 [报告 Presenter](../../dba/reporting/presenters.py)、[HTML Renderer](../../dba/reporting/html_renderer.py)、[Incident](../../dba/incident.py)、[CLI 展示](../../dba/presentation.py)。

拟保留两层证据。基础边来自原生阻塞指针，保留采集时间、两个端点和解析状态。可选锁模块只针对已经观察到的本地等待者和阻塞者，独立保留每条锁记录与采样边界。核验端点及资源后才把锁记录挂到边上。原生边存在但锁证据缺失、权限不足、截断或跨采样矛盾时，按实际原因展示部分证据。唯一会话与原生锁记录独立计数。已知远端 INST_ID/SID 保留为原生线索，当前本地快照不能证实远端身份或完整图。

- **当前等待**只在 STATE=WAITING 时使用 EVENT、WAIT_CLASS 与非负 WAIT_TIME_MICRO。微秒按已确定的单位换算，若使用 SECONDS_IN_WAIT 回退则标记低精度。非 WAITING 的原生值只能作最近等待上下文。状态、起点或身份不足时保留缺失原因。用 SEQ# 和采集时间辅助识别等待是否已经变化。仅时间和边身份可以关联且属于锁等待时才进入最长锁等待。执行年龄、活动调用年龄、事务年龄各有独立字段。V$LOCK.CTIME 表示当前模式的持续时间，不用于等待时长。[V$SESSION 12.2](https://docs.oracle.com/en/database/oracle/oracle-database/12.2/refrn/V-SESSION.html) · [V$LOCK 12.2](https://docs.oracle.com/en/database/oracle/oracle-database/12.2/refrn/V-LOCK.html)
- **TX/TM 候选匹配**按同一数据库及适用容器可见域核对 TYPE、ID1、ID2，核对等待端 REQUEST、对端 LMODE、模式冲突及发生转换的情况。BLOCK 为线索，多实例下需要足够的跨实例证据。双方会话以 INST_ID/SID/SERIAL#/LOGON_TIME 及适用的 CON_ID 校验。事务关联保持 TADDR/ADDR 和 XID 独立校验。TX ID1/ID2 与 XID 的解码只在版本文档和隔离夹具证实后启用。对同一边保留不同锁资源。当前方案以证据不足降级为默认而非仅凭 SID 或锁类型认定持有关系。[V$LOCK_TYPE](https://docs.oracle.com/en/database/oracle/oracle-database/12.2/refrn/V-LOCK_TYPE.html) · [V$TRANSACTION](https://docs.oracle.com/en/database/oracle/oracle-database/12.2/refrn/V-TRANSACTION.html)
- **对象解析**仅接受正在等待且 ROW_WAIT_* 有效的行等待证据，完整核对容器、对象 ID 类型与分区。TX 也可能涉及唯一键或索引相关竞争，单凭 TX 不能推断表和行。TM 锁对象按类型特定证据处理。V$LOCKED_OBJECT 保留为经会话/事务核验的 DML 对象上下文。目录解析优先使用当前容器可见的 ALL_OBJECTS，无法确定是对象变化还是不可见时保留原生 ID 和不确定性。保留原生文件、块、行槽证据的前提是等待有效，不从不完整字段构造 ROWID 或业务键。[Oracle 等待事件参考](https://docs.oracle.com/en/database/oracle/oracle-database/26/refrn/descriptions-of-wait-events.html) · [V$LOCKED_OBJECT](https://docs.oracle.com/en/database/oracle/oracle-database/12.2/refrn/V-LOCKED_OBJECT.html) · [ALL_OBJECTS](https://docs.oracle.com/en/database/oracle/oracle-database/12.2/refrn/ALL_OBJECTS.html)
- **会话来源与 SQL 上下文**统一使用已验证端点记录，活动、根、中间和等待者均可下钻查看。按实例/容器、会话生命周期、SQL_ID 和 child 核对游标。缺失可区分未执行、模块失败、文本不可见、无上一游标及截断，无法细分时保留未知。正常页面以有值字段为主，缺失原因留在详情与 JSON。图只展示拓扑和计数，详情集中展示来源、锁和事务，SQL 正文及复制内容沿用有界文本和脱敏。
- **人工处置**依据与 JSON、CLI 和 HTML 相同的证据。必需身份、当前事务及根可靠性不足时只提供只读复核建议。即使允许显示终止参考，也必须提示 DBA 从最新原生视图重新核验目标会话及事务、确认业务影响和回滚风险。

## 3. 11gR2、12.2 SE2、26ai 范围

11gR2 文档已列出 STATE、WAIT_TIME_MICRO、SQL_EXEC_START、PREV_CHILD_NUMBER 和 PORT。SQL 兼容路由须将非 CDB 路径与适用 CON_ID 的路径隔离，防止在 11gR2 引用容器字段或使用 12c 行限制语法。当前默认 python-oracledb Thin 接入下限为 12.1，项目存在 11gR2 SQL 路由并不构成可部署的 11gR2 诊断支持。实际验证须另有显式配置的 Thick 路径、兼容 OCI（例如 Oracle Client 19）和授权的 11.2.0.4 靶机，确认驱动、超时和资源清理后方可声明。12.2 SE2 在驱动的版本范围内，仍需核实具体补丁、认证和 CDB/非 CDB 可见性。两者本轮实机均为 NOT_EXECUTED。[V$SESSION 11gR2](https://docs.oracle.com/cd/E11882_01/server.112/e40402/dynviews_3016.htm) · [python-oracledb 3.4.2 版本互操作](https://python-oracledb.readthedocs.io/en/v3.4.2/user_guide/installation.html)

默认诊断只使用普通动态性能视图和必要目录。Oracle 12.2 SE2 的许可证范围不包含 Diagnostics Pack 和 Tuning Pack。默认 SQL 禁止使用 AWR、ASH、Real-Time SQL Monitoring 及其相关视图、报告或 API。26ai Free 的历史样本不替代 12.2 SE2、11gR2、RAC 或跨容器验收。[Oracle 12.2 许可说明](https://docs.oracle.com/en/database/oracle/oracle-database/12.2/dblic/Licensing-Information.html)

## 4. 权限、性能及执行风险

核心阻塞图建议用 V$SESSION 基础模块。V$LOCK 作为原生资源采集的独立只读依赖，V$LOCKED_OBJECT 为辅助上下文，目录解析可选。既有最低权限及授权/验证/撤销说明见 [数据库权限](../DATABASE_PERMISSIONS.md)。避免权限提升和泛化目录角色。ORA-00942 以脱敏原生错误保留，只有另有证据时才具体归因为授权。任何新增权限应先确认精确视图和容器，再按项目规则申请；本轮无权限变更。

锁和目录按已观察的端点与候选资源过滤，在 SQL 与 Adapter 保持有界行、结果字节和 SQL 文本投影。现有两个 blocking 脚本各为 1000 行、10 秒，新增步骤需在既有限制内编排，避免逐 SID 查询、全库目录扫描、重复拉取 SQL 或额外跨实例视图。顺序采样期间阻塞解除、SID 复用、游标更换、事务结束均可能让证据不再可配对。发生截断或冲突时保留已观察事实及作用域，输出候选根和已观察影响数。可选模块失败只影响自身及下游，状态未知的连接按现有规则丢弃。

## 5. 拟修改文件及分步实施

1. **原生采集。** 修改 `sql/oracle/active_sessions.sql`、`active_requests.sql`、`blocking_basic.sql`、`transactions.sql`、`previous_sql.sql` 与对应 Registry 元数据，补齐等待、会话端点和游标身份。审阅 `long_running.sql` 的共用投影契约。让 `blocking.sql` 的原生锁逻辑独立于基础边，按版本需要增加有界锁明细或目录投影。修改 `dba/slow_profiles.py`、`dba/oracle_collectors.py` 编排独立状态。`dba/oracle.py` 只在需要修正脚本路由或绑定时改动，沿用 Adapter 安全契约。
2. **Oracle 分析与数据契约。** 修改 `dba/oracle_slow.py`，先校验会话、锁、事务及游标，生成可追溯的原生事实、等待时长、候选根和缺失理由。现有 DiagnosticReport 优先承载。更新 `dba/incident.py` 中必要的 Oracle 同源取值，手工处置复用既有门禁逻辑。
3. **最小报告落地。** 修改 `dba/reporting/presenters.py`、`html_renderer.py` 和 `dba/presentation.py` 的 Oracle 路径。复用现有树及折叠模式，突出根、默认少量直接子节点，其余按层级折叠。拓扑区只保留关系和计数，详情集中放锁、来源、事务和当前/上一条 SQL。若现有接口无法无损显示多个父关系，先保留完整原生证据和独立父关系详情，并交给 P0-05 统一建模。
4. **验证和证据。** 完成定向与全仓离线门禁，回放两组历史报告，再在批准的 26ai Free 实验室做最小实机验收。用 `tests/integration/run_oracle_verification.ps1`、`verify_oracle.py` 作环境和凭据处理参考，专项夹具另审。若未来确需新增权限，相关说明更新 `docs/DATABASE_PERMISSIONS.md`，授权、实际执行和复验分开记录。

P0-04 交付 Oracle 原生事实及最小消费路径。P0-05 负责跨库多父、去重、环、候选根和图完整性语义。P0-06 负责跨库阻塞总览、树与详情交互、只读核查及人工处置参考的一致呈现。两个共享阶段都须保留 Oracle 原生锁与等待语义。

## 6. 拟增改测试及实机验收

- `tests/test_oracle.py` 和 Oracle 阻塞专项测试覆盖 11gR2 SQL 禁用容器字段、12.2+ 非 CDB/PDB、同 SID 跨实例或容器、SID 复用、SQL child 不一致、XID/地址冲突、锁模式转换及多条锁记录。覆盖 TX 等待未知对象、TM 可确认对象、对象变化、目录不可见、边出现后锁解除。验证辅助权限不足、SQL 失败、超时、截断、异常连接丢弃及后续独立采集。
- `tests/test_slow.py`、`tests/test_rc4_workbench_evidence.py`、`tests/test_html_reports.py` 覆盖 WAITING/最近等待/未知、主动 Sleep 及历史同名事件、微秒换算和低精度回退、执行/调用/锁等待/事务年龄区分。核对根与中间及等待者来源、折叠详情、去重计数、部分图、JSON/HTML/CLI 与复制字段一致性、人工参考抑制、文本限长及转义。用 RC5 的 Oracle 历史样本确认基本图仍为 99/0/99，缺失原生锁详情按证据降级。§154 样本仅回放其已有 SQL 文本范围。
- **26ai Free 实机计划，NOT_EXECUTED。** 在已授权 Windows 主机验证目标资产、实例/PDB/容器、正式 CredentialResolver、Oracle 驱动和既有最小权限 `dba_monitor`。独立实验室负载账号仅操作预审隔离夹具。先以两个会话验证 TX 等待及空闲未提交根，核对双方锁身份、XID、源客户端、等待与事务时间、可用对象及最近 SQL。另用有界 TM 冲突验证资源类型与对象语义。如已授权并能安全复用同一夹具，再以第三会话检查单链的直接、间接和总影响。样本不足时保留实际未覆盖范围。每场用正式同次 JSON、HTML、CLI、原生有限投影及清理记录作对照，独立检查测试会话、请求、事务和资源锁已自然释放。测试连接在 finally 路径回滚并关闭，异常清理时停止。无自动终止、权限更改或配置变更。12.2 SE2 与 11gR2 独立验收，RAC/跨容器实机没有证据。

## 7. 本轮证据

- [Acceptance](../roadmap/DBA_TOOLKIT_V0.9.1_ACCEPTANCE.md) §154 的 21 份受控文件逐项通过 SHA-256 和大小核对。Oracle Free 26ai（23.26.3.0.0）、FREEPDB1、CON_ID 3、Thin 3.4.2 的历史样本涵盖限定的当前与长运行查询文本。独立原生 1000 字符硬边界仍为 INCONCLUSIVE，根阻塞者上一条 SQL 仍为 NOT_EXECUTED。位置见 `V0.9.1/P5/manifest.json`，摘要 `b120a59f0b0c3bc03424219d666a91dbeb05daee6203ebe18561631720060731`，按 source 筛选 `p5-oracle-global-text-resumed-20261124-f1d576e1`。
- P0-01 的 RC5 Oracle JSON 和 HTML 两份受控原件通过大小和 SHA-256 核对。JSON 有 99 条原生阻塞边，根 SID 177 的直接、间接、总影响为 99/0/99。没有取得原生锁明细或同次独立锁清理证明。位置见 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261126-p0-01/manifest.json`，摘要 `c92a4191ffedd634799184470538f15b92d0107c0f9290de1bc5576db0024260`，按 `oraclefree_slow_20261126_214735` 筛选。
- ISOLATED_OFFLINE_TEST。四个定向测试文件共 255 passed。首次用沙箱默认系统临时目录时 254 passed、1 failed，失败发生于报告文件名用例调用 `Path.touch()`。同一代码和断言改用工作区内独立 `--basetemp` 全部通过。Registry 校验通过，122 个 SQL 脚本。未执行全仓测试和实时连接。
- 本轮按当前工作区审阅，Git 基准 `622cc199468f957fec8da9f12c3aaf251fbe101c` 加既有改动。历史采集保留各自的代码与时间归属。本轮审计无产品变更。受控清单和范围见 §164 及 [归档指南](../EVIDENCE_ARCHIVE.md)。

