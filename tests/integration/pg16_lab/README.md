# PostgreSQL 16.11 隔离验收脚本送审说明

V091-PG-SSL-SYNCREP-001 · 2026-12-18 · [批准的方案](../../../docs/acceptance/postgresql-ssl-syncrep-v091.md) · 实库 NOT_EXECUTED

本次交付只验证离线逻辑。执行审批、目标主机、镜像摘要、值守人和清理授权仍须逐批确认。§246 已修复 §245 模拟输入暴露的 Slow 控制台摘要缺失，实库三端一致性仍待验收。保持三端判据，缺少摘要的轮次会在恢复核验后以 slow_cli_summary_missing 退出，不能签收。

## 可离线执行的入口

在仓库根目录使用 Windows PowerShell。下例用全 1 的假摘要，只生成 JSON 计划。默认动作也是 plan。此路径不检查镜像、不启动 Docker、不访问 Inventory 或凭据库。

```powershell
$image = 'postgres:16.11-bookworm@sha256:' + ('1' * 64)
.\tests\integration\run_pg1611.ps1 -Action plan -Case chain -Image $image -Batch 0000000000000001
.\.venv\Scripts\python.exe -m pytest -q -m 'not system' tests/test_pg1611_lab.py tests/test_pg1611_freeze.py
```

[Windows 入口](../run_pg1611.ps1) → [批次与审核回执](../verify_pg1611.py) → [资源和初始化 SQL](cluster.py)、[故障与恢复](exercise.py)、[Toolkit 采集核验](reports.py)。使用固定参数数组调用 Docker CLI。无需 Compose、拉取镜像或构建。离线测试用假传输驱动实际 CLI 和报告流水线。

## 未来逐轮执行的约束

- 仅在获准 Windows 本机 Desktop PowerShell 5.1 和项目 .venv 执行。需要已有 psycopg、cryptography、Docker Desktop Linux 引擎、desktop-linux 本机命名管道、本地受信任同架构 postgres:16.11-bookworm 镜像及审核过的 SHA-256。脚本拒绝浮动标签、继承的 PG* 和 DOCKER_* 设置。门禁字符串只能防误操作，不能证明主机获得授权。严禁从 Codex 隔离进程运行实库动作。
- 审核人检查 §244 和 §246 的 after.json、当前代码、脚本摘要、新增文件、主机剩余空间、回环端口独占、Windows 用户目录权限、Docker 主机无其他使用者、镜像签名来源和时间同步。run 在访问 Docker 前核验 reports/pg-gate-audit-20261218/after.json（§244）和 reports/pg-slow-cli-20261218/after.json（§246）的冻结清单。两版均须为相同的 430 个路径，唯一差异须为 dba/cli.py。当前 427 个 dba/、sql/ 文件和 3 个门禁文件必须逐一匹配 §246。缺少任一清单时停止，不得从当前源码重建历史清单。每轮先审 plan，使用新的 16 位小写十六进制批次，不能复用示例值。提供 64 位真实镜像摘要。明确授权明文的时间窗后才可选择 plain、tls。
- 未来入口参数沿用 plan 的 Case、Image、Batch。将 Action 指定为 run、restore、cleanup 或 discard 时须另传 Approve，精确等于动作、用例、批次用连字符连接的字符串。cleanup 和 discard 另需 Receipt，即已人工复核的对应回执文件 SHA-256 小写值。不得以命令行传数据库口令。内部 watch 与 trial 由受控进程调用。
- 每批次只选择一个测试资产，固定 127.0.0.1、postgresql、environment=test、enabled、version_family=16、数据库 lab。ID 为 pg1611_ 加用例名。首份 target.yaml 用于启动前核验，每例在自己的目录写单资产 inventory.yaml。仅 missing-db 负例使用 lab_absent。无端口扫描、备用目标或共享凭据。
- 批次目录 reports/pg1611-<批次>/ 不得预先存在，须预先核对父目录 ACL。只用新建、本地、独占的空环境。容器名及网络名以 pg1611-<批次>- 开头，标签 dbatoolkit.pg1611 绑定批次。所有操作使用完整 ID，复核标签、名称、镜像、网络与端口。禁止交换回执、手改计划、复用证据目录或并发执行批次。

## 资产和权限

| Case | 主机回环端口 | 布局与验收 |
|---|---|---|
| tls | 56434 | 单节点，可信 IP SAN，TLS 上限 1.2。六种模式、来源覆盖、错根/缺根、require、认证、HBA、缺库及 TLS 1.3 最低版本冲突 |
| plain | 56432 | 无 SSL 单节点。三种强制加密模式必须拒绝，另三种核对真实明文 |
| mismatch | 56433 | 单节点，可信 CA 但无回环 IP SAN，verify-full 拒绝，verify-ca 对照 |
| async、healthy | 56431 | R0，双异步和 FIRST 1 双候选健康基线 |
| single、none | 56431 | R1 双备只选 S1，R2 单备特例。断开 S1，分别应剩 S2 异步和无 sender |
| quorum、switch | 56431 | R3，ANY 2 断 S2，FIRST 1 双候选断 S1 检查 S2 接替 |
| apply、flush、write | 56431 | R4，暂停 S1 回放，以 remote_apply、on、remote_write 分轮验证 |
| chain | 56431 | R5，A 锁 X 写标记提交，B 持 Y 等 X，C 等 Y。独立核验 pg_locks、阻塞 PID、backend_start、datid、根与影响数 |
| two、race | 56431 | R6，双提交各一次，另轮在 active_sessions 成功后请求恢复并等待回执 |

