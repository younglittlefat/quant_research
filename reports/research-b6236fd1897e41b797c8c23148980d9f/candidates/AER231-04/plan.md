# 中证500成交额扩张相对沪深300的参与信号：收益前冻结计划

AER227-04按内地与港股价格相对领先轮换，仅改变地域价格敞口；本项检验中证500ETF二级成交额相对沪深300ETF加速是否伴随可交易中盘价格参与。成交额扩张可能是增量注意力，也可能来自恐慌卖出；ETF成交额不等于成分股成交、净申购或大小盘真实资金迁移。

T收盘分别取159922中证500和159919沪深300ETF原始成交额最近20日均值/此前20日均值（均为千元，分母正）；159922扩张比严格高于159919且159922近20日复利价格收益>0时原始全159922，否则全159919。必要控制保留同一159922自身近20日价格严格>0门，满足时全159922，否则全159919，仅移除相对成交额扩张条件。双方用真实Base同日总仓和完整44资产63日协方差向下封顶，两腿均动态new_trade。

历史应用：AER227-04的159920/159919港股与内地相对价格规则只观测价格，本项使用不同市值ETF自身二级成交额相对扩张，且必要控制共享中盘自身价格正收益门，仅检验成交额参与信息的边际价值，不能靠换两个ETF证明独立。A196-13曾预设成交扩散价格发现方向，现有有界检索不证明未做过；本轮用已有原生成交额和同价格门控制检验具体实现。

可推翻结果：若成交额有缺值、零分母或时点越界，或两ETF未均实际新买，或相对纯价格控制与Base三情景净值风险不支持，则该成交参与判据不成立。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with all ten selected source carriers and active Base instruments observed; otherwise Base fallback. For item04, retained raw_amount is ETF secondary-market trading value (thousand CNY), not constituent volume, fund inflow or size-segment capital transfer; available at T close. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.
