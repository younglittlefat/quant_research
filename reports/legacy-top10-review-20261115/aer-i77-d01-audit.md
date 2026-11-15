# AER I77-D01 源定义与可执行重建审计

2026-11-15，工程审计。旧源码仅供阅读，所有数值核对从 NAS 已验 SHA 的保存 CSV 开始。旧 Python 未被导入或调用。此次交付为原公式恢复、来源覆盖与实施边界，正式账户补测由 Root 接续。

## 已恢复的原件与核对

原窗口为 2017-08-24—2026-05-08，共 2,083 日。旧主行的 `annual_return_pct=0.18854996648409172`、`max_drawdown_pct=-0.1378185475367768` 均为比例，分别对应年化 18.8550% 和回撤 13.7819%。原结论为 `seed_for_iter78`。旧 retrospective 已明确要求下一轮进行 executable target reconstruction，保存 memo 的 SHA 为 `db7f40c822e5486090bfc0b8498a464f6cc3e3bf3a8bbce920f079445de29c17`。

本次证据根为 `//FNOS/backtesting_archive/quant_research/audits/legacy-top10-migration-20261115/aer-i77-d01`。

| 文件 | 内容 |
| --- | --- |
| `saved-artifact-formula-exact.json` | 3/5/10 bps 各 2,083 日的六字段逐值 exact，含原件引用及 SHA |
| `saved-artifact-formula-audit.json` | 第一版独立内联核对、实际样本、权重重建、原件 schema、旧源码 SHA；其浮点 exact 首试失败留存 |
| `base-identity-and-sample.json` | 2020-01-02 实际样本及 Base 调用链源码 SHA |
| `source-coverage-readonly.json` | 当前 MySQL 只读物理覆盖及实际列清单，含执行 SQL |
| `source-coverage-first-failure.json` | SQL Decimal 序列化失败及修复说明 |

独立内联算式核对 `overlay_weight/turnover/daily_return/gross_return/cost/nav`。最终三成本共 37,494 个字段值全部相等，最大差为 0。首试对源 CSV 使用了 round-trip parser，且费用乘除顺序不同，产生约 1e-16 的收益差和最高约 7e-14 的 NAV 差。改为旧 `pd.read_csv` 默认源解析及原运算顺序后得到 exact。比较目标用 round-trip parser 回读保存浮点。原失败保留，未使用 epsilon。

## 精确旧公式

直接实现位于旧 [iter77 batch 第271行](D:/git/backtesting/scripts/research/adaptive_etf_rotation/attribution/adaptive_etf_rotation_iter77_execution_turnover_cost_router_batch.py:271)。`I77-D01` 映射 `I76-A02`。取各输入共同日期，按日期排序。

```text
c = cost_bps_per_side / 10000
B_t = iter76 reference_return_t
M_t = iter76 I76-A02 daily_return_t
w_t = clip(iter76 I76-A02 overlay_weight_t, 0, 1)
d_t = 0.05 if abs(w_t) < 0.05 else w_t
increment_t = (M_t - B_t) / d_t
edge_t = cost_edge_5bps_t + 0.25 * score_gap_t
admit_t = edge_t > 2 * c
n_t = w_t if admit_t or w_t < w_(t-1) else 0
turnover_t = abs(n_t - n_(t-1)) / 2
R_t = B_t + n_t * increment_t - turnover_t * c
NAV_t = product(1 + R_s, s <= t)
```

首日的前权重填 0。原代码对收益、权重和特征缺值填 0，对 `increment` 无穷和缺值填 0。减仓旁路比较原始 `w_(t-1)`，并非上日已准入 `n_(t-1)`。每个成本单独算准入门，但 `cost_edge_5bps` 固定继承 5 bps 特征。

iter66 的四资产池为 `510300.SH/511010.SH/511260.SH/511880.SH`。每资产评分为 `0.5*ret21 + ret63 + 0.5*ret126`，`score_gap` 为前两名分差，`cost_edge_5bps=score_gap-0.003`。见旧 [iter66 smoke 第181行](D:/git/backtesting/scripts/research/adaptive_etf_rotation/smoke/adaptive_etf_rotation_iter66_turnover_cooldown_execution_smoke.py:181)及第237行。

I76-A02 的直接前驱位于旧 [iter76 batch 第260行](D:/git/backtesting/scripts/research/adaptive_etf_rotation/attribution/adaptive_etf_rotation_iter76_etf_pool_defensive_leg_batch.py:260)及第360行。

```text
active_loss_t = min(B_t - equity_close_return_t, 0)
severity_t = Z252(lifecycle_score.fillna(0))_t
             + Z252((-active_loss).fillna(0))_t
rank_t = rolling252_rank_pct(severity.fillna(0))_t
w_t = clip(0.10 + 0.40 * rank_t, 0, 0.50) if d04_action_t else 0
A_t = equity_close_return_t if liquidity_relief_high_t else bond_close_return_t
M_t = (1 - w_t) * B_t + w_t * A_t - abs(w_t - w_(t-1)) * c
```

