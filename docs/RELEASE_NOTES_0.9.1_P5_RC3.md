# DBA Toolkit 0.9.1 Windows x64 · P5 RC3 发布说明

2026-11-25，本地候选，等待独立环境验收与发布决定。构建 ID 为 `622cc199468f957fec8da9f12c3aaf251fbe101c-rc3`。源码基于同名 SHA 前缀的 P5 关闭提交，加上本次驱动包缓存过滤、Windows 升级入口及中文手册修订。§60 记录已有同版本公开资产，本候选应凭构建 ID 和校验摘要识别。

## 交付与边界

Windows x64 Full 自带 CPython 3.13.17、SQL Registry 与离线依赖。P5 交付六页工作台和三层证据结构，全局 SQL 文本配置按引擎及来源收紧，PostgreSQL 常规诊断预算使用已验收修复。执行计划页沿用原生查看指引。数据库版本、已认可样本和延期场景见项目 Acceptance §157；本次未执行数据库测试。

Update 提供目标版本程序、运行时和默认驱动载荷。离线驱动包支持按库安装、检查及回退。候选默认 Python 驱动为 PyMySQL 1.1.3、psycopg 与 psycopg-binary 3.3.6、python-oracledb 3.4.2、pyodbc 5.3.0。SQL Server 另需 Microsoft ODBC Driver 17 或 18；Oracle 默认 Thin，主动使用 Thick 时由管理员另行安装兼容 x64 Instant Client。详见包内 docs/DRIVER_SETUP.md。

开发机上在含空格、中文的路径成功启动，四库驱动 READY、120 个 Registry 脚本通过。已核验历史 r4 Full 的 SHA-256，实际从 0.9.0 升至本候选，并手动回退至 0.9.0。用户配置、报告、日志、数据标记及用户选择的 MySQL 驱动在升级和回退后哈希一致。失败后自动恢复由故障注入回归覆盖。旧版 0.9.0 双击升级入口有引号兼容问题，使用独立中文手册中记录的 PowerShell 入口。新版已修正。启动器使用进程局部环境；开发机没有做全系统注册表前后快照。

## 发布资产

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| DBAToolkit-0.9.1-Windows-x64-Full.zip | 89398597 | ad520b629c8fd435412d41482a1f94c66ed8963b25ff05fb311cf5f4bb1d44e1 |
| DBAToolkit-0.9.1-Windows-x64-Update.zip | 40217948 | 0822bed82114d0840773ca1ef4dd274ee5481a6518858f0a281400a5726d3b7d |
| DBAToolkit-0.9.1-User-Guide.md | 3221 | 9393f3e2141c02051e715174e8e085b2887c6befa0f169c99da32bb8891891fd |

官方打包工具生成的 SHA256SUMS 覆盖上表三项。发布说明随候选单独提供。开发机受限 PATH 测试通过，真正无系统 Python、物理断网及该环境的正式升级待现场验收。

## 一次完成独立环境验收

1. 将本批次 Full、Update、SHA256SUMS、中文手册及经核验的 0.9.0 r4 Full（SHA-256 为 `afef502bfd915254b9d0ff176a8e2c908766b0a633b964aeab95fd1f546f4894`）带至一台无系统 Python 的一次性 Windows x64 主机。记录系统构建、无 Python 的镜像或已安装程序证明；拔除网络连接并关闭无线网络，记录网卡状态。全程无需数据库凭据。
2. 通过 `Get-FileHash -Algorithm SHA256 -LiteralPath <实际文件路径>` 比对摘要。将 RC3 Full 解压到空目录，在安装根目录运行 `.\启动.bat --version`、`.\dba.bat validate --json`、`.\dba.bat driver check --json`。应看到 0.9.1 和 120 个 SQL 脚本。SQL Server 若缺系统 ODBC，记录实际提示，其余驱动按导入结果记录。
3. 将旧版 Full 另解压至新的可写目录。在其根目录新建一个合成报告标记，记录哈希，仅将 RC3 Update 放入 updates/。运行 `& .\deployment\windows\update-bootstrap.ps1 -InstallRoot (Get-Location).Path`。应出现 0.9.0 → 0.9.1 和备份路径，升级后运行 `.\dba.bat --version`，核对标记哈希。
4. 只需返回上述主机和断网证明、两次版本输出、Registry/驱动结果、升级退出码与标记哈希，以及测试前后用户和系统 PATH 是否一致。失败时保留脱敏错误、阶段和构建 ID，无需返回 Inventory、凭据或真实报告。
