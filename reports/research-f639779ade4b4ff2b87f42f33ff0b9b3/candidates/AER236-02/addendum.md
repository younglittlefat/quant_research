# AER236-02：经济复盘口径补充

原冻结复盘 `review.md` SHA256 `951f0e402fbe94f161c550e7f25b6c4a5b538042d5d45cf945fffaec2604aee4` 保持原样。本补充只校正分母与实施解释，不重算收益或改动原资格。

风险窗口就绪的546个形成日中，原始振幅规则命中36日，即36/546的**阈值命中日占比**。这些连续、相关的日历日不是36个独立事件，不能代替 event_blocks_v2、实际有效成交或1pp/80%功效。黄金518880.SH在普通账户的目标对齐持有36日、新信号买入27次；`mechanism-audit.json`所列14日仅指黄金在当日所有载体中**排名第一的持仓日**。规则冲击时原始配置本来就是宽基与黄金各半，黄金不需要成为最大持仓才算落实。

核对依据为同一原生账户的 `evaluation/required-sleeve-participation.json`、`evaluation/receipt-information.parquet` 与 `mechanism-audit.json`。黄金对红利的净收益差是已实施36日的资产替换加风险缩放、现金和费用共同作用；不能用14日或36日推断独立择时功效。