`Z252` 使用当日包含的滚动均值及 `std(ddof=0)`，`min_periods=50`，零标准差转 NaN。rank 使用 252 日、至少 63 日，缺值填 0。2,083 日保存 `d04_edge_rank252` 及 I76-A02 权重可由保存 severity 面板重新计算到 exact。

`d04_action` 表示 I75-D04 权重为正。其原权重在 lifecycle 高态为 0.25，否则在 relief 高态为 0.20，否则为 0。替代收益的 relief 分支优先选择 `510300.SH`，其余选择 `511010.SH`。见旧 [iter75 batch 第438行](D:/git/backtesting/scripts/research/adaptive_etf_rotation/attribution/adaptive_etf_rotation_iter75_residual_liquidity_state_batch.py:438)。

必要 lifecycle 变量使用 Shibor 1M/ON/3M、融资余额 `rzye/rqye`、北向 `north_money`、曲线 1Y、沪深300 ETF 价格。funding stress 由 Shibor 五日变化和 basis pressure 的 126 日 zscore 构成。flow stress 为 margin stress 与 north stress 的 252 日 zscore。price weakness 为负21日权益收益与20日年化波动的 zscore。liquidity relief 为负10日 Shibor1M 变化、10日融资余额变化及北向五日和的126日 zscore之和。lifecycle 为 funding+flow+price−relief。lifecycle 高态用252日78%分位，relief 高态用126日70%分位，窗口均包含当日。精确依赖及 min_periods 见旧 [iter75 batch 第303行](D:/git/backtesting/scripts/research/adaptive_etf_rotation/attribution/adaptive_etf_rotation_iter75_residual_liquidity_state_batch.py:303)至第392行。

## 时点和交易含义

旧 `iter76_overlay_daily` 直接把当日新权重乘当日收益，整函数没有执行移位。其 `execution_lag_trade_days=1` 为输出常量，`held_symbol_t_plus_lag` 恒为 `ITER76_OVERLAY`。保存的 iter76 `target_weight_ledger` 共 2,083 行、13列，内容为状态和 leader 诊断，完整资产目标权重仍缺失。

2020-01-02 保存样本的 relief=1，I76源权重与D01权重均约0.1968254，`d04_alt_return` 等于当日510300收盘收益0.012939453125，保存D01收益约0.01386422。severity 又直接使用当日 `B_t-equity_return_t`。该样本与源码共同确认了同日观察和同日收益混合。按下一会话执行重建会改变经济定义。

原收益还继承 Base 净收益中的费用、I76净收益费用及D01自身半差分费用。仅把 `n_t` 转为ETF配权无法同时恢复这些费用。旧 cost-grid 的 iter76 `reference_daily_equity` 也把原5bps Base序列复制到各成本标签，见旧 [iter76 batch 第562行](D:/git/backtesting/scripts/research/adaptive_etf_rotation/attribution/adaptive_etf_rotation_iter76_etf_pool_defensive_leg_batch.py:562)。

本次没有发现 D01 准入或直接 lifecycle 公式使用全期分位拟合。已确认的时点缺陷为当日收益选择，以及来源发布/修订证据不足。原样公式可精确恢复为历史收益诊断。

## Base 的实际计算身份

I75 从 iter61 保存 reference CSV 取5bps收益，I76继续继承，I77的D01使用该I76 reference。直接继承见旧 [iter75 batch 第253行](D:/git/backtesting/scripts/research/adaptive_etf_rotation/attribution/adaptive_etf_rotation_iter75_residual_liquidity_state_batch.py:253)。

iter61 经 iter60、iter52 等 `prepare_context` 继承至 iter40。iter40 在已有 guard context 上，明确以 `iter31.state_model_proxy_arm(ctx)` 替换 `reference_weights`。见旧 [iter40 core 第138行](D:/git/backtesting/scripts/research/adaptive_etf_rotation/attribution/adaptive_etf_rotation_iter40_deployment_hazard_cross_lane_same_risk_batch_core.py:138)。代理公式为 `0.35*price_signal + 0.25*internal_signal + 0.25*macro_signal + 0.15*hedge_signal`，分数严格小于−0.0025时将 broad 权重上限设0.25。见旧 [iter31 core 第531行](D:/git/backtesting/scripts/research/adaptive_etf_rotation/attribution/adaptive_etf_rotation_iter31_execution_cluster_funding_hedge_meta_batch_core.py:531)。

