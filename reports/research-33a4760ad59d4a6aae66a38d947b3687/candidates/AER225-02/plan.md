# 下跌挑战者须补偿近期亏损后才能换仓：收益前冻结计划

AER224-02固定成本死区减少交易并在三情景少亏，但绝对收益负且延迟优势脆弱。挑战者刚出现一周亏损时，即使20日相对领先也可能处于失速；要求其恢复近期亏损后换仓，检验避免追入下跌资产能否改善风险净值。

精确AER224-02父：159915/159919近20日复利收益领先者初始化，每日仅在挑战者减现持仓20日收益>0.0042时切换；0.0042=双边20bps+两笔最低5元/5万元。候选沿用原成本门，但切换阈值加max(0,-挑战者近5日复利收益)。保留各自历史持仓状态、同Base总仓与各自63日协方差风险封顶。

历史应用：AER224-02普通-3.312%、成本-6.101%、T+2 -4.026%，对精确AER223-08父分别+0.519/+0.900/+0.035pp；固定死区后仍130笔，最大亏损来自两权益。新规则是损失恢复条件而非改变固定摩擦常数或窗口扫描，必要控制是精确AER224-02目标。

可推翻结果：若挑战者损失门未实际减少错误换仓、或减少换仓只以滞留亏损资产为代价并在任何主要情景增加风险/降低净收益，则具体增量不成立；保留已有死区成本线索和所有原门。

609 exposed official sessions 2021-07-01..2023-12-29;50000 CNY empty start. Actual deployed daily44-carrier Base in every normal/cost/delay cohort. Each candidate/control uses the same BaseGross each formation and its own down-only trailing63 full-universe covariance cap; no scale-up or ex-post volatility matching. Every formation is a T-close daily native decision because input statistics and the risk cap can change daily; T+1 native raw open normal5bps and cost20bps, T+2 delay5bps, 100-share lots and minimum5CNY commission. All44 return-library columns finite and all currently active Base plus four mechanism source carriers observed for full63 days, otherwise actual Base target fallback. No first-vintage or exact opening-capacity certification. Original12 target/effective interventions,42 active return days,1pp MDE at80% power, risk/net/stress/PIT/capacity and future confirmation unchanged. Actual event_blocks_v2 target count is independent from filled events and power. Descriptive9-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven coefficient, window or carrier scan; five implemented candidates with complete reviews are the minimum stop.
