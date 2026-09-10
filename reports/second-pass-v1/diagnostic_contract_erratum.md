# 诊断合同费用文字纠正

冻结的 diagnostic_contract.json 中「5bp stock commission policy」文字错误。实际冻结 0.1.0 cash_account.transaction_cost 使用 max(5元, 成交额×0.001) 佣金，另有按日期执行的印花税和过户费；股息税另记。两份持久匹配对照始终调用原生 cost=1，和原候选/对照完全相同。没有费用规则或数值回放变化，保留原合同哈希并用本条纠正表达。

ETF 正常档才是3bp佣金（5元最低）加2bp滑点。本次最低佣金诊断也按两个市场分别计算门槛，不能用ETF门槛描述股票账户。
