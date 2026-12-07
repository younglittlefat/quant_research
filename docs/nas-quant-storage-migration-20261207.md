# NAS 量化数据与服务迁移需求（2026-12-07）

## 1. 目标与目录映射

将 `backtesting` / `quant-research` 活跃数据及容器服务统一迁至 `/vol5`，旧备份归档至 `/vol2/1000/quant_backup`，并适配本机 Windows、WSL 与代码仓中的路径引用。

| 类别 | 源路径 | 目标路径 | 体积 / 说明 |
| --- | --- | --- | --- |
| 归档主目录 | `/vol4/1000/backtesting_archive` | `/vol5/1000/quant/backtesting_archive` | 海量小文件（含 90.7 万+ sha256 对象），SMB 对应 `\\FNOS\quant\backtesting_archive` |
| MySQL 数据与编排 | `/vol2/1000/mysql84` | `/vol5/1000/quant/mysql84` | 184 GB（`data/` 属主 `trim-media:Users`，`secrets/` 权限 `600`） |
| Docker 运行目录 | `/vol4/docker` | `/vol5/docker` | 7.8 GB，承载 `mysql84-poc` 与 `chromium`（`chromium` 仅挂载 `/vol1/1000/config`） |
| 旧 MySQL 备份 | `/vol4/1000/backup2/backtesting` | `/vol2/1000/quant_backup/backup2_backtesting` | 9.7 GB |
| 旧研报退役备份 | `/vol3/1000/backtesting_archive_backup` | `/vol2/1000/quant_backup/backtesting_archive_backup` | 历史 PDF 退役备份与 `cold_archives` |
| 旧快照目录 | `/vol4/1000/.bt_snapshots` | `/vol2/1000/quant_backup/bt_snapshots` | 2026-08-17/22 快照 |

说明：MySQL 内部表（`qr_object`、`qr_bt_eng_rust_four_lane_object`、`research_artifact_blob_ref`）均存储逻辑协议 `bt-archive://quant_research/...`，无需修改数据库记录。

---

## 2. 自动交易与定时任务时间窗口（避坑约束）

实测本机 Windows 计划任务（`ops/daily/schedule.json` 及 `TaskScheduler`）依赖关系如下：

| 时间 | 任务 | 依赖 MySQL | 依赖 `backtesting_archive` | 结论 |
| --- | --- | --- | --- | --- |
| `09:29:52` / `22:55:00` | `QuantResearch-TrendShadow-20261119` | 是 | **是（任务动作硬编码旧路径）** | 窗口内禁停服务；迁移后须更新该计划任务路径 |
| `09:35` / `09:50` / `10:10` / `13:05` | `QuantResearch-Daily-trade` | **是**（读写交易状态与历史） | 否 | 窗口内禁停 MySQL/Docker |
| `22:20` ~ `23:30`、`08:35` ~ `09:30` | `backend` / `refresh` / `after-close` / `pcf` / `signals` | **是** | 否 | 夜间与盘前禁停 MySQL/Docker |

**安全执行节奏**：
- **在线预同步（随时可跑，不停服务）**：用 `ionice -c 3 rsync -aH` 先把 `backtesting_archive` 预同步到 `/vol5/1000/quant/backtesting_archive`，以及把三个旧备份目录同步到 `/vol2/1000/quant_backup/`。
- **停机切换窗口**：安排在 **`10:25 ~ 12:55`** 或 **`13:30 ~ 22:00`**（推荐 `13:30` 后，全天无交易任务，时间充裕）。

---

## 3. 迁移与适配步骤

### 步骤一：在线预同步（不停机）
1. 在 NAS 上执行 `ionice -c 3 rsync -aH /vol4/1000/backtesting_archive/ /vol5/1000/quant/backtesting_archive/`。
2. 在 NAS 上将三个旧备份目录同步到 `/vol2/1000/quant_backup/` 下对应子目录。

