# Round6优化需求：先验证真实Base入口，再开展整轮研究

状态：**已汇总Round5五lane实机验收的整改需求，供审阅；未开始Round6开发。** 本文不放宽每轮5个不同候选/全部经济复盘的要求，不改变生产。已授权Round5的必要纠错继续记录在[Round5](research-efficiency-round5-requirements.md)。

## 1. 背景、问题与目标

Round5已经把“至少5个完整比较、所有已回测候选都复盘”接入公共任务结束检查，105项相关测试通过。真实验收又暴露出另一个问题：**知道Base叫什么、读得到目标表，不代表能按这条lane的交易规则实际回测它。** FIRE与股票的共用Base入口未准备好，换候选也无法形成合法比较。

目标是让新对话接手时，先确认真实Base、输入版本和交易规则确实可执行，再投入选题。一个候选失败仍继续找方向；所有候选共用的入口失效，则给出准确未完成状态和可执行修复条件，不能宣称5/100%达标，也不能无限重复查已修复的问题。

## 2. 当前已证实的未达项

| lane / 环节 | 实机事实 | 对交付的影响 |
| --- | --- | --- |
| FIRE | 5万元、8%储备及原债券权重买不起两只必需国债ETF一手；4个旧Base账户均未持有511260，提款账户两国债均无持仓 | N=0/5，M=0、R=0，复盘率不适用；不靠修改候选解决 |
| FIRE桥 | v3 prepare有969日/6854行目标，但真实preflight缺518880黄金ETF；原完整2019窗口、期初目标carry和每日drift也未被当前桥证明 | 读取表成功不能当Base可执行或行为一致 |
| FIRE接入顺序 | 嵌套agent在上述检查前init/import-history并创建任务；父任务已追加waiting_data，保留失败，0 trial/0账户 | 有中央合同不代表接入成功；此任务未完成，不能重复init或发成功closeout |
| 股票 | 旧EMN42有真实研究前沿，但其500标的中213个非主板不在当前完整行情并集；每期50只目标与现adapter 12槽不符，非主板交易单位未适配 | N=0/5，M=0、R=0；可恢复研究Base不等于已完成接入 |
| 来源恢复 | 两lane探针先用了v2并重遇重复权益，仓库其实已有发行人裁决v3；父任务真实加载v3通过股票构造 | 原失败保留；新工作应复用v3，不重复采公告或写同一修复 |
| 多agent验收 | 嵌套agent未出现在清单中、消息路径not found，父任务误重派；后续出现共享工作区并发及迟到的中央写入 | 多一次探针不增加候选数；要统一责任和末态核对 |
| AER/FSTA计时摘要 | AER、FSTA实际公共进度均5/5/5且closeout完成，但timing按runner/result/review事件重复计数，AER显示10机制、FSTA显示15；已有账户却first_comparable_evidence_seconds为空 | 研究交付计数正确，效率摘要口径不正确，原回执保留 |
| AER、趋势、FSTA交付 | 均已完成5个不同候选及100%经济复盘；撤去worktree后main回读真实账户指标一致 | 研究交付通过，但无正式替代；原资格失败不是流程缺陷 |

证据：[FIRE报告](../reports/round5-fire-acceptance/README.md)、[股票报告](../reports/round5-emn-acceptance-20260919/README.md)、[v3和FIRE桥实测](../reports/research-efficiency-round5/receipts/v3-source-and-fire-bridge.json)、[FIRE中央纠错](../reports/research-efficiency-round5/receipts/fire-onboarding-block.json)。0/0不是100%经济复盘。

## 3. 优化方案：改哪里、具体怎么改

### R6-1 让“可以开始研究”依据真实执行回执

**改哪里**：`tools/research/round5-onboarding/prepare.py`、`fsta_contract.py`、后续FIRE/股票专用接入脚本；复用`continuity/execution.py::prepare`与`continuity/representative.py::validate_delivery`；公共skill与`docs/research-efficiency-usage.md`的首次接入顺序。

**怎么改**：接入脚本分清“合同字段合法”“目标表读到”“实际Base执行准入”“代表账户审计/回读”四个结果；只有全部必要步骤有真实回执才标记ready并执行中央接入。直接调用provider.prepare只完成第二步。按冻结资金、cohort、费用、提款及适用角色实际检查；失败引用原异常，不返回笼统passed。已有未完成中央合同先核对、修订和继续，不重建账本。所有lane复用现有准备/审计能力，不新增能力注册表或另一套执行系统。

**验收**：FIRE缺黄金行情、整手不够时不得标ready；只通过prepare不能触发成功接入。合法且代表交付完整的Base可继续。旧合同/账户字节和曝光不被覆盖；工程代表不算研究候选。

