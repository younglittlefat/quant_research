# 机器优化与复用验证

状态：实现及验收完成，随本次Git版本交付。需求见[优化需求](../../docs/research-framework/machine-performance-evolution-20261116.md)。这是工程复现，没有新候选、生产账户重放、MySQL PUBLIC登记或部署资格变更。工程归档仅登记存储对象目录。

## 已完成的实现

| 文件 | 变化与复用范围 |
| --- | --- |
| `src/quant_research_signals/trend_components.py` | Supertrend递归带宽循环用数组索引；逐日500自然日扫描与trend_comparable全历史载体两个实际调用方共用，不改变原ATR、浮点顺序或窗口初始化 |
| `src/quant_research_signal_runtime/trend_deployed.py` | 按实际输入窗口内容、dtype/index、组件参数、形成日及实现SHA复用不可变整数信号；账户现金/持仓/订单独立 |
| `src/quant_research/adapters/storage.py` | 沿现有ContentCache增加64MiB信号预算；完整操作计时和复用统计，日志挂入原timing-links |
| `src/quant_research/continuity/session.py` | 新增有限批量economic_reviews；共享一次经过验证的state/body/period，原单份接口转调；登记仍独立重验与CAS |
| `src/quant_research_signal_runtime/workflow.py` | 原公开批执行/收集/复盘入口接入操作计时及复用；各lane沿同一批量复盘接口 |
| `src/quant_research/adapters/research_efficiency.py` | performance_diagnostics自动展示完整机器操作、回放占比、热点与复用计数；未知保持未知，提示不作为准入门 |
| `AGENTS.md`与框架README | 增加短自纠正流程及需求路由，不增加新研究门禁 |
| `tests/engineering/machine_performance.py` | Git内真实输入基准：冻结、账户/复盘A/B、内核、八周期账表及Base入口核验，无Git外研究编排脚本 |
| `tests/test_machine_performance_evolution.py`、`tests/trend_components_oracle.py` | 原版oracle、内核边角、两个调用方、缓存反例、批复盘授权边界和计时异常回归 |
| `tests/test_research_session.py` | 修复既有ArchiveFixture缺失的只读库存factory/connection协议 |

## 计时方法与实际结果

原代码：Git `2d8fea1c6`；固定输入为本轮迁移真实Base及原始经济复盘。Windows同一Python、性能核0–15、EcoQoS关闭、`PYTHONHASHSEED=20261020`、数值库线程=1、每臂独立进程，计算负载串行。NAS工程根：`\\FNOS\backtesting_archive\quant_research\tests\machine-performance-evolution-20261116`。

趋势代表负载在首个正式配对前选择2026年度×普通/成本/延迟三情景，顺序A/B/B/A/A/B。A恢复原Git模块，B为当前实现；计时包含来源加载、市场准备、三账户回放审计、NAS保存与回读、逐表对原冻结账户exact。每臂新建缓存，B在同一批次内自然复用；没有预填缓存或删除生产缓存。

| 2026三情景 | A原实现秒 | B优化秒 |
| --- | ---: | ---: |
| 第1对 | 159.391 | 58.792 |
| 第2对（B先） | 158.989 | 58.688 |
| 第3对 | 162.386 | 59.542 |
| 中位数 | 159.391 | 58.792 |

中位B/A约0.369，约2.71倍，减少约63.1%。每个B进程12,420次未命中、24,840次命中（66.7%），未缓存账户决策。全部18次账户执行的8张表和审计均与冻结金样exact。B峰值RSS约243–245MB，A约215–218MB；内存略增，均远低于8GiB，不宣称内存下降。

2020—2026七个独立年度加连续周期（原数据截止2026-11-13），三情景共**24账户、192张表、24份审计全部exact**。B完整工程矩阵635.365秒（10分35秒），CPU645.531秒，峰值RSS496,984,064字节（474MiB）。431,412次命中、86,475次未命中（83.3%），缓存计费驻留约21.1MiB。没有另跑完整24账户A，该项证明完整正确性和绝对成本，不能与原192账户正式派发2691.51秒相除。正式研究来源调查、中央写入和结案不在此边界内，不能用2.71倍外推整轮。

真实20标的历史×3组参数，内核A/B/B/A/A/B墙钟依次1.504583、0.157369、0.143279、1.479701、1.504686、0.153040秒；中位1.504583→0.153040秒，**9.83倍**，全部输出exact。这只测内核，等量排除加载与核对，不冒称账户速度。

新Base引用为工程根下`full-eight-B/base.json`，SHA `bebce077fd4dd660e889bc732f500dacd830cbf7ba0d0dc4b801bdc83c278f12`。重新加载24账户后再次逐表exact，并通过原trend_base.resolve/prepare及适配器preflight的八周期核验；见base-validation.json、base-preflight.json。旧provider和旧manifest未覆盖，下一次授权研究在正常冻结入口采用该引用。

