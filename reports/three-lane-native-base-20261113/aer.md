# AER 真实每日 Base 原生生成：工程交接

本次只移植现行 `research_top1_signal_adaptive_etf._compute_adaptive_etf_true_top1_decision` 的实际每日路径；旧工程仅作隔离工程 oracle。纯代码在 `src/quant_research_signals/aer_deployed.py` 和 `aer_deployed_components.py`，运行时源边界在 `src/quant_research_signal_runtime/aer_deployed.py`。实际合同为 `score_gt_neg0p0025_cap25`，模型 `wf_external_plus_endogenous_excess20_cap25`，阈值严格 `-0.0025`、弱信号宽基权重上限 0.25。21 个原始价格帧及 Shibor、HSGT、国债曲线、LPR 四帧由运行时注入；每个 `as_of` 在模型前物理截断，两个合成未来日期只用于状态决策。15 特征岭回归 `lambda=1`、年度训练 `< Jan 1`、至少 504 个完整行、20 日向前超额标签随前缀成熟。没有旧 `tools`、旧工程模块、数据库或文件 IO 进入纯包。

## 当前工程验证

本轮 C889 扩展后源码 SHA：纯主模块 `bc03d6b5f4be1bc3219149707bde3023271cb978b254bfc18903fb293046956d`、组件 `262b1028275a0aa0433281b35a15196d83d7c8febdfe8bceabb2b84d8b79cc25`、运行时 `a48f309edd5234040ef1b12b25faa9040f751e3994b22f822ed24c02e3a0753b`。三个全名模块在 stream identity 中分别占键，不相互覆盖。

- 最新扩展留存源 `f1d7490960e3fe93b4712c02772d1dd3f39da454bda723a18572367860ae3ad7` 的 2026-11-13 加七个原边界，共 8 日旧新完整 core/目标/分数 exact，零 epsilon。旧函数 25 fetch 由同一扩展留存帧在隔离工程 oracle 注入；14 个旧计算相关模块原件留存并在运行前后逐 SHA 稳定。`aer/oracle-final-eight-frozen/receipt.json`：wall 43.818 秒、CPU 39.141 秒、峰值 working set 176,058,368 字节。11-13 日 21 价格帧有当日价格，Shibor/HSGT 截 11-12、LPR 截 08-20、收益率曲线截 06-09；旧部署 ffill 仍按原规则，宏观来源新鲜度/首发 PIT 准入未证明。
- C889 首十日和扩至 209 日：九个原失败日保持 `NO_NEW_INSTRUCTION`/空决策/无目标事件，200 个早期成功日逐日与保存完整 core JSON、目标、分数及 25 路 rows/max_date exact，零 epsilon。早窗源与最新八日同为上述扩展源；官方合并日历 SHA `e0bad41453400aed46f035af18a5c07616376836fa5e0d0f6737fb0362a280de`。首十日 wall 18.106 秒；续 199 日 wall 361.032 秒、CPU 339.344 秒；后者进程退出后未取到可靠 RSS，明确未知。209 条 partial 及回执原字节另留 `checkpoint-209/`；其验证 ref SHA `2d48770c67973c7d0179044250fb54f874d014421929897121997998e0816a81`，在工作 partial 最终重命名后仍能回读。

- 完整流从上述 209 日续算新增 1454 日，形成 2020-01-02 至 2026-11-13 的 1663 条真实逐前缀决策。**1454 日续跑** wall 4688.750 秒、CPU 4431.750 秒、进程峰值 working set 150,409,216 字节；这不是 1663 日从零生成耗时。`decisions.jsonl` SHA `f74aea1bfe5c9117aec16f811c7669085ca752924b88a3faf486f5f51398a433`，完整 batch SHA `ac13d3c4a9aea48e474d72302da79d1168e840c87072361713db20e5af7b4572`。`load_c889_base_prefixes` 只读复核得 1663 行、九个无指令及 1654 个目标事件。运行前后完整三模块代码 SHA 与同一 stream identity 相符。
- 跨留存版本的旧 1636 日**严格全字段 exact 未通过**，原 `c889-validation/full-stream-validation/receipt.json` 保留 `status=failed`。对照细分为：旧保存成功目标 **1627/1627 exact**；九失败语义 exact；完整 core **1635/1636 exact**；25 路输入调用 **1619/1636 exact**。2026-08-20 至 09-10 的 16 日，当前 LPR 源比旧保存多 08-20 一行，core/目标/分数仍 exact。2026-09-30 旧保存当时无当日 000300.SH、Shibor、HSGT，当前留存有三者当日行，旧分数 `0.0128188262`、新分数 `0.0079883747`，目标同为 `511260.SH: 1.0`。将当前同一 25 源注入旧函数，该日完整 core exact；原件及 14 个旧计算相关模块 SHA 稳定见 `aer/oracle-2026-09-30-frozen/receipt.json`。17 日逐例输入差异、分数边界及严格失败 ref 见 `c889-validation/full-stream-validation/vintage-audit.json`（SHA `8afbef72baa4b0ae053871c1cc9ba6353c747190722bbbde85082ab9e28f596f`）。不能把跨版本 1636 日声明为全 core exact，也不能为匹配旧源改公式或伪造缺行。
- 限定来源版本的 Base manifest 为 `c889-validation/full-stream-validation/base-manifest.json`（SHA `7a49e8b8fbc0af52221bf20063a59711d36245c6fa51cdfb7bdd5088c04b1e1a`）；它引用完整流、209 日原件验证及本次 vintage 审计，已由 `load_base` 对 schema、全部来源/批次 refs、官方日历、源码、逐行记录自检通过。此工程 Base 已供 Root 完成下述八窗准备与六个代表账户验收；正式发布及科学晋级不由工程验证替代。

