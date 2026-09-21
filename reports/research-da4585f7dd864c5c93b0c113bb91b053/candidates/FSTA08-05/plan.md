# FSTA08-05 隔夜与盘中分歧承接

隔夜价格变化与盘中收益倾向反向的公司具有更强日内纠偏，可能比隔夜与盘中同向追价公司更稳健。

公式：`-corr63(log(adjusted_open/previous_adjusted_close), adjusted_close/adjusted_open-1), minimum42 observations; lag one session`。形成日前滞后一会话；同业内rank，按Base权重×(0.5+rank)重新归一，保持原子行业预算。

历史：FSTA02-03 overnight_premium; FSTA02-04 gap_absorption。分类variant。旧项是隔夜均值或低开条件下盘中均值；本项检验两个交易时段收益的相关性，对隔夜幅度与盘中同向/反向关系排序。

直接移除父策略是研究Base的原等权配置，经济比较包括反向与随机排序；旧命名亲缘项仅解释历史差异，不声称已回测其新账户。所有收益窗口已暴露；原始计数、风险收益、容量及确认门保持。
