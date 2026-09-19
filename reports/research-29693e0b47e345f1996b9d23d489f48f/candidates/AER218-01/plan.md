# 收益加速度选择：冻结计划

A positive slope in daily log returns can identify strengthening exposures beyond ordinary cumulative momentum.

Information maximizes OLS slope of log(1+r) on centered session ordinal over trailing63; matched maximizes sum log(1+r) over the same63. No fitted price-level slope, slope*R2, path efficiency or threshold search.

Same 609-session exposed development cohort, 50000 CNY empty start; retain all44 Base carriers. Except tracker, choose one of159915/159919/511260/518880 at first ready63-observation date and every20th cohort session; raw=.5 current Base+.5 BaseGross selected carrier. Tracker changes only the CSI300 pair. Both candidate and matched raw portfolios are scaled down daily to common Cov63 variance=min(Base,candidate raw,matched raw); long-only and gross<=Base, never scale up. Missing required observations or nonfinite signal falls back to Base. Lexicographic maximum breaks ties. No asset is mandatory: they are alternatives; full native fills/cash leakage will be reviewed. Normal5bps/T+1, cost20bps/T+1, delay5bps/T+2; native minimum commissions and100-share lots. Four original normal/cost power comparisons and12-activity/42-day gates unchanged. No full-window or prospective claims.

历史关系（variant）：Prior five-round A02 path efficiency and B05 recent Amihud ratios were found and excluded before targets. A08 regresses log price level on time; this proposal regresses daily log return on time, asking acceleration rather than trend level. I184-A04/C03 concern quarterly active-fund demand acceleration, unavailable here and not reused.

原数据、时点、风险、功效和未来确认门槛不变；活动不足仍按新协议做合法描述性比较。未满足5个完整候选不得结案。
