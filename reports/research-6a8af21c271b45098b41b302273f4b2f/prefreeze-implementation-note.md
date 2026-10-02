# FIRE69 收益前实现澄清

父最终方向反馈准入五个经济问题，plan-v2 SHA d69ae2ed688010a94e6ca14d71995fe96a1d4cf7c061387f204a4a304579e00f 保持。最终 policy SHA 47969b8b9930ffc7aa8a16538628852fc27ce22d6b3cf1b081ee0cf4c4bfc87f 固定。父原审读说明在父 reports/fire-ten-rounds-20261002/round-01-final-direction-review.md；本文件是当前人工记录，不冒称原消息自动日志。

旧 policy_draft_v2_before_valid_mask.py 及原 warning stdout 保留。新实现先应用完全相同的有效日数量门，再计算逐列原公式；五共同池逐期相同。内存列布局改变了 numpy 求和舍入，零容差检查实际失败（约2.08e-17绝对、1.26e-15相对误差），失败脚本及 stdout 原件保留。第二次 rtol=1e-13、atol=0 检查在有符号金额抵消项失败（绝对1.91e-16、相对1.165e-13），完整失败保留。policy-consistency-v3 每列记录误差，用128*float64 epsilon*列最大绝对量作明确数值诊断容差；字段中的bound不是求和误差严格数学上界，抵消的严格界涉及输入绝对和。同池同公式且存在舍入差，未核对新旧目标，不能声称目标逐bit相同。这是收益前实现修正，不新增候选或经济失败。

study.py 的03登记公式澄清为 -mean(|log return|/(source amount*1000 CNY))，原政策已如此计算；原有歧义草稿保留。新来源回执为 policy-source-check-v2.json，分列金额缺失与可用正金额价量冲突；后一项实际为0。plan-v2 引用旧来源回执保持原字节，当前冻结另绑定v2。

来源/准备超过30分钟继续理由：历史原件、五方向共同池、年度财报可见版本、实际成交金额单位与 native 逐格一致性及03/04共同预热必须在收益前核实。父已逐项审读且授权进入首账户。继续执行既定五项，不增新设计、不重置任务时钟。第一完整比较先复盘，再执行后四项。