除单节点和 none 外，均为 P、S1、S2。P 独占 client 桥和唯一宿主端口，另接内部 stream 网。S1/S2 只加入 stream，不发布端口，不监听 TCP。客户端桥非 internal，不能视为宿主机出站隔离。每轮最多 4 vCPU、6 GiB 内存，每节点数据区 tmpfs 1 GiB，临时区 16 MiB，禁用额外容器交换空间。只读根文件系统，无宿主目录挂载，不复用卷。参见 [Docker tmpfs](https://docs.docker.com/engine/storage/tmpfs/)。

初始化核验 16.11 和 160011，执行 [pg_basebackup](https://www.postgresql.org/docs/16/app-pgbasebackup.html) 建立物理热备，核对系统标识、时间线、恢复角色、流复制地址和 SSL。P 接受来自连接网络的专用 [证书认证](https://www.postgresql.org/docs/16/auth-cert.html) 复制，私钥仅经标准输入进入 /lab，文件权限由 umask 077 控制。临时 CA 私钥驻留内存，证书有效期约 4 小时。禁止导出私钥、进程环境、原始 SQL 输入或完整 inspect。

| 身份 | 权限和隔离 |
|---|---|
| postgres | 容器内 peer，仅初始化、管理和恢复控制。无 TCP 管理入口 |
| lab_repl | LOGIN REPLICATION，无口令，S1、S2 各自独立密钥，verify-full 校验主库 DNS |
| lab_monitor | CONNECT lab、pg_monitor、默认只读，受产品 Preflight 约束。仅此一次性口令交给 Toolkit，HBA 负例使用不存在的 lab_denied |
| lab_observe | CONNECT lab、pg_monitor、默认只读。独立观察会话，另由本地控制连接 SET ROLE 后读取被测 PID 的 TLS |
| lab_worker | CONNECT lab，拥有 fixture 模式及 x、y、marks，不授管理或复制权限。仅 A/B/C 使用 |

撤销 PUBLIC 对 lab 的库级权限。每轮独立随机 SCRAM 口令只在进程内存和受控标准输入传递。无系统信任库变更，无现有账号授权，无凭据文件读取。SSL 各例新进程，设置独立 APPDATA、根证书、冲突 PGSSLMODE 与禁用 GSS 加密的测试条件。区分一次 Toolkit 派发与 libpq 内部协商。仅保留公开 CA 和脱敏诊断材料。任何疑似泄漏立即封存原件并阻止外发。

## 恢复、清理和证据

1. 双人值守。注入前验证健康状态和恢复路径。仅对选中从库实施 [网络断开](https://docs.docker.com/reference/cli/docker/network/disconnect/) 或回放暂停。独立进程先就绪，40 秒计时从启动子进程前开始。到期、资源采样异常、WAL 增量达到 256 MiB、数据区达到 75% 或收到恢复请求时启动恢复。资源采样与计时分离。Docker 不可用时不能保证恢复成功。
2. 每个状态默认按秒最多观察 15 秒。B/C 锁超时 30 秒并回滚。主进程异常时 finally 请求恢复，子进程失败则主进程补偿。第二负责人必要时从另一个获准 PowerShell 用同一批次 restore 重接原网络或恢复回放。严禁降低同步要求、强行终止、切主或重试提交。进程丢失、身份漂移、回执缺失或恢复超时立即交人工。阻塞的 COMMIT 线程可能继续等待，保留现场，不能将客户端超时当作取消或回滚。
3. 正常恢复按 60 秒预算核对提交回执、sender 回归、固定 WAL 水位、各库唯一标记、无残余业务会话及回放暂停。静默后 RESET 同步名单并验证网络、HBA 摘要和初值一致，再取无等待 Slow。异常中断未完成这些证明时只能保留现场。restore 本身不签发清理证明。
4. 查看 plan、host、identity、各资源 id、healthy、injection、truth、locks、commit/ack、restored、watermark、final 和各采样目录的 cli.txt、audit.jsonl、slow.json、slow.html、observation.json、channels.json。核对版本、时间、间隔、Registry 次数和上限、TLS 协商、报告脱敏、锁链、LSN 四段差与未知值。补查真实错误分类、首轮时延、结果字节、峰值内存及浏览器交互。未经人工核验不得签收。
5. 成功路径 verified.json 仅表示脚本核验结束。失败路径为 incomplete.json。仅有恢复核验记录时才允许对已初始化失败批次申请 cleanup。复核文件摘要、对象和活动会话后另批，按 S2、S1、P 顺序 smart 停库、停止并移除本轮容器，最后按 ID 移除两张专用网络。临时库、角色和私钥随 tmpfs 消失。discard 仅用于无 identity.json、从未进入业务阶段、已有失败清单的初始化中断，需独立批准。部分移除失败、无回执、对象不完整或有未确认事务时人工复核，禁止批量清理。保留目录、卷和历史证据。
6. 真实证据标 WINDOWS_LOCAL_REAL_E2E，按[归档指南](../../../docs/EVIDENCE_ARCHIVE.md)复核受限副本。自动判定只覆盖上述用例。非法模式和拒连、网络超时、SQL 执行失败另有离线对照。未编排额外端口探测、专用从库 Inventory、撤权或超时注入。R7 只覆盖控制端恢复角色，R8、截断、catchup、真实交互和其他主版本仍待独立实测。未触发的场景不计通过。