### R6-2 解决FIRE原Base的实际实施条件

**先明确合同边界**：原5万元与两只必需国债整手要求当前冲突。需用户确认真实更高本金，或保留5万元并审阅有证据的替代工具/不同目标配置方案。不能由工程修复默认涨本金、改权重、移除必需资产或允许零持仓。首日最低资本算式只是必要条件，不是全程可行证明或投资建议。

**改哪里**：FIRE专用provider、`lanes/adapters.py::StockResearch`中实际涉及的FIRE路径、`adapters/market_inputs.py`的FIRE载体桥、FIRE中央mandate；复用`tools/verify_legacy_parity.py::DeployedBasePolicy`、`core/admission.py::allocation_feasibility`和原审计。

**怎么改**：读取真实manifest键`base_targets.parquet`；补全原Base实际载体，包括518880；显式冻结cohort，不把2022硬起点当成2019数据缺失；保留原每日目标延续、持仓drift及期初最近已知目标。优先用已冻结原生FIRE市场和现有v3裁决，不重复下载或借普通股票控制替代部署Base。在获确认的执行合同下通过整手、储备、提款、容量检查，再验证代表账户；原11角色、Base相应路径及提款缺口/被迫卖出/储备分析保持。

**验收**：冻结目标及订单行为与原政策一致；新合同实际持有必需部位且全部账表审计通过；提款情景没有被漏算。旧4账户必需部位失败保留。入口合格后，独立新轮交付5个不同候选及100%经济复盘，才算研究验收通过。

### R6-3 给股票lane恢复有原件依据的研究Base

**改哪里**：股票专用Base/qualification provider、`lanes/adapters.py::StockResearch`的明确执行参数、必要时`markets/cash_account.py`的适用交易单位；既有中央init/import-history入口。

**怎么改**：先查精确历史，优先恢复与当前股票模型兼容、确有研究Base身份的同合同原件。`research_base`已受支持，无须再造角色或因无部署权限而禁止研究。若选择恢复EMN42路线，必须补213个非主板的适用原始输入、完整持有退出期间及公司行动，冻结真实50槽和板块执行规则；不删股后重归一、不用旧NAV反造目标。来源复用v3并验SHA，不再重复裁决已解决的两组权益。原100万元本金按合同明确传入，不能落到默认5万元。

cohort可在看收益前按实际可用证据冻结为共同短窗，并明确研究限制；旧短窗不得外推成长窗。旧matched control或shadow也不能仅靠改名升级。资格沿用原行业/暴露/容量/成本等实际评价；描述性比较与替代资格分列。若恢复EMN42需要超出当前问题的大量跨板块基础设施，先交付具体数据与合同选择，不为凑数量直接大改整个股票引擎。

**验收**：完整Base目标、适用来源、资金、槽位和交易单位一致，真实账户审计及异目录恢复通过；15项旧关闭决策和已暴露样本保留。随后完成5个不同候选全部路径及所有账户的经济复盘。

### R6-4 避免重复探针和过时的“最终状态”

**改哪里**：公共skill和本项目验收派发/收尾说明；各接入报告生成脚本。先改执行约定，不另建agent调度系统。

**怎么改**：多lane验收由父任务直接派发且一个lane仅一个写入责任者；不能再由子任务转派而父任务另行重派。工具清单与消息不一致时，先核对工作区、实际session/事件链与原派发者，不把not found等同于未启动。所有只读探针报告注明观测时点；最终归档前重新读取中央状态、未结束阶段、lease/pending和候选计数。接入与研究失败先保存原件，再追加更正，不能改掉失败证据。

恢复输入前先按已有source_revision/manifest SHA查最新适用修订及原裁决；仍需验证，不能仅按文件日期选源。Base角色不足与数据/执行不足要分开，避免提出重复授权或重复修复。

**验收**：一个lane没有并发写入者；归档中的最终状态绑定最新事件链；旧v2失败与v3已修复明确区分；FIRE误初始化任务保留且不被误报空账本。没有账户的任务不报100%复盘；未达5不能成功closeout。

AER另实测历史搜索选中243篇、实际搜索233篇，10篇原件缺失或尺寸不符。趋势另有3份早期research_item_contracts原文缺失。对这些确切条目，在现有`adapters/central.py::legacy_search/legacy_document`及原索引核对路径/SHA并从已存原件修正映射；无法恢复仍标缺口。不全库重新下载，也不把未命中自动当创新。公共skill已要求说明检索覆盖，不再添加第二张手工历史台账。

