# DBA Toolkit V0.9.1

Windows x64 绿色便携版。发布制品使用冻结构建 `rc6-ab1cf3017128`，包含 Full、Update、SHA256SUMS、中文用户手册和两个 ZIP 的旁车 SHA-256 文件。此交付沿用同一冻结构建。

## 版本变更

- 七种 `diagnose` 场景默认从同一次采样生成 HTML 和 UTF-8 JSON。保留 `--json-report` 与 `--json` 的既有行为，部分采集仍记录有效证据和具体失败原因。
- 四库 HTML Workbench 集中展示阻塞关系、锁资源、会话、当前请求及 SQL。支持会话查看、SQL 搜索与复制。保留原生锁证据、事务身份核验及人工处置限制。
- MySQL 与 PostgreSQL 分离连接前检和诊断 SQL 的超时预算，诊断继续遵循全局配置、Registry 脚本预算及更严格的显式上限。采集不完整时，区分已观测锁等待、已确认阻塞关系及未知的完整阻塞范围。PostgreSQL 保留原生多父关系，并按已配置阈值判定长事务。
- Windows x64 Full 包提供嵌入式 Python 和锁定的 Python 依赖。Update 支持从 0.9.0 升级，并保留用户数据及回滚入口。

## 下载和使用

- 全新部署请下载 Full，解压后运行 `dba.bat --help`。
- 从 0.9.0 升级请下载 Update，按中文手册备份用户数据并执行更新；回滚步骤见手册。
- 下载后用 PowerShell 的 `Get-FileHash -Algorithm SHA256` 核对文件，并与 `DBAToolkit-0.9.1-SHA256SUMS.txt` 比较。两个 ZIP 也可分别对照随附的 `.zip.sha256`。
- SQL Server 连接需要 Windows 已安装 Microsoft ODBC Driver 17 或 18。独立断网部署前请按手册准备所需驱动。

## 验收状态与已知限制

- 已有发布级离线回归及本机制品自检证据，覆盖解压运行、四库驱动加载、合成配对报告、0.9.0 升级、用户数据保留和回滚。
- 独立 Windows x64 物理断网验收及本构建的浏览器交互验收均待执行。历史受管浏览器曾阻止访问本地 HTML。
- MySQL 阻塞采集保留 2,000 行上限。并发复验达到上限，返回 2,000 条唯一的会话级阻塞关系，同时独立观测到 99 个锁等待会话。完整阻塞范围仍未知。
- PostgreSQL、MySQL 原并发场景有定点实机证据。Oracle TM 的特定场景、Oracle 多层阻塞链和 SQL Server 新长当前语句仍有历史实机证据缺口。Oracle TX 与 SQL Server 多层链的既有手工结果保留。
