# 验收证据归档指南

本指南是归档定位、验收索引和迁移的权威入口。下列绝对路径记录 2026-11-25 核实的本机布局，仅供维护人员使用。

| 位置 | 职责 |
|---|---|
| `D:\DBA\DBAToolKit` | Git 工作区。正式规则、验收记录、脱敏交付矩阵进入 Git。忽略的 `reports/` 等目录保留采集时的原件。 |
| `D:\DBA\DBAToolkit-evidence` | 仓库外的受控证据根目录。按版本、阶段、任务定位原始证据副本和哈希清单。 |
| `D:\DBA\DBAToolkit-evidence\V0.9.1\P5` | 已封存的 P5 归档。入口为 `manifest.json`，副本保留在 `files/<原始仓库相对路径>`。 |

## 索引和归档

从 [Acceptance](roadmap/DBA_TOOLKIT_V0.9.1_ACCEPTANCE.md) 的任务 ID 与节次查找归档。P5 父项为 `V091-P5-WORKBENCH-001`，§157 记录关闭决定，§158 记录交付基线及清单摘要。以条目的 `acceptance` 筛选原验收节次，再以 `source` 和 `scope` 区分同节样本。[P5 最终交付矩阵](acceptance/p5-final-delivery-20261124.md)

新归档沿用 `<版本>/<阶段>/`，阶段内的新批次使用 `<任务ID>/<采集日期>-<唯一批次号>/manifest.json`，其 `files/` 保存原相对目录。已有阶段级清单保持原样。每次正式验收在 Acceptance 记录任务 ID、节次、相对归档根的清单和证据路径、代码版本（含工作区差异或候选文件摘要）、带时区采集时间、清单 SHA-256、证据范围与限制。记录实机、离线或未执行的实际类别。历史版本或采集时间无法确认时说明缺失原因，不能用交付提交或文件时间补作采集事实。

归档前核实目标、空间和 ACL。复制到新的批次目录，保留原件。逐文件核对源与副本的大小和 SHA-256，然后将清单摘要记入 Acceptance。失败、部分采集及清理证据与通过样本一同按实际结果留存。

## 清单字段与只读校验

P5 清单顶层 `files` 是证据条目数组，`notes` 记录解释。每项的 `source` 相对采集工作区，`archive` 相对该清单目录，`bytes` 与 `sha256` 对应原始文件字节。`acceptance`、`scope` 和 `database_version_context` 分别标识原验收节次、覆盖范围和引擎版本上下文。`capture_started_at` 允许为空；`source_mtime_utc` 仅表示文件修改时间。`classification` 与 `access` 记录分类及访问限制。

以下 PowerShell 在清单所在目录运行。先从对应 Acceptance 节次取得可信摘要。逐文件比对前先校验清单本身。

```powershell
$expected = Read-Host '输入 Acceptance 记录的清单 SHA-256'
if ((Get-FileHash -LiteralPath manifest.json -Algorithm SHA256 -ErrorAction Stop).Hash -ne $expected) {
    throw '清单摘要不匹配'
}
$manifest = Get-Content -LiteralPath manifest.json -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($entry in $manifest.files) {
    $file = Get-Item -LiteralPath $entry.archive -ErrorAction Stop
    if ($file.Length -ne $entry.bytes -or
        (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256 -ErrorAction Stop).Hash -ne $entry.sha256) {
        throw "文件校验失败 $($entry.archive)"
    }
}
```

## 安全、留存与迁移

可发布的脱敏文档进入 Git。原始 SQL、实例身份、日志和实机报告按受限证据处理。P5 批次目录关闭权限继承，授权当前所有者、SYSTEM 和本地管理员。新批次须先验证等效访问控制。发现疑似凭据时只记录位置和风险，保留原件供受权人员处理。原件、清单和归档副本均不得未经授权删除、移动、覆盖或对外上传；更正另建批次并引用原记录。

迁移 Git 仓库后从新检出的 AGENTS.md 或 README 进入本指南，使用相对归档根的清单路径定位批次。需迁移归档时，经授权先在新位置建立受控目录，通过复制保留目录层级，按 Acceptance 摘要复核清单和全部副本，再在本指南登记新根路径、迁移日期及核验结果。交接中引用指南与相对清单路径。归档迁移不要求修改产品配置。

当前原件和独立目录副本均位于 D 盘。这是同卷留存，磁盘故障可能同时影响两份数据；尚无经核验的异盘备份记录。
