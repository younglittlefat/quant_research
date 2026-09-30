# AER235-02 初次部分账户成交笔数勘误

原始部分复盘表“成交笔数”误用了 `filled_shares > 0`，实际是买入笔数。下面从相同四个原生账户的 order_ledger 按有符号成交量重新计数；原表、经济复盘及收益费用账保留，不重跑。

|账户|买入笔数（原表数）|卖出笔数|总成交笔数|
|---|---:|---:|---:|
|deployed:cost|80|77|157|
|deployed:delay|80|77|157|
|deployed:normal|80|77|157|
|information:normal|9|8|17|

“总成交笔数”只统计 `filled_shares != 0`；没有把请求未成交或目标事件当成交。候选普通的买入数不能被用于解释总换手，原收费金额来自 daily_equity 的原生 commission，未改。