### 步骤二：停机切换（在 `10:25~12:55` 或 `13:30~22:00` 窗口执行）
1. **停本机回测服务**：停止 `BacktestEngineering` 下正在运行的 serve/worker 进程（`four-lane-rust`、`rust-standard-orders`、`census-11-reserves`、`reserves-dividend-clock`、`fsta-salvage`）。
2. **归档最终增量同步**：`rsync -aH --delete /vol4/1000/backtesting_archive/ /vol5/1000/quant/backtesting_archive/`。
3. **停 MySQL 与 Docker**：
   - `docker compose -f /vol2/1000/mysql84/compose/compose.yaml down`
   - 停 `chromium` 容器并停止 `docker.service`（`systemctl stop docker.service docker.socket`）。
4. **迁移 MySQL 与 Docker 目录**：
   - 保留属主与权限拷贝 MySQL：`rsync -aH /vol2/1000/mysql84/ /vol5/1000/quant/mysql84/`（确认 `data/` 仍为 `trim-media:Users 700`，`secrets/*` 为 `600`）。
   - 保留属主与权限拷贝 Docker：`rsync -aH /vol4/docker/ /vol5/docker/`。
5. **改配置并拉起服务**：
   - 将 `/etc/docker/daemon.json` 中的 `"data-root"` 由 `/vol4/docker` 改为 `/vol5/docker`，启动 `docker.service`。
   - 启动 `chromium` 容器。
   - 修改 `/vol5/1000/quant/mysql84/compose/compose.yaml` 中 3 处 `/vol2/1000/mysql84` 为 `/vol5/1000/quant/mysql84`，执行 `docker compose up -d` 并等待 `mysql84-poc` 变为 `healthy`。

### 步骤三：本机与代码仓适配
1. **Windows 用户环境变量**：
   - `BT_ARCHIVE_ROOT` → `\\FNOS\quant\backtesting_archive`
   - `BT_LEGACY_ARTIFACT_URI_MAP` → `\\FNOS\quant\backtesting_archive\research_reports\manifests\20260822_research_report_inactive_storage_cleanup_v1\legacy_uri_map_final.jsonl`
2. **本机回测服务安装目录**：
   - 更新 `%LOCALAPPDATA%\QuantResearch\BacktestEngineering\active-release*.txt` 对应 12 个 release 的 `installation.json`（将 `archive_root`、`work_root` 中的 `\\FNOS\backtesting_archive` 替换为 `\\FNOS\quant\backtesting_archive`），重启所需服务。
3. **Windows 计划任务**：
   - 更新 `QuantResearch-TrendShadow-20261119` 的启动参数，将 `//FNOS/backtesting_archive/...` 与 `\\FNOS\backtesting_archive\...` 替换为 `quant\backtesting_archive`。
4. **WSL**：
   - 更新 `/etc/fstab` 为挂载 `//192.168.1.9/quant/backtesting_archive` 到 `/mnt/backtesting_archive` 并重新挂载（`~/.profile` 中的 `/mnt/backtesting_archive` 路径保持可用）。
5. **代码仓硬编码路径更新**：
   - `quant-research`：`ops/aer_base/through-2026-09-30.json`、`ops/aer_base/through-2026-11-17.json`、`src/quant_research/continuity/native_execution_rule_profiles.json`、`src/quant_research/continuity/models/period_fire_fixture.py`、`docs/unified-storage-usage.md`、`ops/backtest_service/README.md`。
   - `backtesting`：`config/local/nas_mysql84_*.compose.example.yaml`、`scripts/ops/nas_mysql84_backup.sh`（默认备份路径改到 `/vol2/1000/quant_backup/backup2_backtesting/mysql/qlib_data`）及其他 `scripts/ops/nas_mysql84_*.sh`、`scripts/ops/wsl_mysql_sync_nas_app_password.py` 中的 `/vol2/1000/mysql84`。

---

## 4. 最小验收与清理边界

- **Docker 与 MySQL**：`docker info` 显示 `Docker Root Dir: /vol5/docker`；`mysql84-poc` 与 `chromium` 均 `Up` 且 MySQL `healthy`；`docker inspect mysql84-poc` 确认挂载全部指向 `/vol5/1000/quant/mysql84`；本机连 `192.168.1.9:3306` 查询正常。
- **统一存储**：新环境变量生效后，`storage status` 与 `storage object` 从 `\\FNOS\quant\backtesting_archive` 验字节读回成功；WSL `/mnt/backtesting_archive` 可读。
- **回测服务与定时任务**：`four-lane-rust` 服务重启正常，`client.ps1 verify` 可读回历史运行；`QuantResearch-TrendShadow-20261119` 路径指向新位置。
- **旧数据清理**：按用户确认，非 MySQL 目录按“复制 → 校验无差异 → 删除源目录”推进；MySQL 与 Docker 源目录待停机切换验收后再按同样口径清理。

