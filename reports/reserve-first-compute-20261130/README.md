# 拾遗候补的首次计算提速

## 怎么测

2026-11-30 在同一台 Windows 主机及同一台 NAS 上串行测试。A 用原工程服务，B 用主干的新构建。每个请求使用新的运行 ID，两侧都用原冻结策略、行情、形成日、资金、费用和角色清单。资金墙钟从普通客户端提交起算，包含排队、回放、独立核验、签发和客户端读回。信号生成另计。Windows、SMB 和 NAS 均沿用自然读缓存，硬盘冷读比例未知。

趋势取 R5 的年度和连续账户，另选 R8 检验同一内核的复用。FIRE 选取逻辑角色大量重叠、部分重叠和完全独立的三个年度。R8 和 FIRE66 先跑新版再回到旧版，其余四格先旧后新。每格每版一次，端到端数字包含机器上其他工作的自然波动。[冻结范围、两版顺序及计时边界](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/freeze.json>)

## 资金回测实测

单位为秒。端到端六格合计 **668.19 → 441.29 秒，少等 226.90 秒，缩短 34.0%**。表中回放和核验是服务阶段墙钟，另有排队、签发及客户端读回。

| 策略和账户 | 逻辑角色 / 不同新账 | 提交至完整读回 A → B | 回放 A → B | 独立核验 A → B |
| --- | ---: | ---: | ---: | ---: |
| 趋势 R5，2024 年 | 15 / 15 | 117.78 → 82.09 | 74.37 → 50.41 | 30.68 → 25.10 |
| 趋势 R5，2020–2026 连续 | 15 / 15 | 351.55 → 202.46 | 272.99 → 172.86 | 71.20 → 23.03 |
| 趋势 R8，2024 年 | 15 / 15 | 95.26 → 74.57 | 62.70 → 48.50 | 26.40 → 20.34 |
| FIRE69-03，2020 年 | 26 / 10 | 34.29 → 23.66 | 16.58 → 9.42 | 10.20 → 6.39 |
| FIRE66-01，2026 年至截止日 | 26 / 20 | 30.32 → 29.23 | 13.43 → 13.60 | 10.14 → 9.66 |
| FIRE54-01，2020 年 | 21 / 21 | 38.99 → 29.27 | 16.72 → 13.57 | 14.02 → 10.40 |

趋势三格合计节省 205.46 秒。FIRE69 把 26 次完整账审收敛到 10 次，单看执行器内部审计由 3.56 秒降至 1.76 秒。FIRE66 由 26 次收敛到 20 次，内部审计 3.39 → 3.03 秒。FIRE54 前后都审 21 本账，端到端仍有明显波动，因此无法把该格节省的 9.72 秒归功于去重。

**正确性。** 两组各自首次计算 96 本不同的资金账，均无跨运行成品复用。118 个角色共 1,090 次账表比对全部逐字节相同，118 份账户审计及六格完整评价相同。2020 年暖身角色的资格、费用、延迟和提款情景均按原合同保留。完整 A/B 运行 ID、签名产物摘要、账表行数及 CPU 放置均可回读。[签名与逐格比对](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/comparison.json>)

| 本机工程签名样例 | 新版运行 ID | 签名产物 SHA-256 前 12 位 |
| --- | --- | --- |
| R5 年度 | `1ca5a7e2c5e447938fc66e0e1411ca37` | `c44024792529` |
| R5 连续 | `96b90af9758c46aebf561da0f8d13e57` | `6a9d561d734d` |
| R8 年度 | `cf57ce452f524244b7d5c1d277274f16` | `e9d3234f9dd7` |
| FIRE69 | `556552c034b94b0f9b36d0639f722b84` | `462716b54447` |
| FIRE66 | `4deada9aca7f4323837c8d3b78021e0f` | `1a0268d535c7` |
| FIRE54 | `c077d5428e6741aaaf51770a57ba8d84` | `cabbf504a770` |

## 从来源生成信号

FIRE54-01 和 FIRE68-01 均从冻结来源重建 28 个形成日，合计 11 个角色的目标和形成回执，22 份文件逐字节相同。最终对照让新版先跑，两侧都按 FIRE68、FIRE54 的顺序，各启动一个新进程，期间本任务没有运行其他测试或安装服务。下表的单项耗时从该项开始处理算起，批次墙钟还包括启动、准备公共输入及收尾。[预先登记的换序对照](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/source-counterbalance-freeze.json>) · [两版逐角色输出对照](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/signals-A2-B2-exact.json>)

