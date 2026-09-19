# 隔夜与日内收益差选择：冻结计划

A carrier with persistent positive overnight-versus-intraday return composition may provide a different multi-session payoff than total-return momentum.

Information maximizes sum63[log(raw_open/raw_pre_close)-log(raw_close/raw_open)]; matched maximizes sum63 total returns. Formation uses only already observed sessions; no same-morning signal/price is used for that morning execution.

Same 609-session exposed development cohort, 50000 CNY empty start; retain all44 Base carriers. Except tracker, choose one of159915/159919/511260/518880 at first ready63-observation date and every20th cohort session; raw=.5 current Base+.5 BaseGross selected carrier. Tracker changes only the CSI300 pair. Both candidate and matched raw portfolios are scaled down daily to common Cov63 variance=min(Base,candidate raw,matched raw); long-only and gross<=Base, never scale up. Missing required observations or nonfinite signal falls back to Base. Lexicographic maximum breaks ties. No asset is mandatory: they are alternatives; full native fills/cash leakage will be reviewed. Normal5bps/T+1, cost20bps/T+1, delay5bps/T+2; native minimum commissions and100-share lots. Four original normal/cost power comparisons and12-activity/42-day gates unchanged. No full-window or prospective claims.

历史关系（variant）：Five-round A03/A04 separately scale overnight or intraday mean by its own standard deviation; A05 uses their cross product, D12 uses overnight risk. I105-A01..A05 throttle risk entries around gaps. This fixed component difference ranks optional carriers under a common risk ceiling; it is a variant, not a newly discovered return source.

原数据、时点、风险、功效和未来确认门槛不变；活动不足仍按新协议做合法描述性比较。未满足5个完整候选不得结案。
