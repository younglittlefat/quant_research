# FSTA08-02 带方向成交额积累

同子行业内上涨日成交额持续多于下跌日的公司，可能具有更稳定的边际买方需求。

公式：`sum63(sign(adjusted_close.pct_change()) * raw_amount_cny) / sum63(raw_amount_cny), minimum42 valid observations; lag one session`。形成日前滞后一会话；同业内rank，按Base权重×(0.5+rank)重新归一，保持原子行业预算。

历史：FSTA02-08 volume_confirmation; FSTA05-02 turnover_stability。分类variant。旧项分别为收益与成交额变化相关性及换手稳定度；本项估计上涨/下跌方向成交额不平衡，不能解释为真实买卖主动资金流。

直接移除父策略是研究Base的原等权配置，经济比较包括反向与随机排序；旧命名亲缘项仅解释历史差异，不声称已回测其新账户。所有收益窗口已暴露；原始计数、风险收益、容量及确认门保持。
