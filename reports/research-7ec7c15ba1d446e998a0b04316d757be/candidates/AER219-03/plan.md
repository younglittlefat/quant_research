# 多日收益持续性选择：冻结计划

Persistence across several consecutive sessions may contain selection information beyond one-day linear autocorrelation.

Information maximizes sign(sum63 log(1+r))*(Var(overlapping5-session summed log returns)/(5*Var(daily log returns))-1); matched maximizes sign(sum63 log(1+r))*lag1 autocorrelation of daily log returns. Sample variance uses ddof1, no finite-sample correction or significance claim. Undefined variance falls back to Base.

Same 609-session exposed development cohort, 50000 CNY empty start; retain all44 Base carriers. Choose one of159915/159919/511260/518880 at first ready63-observation date and every20th cohort session; raw=.5 current Base+.5 BaseGross selected carrier. Both candidate and matched raw portfolios are scaled down daily to common Cov63 variance=min(Base,candidate raw,matched raw); long-only and gross<=Base, never scale up. Missing required observations or nonfinite signal falls back to Base. Lexicographic maximum breaks ties. No asset is mandatory: they are alternatives; full native fills/cash leakage will be reviewed. Normal5bps/T+1, cost20bps/T+1, delay5bps/T+2; native minimum commissions and100-share lots. Four original normal/cost power comparisons and12-activity/42-day gates unchanged. No full-window or prospective claims.

历史关系（variant）：Five-round A12 uses lag1 autocorrelation multiplied by mean/standard deviation and A11 uses sign runs; AER218 uses absolute-return clustering. The proposed multi-session covariance aggregation is distinct from their exact formula and explicitly compared with signed lag1 persistence. It is an inherited serial-dependence variant, not five window variants or a new data source.

原数据、时点、风险、功效和未来确认门槛不变；活动不足仍按新协议做合法描述性比较。未满足5个完整候选不得结案。
