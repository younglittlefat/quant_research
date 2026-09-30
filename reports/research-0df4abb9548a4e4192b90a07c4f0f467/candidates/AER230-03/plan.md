# 五年与十年国债静态久期梯形：收益前冻结计划

同为国债ETF，五年与十年价格对期限冲击的敏感度不同；事前等额久期梯形可能减少只持十年债时的利率价格回撤，同时保留部分长久期收益。价格不直接观测市场利率或实际到期收益率，五年债机会成本和两笔最低费可能损害净值。

新规则期每个T收盘511010五年国债ETF和511260十年国债ETF原始各占真实Base目标总仓50%；必要控制固定511260全额。各自按44资产近63日协方差向下封顶，事前holding声明；实际账户验证两腿整手新规则持仓。

历史应用：AER228-04依159919价格压力在五年/十年间切换，三情景输固定十年债；本项不含状态择时，检验静态期限分散的组合价值而非重复切换规则。AER226-02/05的低波与股债风险分配也不能当成期限梯形结果。强控制固定长债直接回答牺牲长端收益是否值得。

可推翻结果：若五年与十年持有或5万元整手未实现，或三情景净收益、风险及费用对固定长债和Base不能支持，静态期限梯形在本窗口无替代价值。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with selected source carriers and active Base instruments observed; otherwise Base fallback. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.
