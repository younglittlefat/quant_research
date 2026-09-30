# AER230：五项收益前冻结机制

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with selected source carriers and active Base instruments observed; otherwise Base fallback. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.

## 医疗权益与国债的异类现金流分担

AER229-05把医疗与消费两个权益需求行业等额持有，医疗亏损且共受权益风险。将消费腿换为十年国债价格敞口，可能在医疗承压时以主权债现金流平衡回撤；相同本金下债券机会成本、风险封顶现金和交易费也可能使改进无效。

候选从首次可用63日风险窗口起，每个T收盘对512170医疗ETF和511260十年国债ETF原始各配真实Base当日总目标仓的50%。必要控制精确复现AER229-05的512170医疗与159928消费各半。两者分别按44资产63日协方差向下封顶；三腿均为事前holding型，实际账户核新规则正目标与持仓。

AER229-05普通/20bps/T+2收益-3.789/-5.493/-2.535%，三情景输固定消费控制；医疗原生净贡献-2979.63元，消费-1213.13元，风险封顶后新规则段现金75.351%。本项改的是权益行业间分散为权益与主权债异类现金流配置，不用邻近状态过滤器；精确父策略作同日强控制。不能事前认定债券正收益等于医疗对冲因果。

## 名义长债亏损时有色期货价格风险分担

AER228-05仅在金债样本协方差为负时加黄金，暴露稀少且输固定长债。若十年国债ETF价格近20日下跌、同时有色金属期货ETF价格上涨，两个可交易价格可能反映对名义久期不利而对工业金属有利的冲击；有色期货并非CPI、煤价或实际通胀，需求衰退及滚动损耗可使这一价格对冲失败。

T收盘511260十年国债ETF近20日复利总收益严格<0且159980有色金属期货ETF近20日复利总收益严格>0时，候选原始159980/511260各半，否则全511260；必要控制精确复现AER228-05的518880黄金ETF与511260近63日样本协方差<0时各半、否则全511260。各自用真实Base当日总目标仓与44资产63日协方差向下风险封顶。159980和债券都按动态new_trade声明。

AER228-05三情景收益+2.432/+0.818/+2.965%，虽然胜真实Base，仍输固定511260的+2.912/+2.437/+3.248%，对固定债仅6个目标/5个成交事件。本项改为可证伪的名义久期价格亏损与有色期货价格正向共现，不是替换黄金代码或微调协方差阈值；精确旧机制作强控制，固定债历史机会成本亦报告。官方2023Q2联接报告只核159980身份，不提供PIT首发和价格因果。

## 五年与十年国债静态久期梯形

同为国债ETF，五年与十年价格对期限冲击的敏感度不同；事前等额久期梯形可能减少只持十年债时的利率价格回撤，同时保留部分长久期收益。价格不直接观测市场利率或实际到期收益率，五年债机会成本和两笔最低费可能损害净值。

新规则期每个T收盘511010五年国债ETF和511260十年国债ETF原始各占真实Base目标总仓50%；必要控制固定511260全额。各自按44资产近63日协方差向下封顶，事前holding声明；实际账户验证两腿整手新规则持仓。

AER228-04依159919价格压力在五年/十年间切换，三情景输固定十年债；本项不含状态择时，检验静态期限分散的组合价值而非重复切换规则。AER226-02/05的低波与股债风险分配也不能当成期限梯形结果。强控制固定长债直接回答牺牲长端收益是否值得。

## 宽基权益滚动回撤预算的连续风险垫

宽基权益从近63日高点回撤后，等额股债仍持有相同权益风险；用事前15%价格回撤预算连续减少股票份额并移向国债，可能保护资本复原能力。该价格垫既非保险合约也不保证止损，回撤后反弹、逐日换仓及风险封顶可能使简单等额配置更优。

T收盘用159919近63日小数总收益自1累乘，当前财富相对窗口内含1的最高财富回撤dd<=0；原始权益份额clip(1+dd/0.15,0,1)，511260国债为余数。必要控制事前固定159919/511260各半。两角色均乘真实Base当日目标总仓、各自受44资产63日协方差向下封顶；动态两腿new_trade，静态控制两腿holding。15%预算在收益前固定，不扫描邻值。

AER225-04用水下持续比例在权益/黄金三只中选一，AER226-05在权益机会期按逆波动分股债风险，两者不连续根据股票价格损失幅度设资本风险垫。本项研究连续权益份额与固定等额的组合价值，仍属于广义组合保险家族，不声称学术首创。

## 股市价格压力时军工权益替代国债避险

军工企业可能受相对独立的公共采购需求支撑，广谱股市价格下行时其股票ETF有机会保留权益收益；它仍是股票，并非无风险避险品，股市价格压力也不是政府采购数据。与国债相比，行业亏损和成本可能远超弹性收益。

T收盘159919沪深大盘ETF近20日复利总收益<0时，候选全持512660军工ETF，否则全持159919；必要控制在相同压力日持511260十年国债，否则持159919。各角色乘真实Base当日总目标仓并按44资产近63日协方差向下封顶。三资产均声明动态new_trade，核实际新信号买入/切换。

AER228-02用广谱权益价格状态在银行/券商间选择，AER229-01用有色期货价格状态把债券换煤炭股，均未检验军工权益在广谱股市下行时能否替代国债。这里固定相同压力状态，只问不同风险承担；控制保留强势的安全资产机会成本。广义风险开关家族已知，有界检索不能证明完全新颖。
