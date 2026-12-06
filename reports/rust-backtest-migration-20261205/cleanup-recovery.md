# D 盘 cleanup 的项目材料恢复

2026-12-06 在 D:/cleanup 的 218 个一级目录及 239 个一级文件下，共枚举 163,069 个普通文件。1,865 个重解析点保留原位，盘点没有遍历其目标。原目录中含持续追加的旧服务日志、工程输入、Git 源码副本、代码冻结包、验收脚本，也含编译缓存和一次性测试目录。盘点期间有一份旧 stderr 仍在变化，保留原位。

## 可以取回什么

- **工具链**。已将 Rust 1.100.1 MSVC 编译器及 Cargo registry 的 cache 和 index 安装到 `%LOCALAPPDATA%/QuantResearch/Toolchains/rust-1.100.1-msvc`。主仓库的 `ops/backtest_service/cargo.cmd` 通过此安装及本机 Visual Studio 构建，在固定工具链下完成了离线 release 构建并启动服务。离线 Cargo、rustc、标准库、rustfmt 和 registry 压缩包五份已纳入恢复包。原 cleanup 副本可能仍被历史脚本点名，保留原位。
- **研究和工程证据**。主索引收录 51,107 个路径、11,317 个不同内容。1,415 个可在本仓库可达 Git 历史按 blob 读取，1,111 个已由中央 NAS 对象目录实际读回。其余 8,791 个放入恢复包，含 R85 复核脚本、历史行情或账表副本、四线切换清单和失败记录。此处去重范围为可达 Git 和中央对象目录，各工程实例可能也持有其中一部分。
- **冻结版本**。另外核查 71 个可定位的存储命名空间，恢复 81 个原路径的源代码快照、历史证据包或与已登记服务构建匹配的可执行文件。80 个内容中，26 个在原 NAS 命名空间核实，54 个进入补充包。索引保留原字节 SHA，原始冻结 tar/zip 可以整体恢复。两个索引中的路径有少量重合。
- **保留范围**。可重建的 target、依赖、pytest/临时数据库不作为恢复集。凭据、私钥、私有目录、部分本机配置及筛查命中的敏感内容保留原位。没有将盘点对象登记为新研究或改写原策略交付。
- **性能基准和来源附件**。逐类复查扩展名后，另编入 295 个原路径，包括趋势历史轮次的 15 份性能剖析文件、跨语言账表二进制对照、来源截图和源码依赖锁。64 种不同内容中，7 种在 Git、7 种由中央 NAS 回读，其余 50 种随索引保存。

| 中央 CAS 中的包 | SHA-256 | 字节 |
| --- | --- | ---: |
| 路径索引、证据与工具链 | `831ff63745993591fd678c6c4a94d7f7efc1000fb67aa8c79541a5a6c73afb37` | 751708438 |
| 冻结包与构建补充索引 | `dc6b8b78c4cc9d23a36cb6f50fd010969a52858f991bee7dd3297ce73647bfde` | 61449663 |
| 性能基准、对账样本与来源附件 | `ee65890638bb110b7dc3333e7b52dae878cc75f32f6fd7650eee286df8bb4c5d` | 5778760 |

