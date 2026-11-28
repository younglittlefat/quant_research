# 独立回测服务工程验收记录

2026-11-28。本机 `engineering` 服务按五条研究线的代表样本验收。15 个策略共 57 个标准周期重新走完资金回放、原账对照、独立核验、签发及客户端归档回读。单格去重后合计 938 份资金账户计算身份，覆盖 1,082 个角色、周期和费用情景组合。五条线各取一格进行相同工作量的串行 HTTP 性能对照。原全量目录另有 1,224 个本次未重测的已完成格和 23 个原始缺格。全量派工已在当前格完成后停用，日常服务可继续接单。[开发要求](../../docs/research-framework/independent-backtest-service-requirements.md) · [操作入口](../../ops/backtest_service/README.md)

| 研究线 | 已复测策略 | 去重周期格 |
| --- | --- | ---: |
| AER | AER234-05、AER255-01 | 16 |
| FIRE | F40-01、FIRE80-01 | 16 |
| EMN | E53-01、E53-02、EMN42-B1 | 10 |
| FSTA | FSTA02-01、FSTA10-01、FSTA10-02 | 10 |
| Trend | T43-CROSSASSET、T45-BOND-INCLUSIVE、TREND61-PATH-JACKKNIFE、TREND62-CONFLICT-PRICE、TREND-R5-CLASS-BUDGET | 5 |

逐格配对收益、原项目墙钟、服务与客户端墙钟、归档 SHA 和签发出处在工程 NAS 的 `wall-census/representative-comparisons-final-v1.json`，SHA-256 为 `14fe2a65ac854623303e3e4a513e8f01d78dd691b73f2e60990b5be9a57b8297`。涵盖所有观测、失败、重试和不同计时边界的原件为 `wall-census/representative-final-v1.json`，SHA-256 为 `778b9ae646e2d3a8b9c7aed47c01909b5d6062470826b7bf142aba61178e683c`。

### 当前历史结果

按维护者确认的原合同口径，正式 NAS MySQL 中 10 个已结束的研究任务已切换到 57 个服务回执。126 条对应成功交付的 `result_ref` 已更新。每个任务通过预期旧版本摘要原子提交，回读后逐格核对。未选周期和失败曝光仍属原记录。预检发现 EMN42-B1 有两个历史身份。写入前核对了原登记绑定、真实算式和经济复盘，其原经济身份和历史别名都可追溯。

新结果直接引用服务重算的账户、逐日净值、真实 Base、全部签名配对收益和逐格限制。早期签名未收录限制时，当前记录明确标明限制来自原账户证据复核。原签名保留原字节和工程环境。正式任务的历史结果替换不会改变策略部署资格。[运营方替换](../../ops/backtest_service/supersede.py) · [可信读取](../../src/quant_research_backtest_service/historical_replacement.py)

正式写入回执在 `historical-supersession-57/apply-initial/` 和 `historical-supersession-57/apply-remaining/`。两份 `summary.json` 的 SHA-256 分别为 `90d3a335cf91fce3c7b1e6d3ea93fc89bd5792e58207c38378a39c176221e598` 和 `fe2753d3526f5d2e57875dcf1e3fe771bf36c65a235d00ae6766ce6059108350`。每个任务文件记录旧版本、新版本、服务回执及切换的交付。整合回归 236 项通过，134.47 秒，`historical-supersession-57/final-integrated-tests-01.txt` 的 SHA-256 为 `e2264a5012c7bf234bfe59bd80e5ec8e22c94e31267f02e5873be5382375efe6`。

五条线各从一个已切换的正式任务通过看板的正常 HTTP 详情路由读回结果，并独立验证服务签名与归档内容。AER255-01、FIRE80-01、EMN42-B1、TREND62-CONFLICT-PRICE 各为 2020 年 243 个交易日，FSTA10-02 为连续周期 1,657 个交易日。候选和真实 Base 合计 5,258 个按日期配对的净值点，最大绝对差为零，配对经济指标也逐项相同。测试使用隔离的临时回环监听器与真实生产任务数据，各次 HTTP 响应和归档回执在 `production-adoption/consumer-canary/`。

清理前逐条验证新交付、完整签名归档、旧 SHA 的重放来源及文件绝对路径。57 个旧 `result.json` 的工作路径现均为空。其中 35 个原已不存在，22 份仍在 NAS 的独立文件共 26,783,527 字节，已移至 `G:/cleanup/backtest-service-retired/500093370854674ebd6dc4ab2cb8f69549ae79b87d4390a5a99d5e72088ebd37/`。已核对 22 个备件、22 份逐件映射和全部字节摘要。冻结合同仍引用的原始内容寻址对象、旧版任务、原经济审计及共享账户证据继续供审计和恢复。清理回执为 `historical-supersession-57/retirement-applied-01.json`，SHA-256 为 `8940ddc85c6538a935c7a371a86c3a9c6bc2ec918e289d976a138177617f1a09`。

旧散件移除后，以普通研究客户端再次提交当前安装的 AER255-01／2020。运行 `7fe69ae6f3eb4852ac84a798a5932ef5` 从空仓重算 12 个账户、覆盖 15 个逻辑角色，接入至完整独立读回耗时 16.61 秒。候选与真实 Base 的全部签名经济比较、周期、原评价摘要及资格与已替换的历史结果一致。原文件在重放结束后仍不存在。签发回读记录保存在 `post-retirement-aer255-2020-c07`，SHA-256 为 `accee202017e674355e9693806a132e533b5c8489d9953af0a395bb306eae580`。

## 冻结范围与历史正确性

首份工程冻结选定 150 个定义的 1,200 个完整周期，以及 EMN42-B1 的七个年度格。随后从同一来源对话补录 AER 的 20 个已有完成格，以及 TREND60/61 九个定义的 54 个已有完成格。可归属的已完成历史格共 1,281 个。原七个独立现金起账年度为 2020 至 2026 年，连续账户从 2020 年贯通该策略原截止日。EMN 的原连续失败、AER 的四格缺口及趋势的 18 格缺口仍按原状态保留。

最终操作员索引锁定 AER 108 格、FIRE 416 格、EMN 87 格、FSTA 280 格及 Trend 390 格的输入描述，逐文件记录字节数与 SHA-256，并保留 23 个原缺格。FSTA10-02 连续格使用最后补齐的正式恢复来源，资金运行需安装带该恢复适配器的版本。资金重算、核验及签发状态以对应 API 回执为准。

历史同行核对使用原试验、原资本、原截止日、真实 Base、原对照和全部费用、延迟、提款情景。服务从编录的冻结定义和源恢复账户输入。使用冻结形成目标的路径从该阶段开始计量，证据仍保留相应原始信号来源。回放后逐表核对字段、数值、NULL、dtype 和顺序，并对落盘账表独立运行原完整 N，再复算配对指标。别名仅在经核验的计算身份一致时允许共享同一份账表。前置角色预检及目录生成各自保留证据。[历史执行入口](../../src/quant_research_backtest_service/historical_replay.py) · [历史范围与登记](../../src/quant_research_backtest_service/historical_replay_inventory.py)

### 历史信号形成

`FIRE80-01` 和 `AER255-01` 各有 8 个候选形成格通过 exact 核对，覆盖 2020–2026 独立起账年度和连续周期，共 16 格。按原包、原 Git 源码文件字节和原 Python/依赖/线程配置重新生成候选目标及形成回执。逐格核对日期、索引、列及顺序、dtype、缺失值和每个值，并核对原账户记录的形成日期与两张表的身份。FIRE 2020 有 10,980 条目标及 244 条形成回执，AER 2020 有 243 行目标及 243 条形成回执。比较原件在计算完成后才读取。此项没有启动资金回放。[形成核对器](../../tests/engineering/check_historical_formation.py)

候选形成采用原冻结的共同 Base。FIRE 的候选输入为留存银行行情、股息、带上市日期的银行范围、日历和已冻结的 I9A3 每日 Base。AER 的候选输入为留存收益、行情观测标识、资格面板、原执行报价和已冻结的 C889 每日 Base。原始 Base 再生另从各自的源表与规则开始。I9A3 源清单含 8 张留存表。AER 源清单含 25 张日行情及宏观表，沿用原 C889 无新增指令规则。原行情和公司行动记录为留存版本，首次发布时点未经独立验证。FIRE 使用现有银行名录中的上市日期过滤，无法据此证明历史成分完整。AER 的开盘深度和容量仍需相应原始证据。

