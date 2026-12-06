# RC6-P0-05 四库共享阻塞关系模型

## 报告契约

四库 Slow 分析器在 `details.shared_blocking_graph` 增加版本化结构。引擎提供原生采集证据。新报告的可信关系、根节点和影响量使用共享图，JSON 旧字段从共享结果投影。历史报告缺少共享字段时，报告层继续使用旧入口。

- `capture_id` 标识一次建模，`engine`、`instance_id`、源查询和采集时间标识观察范围。节点 ID 组合采样、资产和原生会话键。Oracle 键包含原生 `INST_ID:SID`，同 SID 可出现在不同 RAC 成员。SQL Server、MySQL 和 PostgreSQL 的会话 ID 只在当前模型内使用。
- `nodes` 保留会话原生键、生命周期身份、数据库、状态、等待及解析状态。会话原文仍在 `details.sessions` 或 SQL Server `details.all_sessions`，节点携带证据路径和原生键。缺失或冲突节点保留标识和状态，省略无法确认的会话值。SQL Server 对请求、精确连接和会话登录生命周期不一致的复用迹象隔离。MySQL 复用线程与事务核验。PostgreSQL 复用 PID、backend_start 和 datid 核验。Oracle 使用实例号、SID、SERIAL# 和 LOGON_TIME，并保留跨采样冲突。
- `edges` 关系方向为持有者/原生阻塞者 → 等待者。每对节点只生成一条关系边。每条边引用 `native_edges` 的零基序号。原生记录保留顺序、重复记录、资源、请求或等待详情，以及无法入图的记录。Oracle 额外保留可选锁采样原件；直接阻塞与最终阻塞线索独立。PostgreSQL PID 0 和 SQL Server 特殊负值保留原意，不生成用户会话节点。
- `completeness` 区分 COMPLETE、PARTIAL、FAILED 和 UNKNOWN。截断、失败原因、无法解析节点、环和证据限制有各自字段。图标记以本轮观测为限，支持保留独立可用的原生锁证据和基础关系。

## 算法和消费者

`dba/blocking.py` 用邻接集合去重会话关系。迭代遍历计算可达下游。直接数为不同直接子节点数，间接数为总可达集合减去直接集合，总数排除节点自身。不同父节点各自的影响量可以包含同一等待者，合计时应对会话去重。

拓扑排序留下循环和受循环影响的下游。迭代强连通分量算法定位实际循环节点及相关边。循环组件没有强制根。未采到上游时，证据不完整的观察根标记为 `ROOT_CANDIDATE`；有原生未解析上游线索的节点不作为共享图的根。完整样本的 `OBSERVED_ROOT` 只表示观测拓扑中的根。人工终止参考只对核心共享图完整、根为 OBSERVED_ROOT 且通过引擎特定身份与事务门禁的会话开放。候选根、核心身份缺失或冲突、截断均保留只读复核建议。可选锁资源查询失败单独记录。

Incident、HTML、CLI 和 JSON 兼容投影使用共享拓扑及影响量。未核验的原生边作为独立证据保留。对 PostgreSQL 和 MySQL 先比较双方可见的身份字段，有明确冲突时优先标记冲突。只有双方可见字段均无冲突时，才根据所需字段判定身份是否完整。各 Slow 入口核对 CollectorResult.database_id；其他资产的采集结果隔离并记录来源错误。可选证据同样接受来源检查。Oracle 兼容图保留旧单值父字段，并明确导出完整直接父列表；多父时受阻会话不选任意一个作为唯一直接阻塞者。

## FIX3 身份与计数投影

- SQL Server 先核对请求起点和已采会话登录时间。精确 connection_id 命中连接样本时，还核对原生 SID 与 session_login_time。冲突保留原生请求和原生阻塞标记，不回填旧会话来源或输出确认归因。请求与会话的生命周期无法确认时，SQL 和原生阻塞观察保留待核验。
- MySQL 根当前 SQL 优先使用已核验会话。补充请求必须同时匹配 PROCESSLIST_ID 和 THREAD_ID。Sleep 根当前 SQL 为空。已核验历史 SQL 作为会话上下文单列。
- Oracle 基础边必须有原生双方实例、SID、SERIAL# 与 LOGON_TIME，且与会话样本相符。原生任一生命周期字段缺失的边只保留在已观察子图，状态为 IDENTITY_INCOMPLETE，根最多为 ROOT_CANDIDATE。该类边不计入已确认阻塞，也不给出人工终止参考。
- 部分图中的根候选在报告和兼容字段中保持候选语义。无可信父边时，等待者角色未核验。仅已观察子图包含待确认关系，影响数字以范围标记说明。
- PostgreSQL 的 blocking_counts 区分原生观察条数、普通受阻会话去重数、PID 0 预备事务原生提示条数及其他未核验原生观察条数。重复原生边按条计数，普通会话按身份去重。仅有预备事务观察时不生成普通 BLOCKING Finding。

## FIX4 展示层不得补齐未核验身份

