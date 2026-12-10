# R106 stage1：cash gate 与 Top1 工程交付

2026-12-11；起点 `a4a9de083c2eadb7f108723d134b47dc435f682e`。本工作树实施，未提交、未初始化 R106 正式 batch、未读取或优化正式候选收益。Root 集成后再决定研究冻结。

## 交付结论

- 已实施版本化 `cash_gate_v1`，公开菜单 `off / positive_score`。`score > 0` 在排序前筛选；NaN、零、负数及 -999 不入选。保留 `method=max` 跨席位同分留现金、原波动缩放、cap、分母 top_k；neighbor 同门控、分母 top_k+1，不重归一。
- 新门控批次要求 `base_policy=broad_liquid_20`，Base 完全独立。主板 15 席上限、100 股整手及独立 slots 沿原实现。ETF `top_k=1 / cap=1.0` 原校验已支持，未添加另一套构造抽象。Rust、资金、服务、预算、C5、finalist 与 seal 未变。
- 已核默认 Rust 的 8 个工程运行、68 个账户、802 张账表。三适配器均实际买入后按空目标卖清；正常/双成本在下一日成交，延迟情景再晚一日。未满席位留有真实现金，全现金账户保持本金及零持仓。ETF legacy/off 的全部 126 张账表 SHA 相等。
- **非货币/非纯债进攻 ETF 分类池未准入**。有界核查已结束，未改变现有池或删除退市基金。Root 已决定 C 可另行冻结原全市场 ETF 池上的相对动量/量能持续 + Top1/cash_gate；该替代不表示分类排除已完成。A/B/D 不受此缺口阻挡。

## 代码与语义边界

实现文件为 [schema.py](../../../src/quant_research_blind_oracle/schema.py)、[market.py](../../../src/quant_research_blind_oracle/adapters/market.py)、[oracle.py](../../../src/quant_research_blind_oracle/oracle.py)、[feedback.py](../../../src/quant_research_blind_oracle/feedback.py)、[evaluator.py](../../../src/quant_research_blind_oracle/evaluator.py)。永久反例在 [test_cash_gate.py](../../../tests/engineering/blind_oracle/test_cash_gate.py)；操作入口见 [README](../../../ops/blind_oracle/README.md)。精确源码 SHA 及受保护路径身份见 [code-input-summary.json](code-input-summary.json)。

旧配置不增加字段、不改写记录；新配置必须同时声明 construction_version 和 gate 菜单。新菜单允许 off 时省略 gate 等同 off；显式 off 在定义/噪声种子/波次去重及形成合同前规范化为原五字段。三个适配器与 `main@a4a9de083` 原构造函数的 coupled/broad 两种 Base 模式逐目标 exact；原反馈金样摘要仍由现有测试验收。

正分模式拒绝 long_short。空目标字典保留在每个形成日，原执行服务按原 next-open / 延迟 / 可成交约束处理；不是“无指令”。本次真实样例没有停牌/跌停，未声称受限日也能立即卖清；这些限制及 T+1 未改实现。原已有工程用例随适用门禁复验，不新增重复金融测试矩阵。

仅 positive_score 的反馈使用以下冻结缺失编码：逐日 rank IC、monotonicity 未定义时编码为 0；无持仓的 bootstrap 样本 holding age 编码为现有最小值 1。**它们不是实测 IC=0、也不是实际持有 1 日**。零收益 V2 固定 fail；恒定非零、非有限收益及其他非法数据继续拒绝。没有新增公开有效数/仓位/日期/代码/来源字段，所有反馈仍过原 allowlist。完整反馈的原有粗粒度统计不被宣称具备新的普适无侧信道证明。

V1 `private_exposure` 从验过的持仓和现金/NAV 读取，含日期、收盘目标 gross、实际 gross、cash_fraction；只进入私有审计 ledger。目标与实际分别保存，现金不由 1-gross 猜测（应收等可使两者不相加为 1）。V2/V3 仍沿原只取必要账户结果的路径，不增加公开诊断。

## 真实服务证据与失败保留

完整运行、trial、definition、输入/形成引用和归档摘要见 [service-evidence.json](service-evidence.json)。环境 engineering，构建 `3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039`。使用现有 ServiceClient/default Rust 安装，顺序提交、没有新 worker 或服务进程；工程状态 namespace `qr_bt_eng_rust_four_lane_`，工程根 `\\FNOS\quant\backtesting_archive\quant_research\research\four-lane-rust`，与生产证据根分离。每个运行均通过完成作业核对、`verify(..., tables=True)` 和实际账表摘要回读。

固定输入是 2025-01-02 至 2025-01-24 的单载体工程探针，主板 600000.SH、ETF/AER 510050.SH；前五个形成日正分，其后 -1。候选 k=1、cap=1、vol=1、step=1；neighbor k=2。收益未用于挑选样例或评价策略。

