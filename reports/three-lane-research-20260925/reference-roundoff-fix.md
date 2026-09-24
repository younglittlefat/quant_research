# 历史参考指标舍入误报修复

FIRE47 在五项新研究已完成后，继承参考1872格中一格复盘未通过，整体ready=false。唯一格为 `I12A3_c5_adv_participation_staged_execution/2021-01-04__2025-12-31/delay`。原件SHA与账户身份均正确；年化收益现算0.13307003271560292，冻结复盘0.13307003271560314，差2.220446049250313e-16；其他指标完全相等。首次失败、源SHA和诊断保存在FIRE47的reference-readback-incident.md及task-progress-reference-failure.json。

本次用户授权研究的正常结案被这一误报阻塞，父任务对 `continuity/reference_delivery.py` 做最小修复：在所有账户字节、身份、日历、表结构均核验后，浮点指标比较采用8倍double epsilon的相对/绝对容差（约1.776e-15）。键集合、会话整数、None含义、有限性仍严格核验；指标计算公式、账户、旧复盘、收益/风险/功效/晋级门及生产均未改。该容差用于原件重建的一致性，不用于判断策略过门槛。

验证覆盖真实fixture的机器舍入差、1e-8实质改值、会话数与类型变更、缺失/额外字段语义、非有限值，以及本次真实的两个年化数字。原41项参考交付和研究演进测试通过；补充真实数字及防止零差fixture后，11项定向测试通过，合计42个不同用例覆盖，重叠不重复计数。旧源/测试已归档，见receipts/reference-roundoff-before.json；原格独立读回及测试源码绑定见receipts/reference-roundoff-verification.json。

后续五lane仅登记相同经济合同下的新runtime，保留轮号、累计使用、曝光、确认、trial/campaign及所有completed任务。FIRE47继续原run/原时钟，必要代表验证复用原账户，旧1872格零重算；趋势60将从新runtime启动。AER223按原runtime已完成，结案原件不重写。运行时接续和最终整体ready仍以实际新回执为准，不从单元测试推定。

局部编辑首次按CRLF定位时因该源码实际为LF而在写前退出；随后保留原换行完成修改。未改变任何研究账户或冻结复盘。
