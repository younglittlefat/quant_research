# FIRE69-02 反向同分实现与收益后诊断

原计划“同分完全沿用”对reverse不准确，原plan-v3-slot-fix.md与冻结policy_v3.py保留，不覆写。正常候选和纯现金控制确实保持cash_season降序、cash_mean降序、代码升序。实际新choose_six反向把cash_season与cash_mean均升序；旧_choose只反主cash_season，cash_mean仍降序。当前reverse只能解释为现金主次分量均偏低的实际诊断，不能冒充只去主信号或原反向语义。

在02收益后、仅用已冻结来源的最小名单统计，17个形成均有6个现金袖名字不同，组合L1目标权重差均0.5；现金季节低值多同分时，次序对实际名单影响大。对照未新算账户或收益，new_accounts=0，不计候选或独立确认。原始统计/代码/stdout分别为artifacts/research-sessions本run reverse-tie-diagnostic-v1.json、tools/research本run reverse_tie_diagnostic.py及同名stdout。

qualification.json的reverse_beaten实际计算值保持true（候选普通5.641%高于冻结reverse0.340%），对应当前两现金分量偏低实现。其negative_controls原计算通过值保留，不据此重释旧门、更不改变不合资格结论；候选和三个必要强控账户未受这一诊断语义差影响，不重跑。
