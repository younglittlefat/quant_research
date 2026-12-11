# 自适应ETF十轮任务：独立子代理执行约定

这是本次任务专用交接，不替代仓库合同或lane skill。父派发消息提供本轮序号、main提交、前驱run、branch/worktree。用户要求10轮，每轮全新gpt-6-sol/xhigh代理、新Git worktree；父逐轮验收合main后才派下一轮。当前代理只完成自己这一轮，是AER唯一经济写入/回测责任者；父只读审计与整合，不嵌套委派。全部沟通中文。

## 工作区与环境

先读主库 D:/git/quant-research 的AGENTS.md、.agents/skills/continuous-lane-research/SKILL.md、docs/README.md、docs/research-efficiency-usage.md、docs/unified-storage-usage.md。读取C:/Users/zijunliu/.codex/skills/using-git-worktrees/SKILL.md，亲自用父指定的分支/目录从main创建新worktree。所有写操作和Git明确绑定自己的目录，不写父main。不得删除临时产物、不自行merge/撤销worktree；父会将原工作区整体搬D盘让用户自行删除。

量化已核冻结环境为 D:/git/quant-research/.venv/Scripts/python.exe：3.10.19/numpy2.2.6/pandas2.3.3/pyarrow25.0.1/scipy1.15.3。mxd_yolo3默认Python3.9缺pyarrow，不用于量化。所有代码、脚本和测试用 D:/miniconda3/Scripts/conda.exe run -n mxd_yolo3 D:/git/quant-research/.venv/Scripts/python.exe ... 启动，设PYTHONPATH为本worktree/src、PYTHONIOENCODING=utf-8、PYTHONDONTWRITEBYTECODE=1。不安装或升级环境，不改中央runtime、经济合同。父reports/aer-ten-rounds-20260930/environment-note.md有已核说明。

## 单轮交付与研究边界

立即正式task领取真实round号和时钟、保存round_scope；先刷新handoff、lease、pending，前驱必须匹配派发消息指定的上一completed任务。不要continue已结案任务。通过中央精确检索和SHA恢复相关历史原文，不只抄旧next_action；此前临时worktree已迁走，依赖须从主干及NAS原件恢复。

本轮至少5个不同经济候选完整同cohort比较，所有已生成账户的尝试100%六项经济复盘。首个完整候选先复盘再进行下一项。控制/情景/重复/修复不增加候选数；零账户预筛不计，部分失败同样保留并复盘。不到5继续有依据的独立机制，不降低计数/科学门。默认2已有改进+2独立探索+1灵活；需要调整就在本轮收益前用证据说明。只改窗口/阈值/载体或给旧机制换名不证明新机制，须解释经济驱动、历史差异与可证伪性；检索有界保持未知，不宣称全历史新颖性。

真实中央资产合同是44 ETF，最近四/五载体只是历史研究子集，不是用户限制。先核现有合同、准入和来源的实际回看、缺值、单位/时点、整手可执行性，再设计候选。AER227所选11载体609日齐备，但其他列可能缺值/可交易性不足，不能声称44只全部始终可执行。新family需按原证据准入条件先获得合法revision，不为凑数扩建数据工程。优先有经济差异的合理探索，不机械追加相邻过滤条件。旧609日结果全已曝光，只是历史开发，不是独立样本外。

真实Base、本金50000、44资产风险约束、100份整手/最低5元佣金、普通5bps/T+1、成本20bps/T+1、延迟5bps/T+2和全部科学资格以中央合同为准，均不改。保持原12目标/有效事件、42活动日、1pp/80%功效、收益风险/成本延迟/PIT/容量/未来确认定义；事件、成交、活动与功效不能混称。改进用精确直接父；独立机制用简单或去机制对照，并始终真实Base同cohort空仓比较。解释现金、仓位、费用、资产机会成本差异，不仅看净收益胜Base。

标准代表账户七步validate_delivery、preflight、direction/plan/claim/run及descriptive_comparison_v1用现有入口和原评价器，比较账户清单在首账前登记。方案/代码在候选自己的目标与收益前冻结，提前做目标真实差异、首正目标整手与参与检查。固定持有控制如实事前声明holding；动态候选核实际new_trade/切换，不能以持有冒充新买。

AER226教训：原06固定债误声明new_trade，生成7账后被拒；修复holding发生在旧收益已暴露后，原失败和时点勘误保留，修复不增候选数，另做07才达到N=5。更正用追加原件，不覆盖冻结代码/计划/报告，不把收益后修复称新收益前假设。

第06轮已见：5万元下511260一手约1.15万元，名义50%配比经风险封顶后仍可能不足一手。设计前把实际价格单位/本金纳入可行性判断；正式目标仍须冻结后再查，不放宽整手或参与门。收益前修订仍保留原盲目标暴露时点、原代码和失败，不作为额外候选。修改经济定义时同步核对探针的REQUIRED来源及报告模板，避免沿用旧资产或“相同目标总仓”文案；以数值公式和原生目标为准，不凭旧selected标签推断权重。

载体身份以现有etf_basic及已归档证据核实；159980是有色金属期货ETF，不是煤价/CPI/宽商品利润；512660是军工ETF，不直接观测公共采购。读父reports/aer-ten-rounds-20260930/carrier-identity-note.md。身份说明不等于PIT首发认证。

## 验证、归档和交接

私有代码修改后做控制字符扫描、py_compile及必要定向pytest；--basetemp放本session artifacts，避免系统共享Temp。每一次pytest（含收口前再次运行）都在命令显式指定唯一、尚不存在的--basetemp，不依赖前次shell环境，也不复用pytest会自动清空的旧目录。第8轮最后一次漏传产生了系统pytest-19，父已按149文件保全到D盘，不能重复此问题。不无故重复公共大测试，父基线11passed/1skipped已有。复用私有helper时核旧静态文案、路径、计数和时间，不生成虚假报告。复制汇总还须核本轮序号及对照名称；analyze依赖mechanism_audit等中间文件时必须顺序执行，不将依赖步骤误并行。大目标矩阵、原生账、详细审计及回读放artifacts/NAS，reports保留可读摘要和精确SHA。prepare_check常含数万行明细，新增完整actual-target-audit也应放artifacts/NAS，reports只写摘要和该原件引用；不要把大对象直接dump到reports。已冻结的有效大审计原件照样保留，不为压缩而覆写。不另造框架、评分器或研究账本，不改生产。

研究和复盘存reports/<run>/README.md及candidates/<id>/review.md，一次性脚本tools/research/<run>；源、原生账、支持代码NAS按SHA归档，异目录恢复核原生表。全部比较/复盘对应、N>=5/R=M/ready后才closeout，中央最终无lease/pending。只提交本轮有效reports/tools，核git status、diff、cached范围与内容；不要改父汇总，不merge或移动worktree。

完成后停止写入并交权，回复run/round、完整commit、branch/worktree、N/M/R、比较次数/角色数/唯一账户/new-reused口径、每项三情景收益风险及必要控制解释、资格/复盘/失败/更正时点、测试/NAS/closeout路径及外置临时目录（尽量无）。中途报告task领取、首项复盘、经济研究完成及实际问题等里程碑。既有授权范围内自主持续，不等父再次批准。
