# 宽基价格下跌与ETF成交额扩张共现时保留权益：收益前冻结计划

沪深300ETF近20日价格下跌时，二级成交额最近20日相对前20日扩张，可能反映风险转手后的反弹机会，也可能是进一步抛压。若共现后保留宽基胜于转红利，可检验这个成交参与信息的边际价值；成交额不是净申购、成分股换手或实际资金流。

T收盘159919近20日日收益复利<0且其原始二级成交额最近20日均值/此前20日均值>1时，仍原始全持159919；若价格下跌但成交额未扩张则全持510880红利；价格非负时全持159919。必要控制保持同一价格<0条件但去掉成交额信息：下跌全持510880，否则159919。双方取真实Base同日总仓并受全44资产63日协方差向下封顶；两腿动态new_trade。raw_amount为千元，比例无单位，所有信号在T收盘可知。

历史应用：AER231-04以中证500相对沪深300 ETF成交额扩张加价格正收益选中盘，三情景输同价格门控制。本项测试宽基自身下跌且交易参与增强时保持宽基而非按价格门防御，预测方向、风险承担与同池控制均不同；有界检索无法证明广义成交反转从未被测试。

可推翻结果：若原始成交额时点或40日来源不全、候选无实际红利与宽基切换，或相对同价格门控制与Base的三情景净收益风险不支持，则该具体成交参与反弹规则失败；不能把上涨归因于已证实资金流。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with all nine selected source carriers and active Base instruments observed; otherwise Base fallback. For item05, retained raw_amount is ETF secondary-market trading value (thousand CNY), not constituent volume, fund inflow or size-segment capital transfer; available at T close. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.