三个包均经中央 catalog 登记、整包读回及包内新成员逐项 SHA 核对。每个包的 `paths.json` 保存原相对路径、SHA-256、长度和取回位置。用已有 MySQL/NAS 配置，在仓库根运行以下命令。输出目录需已存在。恢复程序核对内容并保护已有的异内容文件。

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
& D:/miniconda3/envs/backtesting/python.exe -B reports/rust-backtest-migration-20261205/restore_cleanup.py qr-rust-complete-research-20261205-closed/review-r85-periods.py "$env:TEMP/review-r85-periods.py"
```

实际从归档恢复了 R85 复核脚本、四线旧回执清单、Cargo 安装包以及早期 Rust 服务冻结 tar。早期 tar 的 SHA-256 为 `23050a6707d4f242a3c91f09d65668f3957cc66b4000445d8d0b84ae23595a93`。测试覆盖从独立输出目录恢复、已存在文件保护、内容损坏拒绝以及构建入口脱离 cleanup。[恢复程序](restore_cleanup.py) · [恢复回归](../../tests/test_cleanup_recovery.py) · [Windows 工具链回归](../../tests/test_four_lane_cutover.py)

另从性能基准包恢复趋势第 66 轮审核剖析，SHA-256 为 `1cdc01ec73a1f0038e7e52aa215176e0d3b68f612a77c52c9cc85ba2aadbdddb`。Python 的 `pstats.Stats` 成功读出 470,229 次函数调用。

## 交由用户清空前的复核

2026-12-06 复查时目录含 165,388 个普通文件，共 41,092,447,894 字节。相比初次清点，多出的 2,137 个 Rust 构建文件全部位于 `target/debug`，另有 182 个本轮收尾文件。旧安装配置分别属于测试夹具、已结束的工程演练及预检副本。三个一次性测试各自生成了一对审核和签发用的私钥，验旧回执只使用公钥，六个测试私钥均可随夹具清除。现用服务从安装目录读取配置和密钥。

只新增归档了一份 56 字节的 `worker-service.stderr`。它含两条 `worker: service_unavailable`，已在原工程命名空间 `qr_bt_eng_rust_order_5761062043_` 按 SHA-256 `bb39e093ef464917ed79dcdf6287d9326d88b2e211041032f0ed2a4e02f9cf1b` 登记并读回。原 `rust-standard-order-research` 实例仍持有旧日志句柄。队列排空后用同一构建、端口及队列重新启动，两个进程改向安装目录写日志。历史运行 `6ea0af60ddcf47faa814d824129e1a90` 的两户账表重新验签通过，日常四线服务也通过状态查询。

AER 旧验收程序的可执行文件已在原工程 NAS 中核对，SHA-256 为 `87b3744cab82c30d8dc74eef2f4d43f64d0c3eb0edf75c301d579685eda39097`。原样例按该摘要取回。新样例把当次实际使用的可执行文件路径作为第三个参数传给[验收脚本](../../rust/backtest-service/tests/aer_formation_tables_fixture.py)。

安装计划中有一处旧绝对路径属于 FIRE44-01 的历史工程复现。旧签回执 `aa711b60d3764c75a574714df3a8cbe6` 已验回 21 户、210 张表。只有用**原构建原样重算**时，才需要按冻结路径临时还原 `rust-fire-special-source-assessment-20261205/FIRE44-01/service-plan.json`。已用本页恢复程序在独立目录取回并核对 55,994 字节及 SHA-256 `e9152128aa6dad3f759a569d118067064c44081ce8257704c3147f7124cf1f1d`。

本次未删除 cleanup 内容。Windows 删除访问检查已覆盖普通文件、目录和 1,865 个符号链接，检查链接时只打开链接本身。用户可清空本次核对的目录内容，删除符号链接时保留链接所指向的外部文件和目录。

无公钥版本部署前再次按相同范围检查，仍为 165,388 个普通文件、41,092,447,894 字节，交接后新增写入数为零。本轮未从 cleanup 迁移文件。新构建、服务日志和工程回归均使用独立于 cleanup 的位置。[已部署版本](keyless-receipts.md)

## 第三轮金融反例

独立复核针对 `dfa7fc5ec`。以下两个 ZIP 已在中央 NAS 登记，并逐成员读回核对。用现有 `CentralStore().resolve(SHA256)` 可取得原包。[回归入口与逐项预期](../../tests/engineering/README.md#已复现的金融反例)

| 内容 | SHA-256 | 字节 |
| --- | --- | ---: |
| 原始复现驱动、Cargo 清单及锁文件、修复前的独立复核输出。驱动包含六份 JSON 样例的生成逻辑 | `2fcf82a7113d3105757c68da6af2657d930ceacc08ba81bd00745323727cd622` | 20,176 |
| 修复前四例失败日志与修复后完整 Cargo 测试日志 | `1b0206dafdc77de2f485c889ebd7de75dc68f4d886f1234da9a8ecd78efb72a2` | 73,283 |
