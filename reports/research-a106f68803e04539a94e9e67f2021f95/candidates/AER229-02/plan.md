# 股市平稳时股息权益替代五年债持有：收益前冻结计划

AER228-04按广谱股市压力在十年与五年国债间切换，非压力期五年券净贡献为负、交易费高。此时持股息ETF承担收益资产风险，可能获得股息及低估值权益回报；股息并非保证现金到账或低回撤，也可能放大股票压力误判。

精确直接父AER228-04：159919近20日复利收益<0则持511260，否则持511010。候选保持相同压力日持511260，非压力日改持510880股息ETF。两角色使用真实Base同日目标总仓和原44资产近63日协方差独立向下封顶，T收盘形成。

历史应用：AER228-04普通/20bps/T+2为+0.014/-6.844/+0.554%，明显输固定511260，五年券原生贡献-604.40元而费用2582.48元；本项改变非压力日的收益来源而非阈值。AER227-01在债券相对压力日股息替代失败，方向与本项股市非压力状态不同，仍限制乐观先验。必要控制逐格复现AER228-04。

可推翻结果：股息和十年债若未按新信号实际切换，或三情景对直接父及真实Base净收益风险不能兼顾、成本放大亏损，则冻结股息carry改善失败。

609 exposed official sessions 2021-07-01..2023-12-29;50000 CNY empty start. Actual deployed daily44-carrier Base in every normal/cost/delay cohort. Each candidate/control uses the same BaseGross each formation and its own down-only trailing63 full-universe covariance cap; no scale-up or ex-post volatility matching. Every formation is a T-close daily native decision because input statistics and the risk cap can change daily; T+1 native raw open normal5bps and cost20bps, T+2 delay5bps, 100-share lots and minimum5CNY commission. Require all44 return-library columns finite over actual trailing63 risk window and all currently active Base plus twelve mechanism source carriers observed, otherwise actual Base target fallback. No first-vintage or exact opening-capacity certification. Original12 target/effective interventions,42 active return days,1pp MDE at80% power, risk/net/stress/PIT/capacity and future confirmation unchanged. Actual event_blocks_v2 target count is independent from filled events and power. Descriptive9-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven coefficient, window or carrier scan; five implemented candidates with complete reviews are the minimum stop. All609-day outcomes from prior rounds already exposed, so this is only further historical development.
