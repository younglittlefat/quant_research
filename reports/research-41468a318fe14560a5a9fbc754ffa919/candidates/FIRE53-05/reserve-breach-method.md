# FIRE53-05 储备不足计数口径补注

本补注关联已登记的[原经济复盘](review.md)和原生账户；不更改账户、资格或原评价。原文的普通/双费提款“储备不足6/6日”取自 `daily_equity.reserve_breach`。`src/quant_research/markets/cash_account.py:269` 在提款账户按**日终**现金判定，阈值为 `max(0, reserve - monthly_due)`（允许 `1e-6` 误差）；它不是每天固定8万元阈值的日终不足计数。

普通提款原账在2024-07-01提款3,468元后，日终现金为79,142.092839元；当日 `monthly_due=3,468`，阈值76,532元，故旗标为 `false`。2024-07-02、03、04、05、08、09的 `monthly_due=0`，阈值回到80,000元，这六个交易日旗标为 `true`。2024-07-04实付现金501.60元后现金为79,643.692839元，2024-07-10再实付1,450元后为81,093.692839元。双费提款账户同为六日旗标。7月1日换仓有603227未能卖出，原订单与现金桥保留。

原生结果见 `artifacts/research-sessions/research-41468a318fe14560a5a9fbc754ffa919/campaign/bank_fire_cashflow/items/FIRE53-05/result.json`：普通提款身份 `ff3e6fc02de77fbe9927a374bd0d262ebb45136069540415db8ae53bef504d42`，双费提款身份 `975b8e838ef878b53002cc704720ff774ef426125ce5dddd188549808c46ba9b`。以后比较储备压力应按此原生字段口径，不因这项文字澄清重算账户或改变评价门槛。
