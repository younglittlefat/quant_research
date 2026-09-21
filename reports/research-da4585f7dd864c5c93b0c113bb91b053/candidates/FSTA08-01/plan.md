# FSTA08-01 价格修复滞后回避

同子行业内长期未重返局部价格高点的公司可能承受持续供给压力，降低其权重能减少持续性亏损。

公式：`-mean126(I(adjusted_close < rolling_max63(adjusted_close))); minimum126 observations=84, maximum-window minimum=40; lag one session`。形成日前滞后一会话；同业内rank，按Base权重×(0.5+rank)重新归一，保持原子行业预算。

历史：FSTA02-06 residual_variance。分类variant。旧项度量同业残差波动；本项只度量低于63日局部峰值的时间比例，不使用波动大小，不是原参数调整。

直接移除父策略是研究Base的原等权配置，经济比较包括反向与随机排序；旧命名亲缘项仅解释历史差异，不声称已回测其新账户。所有收益窗口已暴露；原始计数、风险收益、容量及确认门保持。
