# DBA Toolkit V0.9.1 RC5

RC5 保留 RC4 的四库差异化展示，修正 MySQL 非缓冲结果清理，并默认保存同次 Slow 的 HTML 和 UTF-8 JSON。使用 --report 指定 HTML，--json-report 覆盖 JSON 路径，--json 保留结构化终端输出，--quiet 只影响终端。默认在同一目录使用相同文件名主体。JSON 写入失败返回非零，已写入的 HTML 保留。

MySQL 非缓冲查询依赖 PyMySQL 发行版 1.1.3 与已验证的实际对象类型。其他版本对应的 streaming 模块会报告限制，避免无界回退。正常 EOF 仍使用公开游标关闭。提前退出时只对所属关系确认的活动结果解除引用，随后丢弃连接。原有 2,000 行等 Registry 上限、SQL 文本限长、Deadline 和最小权限保留。

Oracle 新增来源字段的实机验证、MySQL 清理路径修复后的实机验证、本次报告配对的四库实机验证均未执行。正式独立 Windows x64 门禁仍需在无系统 Python、物理断网主机完成全新启动、依赖加载、驱动检查及真实跨版本升级。独立环境步骤沿用便携版用户手册与 RC4 验收路径，使用本批次包及摘要。

## 候选包及构建门禁

构建标识 p5-rc5-20261126。源码为 Git 622cc199468f957fec8da9f12c3aaf251fbe101c 和工作区修订，Full 与 Update 的 dba/、sql/ 逐文件摘要一致并与构建工作区匹配。

| 发布物 | 字节 | SHA-256 |
| --- | ---: | --- |
| DBAToolkit-0.9.1-Windows-x64-Full.zip | 89402109 | 2480cf3d5ca10a06d1eadaf34713b6caf49a806f85721c7369ad2d5bc2936540 |
| DBAToolkit-0.9.1-Windows-x64-Update.zip | 40221367 | 42ef3e6e08f9aea52ed4b8ef3643433a36ba2f177de27d0ef5b8c49a32758f2a |
| DBAToolkit-0.9.1-User-Guide.md | 3494 | 723d4aace670f67eb5c352324cb78d2239cc9742161e98731c3f8c282da463a7 |

全仓离线 2447 passed、2 skipped、1 deselected，较 RC4 新增 11 项真实 PyMySQL 对象用例。四库定向 336 passed。Ruff、Strict MyPy、Registry、SHA256SUMS、递归包内容和敏感信息检查通过。

开发机全新解压后启动、双入口帮助、嵌入依赖导入、四库驱动和 120 项 Registry 校验通过。真实 0.9.0 r4 跨版本更新到 RC5 并手工回退通过。RC4 到 RC5 的同版本候选更新及手工回退另有记录，合成用户文件及驱动状态在验收范围内保持原哈希。RC4 原始 ZIP 的 SHA-256 与 §160 一致。