---

## 5. 执行进度登记

| 日期时间（CST） | 项目 | 源路径 → 目标路径 | 状态 | 校验与清理 |
| --- | --- | --- | --- | --- |
| 2026-12-07 10:01 | 旧 MySQL 备份 | `/vol4/1000/backup2/backtesting` → `/vol2/1000/quant_backup/backup2_backtesting` | **已完成** | `rsync -aH` 拷贝 10,346,654,516 字节（5 文件）；`rsync -aHnc --delete --itemize-changes` 0 差异通过；已删除源目录 |
| 2026-12-07 10:34 | 旧研报退役备份 | `/vol3/1000/backtesting_archive_backup` → `/vol2/1000/quant_backup/backtesting_archive_backup` | **已完成** | `rsync -aH` 拷贝 222,999,575,711 字节（128,636 文件）；`rsync -aHn --delete --itemize-changes` 0 文件差异通过；已删除源目录 |
| 2026-12-07 22:24 ~ 2026-12-08 00:12 | 归档主目录 | `/vol4/1000/backtesting_archive` → `/vol5/1000/quant/backtesting_archive` | **已完成** | `rsync -aH` 拷贝 5,721,361 文件（1,472,815,682,734 字节 / 1.47 TB），`TrendShadow` 增量 0 差异；Windows 环境变量、12 个 `BacktestEngineering` release（含 Rust `rust_engineering_root_identity` 更新并拉起 `four-lane-rust`）、`QuantResearch-TrendShadow-20261119` 计划任务、WSL `/etc/fstab` 及双仓代码路径均已切换并通过 `storage object` 验签读回；源目录 `/vol4/1000/backtesting_archive` 已于 2026-12-08 00:12 彻底删除 |
| 2026-12-07 22:30 | `/vol5` 退役目录清理 | 删除 `working/all-lane-period-coverage-20261006`（114G）、`period_readbacks/...`（177G）、149 个非活跃 `tests/*`、`ops_diagnostics`、顶层 `working` | **已完成** | 保留 8 个活跃 release 依赖的测试目录，共释放 **437.89 GiB** |
| 2026-12-07 22:40 | 方案 B 小文件打包 | `/vol5/.../quant_research/objects/sha256`（`< 64 KB` 对象）→ `objects/packs/pack-0001..0008.tar` + `index.sqlite` | **已完成** | 耗时 9m45s，打包并逐对象验签清理 **745,370 个小文件**（收敛为 8 个 `.tar` 卷）；实测 `quant-research storage object` 与 `backtesting resolve_bt_archive_uri` 从打包卷验签读回均通过 |
| 2026-12-07 23:35 | 旧快照目录 | `/vol4/1000/.bt_snapshots`（4 个 8 月只读 btrfs 整卷快照） | **已完成（直接删除）** | 经用户确认后执行 `btrfs subvolume delete` 并移除空目录，现网 `/vol4/1000/backup2/照片视频` 完好 |
| 2026-12-07 12:03 | MySQL + Docker | `/vol2/1000/mysql84` → `/vol5/1000/quant/mysql84`；`/vol4/docker` → `/vol5/docker` | **已完成** | `rsync -aH` 分别拷贝 87,694 文件（5.04 GB）与 1,345 文件（196.6 GB），`rsync -aHn --delete` 0 差异；`Docker Root Dir` 已切 `/vol5/docker`，`chromium` 与 `mysql84-poc` 均 `Up (healthy)`；本机实测 1,096 表、`qr_object=907,525`、`qr_bt_eng_rust_four_lane_object=9,440` 全一致；旧目录 `/vol4/docker` 与 `/vol2/1000/mysql84` 已删除 |