- 较早一般路径七日验证保存在 `aer/oracle-final-seven/receipt.json`；其 basename 源码键覆盖问题由同目录 `source-identity-correction.json` 追加更正，原件不改。该验证的旧代码身份已由上述最终八日同源验证取代。
- 合成未来行不变性及 stream partial 绑定三个全名模块源码 SHA、源身份、完整日期序列 SHA、执行环境、逐行 receipt 复核、rename 后完成回执恢复：`tests/test_aer_deployed.py` 3 passed；所选五文件 `ruff F821/F401/F811` 通过。最终完成前复核源码运行前后 SHA，变动即拒绝。stream 测试为内存 fixture，不称真实整流已生成。
- `generate_stream(ref, dates, destination)` 一次验证并加载 25 源，逐日按前缀调用原生模型；普通成功流返回可供原 `aer_actual.load_prefixes` 消费的 `decisions_ref` 与 `batch_result_ref`。C889 有限流另由 `load_c889_base_prefixes` 读取。`freeze_base` 可生成新流并写完整 Base manifest；本次已生成流由工程入口按同一字段组合 manifest，再调用 `load_base` 自检，不重算 1663 日。失败保留 partial JSONL 和身份回执；同源、同日期、同代码、同环境且逐行 receipt 完整才可续跑。重命名后若回执写入中断，可核完整旧 partial SHA 与每行后恢复完成回执；没有最终回执不能消费。未写中央状态。

## 来源与最新日

NAS 工程根为 `\\FNOS\backtesting_archive\quant_research\tests\three-lane-native-base-20261113\aer`。`input-retention/sources/manifest.json`（SHA `8a9321ec9e4381e323adae602cb9186c9af3dba3e29f8d742e44f9a9b818eb2e`）只读留存原生产 DB 25 件。21 价格/指数帧及 Shibor/HSGT 到 2026-11-12；国债曲线仅到 2026-06-09，LPR 到 2026-08-20。旧生产 ffill 语义被保留，但滞后来源不等于最新或首发 PIT 准入。

`source-probe/index-daily-20261112-13.json` 是一次实际供应商指数请求原响应：000300.SH 两日各一行；11-12 与 DB raw open/close exact。前轮已留存的 `trend/fund-daily-tail/20261112.json`、`20261113.json` 对模型 20 只 ETF 各有 20/20 行；11-12 同日与 DB raw open/close 20/20 exact。完整 SHA/bytes、逐载体比较在 `source-probe/receipt.json`。`source-extension-1113-02/manifest.json` 对 21 路价格追加 11-13，四宏观帧及其原缺口不变，作为混合当前版本工程输入；第一次扩展尝试因 DB Decimal 和供应商 float 混合导致 parquet 类型错误，未完成目录 `source-extension-1113` 保留，修复后使用新目录。扩展源已通过原生 11-13 单日同源旧函数 core exact 与完整 1663 日因果流检查；宏观新鲜度、历史首发 PIT 来源准入及 11-13 执行 Snapshot 尚未证明。

## 2020 年初的原件边界

