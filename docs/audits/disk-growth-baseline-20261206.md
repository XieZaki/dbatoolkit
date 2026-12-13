# 四库 disk-growth 基线审核

范围为正式发布源码 `rc6-ab1cf3017128`（Tag `v0.9.1-delivery`）及本轮 MySQL 差异。实现状态依据 Adapter、Registry、Profile、Analyzer 及报告入口；证据状态依据既有验收和本轮定向回归。

| 审核项 | MySQL | PostgreSQL | Oracle | SQL Server |
|---|---|---|---|---|
| Adapter／Registry／Profile | 已实现。MySQL Adapter 固定 Registry 及 5.7、8.0、8.4 路由。5.7 独立过期配置，8.0 分 8.0.22 前后。 | 已实现。13–16 与 17–18 使用不同 slot SQL，WAL 校验和状态保留原生字段。 | 已实现。11gR2、12.1、12.2 和现代族路由，覆盖固定字典视图与可选动态视图。 | 已实现。2008 R2／2012 使用旧日志回退，2014–2022 使用 DMV 路径，2025 未获支持确认。 |
| 数据与对象空间 | 部分实现。Schema 和表有数据及索引合计估算，FILES 有表空间文件与完整区证据。逐索引空间未实现。 | 部分实现。当前库容量、关系排行及表、索引、总大小；独立物理磁盘与全域空间未实现。 | 部分实现。表空间、数据文件与 TEMP 容量；Segment、对象排行及主机可用容量未实现。 | 部分实现。当前库文件、使用量及 Autogrowth／MaxSize；对象排行与磁盘卷余量未实现。 |
| 日志、保留与复制 | 部分实现。Binlog 清单、配置和可核对总量。原版复制只有接收线程，Relay Log 容量和降级语义本轮补齐。完整下游与生成速率未实现。 | 部分实现。slot LSN 距离、WAL 配置、归档及副本；LSN 距离不能相加为物理占用，实际 `pg_wal` 目录容量未实现。 | 部分实现。FRA 总量及分项、归档目的地、最近 24 小时归档字节和 redo 切换；跨 RAC／容器对照及物理容量证据不足。 | 部分实现。当前库日志已用量、复用等待、最近日志备份和可选 AG 证据；历史趋势和容量瓶颈归因未实现。 |
| 临时空间、事务 | 部分实现。原版具备 FILES 与 `disk_transactions`，本轮展示可见全局临时表空间并修复长事务分析。逐会话临时空间及 purge 阻塞因果未实现。 | 部分实现。临时计数为统计重置后的累计值，另有活跃事务；当前临时文件容量未实现。 | 部分实现。TEMP、Undo 表空间及可选活动事务；逐会话临时空间在该场景无证据。 | 部分实现。TempDB 文件、文件级已用页和活动事务；逐会话 TempDB 压力在该场景无证据。 |
| CLI／HTML／UTF-8 JSON | 已实现同次配对。原版通用展示会丢失容量口径或展开复合值，MySQL 本轮改用专用证据表。 | 已实现同次配对和独立 WAL 区。空间通用展示仍有口径可读性缺口。 | 已实现同次配对。基线通用展示未分离所有列表和细节。 | 已实现同次配对。基线通用展示未充分区分各类文件、页及备份口径。 |
| 既有验收与缺口 | 8.4.11 历史通过基础路径，业务 Schema、复制通道样本为空。5.7、8.0 和新非空通道及权限降级缺实机证据。 | 16.15 有当前库与空 slot 历史证据。非空实机 slot 等缺口见 Acceptance §27。 | 23.0 有数据、TEMP、无 FRA 的历史片段。活动归档与 FRA 压力等证据不足。 | 2022 有文件、日志、TempDB 的历史片段。其他版本、非空事务及 AG 保留压力证据不足。 |

横向共性包括有界 Registry、版本核验与一次诊断的配对报告。现有历史证据见 [V0.8 disk-growth 验证](../VERIFICATION_V0_8.md) 和 [Acceptance](../roadmap/DBA_TOOLKIT_V0.9.1_ACCEPTANCE.md)。本轮未修改 PostgreSQL、Oracle、SQL Server 的采集或展示。

## MySQL 本轮核对

- 5.7 使用 `expire_logs_days` 及 `SHOW SLAVE STATUS`。8.0 使用秒级过期配置，保留可见的兼容天数；8.0.22 起及 8.4 使用 `SHOW REPLICA STATUS`。8.0.29 起可读取自动清理开关，较旧版本缺此变量时不填默认值。沿用现有同类型 Profile、超时与 Registry 脚本。 [复制语法版本](https://dev.mysql.com/doc/refman/8.0/en/show-slave-status.html) · [Binlog 保留变量](https://dev.mysql.com/doc/refman/8.0/en/replication-options-binary-log.html)
- Binlog 总字节要求文件清单完整且每个大小可用。截断清单只显示已观察数量和清单内排行。Relay Log 大小以通道 `Relay_Log_Space` 为准，接收、应用和错误保留原生值。复制采集失败保持明确状态，成功无行才标记本机入站通道未配置。 [MySQL 复制状态字段](https://dev.mysql.com/doc/refman/8.4/en/show-replica-status.html)
- `INFORMATION_SCHEMA.TABLES` 的 InnoDB 数据估算是聚簇索引占用，二级索引单列合计。FILES 的 `TOTAL_EXTENTS × EXTENT_SIZE` 是完整区量，`INITIAL_SIZE` 为初始配置。全局临时空间以可见 `TEMPORARY` 行为证据；本轮未新增逐索引或会话临时空间 SQL。长事务是 purge 复核线索，实际 purge、Undo 回收和增长根因未确认。 [TABLES 统计口径](https://dev.mysql.com/doc/refman/8.4/en/information-schema-tables-table.html) · [FILES 统计口径](https://dev.mysql.com/doc/refman/8.4/en/information-schema-files-table.html) · [InnoDB purge](https://dev.mysql.com/doc/refman/8.4/en/innodb-purge-configuration.html)
- 复用已审查的 Replica Status SQL。变量查询在现有 Performance Schema 聚合中增加四个常量变量名，结果仍为一行，原权限、Registry 超时及行、字节预算保持。保留真实错误，禁止自动清理，未增加主机采集。