| 公共只读复盘 | A原路径秒 | 最终B秒 | 结果 | CPU A→B秒 | B峰值RSS |
| --- | ---: | ---: | --- | ---: | ---: |
| AER，八份 | 142.494 | 51.910 | **2.75倍**，8份报告bytes SHA exact | 132.750→40.094 | 0.995GiB |
| EMN，八份 | 571.564 | 123.768 | **4.62倍**，8份报告bytes SHA exact | 517.844→106.359 | 4.663GiB |

复盘对照排除了两臂相同的中央登记和流互斥写入，保留真实MySQL全链验证、原账表与经济核验及NAS结果写入。不能把该收益解释为AER/EMN正式账户派发全链路的提速。账本状态获取从每份两次减为每批一次；PUBLIC登记的独立重验、租约和CAS保持原实现。

两条生产事件链头在各自运行前后及两臂之间保持相同。每lane测一次A与最终B，不宣称统计分布。早期B的AER50.692秒、EMN120.414秒原样保留；最终删除重复接口形状检查后重跑B，上表使用最终代码结果，没有择优取快。所有观测峰值低于8GiB。

## 正确性、故障与边界

- **183个不同用例通过**：相关组合167项、独立工程金样2项、调用方21项、最终受影响路径55项、观测19项，按classname/name去重。覆盖Supertrend三组参数与随机/并列/缺数/短窗口、两个实际调用方、缓存参数/日期/内容/实现/自定义scanner、组合账户状态隔离、账本篡改、CAS、恢复和作用域退出；原六份冻结每日决策exact。
- 首轮回归77通过、3个已有ArchiveFixture库存读取接口错误；修复测试夹具的只读factory/connection协议后通过，没有放宽生产校验。
- 扩大测试时一次收集失败：两个同名test_trend_deployed模块冲突，以及一个未涉及的旧tools测试依赖没有加入路径。改为原生相关回归，并把工程同名模块放独立进程运行；失败日志保留。
- 首次工程smoke误用了不存在的`trend_account.prepare`，零账户；改用原生`PreparedQuotes`后3账户exact。故障不能算速度样本。
- 最终检查发现新增批量接口的重复非空检查会改变全局金融检查指纹。公开workflow已验证有限非空JSON列表，直接空批量改为无操作；原金融检查完整保留，storage.py和session.py的check_contract与基线相同。没有修改身份规则或准入清单，最终AER/EMN B已重跑。趋势Base实际源码身份变化则正常生成新验证引用，不能靠全局指纹代替Base验证。
- 观测缺失耗时原先可能被汇总为0，已改为null并补回归。性能诊断沿原efficiency CLI，无新Web页面或服务。部分既有测试使用旧tools作oracle；新增产品与本次真实基准不导入tools，不宣称所有历史测试均脱离tools。
- 自纠正是“自动观测→agent按工作量区分规模、重复工作、算法和IO→热点采样→固定输入A/B→exact→公共组件→提交/适用准入”的流程。新增失效类型才扩大代表基准，不同工作量不自动判为同负载退化。不会自动修改策略、调节并发或切换运行中代码。
- 新代码供后续正确冻结和适用准入的研究使用；现有冻结provider/历史身份不被覆盖。缓存仅限当前进程操作；多进程之间未新增共享内存或缓存服务。

## 复现入口

`tests/engineering/machine_performance.py`为Git内的工程驱动：`--freeze`固定基线与引用；`--arm A|B --cohorts cash_start_2026 --output NAS目录`做账户对照；省略cohorts覆盖八周期；`--lane aer|emn`做真实MySQL只读复盘。每次output必须新建。复盘两臂排除相同的流互斥写操作，并核前后event head不变，输出只写独立工程根。

所有命令提供`--root NAS工程根`。`--kernel --output 新NAS子目录`测内核三对；`--certify-base --output 已验证的八周期B目录`重新核账表并走原Base入口，不重放账户。使用本工作树src/tests及原解释器，不导入其他checkout。

输入引用、完整账户、实际源码、逐次资源观测及故障留在上述NAS工程根；acceptance.json记录环境、代码SHA、全部样本和验收，candidate-source保留实际源码。685文件、378,416,843字节已通过既有archive/restore API归档及异目录逐文件SHA回读，见[归档回执](archive-receipt.json)。普通需求、AGENTS和本报告仅Git留史，未NAS归档。

回读副本核验后移入D盘cleanup；[清理映射](cleanup-map.json)列未使用的重复oracle、空失败目录、pytest临时目录及回读副本。仍被引用的原件和失败记录保留；没有删除生产缓存或旧研究证据。完整正式研究的中央写入及结案提速仍未知；跨worker缓存或更多并发待新热点证据，本次不继续扩建。
