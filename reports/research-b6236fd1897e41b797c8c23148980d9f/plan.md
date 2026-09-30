# AER231：五项收益前冻结机制

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with all ten selected source carriers and active Base instruments observed; otherwise Base fallback. For item04, retained raw_amount is ETF secondary-market trading value (thousand CNY), not constituent volume, fund inflow or size-segment capital transfer; available at T close. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.

## 宽基回撤预算的黄金储备

AER230-04按宽基价格回撤连续缩减权益后把余额留现金，三情景不胜固定半仓且新规则现金均重71.863%。若黄金ETF价格在股票回撤阶段保留购买力，替换现金余量可能改善资金效率；黄金本身会下跌，更多交易和风险封顶可抵消收益。

T收盘用159919近63日总收益序列从1累乘，dd=末值/max(1,窗口最大值)-1；股票原始份额clip(1+dd/0.15,0,1)，其余给518880黄金。必要控制精确AER230-04最终v3：同一股票份额，余量现金。真实Base同日总目标仓为基数，双方各受完整44 ETF近63日协方差向下封顶。股票和黄金动态new_trade，父股票动态new_trade。15%是前驱冻结预算，不扫邻值。

精确父AER230-04年化普通/成本/延迟-2.310/-4.365/-2.881%，三情景输固定半仓权益/现金；本项只改变风险垫余量的经济载体，从零收益现金到可涨跌黄金，不宣称已识别黄金避险因果。AER225-04的水下持续时间选单一股/金资产与连续回撤份额不同。

## 股市压力下军工相对韧性与国债备用

AER230-05在宽基价格压力日无条件用军工股替代国债，普通和20bps对国债控制占优但T+2反转。军工价格若在压力中仍相对宽基坚挺，股票风险承担可能更合理；相对强不保证未来收益，转向国债又可能牺牲军工弹性并增加成本。

T收盘159919近20日复利收益<0为宽基价格压力；压力且512660近20日复利收益高于159919时全持512660，压力但未相对领先时全持511260，其余全持159919。必要控制精确AER230-05：压力日无条件512660，其余159919。双方乘真实Base同日目标总仓并受完整44资产63日协方差向下封顶。三个候选必要资产与父两资产均按动态new_trade声明。

直接父AER230-05候选对其国债必要控制三情景+1.380/+3.051/-1.544pp，延迟反转；该改进把无条件行业抗压假设变为可证伪的相对价格韧性假设，不是更改压力窗口或相邻阈值。512660为军工股票ETF；相对强度与公共采购/政策现金流无直接观测关系。

## 沪深300与恒生价格地域分担

A股沪深300与恒生ETF代表不同上市市场的股票价格敞口，事前各半可能降低单一内地股票路径的集中回撤；两者仍可能共跌，港股ETF价格还含多重市场及汇率影响，不能从ETF价分解因果。

从首个完整63日风险窗口起，T收盘原始159919沪深300ETF与159920恒生ETF各占真实Base目标总仓50%；必要控制原始全159919。双方各受完整44资产近63日协方差向下封顶；两腿为holding，控制宽基为holding，核整手实际持仓。无状态阈值或收益扫描。

AER229-05医疗/消费双行业与AER230-03五年/十年债静态梯形都未回答A股与香港上市市场同时持有的组合价值；历史广义跨市场配置可能存在，有界检索不能证明全历史新颖。强控制单持沪深300，清楚保留港股载体和现金机会成本。

## 中证500成交额扩张相对沪深300的参与信号

AER227-04按内地与港股价格相对领先轮换，仅改变地域价格敞口；本项检验中证500ETF二级成交额相对沪深300ETF加速是否伴随可交易中盘价格参与。成交额扩张可能是增量注意力，也可能来自恐慌卖出；ETF成交额不等于成分股成交、净申购或大小盘真实资金迁移。

T收盘分别取159922中证500和159919沪深300ETF原始成交额最近20日均值/此前20日均值（均为千元，分母正）；159922扩张比严格高于159919且159922近20日复利价格收益>0时原始全159922，否则全159919。必要控制保留同一159922自身近20日价格严格>0门，满足时全159922，否则全159919，仅移除相对成交额扩张条件。双方用真实Base同日总仓和完整44资产63日协方差向下封顶，两腿均动态new_trade。

AER227-04的159920/159919港股与内地相对价格规则只观测价格，本项使用不同市值ETF自身二级成交额相对扩张，且必要控制共享中盘自身价格正收益门，仅检验成交额参与信息的边际价值，不能靠换两个ETF证明独立。A196-13曾预设成交扩散价格发现方向，现有有界检索不证明未做过；本轮用已有原生成交额和同价格门控制检验具体实现。

## 七只重叠股票ETF价格上涨扩散的权益参与

仅沪深300自身上涨可能掩盖其他股票ETF不同步；七只覆盖大盘、成长、中盘、红利及三个行业的可交易ETF价格同期上涨，或能描述这组股票价格的扩散。它们成分重叠、收益相关，绝不是七个独立信息源，也不是整体市场真实广度或资金流。等待多数同涨可错失反弹并提高国债机会成本。

T收盘对159919沪深300、159915创业板、159922中证500、510880红利、512660军工、512480半导体、512700银行七只ETF各算近20日复利价格收益；严格>0至少4/7则原始全159919，否则全511260十年国债。必要控制仅159919自身近20日复利>0选159919，否则511260。双方共用真实Base同日总仓和完整44资产近63日协方差向下封顶；宽基/债券均动态new_trade。

AER225-01的第二权益参与确认和AER230-05单一宽基压力不同于七条已核但高度相关的ETF价格序列同期同涨；七只并非相互独立家族信息，4/7仅是预定价格扩散描述。简单控制去除其余六只价格信息，不声称市场广度真值。