现行旧生产函数在 2020-01-02 和 01-15 均因 588000.SH 上市前无日行情报 `RuntimeError`；原生一般入口同样拒绝空前缀，实际两边错误见 `aer/early-boundaries.json`。不能以 11-16 作为 2020 年度隐含起点。用户本轮已明确批准将旧 C889 有限历史语义**仅用于新框架真实 Base**，须逐项核对，不能借此准入新候选。原 `C889 parent finite historical representation policy v1` SHA `7bf4b1d65c7c821ae7d558d9981ab18902954ce0e98a81e0b78e9a6102d078bc` 原限 AER234-05、AER235-01、AER235-02、AER235-04、AER235-05 的 `cash_start_2020` 与 `continuous`，原 5 万元空仓、504 训练行/20 日标签/44 列风险与必需腿不变。政策原件可从 `aer_actual._load_c889_prefixes` 中 `proof['policy_ref']` 按 SHA 回读；连续窗 Base proof SHA `f27a82bd463c37c46ac18d3fdd5a40a95029e40bc171d94545d777377ec11756`。

其中 2020-01-02 至 01-14 九个实际失败观察是模型训练不足 504 行时的 **NO_NEW_INSTRUCTION**；零权重是空初始账户执行占位，没有模型分数、新目标或目标事件，绝非“模型建议现金”。01-15 至 11-13 的 200 个保存成功决策中，588000 的原调用均为 `rows=0/max_date=null` 的有类型空帧，未进入排名且没有正目标；后缀 1427 决策自 11-16 起。原 early/suffix SHA 为 `9b7de8296fe830d011cb32959248cf5dea7cf8ef640c284906b5f7f83c6e529c` / `bccd55626a4ee5c991b14ddc3a5f8be48acfcd512e324dde4d929468af8937ce`。`aer_actual._load_c889_prefixes` 还按原 Base targets/receipt、官方日历及九失败观察 exact 核验。保存的 Source180 有十条精确早窗路由，只覆盖上述五 CID×两个窗；其余 204 CID 没有此路由，见 `reports/all-lane-period-coverage-20261006/native-AER-588000-original-Base-and-Source181-saved-boundary-static-20261015/README.md`。

新有限 `generate_c889_base_stream` 仅生成一次 `continuous` 完整官方日历流，复用时 `load_c889_base_prefixes` 可取 `cash_start_2020` 子段；不设置旧 `finite_c889_representation` 键或沿用五 CID 豁免。严格 2020-11-16 前，588000 保留有类型空价格帧，`latest_price`、合成行及 `price_map` 跳过空成员，score/tail 排名仍为 NaN，所选真实交易腿继续检查当日及后日有效报价。九日仅捕获原文 `adaptive ETF true top1 model produced no live predictions`，写 `decision=null`、`NO_NEW_INSTRUCTION`、`actual_target_event=false`；账户读取器给空初始仓位执行占位，模型分数为 NaN，没有新目标或目标事件。一般 `compute_decision` 仍拒绝空前缀。200 个早期成功日及九失败原件已经全日 exact 核验；旧后缀的来源版本分叉按上节留痕。

## 剩余边界

Root公共账户验收已完成（`aer/public-base`）：原2026-09-30执行Snapshot上2020–2026年度加连续八窗prepare通过，逐窗目标与原保存Base exact；2020及连续各正常/成本/延迟共六新账户的完整七表、审计、持久化回读通过，随后六账户全部0回放复用。一个已有AER245-05的2024信号prepare成功接入同一Base，无候选账户或新研究登记。冻结31.0925秒、峰值436,531,200 bytes；单cohort准备3.18–4.82秒，账户0.37–1.40秒。这些不含完整模型流生成，不能当作冷生成提速。

另直接核对六个真实账户的2020年初九日：现金与净值均为50,000元，持仓数和换手为0，无订单、无持仓；决策为NO_NEW_INSTRUCTION、模型分数缺失且没有目标事件。证据为`aer/public-base/no-instruction-account-check.json`，不是仅凭目标权重为零推断现金语义。

已完成全部 1663 个每日物理前缀，并保留同一份可由各 cohort 复用的真实 Base stream。当前没有将它申请为新候选的历史豁免，也没有把旧 C889 五 CID 的 Source 路由推广到新研究。旧执行 Snapshot 只覆盖至 2026-09-30；2026-11-13 模型决策虽有完整价格形成来源，仍需独立真实执行行情/资格证据方可称最新账户可回放。宏观源滞后被原部署 ffill 语义接受作工程 oracle，但不是历史首发 PIT 或当前来源新鲜度准入。八窗准备、2020 与连续窗六账户及零回放验收已完成；其余六年度并未在本轮重新计算账户。