| 工程样例 | run_id | 账户 / 表 |
| --- | --- | --- |
| 主板 buy→cash | 88b40e102cd940b79f41dc953a9c2fb1 | 9 / 72 |
| ETF buy→cash | 290b226b947a4a068187497a1e0ca211 | 9 / 126 |
| AER buy→cash | d7885c72adce453a9104445d2348375e | 9 / 99 |
| 主板全现金 | 8d3127ddcadf4cd2921b311d7bc9558c | 9 / 72 |
| ETF 全现金 | fe5e0b954e6944dd8fabcbf47ee63962 | 9 / 126 |
| AER 全现金 V1 | d6f1dccf58894b3d89b7386fc018ab8f | 5 / 55 |
| ETF legacy | b62fcee07c644318b5fa2a80156f0f2d | 9 / 126 |
| ETF explicit off | 828790a211e6439c9d36a6881e5bbee1 | 9 / 126 |

保留失败及修复关联：

1. 初次合成 tie 断言误以为 fixture 全部六标的一直可买，实际有新上市/不可买日；改为按实际可买且波动有效的席位判断跨 k 同分，未改构造规则。
2. 首轮三个真实清仓测试的账户/现金/卖出断言均通过，但测试打印错误读取不存在的 receipt.definition_sha256 而失败。定义摘要从 status/verified_plan 取得。三个成功运行后续仅 readback，没有重算。
3. 全现金主板的 Rust 账户成功，旧 Python 反馈读取空 orders 的可选 old_quantity 列失败。evaluator 只在 positive_score 且 orders.empty 时生成空的 retention 序列；原 `8d3127…` 读回通过。ETF/AER 不需要此修复。
4. 有界目录检索一次 MySQL REGEXP 语法失败，改为固定 LIKE 条件；不影响分类结论。未进行全量补采或反复尝试。

验证记录：cash gate 专项 9 passed（原成功运行全部 readback），包含 NaN/零/负数/同分、未满席位、两个半池输入隔离、版本拒绝、旧身份、V2 波次重复、私有诊断与公开 allowlist。NumPy 的未定义相关系数/旧模式全 NaN 负例保留预期 warnings。适用全仓门禁结果见下方交付验收记录。

## ETF 分类来源与边界

对实际冻结包、raw master、现有 NAS 表和有限目录命中进行了验字节核对；未浏览/采集新供应商数据，不把有界未命中当成全 NAS 不存在。

| 原件 | SHA-256 / bytes | 已证实与缺口 |
| --- | --- | --- |
| ETF packet | `987da1b89c5035e95672e6fc120ba20dd46689c4a915435939d4212268a81bad` / 58,609,768 | 1,878 个目录实体，含 131 退市；仅 cname/csname/list_date/delist_date/list_status/exchange/ts_code |
| 包内 raw/master.zip | `f45edebd9e32d94256546bcf38f86f0588e3d0282a8472faaea1cbff3b95a665` / 139,833 | 2026-12-08 抓取；基金页面无分类、原公告或分类可用日期 |
| fund_basic L 页面 | `6e61be64b1da3119515d44dff256bdba62626b7c13dc95320a1a114de4862535` / 159,440 | 2,296 行，仅 ts_code/name/list_date/delist_date/status |
| fund_basic D 页面 | `c3ab2fe441a58158ab9131d9905781a95a92afbf4f3994f6225421e00811e400` / 52,138 | 682 行，同上字段，不能据此判历史类别 |
| etf_basic L 页面 | `79ae7a71254db14f639433a00231d03e55b3bcf8fb998b996a2261bdb7c403fb` / 302,083 | 2,155 行，仅代码/名称/上市状态字段 |
| etf_basic D 页面 | `48be69495a4995654212943bb2c39117f10dc9f9ed779d5f75f3b89996b14e96` / 30,015 | 217 行，同上 |
| 历史 fund_basic_snapshot.csv | `7a5baf7f02f53a1f6b1877fca94a02e900ac8518687e7b68af9234ca190da906` / 10,786,043 | AER iter184 的四个目录引用同一对象；28,984 行，有 fund_type/invest_type/found_date 等，但无分类公告日期/历史修订版本/生效区间；债券型不等同已证实纯债 |

现有 `fund_info` 表字段为 id/code/name/fund_type/manager/status/establish_date/created_at/updated_at，实际 0 行。`created_at/updated_at` 即使有值也不证明分类历史可用时点。snapshot 的 found_date/issue_date 也不能证明当前分类从设立起一直有效。未采用按今天名单、当前名称关键词或事后收益/波动过滤。

分类子项的精确缺口：每只基金可追溯的设立合同/类别变更公告原件、披露时点、适用区间、修订链和足以区分货币/纯债的投资范围证据；包括历史退市实体。缺口解决前无分类 eligibility 版本、无“PIT分类边界测试通过”的声明。最小可执行替代是继续现有冻结全池及其上市/退市边界，明确不称为分类排除池。

## 四批冻结示例与预检

以下是 Root 后续冻结的工程可用菜单示例，不是已冻结批次，不设定新的预算/阈值/C5。这三个字段须从本轮原授权和中央当前值取得，绝不可填 0 重置。每批固定 `construction_version="cash_gate_v1"`、`base_policy="broad_liquid_20"`、`finalist_rank_by="excess_cagr_band"`。