| 来源范围 | 原版 | 新版 | 节省 |
| --- | ---: | ---: | ---: |
| FIRE68-01 | 139.40 秒 | 134.66 秒 | 3.4% |
| FIRE54-01 | 186.72 秒 | 20.57 秒 | 89.0% |
| 两项批次墙钟 | 339.41 秒 | 170.34 秒 | 49.8% |

FIRE54 的三年实付现金和逐月股息使用新的公共计算。三个冻结形成日覆盖 5,448 行股票数据，六列现金和收益率特征逐值相同，4,759 份十二个月现金分布逐项相同。FIRE68 的来源和股息口径不同；这两项之间实际共享财务计算及支付历史的次数均为零。首轮探索的批次为 465.10 → 224.57 秒，对照组期间重叠了单元测试，新版期间安装过服务，正式比较使用上表的同顺序串行实测。[全股票核对](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/profiles.json>) · [原版计时](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/signals-A2-timing.json>) · [新版计时](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/signals-B2-timing.json>)

独立的 FIRE57-02 使用普通研究入口 `read_inputs → build_signals → legacy_output`，完整重算四个角色。先旧后新为 12.23 → 10.06 秒，先新后旧对应的原版、新版为 11.05 → 9.84 秒。两轮的目标、回执及实施声明一致。[普通入口换序实测](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/ordinary.log>)

**真正共享财务输入的两项。** FIRE-R6-03 与 FIRE-R8-01 使用相同的股票快照、财务构建程序和交易日历，选股规则不同。新版计数显示 R6 首算一次，R8 复用一次，各自重新选股。整批从 34.83 秒降至 21.31 秒，缩短 38.8%；第二项自身从 7.99 降至 3.46 秒。两项共八个角色、16 份目标与形成回执逐字节相同。这是仅生成信号的一次串行对照，准备与文件读取也占用了两侧的总墙钟。[输入条件](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/eligible-source-pair-freeze.json>) · [逐角色结果](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/signals-SA-SB-exact.json>) · [R8 实际复用计数](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/signals-SB/FIRE-R8-01/source-proof.json>)

## 后续研究怎么用

- 采用同一历史日线成交合同的趋势策略，由服务准备行情和除权、派息等事件的交易日索引。回放与独立核验分别准备输入，逐日计算各自的现金、应收、仓位和净值。已修订的开盘规则有独立的运行路径。
- FIRE 的实付股息按支付日和送转股份可用日准备。普通研究使用公共信号组件；历史重建可在一个批次传多个候选，同一冻结输入能共享来源计算。每个候选按自己的价格、形成日和选股规则生成目标。[信号入口](../../docs/research-framework/README.md)
- FIRE 年度账户只有在计算身份与落盘清单摘要都相同时才共享一次独立审计。每个逻辑角色仍核对自己的目标、形成记录和活动资格，独立保留配对指标及签名证据。新定义按既有流程准入，已登记试验用实例名 `reserves` 或 `fire-reserves` 调用。[服务入口](../../ops/backtest_service/README.md)

两实例分别安装 `reserves-05`（73 份计划）及 `fire-reserves-08`（143 份计划），构建摘要为 `68eb9950636060adba4b0e5daebb8b8d0628f3aad80f14bd4a4edaf9149a9e02`。迁入计划逐份核对，仅更新执行构建标识。对照用之前实际在运行的两个版本，FIRE 旧版源码与对照工作树完全相同，趋势旧版有三个差异文件，均在 FIRE 或换股代码中。[趋势安装及归档回执](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/reserves-05-release.json>) · [FIRE 安装及归档回执](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/fire-reserves-08-release.json>)

## 回归与清理

定向回归通过 147 项；事件日期边界、行情归属和支付时钟所在的两组测试复验 16 项。首次收集测试缺少工具模块路径，在当前工作树补齐导入路径后通过。信号对照工作树已移除，各版来源程序可通过 Git 对象还原。[测试输出](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/targeted-tests-with-tools.log>) · [来源程序版本](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/source-provenance.json>)

确认签名归档可取回后，将 12 个工程运行目录中的 2,076 个临时文件从 NAS 移到 `D:/cleanup/reserve-first-compute-20261130`，逻辑大小 62,697,965 字节。另收走五个临时脚本。清理后，通过当前两个实例重新验签全部 12 份结果及 236 个角色回执，均与清理前一致。中央研究交付继续指向原已验收的策略结果。[工作副本去向](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/cleanup-map.json>) · [清理后回读](<//FNOS/backtesting_archive/quant_research/tests/reserve-first-compute-20261130/verified-after-cleanup.json>)