初始 guard 为 `vol14_max75_deadband5_rs20_thr0_cap50`，14%波动目标、75% broad上限、5%调仓deadband、20日相对强弱弱态上限50%。代理额外使用 ETF横截面、期权PCR、IF基差、回购、PMI、M2、社融等输入。见旧 [iter31 contracts 第657行](D:/git/backtesting/scripts/research/adaptive_etf_rotation/attribution/adaptive_etf_rotation_iter31_execution_cluster_funding_hedge_meta_batch_contracts.py:657)。

旧 reference CSV 虽标 `score_gt_neg0p0025_cap25`，实际是上述固定加权 state proxy。在现行原生 true-top1 中，该名字绑定 external+endogenous 岭回归模型、15特征、年度训练和已成熟20日标签。两者共用字符串名称，计算身份有实质差异。将现行Base收益用于 severity 和组合底仓，需要记录为显式重建选择。

## 当前数据与标准周期

2026-11-15对现有MySQL执行 `START TRANSACTION READ ONLY`，仅统计覆盖并读取列名。

| 必要直接输入 | 当前实际物理末日 | 观察 |
| --- | --- | --- |
| 四个iter66 ETF close | 2026-11-13 | 511260从2017-08-24开始，其余早于2020 |
| Shibor ON/1M/3M | 2026-11-13 | 必要列全表无NULL |
| margin rzye/rqye | 2026-11-06 | 必要列全表无NULL |
| north_money | 2026-11-13 | 全表6行NULL，交易日历与A股存在差异 |
| 1Y/10Y曲线 | 2026-06-09 | 1/3/5/10年各2498行 |

上述表在2020—2026均有实际观察。现有列主要为观察日及入库/更新时间，首次发布时间、修订版本与 `available_at` 证据仍待补齐。最近已发布值可按原已冻结 `ffill` 政策沿用，稀疏序列的物理末日仅说明最新留存观察，不能单独据此判定11月非法。源首次可得时点、修订PIT、必要值真正缺失及允许陈旧期限须各自核对。

当前四ETF与直接宏观物理覆盖支持准备2020—2026年度及连续输入探针。完整旧 state-proxy Base的额外输入、最新执行Snapshot与全部选中ETF资格尚待核验。现有原生真实Base已生成2020-01-02至2026-11-13流，但其C889上市前有限政策只授予真实Base，Root需按新候选真实必要依赖判定适用范围。

## 最小可执行重建路径

原件可唯一恢复旧 `n_t` 与收益诊断。原件没有唯一指定完整自融资账户目标。直接经济分解与旧iter78已实施路线之间存在三项有实质影响的选择。

| 选择 | 最接近D01直接分解的路线 | 旧iter78实际路线 |
| --- | --- | --- |
| 底仓及severity参考 | 原state-proxy Base，或显式改为现行真实Base | iter66四资产动量第一名one-hot底仓 |
| 替代腿 | relief选510300，否则511010 | defense选safe leader，relief选core leader |
| 门控状态 | 原始权重下降旁路，门不满足时归零 | 增仓门额外减turnover_penalty，门不满足时carry已准入权重 |

旧iter78目标方案见 [iter78 batch 第241行](D:/git/backtesting/scripts/research/adaptive_etf_rotation/attribution/adaptive_etf_rotation_iter78_path_distinct_sleeve_combo_batch.py:241)。该方案已明确记录为 `executable_reconstruction_not_exact_synthetic_overlay`，其A01也没有应用D01准入门。旧iter78本身不构成D01唯一目标解释。

建议Root在任何新收益计算前冻结最小直接分解路线。信号日t只用在截止时刻已发布的状态，先算上述原始 `w_t/n_t`，构造 `W_t=(1-n_t)*BaseTarget_t+n_t*one_hot(alt_t)`，由公共账户入口在下一可交易会话执行。当前真实Base作为底仓或信号参考属于显式改定义。原state-proxy Base如完整恢复，应作为具名历史参考，独立绑定来源与公式。

severity只读取完成估值后的Base影子历史，影子始终独立于候选账户。影子收益需要明确采用原5bps模型收益，或同cohort真实独立Base账户收益，并绑定初始状态、预热起点及完成时点。后者会改变 severity，年度现金起账与固定2017模型影子也有差异，原件没有替本次八cohort决定该选择。全部标准cohort的候选账户按各自资金空仓起账，参数和输入归一口径冻结。

公共能力可复用 `SignalSpec`、公开adapter、AER Base输入、cohort账户及完整N。纯信号仅需新增具名 lifecycle/门控/混合函数，显式接收已准入价格、可见宏观和Base参考收益。实际费用、现金、持仓、交易限制和成交交给公共账户引擎。建议最少比较真实Base、同底仓未加D01门的I76权重父策略，以及简单股债风险参照。旧诊断原件继续用于重建差异解释。

本次产品源码改动为0，新增本审计文档1份。数值核对均为一次性只读内联检查，NAS留输入引用与证据。正式补测尚待Root冻结Base身份、影子参考时钟和目标重建路线。
