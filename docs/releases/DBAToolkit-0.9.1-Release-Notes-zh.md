# DBA Toolkit V0.9.1 Windows x64｜磁盘、日志与空间回收

Build ID `dg-reclaim-final-66fb38198527`。本版提供 Windows x64 绿色便携 Full 和 Update。Full 用于新装，Update 用于受支持的 0.9.0／0.9.1 安装。下载后用同批 SHA256SUMS 或 ZIP 旁车校验文件核对完整性。

## 本版变更

- 四库 Disk-Growth 汇总磁盘、空间和日志当前状态。MySQL 收录 Binlog、复制及表空间证据；PostgreSQL 收录 WAL、复制槽及表索引容量；Oracle 收录表空间、归档、FRA、TEMP 与 UNDO；SQL Server 收录目标库文件、事务日志、TempDB 与日志复用证据。
- 空间回收分析 P1 提供专用证据。Oracle 按容器与数据文件核对高水位、连续尾部及保守可收缩估算；SQL Server 显示目标库数据文件的内部空闲及理论上限；MySQL 分开列出独立表 DATA_FREE 排行、共享表空间和未知归属；PostgreSQL 使用目录统计和填充因子估算表堆膨胀，范围不含索引和 TOAST。
- HTML V2 提供容量卡片、比例条、排行和折叠技术明细。CLI 显示关键容量、异常及采集限制。默认 HTML 和 UTF-8 JSON 来自同次采样，JSON 保留原生值和错误证据。
- 修复 Oracle 12c 版本检测语句终止符兼容问题。版本检测失败经 CLI 正常错误路径返回，并保留脱敏的原生错误。

容量采用二进制单位。内部空闲表示数据库或文件已经分配的空间中可供复用的部分。理论回收上限是基于已采集证据的上界。可归还给文件系统的容量取决于实际文件尾部、最小文件尺寸以及引擎限制。单次快照不提供增长速率或文件系统剩余空间，工具全程只读。

## 验收及已知限制

- 最终候选一次完整离线门禁通过 2,860 项，其中 Portable Update 31 项通过。已验证普通 Windows 本机中文路径启动、四库驱动离线加载、默认双报告，以及 0.9.0 r4／前一正式 0.9.1 两条升级回滚路径。用户配置、合成加密凭据、报告、日志和 ACL 保全通过。
- 独立 Windows 物理断网验收待执行。SQL Server 宿主需预装 Microsoft ODBC Driver 17 或 18。
- Oracle Free 的 `SYS.DBA_EXTENTS` 可见性限制影响回收正例，报告保留 ORA-00942 和基础容量。Oracle 12c 内网复验独立待执行。
- PostgreSQL 在现有 Pagila 库采集成功；实机有效膨胀估算正例尚未验证。MySQL 已确认独立表前十，另有 11 条表空间身份待核验样本。
- 已完成本机 Chrome 对四份报告的导航、展开和窄屏检查，复制验证范围为有采样 SQL 的 Oracle、SQL Server 合成报告。
