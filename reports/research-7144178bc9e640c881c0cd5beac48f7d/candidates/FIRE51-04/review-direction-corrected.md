# FIRE51-04 控制组排序方向澄清

[首次复盘](review.md)和其中央经济复盘原件保留。首次复盘机制段把控制写成“当前净占用/当前资产”，漏了实际用于排序的负号。收益前冻结的 `study.py` 对 `wc_level_control` 实际计算：

`-(accounts_receiv + inventories - coalesce(acct_payable, accounts_pay)) / total_assets`

因此同池控制偏好**较低**当前净营运资本占用。其余FIRE51-04公式、方向、账户身份、订单、普通/双费提款财富、对照收益差、资格及关闭结论不变。本文件只纠正说明文字，关联原比较的新六项经济解释以该方向为准；不重新计算账户。
