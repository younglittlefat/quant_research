# 持仓数量与正市值口径补充

此前评论将“最多13个正市值持仓”泛称“最多13槽”，该泛化撤回。130角色原账复建：daily_equity.positions逐日等于position_after>0的数量持仓数；非Base数量持仓最多14，正市值持仓最多13，仍符合原14槽。旧account-inventory.actual_positive_slot_maxima字段确为正市值口径，保留原字节和原生结案证据，不改账户、门或结论。

FIRE71-02 candidate在2024-07-01有14个数量持仓、13个正市值持仓；002013退出因missing_execution_quote未成交，603227因suspended未成交，603629部分成交。零市值持仓、未成功退出及部分买入不可从正市值统计抹除。逐项130角色两种最大值、原14持仓行及订单列在artifacts/position-count-semantics-v1.json，摘要及旧引用的SHA关联见receipts/position-count-supplement.json。

父纠正在原生closeout固定证据集验证期间收到，本补充以新文件/operational_review关联，随后整树NAS归档和独立回读覆盖；不重开completed任务、不重算任何账户。旧私有代码均保持，新补充脚本语法/控制字符及三个冻结经济代码SHA已核。研究资格、全期/新规则经济关闭不变。