| 批 | adapter / asset_split | top_k | vol | cap | step | cash_gate |
| --- | --- | --- | --- | --- | --- | --- |
| A 主板稳态领涨 | trend_mainboard / true | 5,8,10 | 0.5,1.0 | 0.2,0.35 | 10,20 | off,positive_score |
| B 主板压缩后突破 | trend_mainboard / true | 5,8,10 | 0.5,1.0 | 0.2,0.35 | 5,10 | off,positive_score |
| C 原全市场 ETF 替代 | trend_etf / true | 1,2,3 | 0.5,1.0 | 0.5,1.0 | 5,10,20 | off,positive_score |
| D 既有 AER17 | aer_etf / false | 1,2,3 | 0.5,1.0 | 0.5,1.0 | 5,20 | off,positive_score |

C 采用的是 Root 已明确的新替代方向，不满足原“非货币非纯债池”；分类排除仍待完成。D 的既有 17 池和公开 feature 名单不变。主板 Early supplement 继续按原已准入环境绑定。

一个 ETF 菜单片段（须合并本轮预算、阈值、noise_scale、finalist_limit 及真实 c5_baseline 后方可初始化）：

```json
{"adapter":"aer_etf","asset_split":false,"construction_version":"cash_gate_v1",
 "base_policy":"broad_liquid_20","finalist_rank_by":"excess_cagr_band",
 "menu":{"top_k":[1,2,3],"volatility_target":[0.5,1.0],"weight_cap":[0.5,1.0],
         "rebalance_step":[5,20],"mode":["long_only"],"cash_gate":["off","positive_score"]}}
```

Proposer 单次构造示例：`{"top_k":1,"volatility_target":1.0,"weight_cap":1.0,"rebalance_step":5,"mode":"long_only","cash_gate":"positive_score"}`。评分仍须符合既有沙箱有限数要求；用 fillna(...,-999) 表达缺失，不扩大信号语法。

```powershell
$env:PYTHONPATH="$((Get-Location).Path)/src;$((Get-Location).Path)"
$env:PYTHONUTF8='1'
$python='D:/miniconda3/envs/backtesting/python.exe'
& $python -c "import quant_research_blind_oracle; print(quant_research_blind_oracle.__file__)"
# 仅检查菜单；config.json 是 Root 尚未初始化的完整冻结草案。
& $python -c "import json; from quant_research_blind_oracle.schema import ConstructionMenu; c=json.load(open('config.json')); m=ConstructionMenu(**c['menu']); assert c['construction_version']=='cash_gate_v1'; assert c['base_policy']=='broad_liquid_20'; print(m.record())"
# Root 完成正式初始化后，在交给 Proposer 前使用原入口：
& $python -m ops.blind_oracle.mcp_server --campaign CAMPAIGN --factory ops.blind_oracle.cli:make_oracle --preflight
```

本交付的原账复验命令如下。Python 读取 JSON 保留时间字符串；readback 不新算成功账户。

```powershell
$env:BT_ARCHIVE_ROOT='\\FNOS\quant\backtesting_archive'
$env:BLIND_CASH_READBACK = & $python -c "import json; d=json.load(open('reports/blind-oracle-r106-20261211/stage1/service-evidence.json')); print(json.dumps(d['readback_runs']))"
& $python -B -m pytest -q tests/engineering/blind_oracle/test_cash_gate.py
# 全仓适用门禁使用离线工程fixtures，防止自动触发旧长期真实样例：
Remove-Item Env:BT_ARCHIVE_ROOT -ErrorAction SilentlyContinue
& ./ops/verify_gate.ps1
```

## 交付验收记录

`ops/verify_gate.ps1` 已通过：docs + Python，180 passed、11 skipped、2 个上述旧模式负例 warnings，90.21 秒。11 个跳过项为需显式 NAS 的真实服务用例；本次现金专项已有单独真实服务证据。未改 Rust 或服务构建，无需构建/发布及 Full 门禁。`git diff --check` 通过，受保护路径 diff 为空，源码摘要已与最终文件核对。

工作树：`C:\Users\zijunliu\.t3\worktrees\quant-research\t3-05286bbb-4df66676c7f6eb0c`。10 个交付文件：上述 5 个 src、1 个测试、ops README、本 README、code-input-summary.json、service-evidence.json。无提交、无主树改动、无新增正式研究任务。分类池原件与 PIT 准入未完成；本次不承诺完整历史样本的新侧信道安全证明。Root 后续负责集成、提交、正式四批冻结及 worktree 清理。

Root 集成验收（2026-12-11）：10 文件逐字复制并核摘要，在主工作树按上述 readback map 独立复验全部 8 个原成功运行，9 个专项测试通过（12.29s），未重算账户。已审查 5 个实现文件、测试及实际账表断言；Rust 与受保护股票执行路径无变更。表内 A/B 的旧示例已改为本次稳态领涨/压缩后突破分工，此修正只涉及文档。分类池保持未准入。
