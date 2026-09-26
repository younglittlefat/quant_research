# 所有候选与控制的实际参与

下表为普通路径，全部三路径及逐资产新买/卖出/持有天数详见 actual-participation.json。每个角色使用原生账户，未重算收益。

原旧 parent7/parent_corr 没有补造 implementation 声明，仍核查实际持仓与成交；其余角色按各自收益前 prepare_check 核对。现金控制应无持仓。首项集合切换使用保留原件后的附注更正。

| 机制 | 角色 | 实持资产数 | 买入/卖出 | 持有集合变化 | 平均实仓 | 严格现金 | 佣金/滑点元 |
|---|---|---:|---:|---:|---:|---:|---:|
| coloss_budget | candidate:normal | 7 | 119/115 | 42 | 39.941% | 60.059% | 1210.79/924.39 |
| coloss_budget | control:cash:normal | 0 | 0/0 | 0 | 0.000% | 100.000% | 0.00/0.00 |
| coloss_budget | control:direct_parent:normal | 7 | 121/116 | 42 | 39.997% | 60.003% | 1227.63/931.71 |
| coloss_budget | control:no_trend:normal | 7 | 179/157 | 1 | 38.724% | 61.274% | 1680.00/289.87 |
| coloss_budget | control:parent7:normal | 7 | 141/155 | 42 | 40.384% | 59.615% | 1483.69/613.02 |
| coloss_budget | control:parent_corr:normal | 7 | 151/156 | 42 | 41.354% | 58.644% | 1538.84/651.36 |
| coloss_budget | deployed:normal | 20 | 489/418 | 246 | 24.567% | 75.433% | 4537.66/3411.38 |
| path_jackknife | candidate:normal | 7 | 131/132 | 59 | 33.624% | 66.376% | 1333.32/1068.72 |
| path_jackknife | control:cash:normal | 0 | 0/0 | 0 | 0.000% | 100.000% | 0.00/0.00 |
| path_jackknife | control:direct_parent:normal | 7 | 127/145 | 60 | 33.796% | 66.204% | 1386.39/1184.86 |
| path_jackknife | control:no_trend:normal | 7 | 182/159 | 1 | 33.204% | 66.794% | 1705.00/308.13 |
| path_jackknife | control:parent7:normal | 7 | 141/155 | 42 | 40.384% | 59.615% | 1483.69/613.02 |
| path_jackknife | control:parent_corr:normal | 7 | 151/156 | 42 | 41.354% | 58.644% | 1538.84/651.36 |
| path_jackknife | deployed:normal | 20 | 489/418 | 246 | 24.567% | 75.433% | 4537.66/3411.38 |
| liquidity_recovery | candidate:normal | 7 | 184/176 | 71 | 38.929% | 61.070% | 1821.94/1345.87 |
| liquidity_recovery | control:cash:normal | 0 | 0/0 | 0 | 0.000% | 100.000% | 0.00/0.00 |
| liquidity_recovery | control:no_trend:normal | 7 | 210/183 | 3 | 38.251% | 61.747% | 1965.00/418.33 |
| liquidity_recovery | control:parent7:normal | 7 | 141/155 | 42 | 40.384% | 59.615% | 1483.69/613.02 |
| liquidity_recovery | control:parent_corr:normal | 7 | 151/156 | 42 | 41.354% | 58.644% | 1538.84/651.36 |
| liquidity_recovery | control:reverse:normal | 7 | 151/152 | 71 | 33.532% | 66.467% | 1547.38/1406.23 |
| liquidity_recovery | control:simple:normal | 7 | 211/143 | 69 | 36.768% | 63.230% | 1815.12/1448.02 |
| liquidity_recovery | deployed:normal | 20 | 489/418 | 246 | 24.567% | 75.433% | 4537.66/3411.38 |
| gap_risk | candidate:normal | 7 | 112/93 | 32 | 34.089% | 65.907% | 1028.05/568.86 |
| gap_risk | control:cash:normal | 0 | 0/0 | 0 | 0.000% | 100.000% | 0.00/0.00 |
| gap_risk | control:no_trend:normal | 7 | 179/149 | 1 | 33.267% | 66.731% | 1640.00/273.58 |
| gap_risk | control:parent7:normal | 7 | 141/155 | 42 | 40.384% | 59.615% | 1483.69/613.02 |
| gap_risk | control:parent_corr:normal | 7 | 151/156 | 42 | 41.354% | 58.644% | 1538.84/651.36 |
| gap_risk | control:reverse:normal | 6 | 116/111 | 36 | 38.361% | 61.639% | 1180.49/836.88 |
| gap_risk | deployed:normal | 20 | 489/418 | 246 | 24.567% | 75.433% | 4537.66/3411.38 |
| close_vwap | candidate:normal | 7 | 147/145 | 58 | 39.376% | 60.621% | 1478.81/977.63 |
| close_vwap | control:cash:normal | 0 | 0/0 | 0 | 0.000% | 100.000% | 0.00/0.00 |
| close_vwap | control:no_trend:normal | 7 | 204/168 | 1 | 38.683% | 61.315% | 1860.00/405.73 |
| close_vwap | control:parent7:normal | 7 | 141/155 | 42 | 40.384% | 59.615% | 1483.69/613.02 |
| close_vwap | control:parent_corr:normal | 7 | 151/156 | 42 | 41.354% | 58.644% | 1538.84/651.36 |
| close_vwap | control:reverse:normal | 7 | 132/122 | 58 | 33.449% | 66.550% | 1274.97/738.16 |
| close_vwap | deployed:normal | 20 | 489/418 | 246 | 24.567% | 75.433% | 4537.66/3411.38 |

目标坐标差、形成次数、持有集合变化、买卖笔数、有效干预区块及功效衡量不同事实，不能互充样本数。所有公共 v2 摘要均保留全期与同账户新规则期。

勘误入口：[输出层错误与修复](implementation-error.md)、[首项辅助轮动计数](candidates/coloss_budget/rotation-correction.md)。
