# FSTA08-04 下跌成交冲击不对称回避

同子行业内下跌时单位成交额价格冲击显著大于上涨时的公司更易受到卖出压力，应降低配置。

公式：`-(mean126(abs(return)/amount on negative-return days)-mean126(abs(return)/amount on positive-return days)); each side minimum30 observations; lag one session`。形成日前滞后一会话；同业内rank，按Base权重×(0.5+rank)重新归一，保持原子行业预算。

历史：FSTA02-09 price_impact。分类variant。旧项是无条件绝对冲击；本项为下跌与上涨两侧冲击之差，测试卖出侧脆弱性，不自动改变执行容量门。

直接移除父策略是研究Base的原等权配置，经济比较包括反向与随机排序；旧命名亲缘项仅解释历史差异，不声称已回测其新账户。所有收益窗口已暴露；原始计数、风险收益、容量及确认门保持。
