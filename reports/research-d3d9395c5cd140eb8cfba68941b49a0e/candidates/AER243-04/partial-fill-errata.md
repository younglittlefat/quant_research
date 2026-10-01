# AER243-04 原部分复盘成交笔数更正

原 review-initial-failure.md 表中的“成交笔数”与 partial-native-summary.json 的 filled_orders 实际使用 filled_shares>0，只表示**买入笔数**。原文、原账户及中央初始复盘保持冻结，以下为原生订单账重读后的买入、卖出和非零总成交。费用、收益、风险与参与结论不因本口径更正而重算。

|原角色|买入笔数|卖出笔数|非零总成交笔数|
|---|---:|---:|---:|
|deployed:cost|80|77|157|
|deployed:delay|80|77|157|
|deployed:normal|80|77|157|
|information:cost|68|67|135|
|information:delay|74|72|146|
|information:normal|68|67|135|
|matched:normal|9|9|18|

只有完整修复比较才能对候选与固定对照三情景的总成交和费用作有效对比；原失败固定对照普通仍是545日十年债持有、0次新规则买入，不能因总成交更正而视为符合 new_trade。
