# FIRE78原生可投资基数与现金解释更正

这是首项经济解释的关联更正，不修改冻结计划、来源、目标、账户或收益。原已登记review.md与economic-review.json保持；有效更正人读为FIRE78-01/review-v2.md。后续四项使用本说明。

实际cash_account.py的reserve=initial_cash*0.08 if withdrawal else 0，investable=max(0,last_nav-reserve)，每标的allocation=investable*target_weight。因此8股共50%、两债25%/15%都是可投资基数的目标权重。普通情景基数为前一NAV；提款情景固定储备80000，基数为max(0,前一NAV−80000)。前一NAV足够时，尚未计整手、开盘价格、费用、持有期间漂移及当天提款的名义现金余量为80000+10%*(前一NAV−80000)=10%前一NAV+72000。它不是“当时NAV的10%”，也不是固定80000+20000。

原生reserve_breach另以max(0,80000-monthly_due)-1e-6检查当日现金。固定储备、名义配置余量、固定80000补充观察、实际收盘现金与真实强卖是不同量，分别列示。实际现金、净分配、应收、提款和费用结果保持原账，没有用此说明造反事实账户。

冻结计划和父方向原稿中的原措辞保留作为历史字节，结合本说明解释真实实施。该更正不会消除首次PIT、独立功效、未来确认或经济未胜Base的缺口。
