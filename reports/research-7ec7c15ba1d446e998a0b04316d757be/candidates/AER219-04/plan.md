# 涨跌日冲击不对称选择：冻结计划

Relative daily price movement per unit turnover on rising versus falling days may distinguish upward demand pressure from downside fragility beyond overall illiquidity.

I=abs(total_return)/raw_amount over63 observed sessions. Information maximizes log(mean(I where r>0)/mean(I where r<0)); matched maximizes -mean(I). Zero/missing conditional means fall back to Base. No inference of actual buyer/seller order flow or causal market impact.

Same 609-session exposed development cohort, 50000 CNY empty start; retain all44 Base carriers. Choose one of159915/159919/511260/518880 at first ready63-observation date and every20th cohort session; raw=.5 current Base+.5 BaseGross selected carrier. Both candidate and matched raw portfolios are scaled down daily to common Cov63 variance=min(Base,candidate raw,matched raw); long-only and gross<=Base, never scale up. Missing required observations or nonfinite signal falls back to Base. Lexicographic maximum breaks ties. No asset is mandatory: they are alternatives; full native fills/cash leakage will be reviewed. Normal5bps/T+1, cost20bps/T+1, delay5bps/T+2; native minimum commissions and100-share lots. Four original normal/cost power comparisons and12-activity/42-day gates unchanged. No full-window or prospective claims.

历史关系（variant）：Five-round B05 tracks recent-versus-older Amihud, B06 averages downside impact and B15 divides mean return by average impact. This conditions the same proxy on up/down signs and compares relative asymmetry with total level; a liquidity-family variant. It does not reopen A197 fee buffer or call turnover actual flow.

原数据、时点、风险、功效和未来确认门槛不变；活动不足仍按新协议做合法描述性比较。未满足5个完整候选不得结案。
