# AER232：五项收益前冻结机制

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with all nine selected source carriers and active Base instruments observed; otherwise Base fallback. For item05, retained raw_amount is ETF secondary-market trading value (thousand CNY), not constituent volume, fund inflow or size-segment capital transfer; available at T close. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.

## 黄金储备仅在近期股金负协方差时启用

AER231-01以黄金ETF替代宽基回撤预算留下的现金，黄金净贡献为正但现金减少、费用增加且普通/T+2仍弱于Base。若黄金储备的组合用途是对冲股票损失，只有近期两者负协方差时配置黄金或可减少无效保险；协方差会失稳，现金机会成本也可能更高。

沿用AER231-01的159919近63日回撤和15%权益预算，股票原始份额clip(1+dd/0.15,0,1)。在同63日159919与518880日收益样本协方差<0时，将余额投入518880；否则余额留现金。必要控制精确AER231-01：同样权益份额、余额始终投入黄金。双方用真实Base同日总仓并经44资产63日协方差向下封顶；两资产动态new_trade。负协方差是对冲定义而非事后收益拟合。

直接父AER231-01三情景均胜现金父但普通/T+2仍输Base，黄金相对现金的组合价值与保险有效性未分清。本项在保持股票预算不变下，让有实际负协方差的黄金承担储备，其余保留现金；只是动态保险假设，不将历史正贡献推断为稳定避险因果。

## 五年与十年国债相对回撤管理

AER230-03静态五/十年国债各半虽降低波动，却三情景输全十年债且减少长债贡献。若利率上行时长久期损失更深、回升时长久期收益更高，按相对水下损失选择久期或能保存上涨参与和下跌资本；此价格模式未直接观察收益率曲线。

T收盘分别用511010五年及511260十年国债ETF近63日总收益路径计算从窗口起点1累乘的当前回撤。十年债回撤严格比五年债深时原始全持五年债，否则全持十年债。必要控制精确AER230-03：两债原始各半静态梯形。双方乘真实Base当日目标总仓并经全44资产63日协方差向下封顶。动态两腿new_trade，控制两腿holding；无邻近阈值扫描。

直接父AER230-03相对全十年债普通/成本/延迟-0.927/-1.013/-0.851pp，且只2目标、1实际有效成交。新机制由固定分散转为按长短久期相对已实现损失切换，检验避免长债下跌与保留长债回升是否能抵消交易和现金机会成本。

## 煤炭与钢铁生产者股票ETF相对价格回归

515220煤炭股与515210钢铁股都是周期性生产者股票，但业务、政策和价格路径不同。若共同工业风险引发短期相对过冲，买近20日相对落后者可获回归收益；结构性分化会使落后继续落后。ETF股价不能当煤价、钢企原料成本或已证实均衡关系。

T收盘比较515210与515220各自近20日日收益复利；持有收益较低者，平局选钢铁。必要控制使用完全相同两只ETF和20日观察但持有较高者，精确隔离均值回归方向对顺势方向；双方取真实Base同日总目标并受全44资产63日协方差向下封顶。两腿动态new_trade；不加入事后价差均衡估计。

AER228-03和AER229-01将有色金属期货ETF价格作为钢铁或煤炭的跨商品粗代理，不能识别企业利润；本项只比较两个生产者股票ETF自身的相对价格，检验一个不同的短期相对定价假设。有界检索不证明整个配对回归家族新颖。

## 成长与红利股票风格的已实现波动分配

159915创业板成长风格与510880红利股票风格在风险重估时波动可能分离。按近期已实现波动持较稳定风格可减少跌幅，但低波动可能错过成长反弹，两个风格仍相关且ETF不能直接观察未来风险溢价。

T收盘计算159915与510880各自近20个已知日收益的样本标准差，原始全持较低波动ETF，平局选创业板。必要控制用同两只ETF原始各半静态持有，隔离波动排序相对简单风格分散的增量。双方按真实Base当日总目标及完整44资产63日协方差向下封顶；动态两腿new_trade、控制两腿holding。

AER227-03银行/券商相对价格领先和AER229-05医疗/消费静态双行业回答不同问题；本项以跨风格风险差决定持仓，对固定成长/红利组合检验风险调整配置，而非更换一个赢家行业或调整旧阈值。

## 宽基价格下跌与ETF成交额扩张共现时保留权益

沪深300ETF近20日价格下跌时，二级成交额最近20日相对前20日扩张，可能反映风险转手后的反弹机会，也可能是进一步抛压。若共现后保留宽基胜于转红利，可检验这个成交参与信息的边际价值；成交额不是净申购、成分股换手或实际资金流。

T收盘159919近20日日收益复利<0且其原始二级成交额最近20日均值/此前20日均值>1时，仍原始全持159919；若价格下跌但成交额未扩张则全持510880红利；价格非负时全持159919。必要控制保持同一价格<0条件但去掉成交额信息：下跌全持510880，否则159919。双方取真实Base同日总仓并受全44资产63日协方差向下封顶；两腿动态new_trade。raw_amount为千元，比例无单位，所有信号在T收盘可知。

AER231-04以中证500相对沪深300 ETF成交额扩张加价格正收益选中盘，三情景输同价格门控制。本项测试宽基自身下跌且交易参与增强时保持宽基而非按价格门防御，预测方向、风险承担与同池控制均不同；有界检索无法证明广义成交反转从未被测试。