- SQL Server 请求带有 connection_id 时，连接样本必须有唯一精确记录，且请求起点、连接 `session_login_time` 和会话 `login_time` 属于同一登录代际，才允许回填用户、主机、程序、地址和端口。记录缺失、登录时间缺失或代际冲突时身份为不完整或冲突，原生边保留，图为 PARTIAL，根为 ROOT_CANDIDATE，不生成 KILL。
- MySQL 当前 SQL 只来自已核验会话，或同时匹配 PROCESSLIST_ID 与 THREAD_ID 的活动请求。Sleep 根的当前 SQL 为空；已核验线程上的请求文本只标为历史 SQL。错线程或缺线程文本留在未归属观察中。会话状态来自已核验会话，不改用其他请求的命令名。
- Oracle 原生边缺少 SERIAL# 或 LOGON_TIME 时，不用同 SID 的会话或事务样本补齐根身份、当前 SQL 或已确认事务。该样本作为独立观察保留。身份齐全的正向链仍可给出 `KILL SESSION`。
- HTML 角色和影响口径跟随共享图。候选根显示候选，部分图等待者显示待核验，已观察人数不写成已确认人数。PostgreSQL PID 0 只作为预备事务提示，不进入普通被阻塞分类，也不计入普通直接阻塞者个数。

## FIX5 候选根投影与历史 SQL

- Oracle 候选根的 CLI 优先核查、HTML 活跃会话表、阻塞关系表和根卡片只使用根对象上已经确认的身份。`oracle_unbound_blocker_keys` 中的 INST_ID 与 SID 不再回读同 SID 会话样本的 SERIAL#、LOGON_TIME、用户、主机、程序、状态、SQL 或事务。原生边保留，图保持 PARTIAL，根保持 ROOT_CANDIDATE。Incident 不提供具体 KILL SESSION 目标。同 SID 样本仍可留在独立观察中，并标明未用于补齐阻塞身份。身份齐全的阻塞链仍可给出 `ALTER SYSTEM KILL SESSION '227,37872' IMMEDIATE`。PREV_SQL_ID 只作为上一条 SQL 线索。
- MySQL HTML 根卡片读取根对象里已经按 PROCESSLIST_ID 和 THREAD_ID 核验的 `last_sql`，标题标明历史 SQL，不是当前执行语句。没有这段证据时才显示未采集历史记录。其他线程的 SQL 不进入根卡片。活动会话的 `current_sql` 保持在当前 SQL 区域。

## FIX6 事务核验与历史 SQL 来源

- Oracle 会话详情和根卡片只消费分析层已经核验的事务关联。核验要求 INST_ID、SID、SERIAL#、LOGON_TIME 完整且与唯一事务行一致。未绑定候选根显示“事务归属未核验”，不展示具体 XID、年龄或开始时间。全局事务表可以保留原始记录，并标记“已观察，关联身份未核验”。完整身份的 `KILL SESSION '227,37872'` 仍然保留。
- MySQL 历史 SQL 由 `bind_mysql_recent_history` 写入根对象的 `last_sql`、来源、THREAD_ID、EVENT_ID 和身份状态。选择依据是匹配的 EVENT_ID，不是列表位置。HTML、CLI、JSON 和 Incident 读取同一份结果。活动会话的当前 SQL 不被历史记录覆盖。

## FIX7 生产调用链与事件歧义

- MySQL Slow CLI 把 `recent_statements` 的 CollectorResult 交给 `build_slow_phase_report`。该函数和随后的 `publish_mysql_recent_history` 在 Incident、JSON、HTML、CLI 之前完成绑定。`diagnose_slow` 走同一个辅助函数。展示层不另行选择历史 SQL。
- 绑定要求 PROCESSLIST_ID 与 THREAD_ID 同时匹配。最大 EVENT_ID 只有一条 SQL 时写入根对象，并标明这是上一条历史记录，不是当前执行语句，也不是已证实的持锁语句。同一最大 EVENT_ID 有多条不同 SQL 时状态为 `AMBIGUOUS_EVENT_ID`，`last_sql` 为空，不按文本或列表顺序任选。`current_sql` 保持当前语句。

## 边界

scope 为当前资产中观察到的会话图。既有采集相继发生，节点和原生边的时间与解析状态保留在输出中。SQL Server 只在可核验生命周期内回填请求来源。原生观察保留顺序采样的复核限制。Oracle RAC 远端节点可保留原生实例与 SID，存在未解析节点时计数仅限观察子图。四库无新增 SQL、权限、检测机制或 HTML 页面。

邻接构建和循环遍历对节点数与边数线性，稳定排序另计。逐节点影响量使用迭代可达计算，密集或很深的图受既有采集行数约束。模型无需保存完整传递闭包。采集限额沿用既有值。

本阶段验证为离线 Fake、脱敏夹具和历史固定 PostgreSQL 基准。P0-05 无新鲜数据库 E2E。后续页面布局和交互属于 P0-06。