FIRE I9A3 从 8 张留存源表独立再生原完整流，14,495 条目标与 1,823 条日回执逐项 exact。切到 `FIRE80-01 / cash_start_2020` 的真实 Base 后，1,913 条目标、242 条形成回执及原日期和身份也一致。仅信号形成及核对耗时 10.093 秒，CPU 8.766 秒。报告为 `signal-raw-base-FIRE80-01-2020/receipt.json`，SHA-256 `69248001c5a725ed160ec88398756b2d86e74af55d556773b9b59dec38aadda4`。

汇总证据 `signal-formation-candidates-16-exact-v1.json` 的 SHA-256 为 `b4558a194dea37c2849fd995bb84767b6644c44c77d8f8ef7dc02b71dd330ca1`，内有逐格原包、源码版本、产物 SHA 和 UTC 时钟。单进程串行重核时使用工程 NAS 上全新输出目录，先运行 `--preflight` 检查来源。多个 cohort 可按逗号传入。已有原源码复原目录可通过 `--reuse-source` 指定，进一步按发布清单逐文件验字节。`--base-only` 启动原始 Base 再生，独立记录并避开性能对照和正式资金作业。

AER 原 C889 政策文件的工作区路径已失效。NAS 保存 3,398 字节的同摘要原件，可通过 `--policy-source` 向核对器传入只读路径。原包保留原引用，核对器校验替代读路径的原 SHA。`AER255-01 / cash_start_2020` 从 25 张原留存表和原日历按原实现重算，243 条逐日决定按 JSONL 字节完全相同，其中 234 次返回目标、9 次无新增指令。真实 Base 的 243 行目标、243 行形成回执、决定日期及原账户身份逐项一致。候选所用的冻结 Base 输入前缀为 243 行、45 列，与生成的同格前缀也完全一致。单进程信号形成及核对为 535.079 秒墙钟、501.063 秒 CPU。首个尝试因旧解包缺少运行时清单提前退出，原错误保留。验证限于 2020，留存数据库版本仍缺首次发布及逐次修订证明。

以冻结 `census-03` 版本的公钥和原登记计划重新核对既有签发 `f0372d604fa54bb7979e4fed204909df` 的签名与完整归档，原真实 Base 和候选标准角色都连到各自核对过的原账清单。纯信号回执在 `signal-raw-base-AER255-01-2020-r2/receipt.json`，SHA-256 `cf2dcbe8ca78ca0cb604b09cc5ca7e4cd4794968470ea9fc58206d0919fcbf19`。同目录 `linked-evidence.json` SHA-256 `505954da6e133eeec9249bc2a9c6f9a7d3b210932e0ba83d4b1aabaa5279953d`。本次未派发资金账户。 [候选与签发证据核对器](../../tests/engineering/link_aer_raw_base_evidence.py)

现代 AER 的现金回放输入另完成 52 格只读预检，包括 40 格 AER255、4 格历史选中部分和 8 格 `I77-D01`。恢复原包固定的三份 AER Base 读取模块，补齐实际使用的 22 个不同归档对象。C889 政策用于其中 51 格，`AER245-05 / cash_start_2024` 的原规则无需该政策。每格在无数据库凭据的子进程中核对，工作目录为独立工程 NAS，逐格合计验证 843 个原账户身份，覆盖 1,002 个逻辑角色引用。新描述在 `inventory/execution-ready-v2/adaptive_etf_rotation/`，旧失败按原运行保留。这批预检没有运行资金账户。[修复与预检入口](../../tests/engineering/close_modern_aer_catalog.py)

```powershell
$env:PYTHONPATH = (Resolve-Path -LiteralPath src).Path
& $py -B tests/engineering/check_historical_formation.py $inventoryCells FIRE80-01 cash_start_2020 $newNasOutput --preflight
& $py -B tests/engineering/check_historical_formation.py $inventoryCells FIRE80-01 cash_start_2020 $newNasOutput
```

### AER 独立核账

逐表 exact 证明复现一致，原核算与复现仍可共享同一金融错误。单独的只读核账器从已封存成交、持仓、形成回执和独立的冻结行情及公司行动出发，按原始股数和报价逐日重建可用现金、股息应收、开盘和收盘净资产，并用开盘净资产、盘中持仓损益、成交损益和费用复算自融资恒等式。交易摩擦使用原冻结合约的 3 bp 佣金、5 元最低额和 2/17 bp 滑点。下单日期按官方交易日核对冻结决定的 T+1/T+2；形成回执中可读的估计日期和基准日期也与当日比较。

执行及估值使用原冻结原始成交价和估值标记，单位为人民币每原始份额。现金分红按来源声明的人民币每份计算，以登记日收盘份额确认权益，除息日转入应收，支付后转为现金。拆分依来源声明的份额比例和取整规则。复权收益面板属于信号输入。核账没有从复权因子或价格缺口推断现金流，也没有把收益率直接当作现金净资产。价格留存版本、真实首发时点和开盘深度的证明仍取决于原来源。手算和变异用例覆盖拆分后每份现金权益、收款时点、现金与 NAV 同时被改、费用少记和当日形成越界。[AER 核账器](../../tests/engineering/check_aer_ledger.py) · [手算和变异用例](../../tests/test_check_aer_ledger.py)

| `AER255-01` 来源与周期 | 不同资金账户 | 账户日 | 下单 / 成交 | 正额现金股息确认 / 支付 | 差异 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原封存账 `cash_start_2020` | 12 | 2,916 | 992 / 455 | 0 / 0 | 0 |
| 服务新账 `cash_start_2020` | 12 | 2,916 | 992 / 455 | 0 / 0 | 0 |
| 原封存账 `cash_start_2025` | 18 | 4,374 | 2,014 / 768 | 42 / 42 | 0 |
| 服务新账 `cash_start_2025` | 18 | 4,374 | 2,014 / 768 | 42 / 42 | 0 |

已安装 `census-03` 的两个新账均使用同格签名回执，独立验证签名、计划和归档字节后再核账。2025 服务样本完成 42 笔正额股息支付和 72 条来源声明的拆分分录检查，日内自融资和收盘 NAV 最大绝对差均为 5×10⁻¹¹ 元，报告容差为 0.01 元。

### 五条历史路径的成交假设

本节只核下表各 2020 年候选标准情景，覆盖四个服务签发账本和一份趋势原封存账。按原计划及原账清单的 SHA 定位源码和账表。账表一致证明原模型复现一致。券商成交仍取决于历史价格、单位、可得数量、实际收费及税务条件。

