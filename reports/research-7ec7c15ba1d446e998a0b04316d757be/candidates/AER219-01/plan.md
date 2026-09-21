# 成交加权价格锚修复：冻结计划

A low current total-return wealth level relative to its recent turnover-weighted median may identify temporary selling pressure better than a time-weighted median anchor.

Over trailing63 sessions W=cumprod(1+r), A=observed raw_amount. Information maximizes -log(W_last/weighted_median(W,weights=A)); matched maximizes -log(W_last/median(W)). Weighted median sorts W ascending and chooses first cumulative weight>=half total. This is a turnover-weighted historical price proxy, not investors actual cost basis.

Same 609-session exposed development cohort, 50000 CNY empty start; retain all44 Base carriers. Choose one of159915/159919/511260/518880 at first ready63-observation date and every20th cohort session; raw=.5 current Base+.5 BaseGross selected carrier. Both candidate and matched raw portfolios are scaled down daily to common Cov63 variance=min(Base,candidate raw,matched raw); long-only and gross<=Base, never scale up. Missing required observations or nonfinite signal falls back to Base. Lexicographic maximum breaks ties. No asset is mandatory: they are alternatives; full native fills/cash leakage will be reviewed. Normal5bps/T+1, cost20bps/T+1, delay5bps/T+2; native minimum commissions and100-share lots. Four original normal/cost power comparisons and12-activity/42-day gates unchanged. No full-window or prospective claims.

历史关系（variant）：Five-round B01/B02/B10 use signed volume, up/down amount totals or intraday close location, not the distribution of historical total-return price levels weighted by turnover. AER218 tracker is same-index relative return convergence; this rule is within each carrier then cross-carrier selection. Exact price-anchor query has no match, which does not certify novelty; classify variant.

原数据、时点、风险、功效和未来确认门槛不变；活动不足仍按新协议做合法描述性比较。未满足5个完整候选不得结案。
