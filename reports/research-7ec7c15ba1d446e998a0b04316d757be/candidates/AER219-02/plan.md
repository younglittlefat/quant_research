# 亏损日集中度回避：冻结计划

Concentration of downside squared returns in a few sessions may distinguish fragile tail risk from the overall size of downside fluctuations.

For trailing63 L=min(r,0)^2, information maximizes -sum((L/sum(L))^2); matched maximizes -sqrt(mean(L)). Undefined denominator falls back to Base. Concentration uses all negative sessions, is scale-invariant, and is not a downside volatility parameter change.

Same 609-session exposed development cohort, 50000 CNY empty start; retain all44 Base carriers. Choose one of159915/159919/511260/518880 at first ready63-observation date and every20th cohort session; raw=.5 current Base+.5 BaseGross selected carrier. Both candidate and matched raw portfolios are scaled down daily to common Cov63 variance=min(Base,candidate raw,matched raw); long-only and gross<=Base, never scale up. Missing required observations or nonfinite signal falls back to Base. Lexicographic maximum breaks ties. No asset is mandatory: they are alternatives; full native fills/cash leakage will be reviewed. Normal5bps/T+1, cost20bps/T+1, delay5bps/T+2; native minimum commissions and100-share lots. Four original normal/cost power comparisons and12-activity/42-day gates unchanged. No full-window or prospective claims.

历史关系（variant）：Five-round A07 discounts momentum by the five largest absolute days; D02/D03/D04 measure downside amplitude or tail mean, while D10/D11 are skew/kurtosis. I146/I147 loss-concentration language concerns monthly/yearly active contribution or cross-asset tail overlap. This within-carrier negative-square HHI is a risk-family variant, with ordinary downside risk as explicit control.

原数据、时点、风险、功效和未来确认门槛不变；活动不足仍按新协议做合法描述性比较。未满足5个完整候选不得结案。