经济复盘继续同时展示收益增量与实际现金/风险暴露。AER前四项现金比例显著不同，本轮已解释；后续若主张纯信息增益，应在收益前冻结有经济依据的暴露匹配控制。这是候选设计约束，不给所有lane强加同一现金阈值，不事后修改本轮控制以争取通过。

趋势还实遇两处Round5尚未补全的输出问题：`adapters/storage_cli.py::dispatch`接受`search --out`却在写文件前return；按已有参数把完整结果写out，控制台仅给摘要和路径（或明确拒绝不支持参数），补一个命令级反例。`continuity/execution.py::run_trial`仍返回完整handoff，首次执行回执达到9,277,714字节；沿用现有compact handoff，只返回outcome和所需引用，完整账本仍在中心，不再逐trial重复落盘。这两项修现有命令，不新增SDK、日志系统或另一层API。

### R6-5 修正效率摘要的重复计数和首次结果时点

**改哪里**：`adapters/research_efficiency.py`的`research_delivery`汇总、`continuity/session.py`交付事件字段，以及`tools/aer_development_evaluation.py`描述性比较完成段。

**怎么改**：结果登记和经济复盘登记都是合法事件，但同一个comparison/trial只能算一个交付候选；与公共task-progress使用一致的身份口径，保持Base/控制/代表验证不计候选。首个完整可比账户清单及审计真正齐全时，用既有`task-evidence/record_evidence`记录`returns`引用；只有目标、单边账户或部分压力情景时不提前报可比结果。不重估旧时间，也不改本次原计时回执。

**验收**：5个候选各有结果和复盘两次登记，效率汇总仍为5；首次可比时点可追溯到真实完整账户，恢复/重试不重复起钟。保留AER本次10与null、FSTA本次15的旧统计及其更正说明。趋势本次计数5且首次可比时点有记录，作为已有正确接线参照，不能误报其同样失败。只补必要的去重及事件接线测试，不做新的计时系统。

### R6-6 把最终结案回执自身也完成内容归档

**问题与证据**：AER已成功closeout，结果包、账户和clock均有NAS对象，但`session.closeout_ref`指向的最终receipt SHA尚未登记，父任务直接`store.resolve`实返`object is not registered`。原目录在时本地verify_ref掩盖这个尾部遗漏。父任务在清理前将原字节补存并验证，没有重跑账户或改写结果。

**改哪里、怎么改**：`continuity/session.py::_finish_closeout`写完最终receipt后，按最终SHA调用现有stage/register/readback，再保存引用该SHA的session。不能归档更新final_clock/publication_revision之前的旧receipt后误称完成。旧已完成任务缺此对象时，仅在原件或经SHA核对的Git副本存在时补存；没有原件必须保留缺口，不能重造不同字节冒充旧回执。

**验收**：撤去整个原worktree后，main从中央session取得closeout_ref、结果、账户及clock，真实5/5/5和相同指标仍可核验，重复closeout返回同一完成回执；无新回测或计时重置。只补这条真实漏归档的集成反例，不重写NAS或publication框架。

## 4. 范围控制和最终交付

不新增数据库、任务状态机、调度器、自动经济评分或五套lane流程；不为本次重复探针引入通用分布式锁。公共5/100%结束门已存在，Round6不再重写。仅修实测Base桥和适用参数，复用既有来源、账户、评价与归档。

Round6成功标准仍是实际研究交付，不是修复数量：每条被整改lane至少5个不同候选完成全部预登记同cohort比较，所有已回测候选/attempt复盘100%，逐项列收益风险及Base差、盈亏解释和资格，NAS/MySQL回读并能从main继续。共同Base硬阻塞必须先消除；“未找到可替代策略”可以是合格研究结论，“没有完成足够回测”不是。


## 5. 与Round5的交付边界

Round5最终3条研究交付通过、FIRE和股票2条未通过，15个候选及15份复盘，0合格替代；全部本轮worktree已经证据保全并撤销登记。收益风险和逐项结论见[Round5第8节](research-efficiency-round5-requirements.md)。AER/FSTA效率重复计数、公共输出过大以及最终receipt漏登记仍是未修公共代码问题；本轮补存原字节、子任务保存紧凑引用只是保全/绕行，不冒称自动流程已修好。

建议先修共用入口及归档/输出小缺口，再解决两个真实Base的具体条件。FIRE实施合同需在可审阅的资本/资产方案上明确，股票先选择有原件依据且与交易模型匹配的研究Base；没有这些条件时不能承诺一定交付5个合法比较。修复后仍以两lane各自真实5候选/100%复盘及归档恢复验收，不要求所有已通过lane机械重跑五套研究。
