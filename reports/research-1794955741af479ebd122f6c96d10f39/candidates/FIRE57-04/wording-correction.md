# FIRE57-04 已登记复盘来源措辞澄清

原 `judgment.json` 中“两年均缺该配对才用adv_receipts”容易被读作两个年度的 `contract_liab` 均须缺值。冻结代码实际规则为：**当且仅当两个年度的 `contract_liab` 不能同时非空时，才退到两个年度均非空的 `adv_receipts`；绝不跨科目拼接**。任一年度 `contract_liab` 缺失就不能构成该科目双年配对。原生账户与关闭结论不变；保留已登记原文，不覆写。