| Lane 与样本 | 原模型的单位及价格 | 费用、现金及可交易量 | 现实成交边界与原生账户映射 |
| --- | --- | --- | --- |
| FIRE `FIRE80-01` | 100 万元长仓现金。按板块整股或整份，开盘及估值使用原价。604 笔非零成交均为整数。 | 10 bp 佣金、最低 5 元，股票另按日期计过户费及卖出印花税，成交价无另加滑点。股票红利按 FIFO 持有期补税，样本记约 549.825 元。提款情景为首年本金的 4% 年率逐月支付、每年增 2%、初始储备 8%。按停牌、开盘限价、当日成交量及前 20 日平均成交额 1% 容量代理。 | 股票长仓现金、限价、批次及股息税有原生 A 股对应能力。历史 ETF、家庭提款和容量代理须沿原合同解释。 [旧现金账户](../../src/quant_research/markets/cash_account.py) |
| AER `AER255-01` | 5 万元非杠杆 ETF 现金，买入按 100 份。执行和估值用原始报价及指定标记，复权收益用于信号。34 条订单中有 18 笔非零成交，均为整数份额。 | 3 bp 佣金、最低 5 元，常规和压力滑点分别 2 和 17 bp，滑点记入费用。原事件每份现金按时点入账，拆分按来源规则，无单列股票股息税或家庭提款。所读账户 `daily_adv_passed=true`，`opening_tradability_certified=false`。ADV 为成交后检查，开盘、涨跌限制和现金使用历史模拟规则。 | ETF 每份金额、拆分取整和交易制度须单独绑定。日均成交额无法证实开盘深度。当前原生账户覆盖普通股。 [ETF 账户](../../src/quant_research/markets/etf_account.py) · [容量审计](../../src/quant_research/lanes/aer_actual.py#L108) |
| FSTA `FSTA02-01` | 1 亿元权重组合。原合约 `fractional_compatibility` 和 `adjusted_total_return_units`，复权开盘成交、复权收盘估值。850 笔非零成交中，848 笔数量带小数。 | 标准 20 bp、压力 50 bp，单一成交费率，未分列佣金、税费和滑点。原账采用总回报单位、停牌标记和终止估值规则。样本无独立股息现金或股息税账、融券和家庭提款。原模型有停牌及价格门，所读合约未证实开盘容量上限。 | 小数是复权研究单位，无法直接向券商报单。原生 A 股的原始报价、整数股数、现金公司行动和费用口径须另做 FSTA 验证。 [权重账户合约](../../src/quant_research/markets/weight_account.py#L1358) |
| EMN `E53-01` | 100 万元 `C5PeriodEMN`，原始 A 股开收盘、板块整数股。134 笔非零成交均为整数，所读持仓最低值为零。 | 长仓现金内核，10 bp 佣金、最低 5 元，股票另计过户费、卖出印花税及 FIFO 股息税，无另加滑点。样本补税 164.58 元。仅卖持有头寸，无融资、融券、空头股息代偿或提款。按停牌、开盘限价和历史成交额限制撮合。 | 普通 A 股长仓部分可映射原生现金账。借券可得性、保证金、借费、召回和空头股息均暂无本样本的对应证据。 [C5 冻结路由](../../src/quant_research_backtest_service/historical_emn_c5.py) |
| Trend `TREND62-CORE-PERMISSION` | 10 万元长仓现金。原始开盘价加方向性滑点、原始收盘估值。100 份整数买入，原账 37 条订单均有整数成交。 | 3 bp 佣金、最低 5 元，常规/压力滑点 5/10 bp。按来源事件计股息、拆分，样本无股票股息税账或提款。旧开盘成交门以全日高低相等或全日成交量不正为拒单条件，也检查估值专用行、开盘价偏离昨收至少 9.5% 及报价限价。 | 全日高低与成交量在开盘时未知，构成执行前视。原 `TREND62` 样本组合日线门拒绝 0/37 条，旧 `T42-12` 原账记录该组合原因 3/186 条。现有原因列无法拆分触发条件，真实开盘受影响的成交数未证实。 [趋势成交门](../../src/quant_research/markets/trend_account.py#L224) |

FIRE 另经独立只读核账，31 个账户的 17,190 笔成交、2,161 条税务批次和 7,533 个账户日均完成费用、股息税率及金额、现金和净值核对。17 项检查无超过 0.01 元的差异，最大净值差异为 `6.999 × 10⁻¹⁰` 元。独立计算以已记录成交价和税批次基础为输入，未独立重建原 FIFO 批次匹配或核验逐笔交易所成交。原生沪深主板 A 股和美股现金样例覆盖普通股长仓、整股、原价、指定券商条款及基于滞后量的参与率。美股另外核算历史交收、费用和非居民股息预扣 30%/符合协定 10%。三个样例只验已冻结工程条件，ETF、融券和家庭提款仍由原合同解释。 [FIRE 核账器](../../tests/engineering/check_fire_cash_journal.py) · [原生市场规则](../../src/quant_research_backtest_service/markets/listed_cash_rules.py)

逐案例原计划、原账户、原源码及所读账表的完整 SHA 见 `historical-economics-five-lane-evidence-v1.json`，SHA-256 `05fef0b5bd991c5c675e055afb93b4938a5dafeea5b1c6485eeaea2d5432d545`。`T42-12` 的补充成交表 SHA-256 `22013f8e31069a30290c1d5cd6ea249ba8e07c2aa40a27089c0e9e6c226783c3`。原生账户验收 `acceptance-native-b17185a89f294d038fc84c2a61d8f0df.json` 的 SHA-256 为 `7ced1d50c6d7f8ad7ffd6a45a420786a1e906d5c954709e6d8f986d7e3704e48`。本节未发起资金回放。

新版本把适用范围签入 `manifest.evaluation.qualification`。历史回执登记原账表和原经济评价复现，并将开盘可成交及生产采用认证均标为 `false`。能由原冻结源码 SHA 或原账户合约摘要证明的执行假设会逐项列出，计数按去重原账户。无证据时该项为 `unknown`，部分账户有证据时同时列出已证明及证据不足的账户数。Trend 标记只证明全日线前视判据，实际影响的成交数量仍未知。FSTA 标记说明交易单位口径，实际小数成交数仍按账表取证。原生样例登记冻结信号、市场输入及账户税务配置，市场证据限于运营方冻结的工程输入。旧回执可照常验签，缺少该字段时资格未知。[签名范围定义](../../src/quant_research_backtest_service/qualification.py)

#### FSTA02-01 的原价映射

`cash_start_2020` 的 19 个逻辑角色归为 14 份原账。候选、Base 和控制共有 117 个有效目标证券，27,655 条有效报价的原复权开盘、收盘逐值等于同日原价乘原复权因子。用该因子把调整单位折算为保值等价数量，标准候选 480 笔买入成交中有 478 笔为非整数，真实 Base 的 460 笔买入成交均为非整数。候选 17,426 条有同日原始因子的正持仓折算后均为非整数。折算可复核原持仓价值，无法据此恢复真实整股成交、批次或现金红利账。

原 FSTA 报价快照清单 SHA-256 为 `2c4c1a5333d0c14bea72a29f5cafcb3a9575ea7f5a0b5d8611c5997ec4f5ece5`，含原价、价格带、停牌及上市区间。原 EMN 股票快照清单 `bd24259e5b6eb699001a762b34e7eda5275ae0c2bda1cfea4c8045dff22549d0` 提供 97 条实施分派，其中 4 条含股份分派。两个留存股票公司行动快照均无法解释同周期 7 个因子跳变。6 个跳变前有原账户持仓，其中 5 个同时涉及标准候选和真实 Base。整股纠正重测仍需冻结原始事件类别、记录和执行日期、权益及现金条款与适用持仓处理。现有证据支持原单位研究账复现，整股资本和实际成交资格仍未证实。只读映射 `inventory/independent-fsta02-raw-share-2020/summary.json` 的 SHA-256 为 `acc132de7a38504967987d7be6824e9380717486011852b09537a83545088c64`。候选数据源交叉核对 `source-alternatives.json` 的 SHA-256 为 `bb1ef59e73b6425a9938b4146e46ed19384d24a1e1ab7cd9d5dd279fe11fd4cc`。[原价映射复核入口](../../tests/engineering/check_fsta02_raw_share_mapping.py)

进一步核对发行人披露后，7 个因子跳变日均与一次成功的 A 股有偿配股除权日相符。公告配售比例均为每 10 股可认购 3 股，零股按各公告规定处理。表中缴款为公开申报窗口，上市日为新增股可流通日期。山西证券年报另披露获配股份在除权日收盘后计入获配股东证券账户。其他案例的账户到股时间仍未核明。原行情供应商的复权算法未获独立确认。

| 证券 | 股权登记 | 缴款窗口 | 除权 | 配股价（元/股） | 新股上市 | 发行人或交易所证据 |
| --- | --- | --- | --- | ---: | --- | --- |
| 国元证券 `000728.SZ` | 2020-10-13 | 10-14 至 10-20 | 2020-10-22 | 5.44 | 2020-10-30 | [发行](https://static.cninfo.com.cn/finalpage/2020-10-09/1208521700.PDF)、[上市](https://static.cninfo.com.cn/finalpage/2020-10-29/1208636972.PDF) |
| 国海证券 `000750.SZ` | 2020-01-03 | 01-06 至 01-10 | 2020-01-14 | 3.25 | 2020-01-23 | [发行](https://static.cninfo.com.cn/finalpage/2019-12-31/1207208640.PDF)、[上市](https://static.cninfo.com.cn/finalpage/2020-01-22/1207277683.PDF)、[年报](https://static.cninfo.com.cn/finalpage/2021-03-20/1209419463.PDF) |
| 山西证券 `002500.SZ` | 2020-06-16 | 06-17 至 06-23 | 2020-06-29 | 5.00 | 2020-07-10 | [发行](https://disc.static.szse.cn/download/disc/disk02/finalpage/2020-06-12/08bff09f-99c5-454b-87f7-229ec8695bb1.PDF)、[结果](https://static.cninfo.com.cn/finalpage/2020-06-29/1207962044.PDF)、[年报](https://static.cninfo.com.cn/finalpage/2021-04-20/1209729163.PDF) |
| 江苏银行 `600919.SH` | 2020-12-08 | 12-09 至 12-15 | 2020-12-17 | 4.59 | 2021-01-14 | [发行人刊载的说明书摘要](https://epaper.cs.com.cn/zgzqb/images/2020-12/04/A46/AGG0461204C.pdf)、[发行人结果公告转载](https://finance.sina.com.cn/roll/2020-12-17/doc-iiznctke6907599.shtml)、[年报](https://static.cninfo.com.cn/finalpage/2021-04-29/1209858565.PDF) |
| 招商证券 `600999.SH` | 2020-07-09 | 07-10 至 07-16 | 2020-07-20 | 7.46 | 2020-07-31 | [发行](https://static.cninfo.com.cn/finalpage/2020-07-07/1208008821.PDF)、[结果](https://static.cninfo.com.cn/finalpage/2020-07-20/1208046671.PDF)、[上市](https://static.cninfo.com.cn/finalpage/2020-07-28/1208080267.PDF) |
| 天风证券 `601162.SH` | 2020-03-10 | 03-11 至 03-17 | 2020-03-19 | 3.60 | 2020-03-31 | [发行](https://static.cninfo.com.cn/finalpage/2020-03-06/1207348215.PDF)、[结果](https://static.cninfo.com.cn/finalpage/2020-03-19/1207383673.PDF)、[上交所统计](https://www.sse.com.cn/aboutus/publication/yearly/documents/c/10061073/files/3434d1799d1145dc826c16c34bd097bf.pdf) |
| 东吴证券 `601555.SH` | 2020-03-12 | 03-13 至 03-19 | 2020-03-23 | 6.80 | 2020-04-02 | [缴款提示](https://static.cninfo.com.cn/finalpage/2020-03-19/1207383802.PDF)、[结果](https://static.cninfo.com.cn/finalpage/2020-03-23/1207391500.PDF)、[上交所统计](https://www.sse.com.cn/aboutus/publication/yearly/documents/c/10061073/files/3434d1799d1145dc826c16c34bd097bf.pdf) |

配股公告要求在窗口内主动申报和缴款，逾期视为放弃。按登记日重读原账，国元、山西、招商、天风和东吴均有标准候选及真实 Base 的复权单位持仓。江苏银行仅两份控制账持有，国海证券在原账无持仓。发行人披露的总认购率和大股东承诺没有账户层的认购明细。旧账仍缺真实登记股数、是否认购、实际缴款日与股数、获配记录，以及可用于新研究的事前认购与现金处理规则。历史账户的现金流、到账批次和实际整股仍无法恢复。公开公告核对及所取 21 份披露文件的字节摘要见 `inventory/independent-fsta02-raw-share-2020/official-rights-2020-v1/summary.json`，SHA-256 `e9c0e8990bb7ac1e63926cc2c93d777171a64eb76646494eda4a9885cc0404a9`。江苏银行的上交所旧地址未返回 PDF，所列条款另据巨潮年报与公开刊载的发行人公告核定。[山西证券认购条款](https://disc.static.szse.cn/download/disc/disk02/finalpage/2020-06-12/08bff09f-99c5-454b-87f7-229ec8695bb1.PDF) · [东吴证券认购条款](https://static.cninfo.com.cn/finalpage/2020-03-19/1207383802.PDF)

#### Trend 开盘拦截的历史证据

检查逐笔原订单的方向、昨收、原始开盘价、来源价格带与可见停牌标记，再用同一逐笔输入复核旧全日高低价、全日成交量和 9.5% 经验阈值。价格带和停牌标记沿用留存来源，首次发布时间未获独立认证。九格的订单去重单位为同格原资金账户，独立年度与连续周期单列计数。

| 历史范围 | 资金账户 | 原订单行 | 旧合并守卫拒单 | 其中全日 H=L / 全日量不正 |
| --- | ---: | ---: | ---: | ---: |
| `TREND62-CONFLICT-PRICE / cash_start_2020` | 18 | 2,648 | 0 | 0 / 0 |
| `T45-BOND-INCLUSIVE / cash_start_2020` | 15 | 660 | 0 | 0 / 0 |
| `T45-BOND-INCLUSIVE` 八个原周期（含上行） | 120 | 14,448 | 82 | 4 / 0 |

`T45` 的 82 条旧拒单中，50 条有开盘或全日停牌标记，4 条在订单方向触及来源价格带，余下 28 条均触发旧 9.5% 经验阈值且缺少开盘停牌或侧向价格带证据。4 条全日高低相等的行也落在这 28 条内，全部来自 2024-10-08 的 `159841.SZ` 和 `159842.SZ`，分别是 2024 独立起账和连续账户真实 Base 的 T+2 卖单。两只 ETF 的已见开盘价都在上限，订单方向为卖出，两只当日成交量均为正。仅移除旧高低价和成交量判据时，旧 9.5% 阈值仍拒绝这 4 条订单。若改用开盘可见条件，现有来源不足以确定成交队列、可成交量、价格或后续 NAV。该证据仅支持历史假设复核与限定样本的结果复现，开盘可成交及生产采用均未获认证。

`TREND62-CONFLICT-PRICE / cash_start_2020` 和 `T45-BOND-INCLUSIVE / cash_start_2024` 的签发分别重新验证 Ed25519 签名、冻结登记计划及 131 和 109 个不同归档对象，18 和 15 个不同账户的服务成交表与原件逐项 exact。签名归档清单 SHA-256 分别为 `555a7cd13537ce2822a70ef64dba8a57b12ce1f1147cf5896d42bc36defc4d9e` 和 `59d5a88e243a43137fefb8c34c963aadd7c44564318ecf3eb51205b3cd57fe6c`。两者的原报价 SHA-256 分别为 `2203f0eab045c84a16011854beee6fe374ed6dd01051a18c5d6823ee01799ea6` 和 `ae9212a1ba12a01f1c858452fe145e38c5d0ed4a398ef88cf00c0b2a39ff5be0`。只读核对 `inventory/independent-trend-open-guard-v2/summary.json` 的 SHA-256 为 `c5fb445297096def3b178ec1f3b65f7eb1356a93b49cf41624445dfaac3f83c6`，逐单明细 `original-orders-and-marketable-evidence.parquet` 的 SHA-256 为 `765764f49b00e2a1e7782a25ff639f24446eee66549b58846d2e2863a48975ed`。[原订单复核入口](../../tests/engineering/check_trend_open_guard.py)

### 原生真实数据输入盘点

`600036.SH` 与 `601398.SH` 的工程草案先冻结 2024-06-03 至 2024-08-30 双股窗口和调仓参数。64 个执行会话、10 个预热会话，148 行原始开收盘、成交量与两侧限价逐值匹配留存股票快照和登记库。两股区间内未查见停牌，上一交易日成交手数乘 100 转为股数。招商银行每股 1.972 元，7 月 10 日登记、7 月 11 日除息并支付。工商银行每股 0.3064 元，7 月 15 日登记、7 月 16 日除息并支付。两份上交所实施公告的发布日分别为 7 月 4 日和 7 月 9 日。为避免猜测公告小时，输入取各次日上海时间零时为保守可见上界，均早于登记及除息。 [招商银行实施公告](https://www.sse.com.cn/disclosure/listedinfo/announcement/c/new/2024-07-04/600036_20240704_UPKN.pdf) · [工商银行实施公告](https://www.sse.com.cn/disclosure/listedinfo/announcement/c/new/2024-07-09/601398_20240709_N2N1.pdf) · [上交所日历](https://www.sse.com.cn/disclosure/announcement/general/c/c_20231226_5733939.shtml) · [日线及单位](https://tushare.pro/document/1?doc_id=27)

草案位于 `native-cn-real-2024-two-banks-v1/drafts`，可经正常运营方入口登记。`preflight.json` SHA-256 为 `524a606322dab4d0662af76a026925c84d5a51ddf23daaba344d797577cc6ea4`，包含范围、源表、公告、三份草案，以及 13 次纯信号形成和 26 条目标。使用 100 万元空仓、境内个人股息税、假设佣金 3 bp 且最低 5 元并含经手费、2 bp 半点差及前一会话成交量 1% 的参与假设。收盘价以留存版本按供应商最晚入库说明后可见，具体首次价格记录和历次修订未经核实。逐日昨收仅在两个已公告的除息日按分红调整，两股 6 月 25 日同时出现并在次日复原的微小复权因子异常未进入任何价格或信号。账本验收走单独的签名服务执行。 [输入预检](../../tests/engineering/freeze_listed_cash_cn_real.py)

已登记运行 `49cbff2811c447028aae333259f8e49e` 通过正常客户端取回，并按保留的公钥、批准计划和 CAS 字节独立验签。外部核账器从冻结行情、公告及已登记假设复算 26 条目标、20 笔全额成交、89 条费用、128 条持仓、444 条 FIFO 批次日记录、168 条分录和 64 日现金净值，金额零容差、差异为零。股息支付合计 39,396.40 元，交易费用合计 334.20 元。工商银行原持仓中 4,900 股在登记日后分五笔转让，其中一笔在除息日开盘，按 10% 计收股息税共 150.14 元。期末现金 327,731.06 元、净值 1,051,247.06 元，另列假设期末清仓税 3,789.50 元。该样本无部分成交，开盘价格及参与率仍属已冻结的模拟约定。

账本及冻结源重读、验签和复算共 1.227 秒。`native-cn-real-2024-two-banks-v1/evidence/journal-independent-49cbff2811c447028aae333259f8e49e.json` 的 SHA-256 为 `fb38a1d806fcd10b0f0402c4b6c54a8ca0bd0647be496e04fa4bb68a5b4ea3e8`。对成交价、费用、净值、批次数量、分红及扣税分录的六种内存篡改均被拒绝，变异回执 SHA-256 为 `e8b1e287cba4f110e2e761e162a5a788cef4faa017d7995774f10bc635800367`。原签名证据保持原字节。 [外部核账器](../../tests/engineering/check_native_cn_2024.py)

`census-06` 的同一策略和周期运行 `2cc3e8d62032467f8e965b105d3be3eb` 也通过外部验签、整包回读和真实源复算。前后两版归档包 SHA-256 同为 `ab6b9bfaaf6b8adb77e237feb7e4b15794aacc09a351dffd16a7a0389556d938`，13 个账户证据成员逐字一致，独立核账及所有签名经济评价一致。新版签名资格绑定运营方冻结的定义、历史和市场数据，以及境内个人股息税口径。开盘可成交、生产采用、交易所或券商记录三项认证均为 `false`。新版核账 SHA-256 为 `b32a542b4f503eb111d07e2d037f52c8de22d3869823ee72352e74dc113632b1`，同目录 `qualification-cross-release-2cc3e8d62032467f8e965b105d3be3eb.json` 的 SHA-256 为 `6bc4f2c3ce66e6f803d130908258abcaa649871fa8a2b3fb5a195216d7a9ef91`。

本机市场目录及登记库未找到美股可直接采用的日线与公司行动闭包。SEC 可为 2024 年 NVDA 拆分与现金红利提供当时受理时间、拆分生效交易日、登记日及支付日。美股原生规则从 2024 年起，公共域 WIKI 数据已于 2018 年停止维护。IEX 的归档条款要求署名，数据只覆盖该单一交易场所。Alpaca 文档提供延时 SIP 原价和独立竞价接口，既有环境无相应凭据，覆盖本服务归档和授权主体的条款仍需核实。Tushare 美股日线另开权限，现有 8000 积分无法证实。盘点 `native-real-market-source-coverage-v2.json` 的 SHA-256 为 `633045d2ac581bf7136039055a52701afd0a6def79ecafb6e3c8e65f672c239b`。 [SEC 受理记录](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000113/0001045810-24-000113-index.htm) · [NVDA 拆分 8-K](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000144/nvda-20240607.htm) · [IEX 归档条款](https://www.iex.io/legal/hist-data-terms) · [Alpaca 历史数据](https://docs.alpaca.markets/us/docs/market-data-faq) · [Tushare 权限](https://tushare.pro/document/1?doc_id=290)

### 失败来源恢复

FSTA10-01 的首个服务尝试在读取原交易规则来源时缺少目录条目。新版描述按实际原始读取编录全部对象。FSTA10-01 与邻近 FSTA11-01 的 2020 周期均在无数据库凭据和用户目录环境的子进程匹配各 20 个原角色。EMN42-B1 的首个服务尝试缺失历史信号模块，从原冻结 Git 版本恢复该模块和依赖，重新核对原准入运行时来源。2020–2026 七个年度子进程均匹配各 15 个原角色，共 105 个，覆盖真实 Base、控制和费用及延迟情景。原连续周期失败保留。[来源闭合工具](../../tests/engineering/close_modern_equity_catalog.py) · [EMN 历史模块](../../src/quant_research_backtest_service/historical_emn_packet.py)

旧 EMN C5 七格全部经过单格冷读和独立子进程预检，共 91 个原角色。此前三个年度缺失的同一 CAS 对象已在各格的原始读取目录中验明。原环境字段为空，所用子进程的实际环境另记。封存路径位于 `inventory/execution-ready-v2/<lane>/`，每格的 `catalog_preflight_ref` 指向其逐角色证据。资金重算及验签结果沿用各自服务回执。

FSTA10/11 的 80 格已完成来源和身份预检。FSTA10-02 连续周期的正式恢复计划绑定原失败和同试验的子成功记录。原保存的 candidate、control 及 control 的真实 Base 别名仍沿用原 manifest 摘要。这些 manifest 保存完整盘中审计，正式交付另保存对落盘账的独立复核。安装版本 `census-06` 的资金运行 `6dd20a9b7d1243b38ba7c0096684d4af` 从空仓重算了 15 个不同账户，覆盖 20 个逻辑角色。新完整审计与原 manifest、新独立复核与原正式结果两组对照均吻合。独立客户端验签并读回归档，归档包 SHA-256 为 `6d2dafa47392a99b68bd3b41f3ecbd909622b01b6cc983d4f1930b6ad2283c85`。原失败和首次来源预检拒绝均留存。[恢复核验](../../src/quant_research_backtest_service/historical_fsta_recovery.py)

### 已安装路径

代表格的主要验收版本为 `census-06`，工程构建 SHA-256 为 `372c4bbc072dcd2db13ba43494107cece3494a21e478000e365159e3945b8e38`。登记的 1,284 份计划包括 1,281 个历史格、沪深及美股份额规则样例、两银行真实数据样本和其仅改信号权重的变体。归档 `release-evidence/census-06-all-1281.zip` 包含安装源码、运行依赖版本、公钥和每份计划，逐成员回读通过，SHA-256 为 `46828b17e19a77e0fecd2d1cc3e8eab09956dc1038300325355ca9064e259f66`。历史批次使用单个资金工作进程，冻结选择 SHA-256 为 `a3a846b7783f46b7fdbc49d97bcedc0e18fd211f9d89c0e0c2a1f2847cbb2081`。

当前安装版本 `census-07` 的构建 SHA-256 为 `6c66a14437501ad2d506e10b72541c1260af064bf5a82de3099b3b1e3154dc62`。1,284 份登记计划包括相同的 1,281 个历史格和三个原生计划。对本次替换的 57 格，安装时逐份绑定了原 `result.json` 的不可变归档字节，以便旧散件退役后仍可重放。已安装源码、计划和公钥的归档 `release-evidence/census-07-historical-successors.zip` 经逐成员取回，SHA-256 为 `c516278ec4bf9a9bc1db71d5047dac4f798012376ff18c99700fa41915dca651`。服务和串行 worker 以原登录任务持续运行。

独立研究 agent 通过普通客户端提交两银行变体 `native-cn-two-banks-w50`。研究输入只把信号总权重改为 50%，资金、税务、行情、公司行动和滑点均沿原登记模板。以相同幂等键重复提交返回原运行 `5274a009618647db8e962119a63dc51b`。从首次调用至独立回读验签为 31.33 秒，服务接单至签发为 18.80 秒。64 个交易日产生 18 笔成交，股息 27,859.92 元、股息补税 131.75 元、成交显性费用 256.77 元、期末净值 1,036,591.40 元。计划及账户可通过研究客户端按运行 ID 复核。[研究方调用及运营准入](../../ops/backtest_service/README.md)

| 行为 | 已有证据 | 待验收范围 |
| --- | --- | --- |
| 已安装历史入口 | 五条线 57 格走受认证提交、资金重算、完整核验、归档和签名取回，逐格数据见上表。FIRE 配对性能臂各重算 31 个不同资金账户，四臂原经济复盘摘要相同 | 其他已登记格可按需复测 |
| AER 和 EMN C5 输入恢复 | 40 个 AER 完整周期、16 个旧 AER 补充格、7 个 EMN C5 格的真实 Base 和完整账户身份预检通过。每格均有只读归档目录和操作员提交描述 | 只有汇总表列出的已签样本具有资金重测结论 |
| 已安装原生账户入口 | 使用获准信号算子生成目标，三份工程样例走同一 API 到独立账表回读，分别是沪深 A 股、美股普通非居民和美股协定待遇 | 实际券商历史条款、市场数据授权、真实生产账户及新市场性能预算 |
| 受认证 API 和回执校验 | 安装实证拒绝无凭据、提交自带 NAV、未准入试验、错 trial、预期角色矩阵不完整、已签内容被改，及将工程回执用作生产结果 | 真实独立研究身份下的生产 NAS 和 MySQL ACL、旧入口直写权限及中央发布与所有消费端切换 |

工程安装的消费者负验收另取了两个真实签发结果。普通客户端以其他已登记试验取回 W50 签名时拒收；对三账户样例，完整预期矩阵先验签通过，去掉美国协定账户后返回 `attestation_account_matrix_differs`。携带自算 NAV 的真实 HTTP 请求返回 400 `invalid_submission_fields`，未分配运行 ID。证据为 `census-06-consumer-negatives-01/summary.json`，SHA-256 `7ea0a57762460e69af0292eb01361d742b721088669f5c94ef9f1bd21ca31ada`。

正式发布仍由既有中央 owner 管理。工程试验引用和回执限本次恢复、复测和安装验收。共享 Windows 用户的操作结果不足以证明正式环境权限隔离。[服务权限要求](../../docs/research-framework/independent-backtest-service-requirements.md#2-服务边界与权限)

## 可比性能

A 固定在 Git `1038073d58b7004a53834d9d1b27cfc4db50996b` 的原账户及运行时源码。B 使用保护安装的服务代码。历史兼容适配器使用同一安装目录内的同一份冻结字节。四臂按 A、B、B、A 顺序串行，绑定同一性能逻辑处理器和原线程配置，各用独立进程、空账户输出及独立工程归档目录和 MySQL 命名空间。保留进程树、机器 CPU 和共享 SMB 观测。系统及 NAS 读缓存自然沿用，服务端缓存状态未知。原账户已按核验通过才进入性能汇总。[性能入口](../../tests/engineering/service_performance.py) · [性能验收要求](../../docs/research-framework/independent-backtest-service-requirements.md#7-正确性恢复与性能验收)

`FIRE80-01 / cash_start_2020` 每臂覆盖 36 个逻辑账户引用、31 个实际首算及 344 个归档成员。历史路径从原冻结形成输出开始。共同核计窗含账户回放、完整独立 N、原账表及经济复盘核对。端到端 A 含归档与回读，B 还含服务接单、阶段检查点和签名。B 通过实际接单处理器和 MySQL/worker 测量，从该次接单至签发结束计时。HTTP 传输、研究客户端稍后独立读回和原策略重新形成未计入这些端到端秒数。

| 对照 | 共同核计墙钟 A / B（秒） | B/A | 端到端墙钟 A / B（秒） | B/A |
| --- | ---: | ---: | ---: | ---: |
| `abba-01` 第一版 | 46.44 / 43.82 | 0.944 | 76.54 / 93.70 | 1.224 |
| `abba-03` 归档优化版 | 46.22 / 43.17 | 0.934 | 83.88 / 55.61 | 0.663 |

第一版端到端慢于基线。改动集中在复用独立核验形成的证据摘要、减少重复路径及对象读取，并保留源文件、归档对象、完整成员和大小检查。归档优化版的代表样本端到端墙钟减少 33.7%，共同核计 CPU 中位为 25.70 / 25.13 秒。该结果对应一组既有形成信号的样本。`abba-02` 的首 A 臂导入了原 Git 无法提供的新归档符号，退出码 1，原日志保留且未计入对照。其他 lane、冷混合和全缓存负载、新市场及全部适用 B3 门仍待补证。[归档实现](../../src/quant_research/adapters/central.py) · [框架性能目标](../../docs/research-signal-and-cohort-execution-requirements.md#5-b收益目标与测量)

性能入口的 `--mode http` 从 B 的真实本机 HTTP 提交开始计时，覆盖状态轮询、结果取回、独立验签和逐成员归档读回。B 使用临时回环端口。各臂使用空输出及独立归档目录和 SQL 命名空间，拒绝启用已核验账户复用的计划。A 在原会计代码归档检查后，同样使用独立消费者进行完整读回。原研究的形成、人工审查和生命周期墙钟属于不同工作范围，留作来源记录。这一模式的工程 fixture 已与历史账户回放分开。

在本机服务同时接收请求时，添加 `--share-service-slot`。基准在当前资金作业交还服务工作锁后取得同一把锁，四臂依次运行，HTTP 仍可收件和查询。等锁耗时在预检回执中单列，已排队的普通作业将在基准结束后继续。

资源回执分列 Windows Job Object 的本机进程树用户态和内核态 CPU 合计、账户子进程核计 CPU、全主机 CPU 观测及共享 SMB 采样。硬上限约束本机作业的提交内存。进程树工作集为采样峰值，物理内存余量用于启动门并在运行中采样。远端 MySQL、NAS 及同机其他任务的资源使用不计入作业 CPU 和提交内存。

`abba-03` 四臂均启用 8 GiB 作业提交内存上限，作业提交峰值为 1014.17–1030.43 MiB，采样工作集峰值为 285.75–291.44 MiB，主机可用物理内存的最低采样值为 9.60 GiB。四臂的账户回放和核验子进程 CPU 合计 101.64 秒，整作业进程树 CPU 当时未采集。原 FIRE80 完整研究任务总墙钟为 23,918.84 秒，其中按原日志和 UTC 命令回执可定位机器区间 8,580.47 秒。该历史统计覆盖完整任务，用来追溯原有工作量。[历史墙钟归因](../research-clock-20261119/README.md#历史墙钟补录)

真实 HTTP ABBA（`abba-04-http`）进一步计入客户端提交、查询、取回、验签与独立 NAS 回读。A 路径同样增加完整消费者读回。原会计路径中位墙钟 81.84 秒，服务 54.13 秒，B/A 为 0.6614。本机作业进程树 CPU 中位分别为 40.73 和 33.43 秒。每一臂均从空账户缓存和空工程归档起算，财务工作及评价一致。另对原 2020 候选的九张账表连续五次读取同一组 486,626 字节并验 SHA，耗时依次为 142、31、42、21 和 24 毫秒。样本表明重复读显著更快，首次观察已处于既有缓存状态，无法据此划分 SMB 客户端、NAS 内存与磁盘各自的贡献。

TREND62-CONFLICT-PRICE 的 2020 年代表格也完成了相同边界的 HTTP ABBA，每臂实际新算 18 个账户并读回全部原表。旧路径和服务整段墙钟中位为 98.08 / 91.39 秒，缩短 6.82%。账户回放与核验阶段为 78.50 / 80.71 秒，服务的整体节省来自其余处理阶段；本机作业进程树 CPU 为 62.39 / 63.30 秒。四臂与日常服务共用同一资金作业锁。证据为 `abba-07-trend-http/summary.json`，SHA-256 为 `b167a58ef4129b9bcc2036f84f5bcaf7b4edf07c0c42058943e5df749ee8da83`。

五条线的同负载 HTTP 对照均取 2020 独立起账年度。每臂新算全部不同账户。下表为每组两个 A 臂和两个 B 臂各自的墙钟中位数，单格收益与完整账表均已核对。FSTA 的第一对观测为 50.01 / 50.08 秒，第二对为 45.56 / 41.53 秒，共享主机的短时波动对较小差值有明显影响。

| 候选 | 每臂不同账户 | 原会计完整路径（秒） | 服务完整路径（秒） | 中位墙钟缩短 | NAS 对照目录 |
| --- | ---: | ---: | ---: | ---: | --- |
| FIRE80-01 | 31 | 81.841 | 54.131 | 33.86% | `abba-04-http` |
| AER255-01 | 12 | 28.606 | 24.927 | 12.86% | `abba-05-aer-http` |
| E53-01 | 13 | 38.947 | 32.049 | 17.71% | `abba-06-emn-http` |
| TREND62-CONFLICT-PRICE | 18 | 98.080 | 91.393 | 6.82% | `abba-07-trend-http` |
| FSTA02-01 | 14 | 47.786 | 45.806 | 4.14% | `abba-08-fsta-http` |

最终安装构建另外复核了两组。FIRE 的四臂均新算 31 个账户，完整墙钟中位由 68.59 降至 49.58 秒（缩短 27.72%）。Trend 的四臂均新算 18 个账户，由 77.05 降至 66.35 秒（缩短 13.88%）。原 Git 会计代码保持同一 SHA，A 臂按预检记录使用固定早期兼容适配器，B 臂使用与当前部署相同的服务源码。本次 FIRE 的最早一组中 A1 与回归测试部分重叠，该组保存在 `abba-09-final-fire-http`。上述 FIRE 数字取自测试结束后独立重做的 `abba-11-final-fire-http`，Trend 取自 `abba-10-final-trend-http`。

账户缓存另按真实作业测量。工程构建、计划和账户身份相同的 E53-01 首次运行新算 13 个账户，再次运行 `8227fe9002c2475db30a142f615e2c33` 复用了 13 个已签发账户。首算与全命中的回放阶段分别为 14.08 和 16.73 秒，独立核验分别为 15.75 和 15.66 秒。对这个较小的负载，验证并复制 13 套封存账较重新计算更慢。[复用的签名与内容检查](../../src/quant_research_backtest_service/historical_replay_cache.py)

进一步在同一 E53 已签账户上比较了直接从归档物化的原型。包含独立字节回读的中位耗时从 457.29 毫秒增至 478.81 毫秒，因此保留已部署实现。原型、7 项测试和数据已封存供复查，见 `retired-e53-sealed-cache-prototype/retirement-receipt.json`，SHA-256 为 `8ab08db07e3cea1dda67f4e1a47b92b1be958ec4281c6d83766eae76468a56a1`。


### TREND62 单格输入准备诊断

`TREND62-CONFLICT-PRICE / cash_start_2020` 使用 `census-03` 已安装源码和同一冻结输入，A/B/B/A 各次为独立无凭据进程，均绑定性能核 CPU 2。每臂依服务顺序核对 18 个唯一原账户，再逐个核对 3 个逻辑别名。21 个完整计算身份在各臂完全相同。系统和 NAS 缓存自然沿用。

原输入准备中位 23.778 秒。仅将六次 `verify_provider` 中的独立路径核验以最多四线程发起、按原声明顺序收取，各路径仍逐次校验内容，准备中位变为 21.446 秒，下降 9.81%。`verify_provider` 墙钟中位从 5.437 秒降至 2.147 秒，进程 CPU 中位从 13.070 秒增至 13.336 秒。每臂均有 559 次引用解析、1,133 次文件哈希。权重适配准备含一次共享形成，中位约 12 秒，仍是最大的准备阶段。真实 Base 准备约 0.7 秒。两次原 Parquet 解码合计约 0.1 秒。各子阶段嵌套，不能相加。原 Base 回调、资金订单、核验和封存未在本试验调用或计时。

单格探针 `trend-formation-preflight-cpu2-profile/summary.json` SHA-256 `843528a2a42e7ff0177c8215ac1252bef7b57cd84d6776f3aff844109e352aa5`。原型 ABBA `trend-formation-preflight-cpu2-abba/summary.json` SHA-256 `a04564aec8acafd54a9aaf1a70cef9211ae1d0416d20442d8c5f0cb665766de6`。首个探针因包裹冻结模块函数被代码身份校验拒绝，原日志保留，正式采样去掉该插桩。

正式实现仅接入 `FrozenTrend.prepare` 的依赖核验。原 `verify_provider` 按声明次序消费每条引用的核验结果。子线程只接收明确的只读目录，不持有主线程证据操作或数据库连接。没有该目录的既有调用沿用原串行路径。退役原件、未登记或缺失对象、同大小篡改、结构检查和异常顺序均有回归覆盖，50 项测试通过。核心检查身份摘要保持一致。服务发布文件摘要换版，因此真实 Base 的包装文件所绑定的三个服务计算身份以及对应三个逻辑别名随新版变更。原冻结账户身份逐个复核一致。

同一准备工作负载使用正式实现重测，A/B 中位从 28.589 秒降至 23.915 秒，下降 16.35%。进程 CPU 中位为 13.898 和 13.695 秒。四臂的 21 个完整角色身份一致，均未启动资金回放或账户核验。`trend-formation-preflight-cpu2-formal-abba/summary.json` SHA-256 `00f5ac24abccccfd337441c337423c7c270997c87e53150e48409421765b7504`，所测源码构建 SHA-256 `0f45f8564b2fed85956c4af496e4b60d3773808a4714ab348bbd9dee94d9d8a9`。 [计量入口](../../tests/engineering/measure_trend_historical_formation.py)

## 原对话墙钟与本次服务进度

原对话的首轮三 lane 时钟、正式结案计时和优化实验各有原记录。初次范围内的 1,281 个完成格已逐项回读原注册 `result_ref`，都有独立候选项目的 `elapsed_seconds`，另保留 23 个原始缺口。归档的正式任务 JSONL 又提供 TREND62、FIRE80 和 AER255 的完整绝对起止。三条任务从最早启动至最终结案为 46,189.09 秒，包含并行、排队、准备和人工复盘。三个任务的独立墙钟分别是 28,729.59、23,918.84 和 46,163.28 秒，原阶段及小计不分摊到候选或周期。[原对话相关墙钟补录](../research-clock-20261119/README.md) · [旧优化实验](../../docs/research-framework/three-lane-performance-20261118.md)

原 `FIRE80-01` 的八周期公共派工于 `2026-11-17T19:37:23.070337Z` 至 `19:57:03.721701Z` 执行，原记录为 1,180.65 秒。其内部派工耗时 1,112.44 秒，另有独立内部收集计时 248.81 秒。`original-clocks-v4.json` 保留这些原始计时及其他共 84 条共享观测，并保存原失败命令。

首个完整策略 FIRE80-01 八格均已签发并独立读回。八格从首次接单至末格签发的墙钟为 843.87 秒，首个客户端确认接单至末格独立读回为 846.63 秒。原八格派发的历史墙钟为 1,180.65 秒。各自包含的信号准备、收集、核验与署名环节不同。下表保留原格与本机格的直接观测，受控 A/B 单列。

| FIRE80-01 独立起账周期 | 原项目墙钟（秒） | 现服务接单至签发（秒） | 客户端等待至回读（秒） |
| --- | ---: | ---: | ---: |
| 2020 | 54.35 | 68.85 | 71.18 |
| 2021 | 60.56 | 84.29 | 87.27 |
| 2022 | 60.88 | 81.95 | 85.09 |
| 2023 | 59.72 | 88.67 | 91.05 |
| 2024 | 62.88 | 86.52 | 88.96 |
| 2025 | 58.46 | 91.95 | 95.07 |
| 2026 | 55.92 | 77.83 | 80.63 |
| 连续 | 366.94 | 244.47 | 247.31 |

新采集文件另存每次 HTTP 请求和独立回读实测耗时。旧客户端版本的表中总量含轮询、等待和回读，HTTP 单请求耗时仍未知。续看多份未完成批次可以重复指定 `--batch`，并将报告快照写入全新文件。读取已安装命名空间的 job events 可传 `--release`，仅用只读事务。统计输出包含原始失败、已知缺格，及按 lane、候选和周期聚合的观测分母。[墙钟汇总入口](../../tests/engineering/service_wall_census.py)

2020 年独立起账的一组代表结果如下。收益为正常费用情景的配对年化收益，均已按各自冻结的原评价函数重算相等。旧项目墙钟与新服务接单到签发的墙钟覆盖范围不同。各 lane 的经济单位和现实成交条件见上文。

| 策略 | 候选年化 | 真实 Base 年化 | 差（百分点） | 原项目秒 | 服务接单至签发秒 |
| --- | ---: | ---: | ---: | ---: | ---: |
| AER255-01 | 4.5074% | 35.7150% | −31.2075 | 30.13 | 21.05 |
| E53-01 | 4.6667% | 41.4368% | −36.7701 | 90.58 | 40.51 |
| FIRE80-01 | 5.2408% | −0.9949% | +6.2357 | 54.35 | 68.85 |
| FSTA02-01 | 24.7234% | 25.1391% | −0.4158 | 15.89 | 35.22 |
| TREND62-CONFLICT-PRICE | 1.1573% | 3.8696% | −2.7124 | 28.28 | 101.97 |

表中趋势原格为 12 个首算、6 个已共享账户。服务该次为 18 个首算、零已有账户命中，另有独立核验约 37 秒。该格账表及费用均与原结果一致。完整数值和逐次签发的出处见 NAS `wall-census/census-03-comparison-table-01.json`。

```powershell
& $py -B tests/engineering/service_wall_census.py summarize $originalClock $newSnapshot --batch $evidence --release $release
```

添加 `--comparison-output $newComparisonFile` 可导出每个原策略周期一行的 JSON。每行保留原始状态、候选和真实 Base 的正常情景收益及回撤、原评价摘要、客户端与服务墙钟、账户首算和复用数、已签回执位置。导出时重新验签，检查重复签发的经济结果一致；资格字段按各自版本读取。失败或原始缺格只保留实际观测。所有压力情景及完整角色的结果沿回执查阅。

## 批处理与恢复

先由操作者登记计划，然后用正常 API 按冻结顺序逐格提交。`--priority` 可重复，指定的代表计划先运行。`--plan-dir` 扫描已登记历史计划并按文件名排序，重复计划只提交一次。只运行代表集时可直接给出其计划文件，省略 `--plan-dir`。`--check-only` 验证计划和顺序，不提交作业。批次证据使用独立的工程 NAS 路径。[批客户端](../../tests/engineering/service_period_batch.py) · [安装与计划登记](../../ops/backtest_service/README.md)

```powershell
& $py -B tests/engineering/service_period_batch.py $release $evidence --plan-dir $plans --priority $representative --check-only
& $py -B tests/engineering/service_period_batch.py $release $evidence --plan-dir $plans --priority $representative
& $py -B tests/engineering/service_period_batch.py $release $evidence
```

第三条命令从已经冻结的选择和本地保存的运行 ID 续采。提交请求使用原 `replay-<plan_sha256>` 幂等键。等待中的作业无法确认时暂停后续提交。历史失败以独立记录保留。操作者用既有 `backtest retry` 恢复同一运行，研究客户端续查原 ID。独立回读失败也可续采，成功回执保留原签名与账表引用。对已保存签名回执的续采会再次校验作用域和归档字节。`--keep-going` 只在已确认当前作业终止或只剩回读时继续后续计划。[服务重试与曝光记录](../../src/quant_research_backtest_service/jobs.py) · [批处理恢复用例](../../tests/test_service_period_batch.py)

正常客户端从签名回执取得逻辑账户和不同计算身份数。若需要区分本次真实首算和核验后复用，操作者可附加 `--operator-audit $engineeringRuns`，路径指向受保护的 `work_root/engineering`。新版检查点验核 Ed25519、阶段、环境、构建、运行、计划及正文摘要，并把计数和签名账户映射核对。只有显式添加 `--allow-legacy-checkpoint` 才读取旧版无签名检查点，结果标明旧保证。缺少该来源时首算与复用数为未知。消费端回执摘录及服务端原日志使用独立计时边界。[工作进程检查点](../../src/quant_research_backtest_service/worker.py)

## NAS 证据索引

以下路径相对于 `\\FNOS\backtesting_archive\quant_research\tests\independent-service-20261128`。全量成功、失败、恢复和重复验收仍应引用对应格的原 API 回执和账表摘要。

| 记录 | SHA256 |
| --- | --- |
| `release-evidence/census-03-including-real-cn.zip` | `64951ecd7217c39ab22fb54884c476f20db4a750301353ca262cde4aa903175f` |
| `abba-10-final-trend-http/summary.json` | `9abe72731b2494f8c61dd187095194495a7d1600df15ca34a2b831b19d0b1dba` |
| `abba-11-final-fire-http/summary.json` | `5aa47358f60857be22c837c0441a03bb741c547c5e771126a432ac68d14637c5` |
| `abba-05-aer-http/summary.json` | `456f6c587e6e6eaaf8bbc094a2ec0555925eac608f0a42f5cfb2904fd8195161` |
| `abba-06-emn-http/summary.json` | `7eb29e70d4c702b8efeb59d3ec90350c10f6e00af42bbacc7f532e89c8dd0842` |
| `abba-08-fsta-http/summary.json` | `5067ccdd51281a4d9620e4bb256afb61c92335763c8358d8084667657fda364c` |
| `abba-04-http/summary.json` | `b164dd1587db7ddb9120844aa62e89ef76369de1da9f30a18c4a51c74dc25ffb` |
| `inventory/aer-modern-catalog-preflight-v2/summary-52-complete.json` | `0ebf56c41cec7712abf5796b54ac30e414d6ed54cf94725ed207731710e6aeeb` |
| `fire-original-read-cache-observation.json` | `18f3619608fa2f8aa8fa562fbb86b183def07f8280cc855b47df638b40297735` |
| `wall-census/census-01-eight.json` | `9787acdb250a0bd832421535b43605d34cb507abb02d6b83d265815cd0696cd4` |
| `independent-client-fire-07ae9d13f09d4dbebadbe88c5a2151b1.json` | `9dbe74b1940a3d8ee51a67eced3353c4ae55f631f6d5d726cf74394bc60a7c03` |
| `verification-freeze.json` | `b3f663694c6ea0aac5dedcb7bbdcb298b94ff50345eb8991546e67440cb5586d` |
| `inventory/conversation-attributed.json` | `c0482b587091c4aa4dfc533f39e318131e20502f67f60b5482931ea4d6767216` |
| `inventory/conversation-partial-supplement.json` | `72f044988715cf7b6da8ee48b7ac4309968ca6a41a2472ad2a8cbe7bb47f6f22` |
| `inventory/operator-ready-index-51dab743ebe223876b78c7a5cf7ccfed81811b217973a3450c9021ef2beaf4f4.json` | `51dab743ebe223876b78c7a5cf7ccfed81811b217973a3450c9021ef2beaf4f4` |
| `inventory/operator-census-51dab743ebe223876b78c7a5cf7ccfed81811b217973a3450c9021ef2beaf4f4.json` | `c78fe8262cc0ac1ca4849ceac1d60ebd747f983c5327a02d74de19d64d7d3155` |
| `pilot-02-installed-acceptance.json` | `1f171c2d6825ea91f87ba4b0aa5a52f9c42aa29fbec89204257ab6f85b9c61b7` |
| `abba-01/summary.json` | `99e325616a7370093df02079d6126658e7061950c45b01fb65f419bff1535cb8` |
| `abba-02/01-A/launcher.json` | `8dcef42f75a1baa0daa7d39b8aa4e4abc5bc78b3bcc23b7a8436ab5dbeb19def` |
| `abba-03/summary.json` | `d266d14dcf90933aeeb55bc6f744b4361bfd2e8f5a1cdee38b0d183bb5e63d52` |
| `wall-census/historical-source-index-v1.json` | `7cc5e7977e988ecf37da5fd91b334b25625207d019d20e3cdc74d221b64211e8` |
| `wall-census/original-clocks-v4.json` | `325931035ab05350a344b18f61bfbdc3c4e9b90bdc0904a53bdfcd84993c715d` |
| `wall-census/census-01-live-clock-v4.json` | `33dcc2755c1b91d5bbd9460d03f2c8fe0d7a95dfadc35c4c5066257206423bb4` |
| `aer255-01-2020-journal-original-v2.json` | `fede2a2594ee3e773b3cbc124727dc18cca78779f560e4f5e0a92b42c223bb2f` |
| `aer255-01-2020-journal-service-v1.json` | `acdc6b761527d391511cb893f0d83a8eaceffcf12ffc90c3bc66c2c1e4ca0a87` |
| `aer255-01-2025-journal-original-v1.json` | `5dd51b25817c05b6c6f4d3a07475fdcdc53bb5d932e9883a13624c81090236ed` |
| `aer255-01-2025-journal-service-v1.json` | `36cdc4b096cd421c59a51636e153759f2ef3a9323d9a7345799e7ed9ea431b2a` |

历史格原始注册引用见 `inventory/cells/` 和 `inventory/admitted/`。逐格拟提交描述及其 `archive_catalog_ref` 见 `inventory/execution-ready/<lane>/`。AER 和 C5 的只读输入恢复记录分别见 `aer-legacy-input-preflight/` 和 `emn-c5-input-preflight/`。
