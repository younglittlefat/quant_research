# FSTA08-03 同业残差持续性配置

短期相对价格压力若具有可观测持续性，应顺势；若呈均值回归则逆势，避免统一押注反转。

公式：`corr63(residual_return, residual_return.shift(1)) * sum21(residual_return); minimum42/15 valid observations; residual=stock return minus current PIT subindustry equal-weight return; lag one session`。形成日前滞后一会话；同业内rank，按Base权重×(0.5+rank)重新归一，保持原子行业预算。

历史：FSTA02-07 residual_reversal。分类variant。旧项固定负号押注五日反转；本项用残差一阶自相关确定过去21日相对压力的方向，经济预测改变，不是仅调窗口。

直接移除父策略是研究Base的原等权配置，经济比较包括反向与随机排序；旧命名亲缘项仅解释历史差异，不声称已回测其新账户。所有收益窗口已暴露；原始计数、风险收益、容量及确认门保持。
