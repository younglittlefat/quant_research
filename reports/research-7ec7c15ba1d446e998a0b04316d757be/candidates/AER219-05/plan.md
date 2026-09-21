# 下跌后波动放大回避：冻结计划

An asset whose next-session squared returns rise strongly after a loss may carry asymmetric risk beyond ordinary volatility level.

In trailing63 pair the last62 squared daily returns r_t^2 with preceding return sign. Information maximizes -log(mean(r_t^2|r_(t-1)<0)/mean(r_t^2|r_(t-1)>=0)); matched maximizes -sample_sd63(r). Undefined conditional mean falls back to Base. Both members of every pair are already observed by formation close.

Same 609-session exposed development cohort, 50000 CNY empty start; retain all44 Base carriers. Choose one of159915/159919/511260/518880 at first ready63-observation date and every20th cohort session; raw=.5 current Base+.5 BaseGross selected carrier. Both candidate and matched raw portfolios are scaled down daily to common Cov63 variance=min(Base,candidate raw,matched raw); long-only and gross<=Base, never scale up. Missing required observations or nonfinite signal falls back to Base. Lexicographic maximum breaks ties. No asset is mandatory: they are alternatives; full native fills/cash leakage will be reviewed. Normal5bps/T+1, cost20bps/T+1, delay5bps/T+2; native minimum commissions and100-share lots. Four original normal/cost power comparisons and12-activity/42-day gates unchanged. No full-window or prospective claims.

历史关系（variant）：AER218 clustering measures autocorrelation of absolute returns without conditioning on sign; five-round E03/E09 predict next-day mean returns from sign/downshock while D02 measures contemporaneous downside magnitude. This measures the next-day second moment after prior losses, not either exact formula. It is an asymmetric-volatility variant; no corporate leverage data or GARCH fit claimed.

原数据、时点、风险、功效和未来确认门槛不变；活动不足仍按新协议做合法描述性比较。未满足5个完整候选不得结案。
