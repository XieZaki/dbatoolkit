# DBA Toolkit 0.9.1 · 四库只读权限预检

Windows x64，Build ID `permissions-dbd318cded65`。上一版为 `slow-wb-int-b3079ec24faf`。**PostgreSQL 从本批起支持 14–18，12、13 无法通过版本预检，请在升级前确认目标库版本。**

## 升级前核对监控账号

工具及配套诊断脚本只读，不要求新增写入、建对象或管理权限，也不执行授权或撤权。可核实的原生默认权限按现状保留。请勿为通过检查而恢复已收紧的公共权限。预检通过只说明未命中已核查的风险，具体采集权限仍由数据库判定。

- **PostgreSQL**　核对监控角色、对象归属和访问控制列表。仅对能匹配初始化授权及原生规则标识的 `pg_catalog.pg_settings` 公共 `UPDATE` 保留默认行为。15–18 另查参数权限。工具不通过此视图修改参数。
- **SQL Server**　核对固定角色、登录及当前数据库的有效权限。在 `master` 中，仅对已核实由内置 `guest` 拥有且为空的同名架构接受指定默认权限。连接时会提示共享身份风险。**该身份可创建持久序列，请勿在此架构存放业务对象。** 其他架构、直接或继承的额外写权限仍受检查。
- **MySQL**　识别 `LOCK TABLES`、写入及管理权限。遇到无法确认的授权来源或不完整的授权结果时停止准入。按实际范围核对 Performance Schema 读取权限。
- **Oracle**　核对转授权、写权限及对象归属。遇到 ORA-00942 时保留原生错误，并提示核对当前容器、对象解析和可见性。锁明细不可用时，保留已观测的会话阻塞关系。

## 安装与升级

1. 首次安装或迁移到新电脑请选择 **Full**。已有受支持的 0.9.0 或 0.9.1 便携版请选择 **Update**。SQL Server 另需本机 Microsoft ODBC Driver 18 或 17。
2. 对照 SHA256SUMS 和 ZIP 旁车文件核验下载。关闭 Toolkit，仅将一个 Update ZIP 放入安装目录的 `updates/`，运行 `升级.bat`。不要把 ZIP 手工解压覆盖旧目录。
3. 通过安装目录的 `portable-manifest.json` 核对 Build ID。升级保留 Inventory、用户配置、凭据存储、报告、日志及自选驱动。验证失败时检查提示和备份，手工回退见随包 `docs/UPDATE_GUIDE.md`。
4. 使用 `.\dba.bat list` 核对资产，再运行以下命令。详细权限说明见随包 `docs/DATABASE_PERMISSIONS.md`。

```powershell
$DatabaseId = Read-Host '输入资产 ID'
.\dba.bat test-connection $DatabaseId --json
```

## 验证范围

四个指定测试资产分批通过连接预检。预检范围不覆盖全部数据库、特权例程或未来新增对象。超大目录开销、其他版本兼容性、生产环境和独立 Windows 物理断网运行仍需按现场条件验证。本次未重复 Oracle 12c 内网及文件尾部段、PostgreSQL 精细膨胀检测等历史实机专项。
