# DBA Toolkit V0.9.1 RC4

RC4 修正 Slow 工作台的 MySQL 等待假零、PostgreSQL 假缺失、MySQL 来源说明和 Oracle 等待及活动调用口径。SQL Server 保留既有请求级指标。Oracle 从现有 V$SESSION 投影读取客户端 PORT 和 PROCESS。旧版源报告没有这两个字段时保留未知。MySQL 在等待采样受限时可展示已确认的部分观察。

## 功能边界

- MySQL 语句 CPU_TIME 自 8.0.28 提供，已核对 8.0.28 和 8.4.11 源码在语句结束路径结算。当前未结束语句不显示实时 CPU。客户端原生端口、连接属性和 MDL 等能力后续设计。
- Oracle V$SQL 子游标累计单独标注。会话累计和区间增量留待后续，默认仅使用普通动态视图。12.2 SE2 兼容性按 Oracle 的普通视图定义核对。本轮无新增 Oracle 实机采样。
- PostgreSQL 活跃页使用现有活动和事务证据。SHOW 或权限限制继续影响可见性。三库锁对象、锁模式和执行计划辅助维持原路线。
- 0.9.0 r4 的可信 Full ZIP 在全新解压后正常启动，PyYAML 6.0.3 来自 app/vendor。历史故障目录和启动入口未经核实，原故障的具体原因仍未知。

## 独立环境验收

剩余正式门禁是无系统 Python、物理断网和同一独立主机上真实 0.9.0 至 0.9.1 更新。使用本次 SHA256SUMS 校验包，验证两种启动入口、Registry、四库驱动，再从可信 0.9.0 r4 Full 使用 Update 验证数据保留。只需返回主机环境、启动输出、驱动或系统 ODBC 状态、升级结果及用户数据标记摘要。无需数据库凭据。

## 候选包与已完成门禁

构建标识为 p5-rc4-20261126。源码基线为 622cc199468f957fec8da9f12c3aaf251fbe101c 加工作区修订。Full 与 Update 各自的 335 个 dba/、sql/ 条目均与实际构建工作区逐文件核对 SHA-256。受控构建清单记录具体文件摘要。

| 文件 | 字节 | SHA-256 |
| --- | ---: | --- |
| DBAToolkit-0.9.1-Windows-x64-Full.zip | 89401286 | d17fee1cc2dc60c446ef0cda61051d667fc54d0baf28b0c50bfd8a09a67a09de |
| DBAToolkit-0.9.1-Windows-x64-Update.zip | 40220517 | 2f9d389814a474951e472e019f87aa09da185b5e3db455f036bb89b960e7ab18 |
| DBAToolkit-0.9.1-User-Guide.md | 3221 | 9393f3e2141c02051e715174e8e085b2887c6befa0f169c99da32bb8891891fd |

Windows 开发机离线套件 2436 通过、2 跳过、1 排除。Ruff、Strict MyPy、Registry、包内 SHA256SUMS、递归包内容与敏感信息检查通过。嵌入 Python 3.13.17 x64。驱动为 PyMySQL 1.1.3、psycopg 3.3.6、oracledb 3.4.2 和 pyodbc 5.3.0。SQL Server 系统 ODBC 和可选 Oracle Thick Instant Client 仍按用户手册管理。

开发机全新解压验证了两个启动入口及 dba.bat 的版本输出。Registry 通过 120 个脚本，四库驱动检查通过，核心依赖从 app/vendor 导入。真实 0.9.0 r4 → 0.9.1 RC4 更新及手工回退通过，已保留合成配置、报告、日志、数据标记和用户选择的 MySQL 驱动。正式无系统 Python 与物理断网门禁待独立主机取证。
