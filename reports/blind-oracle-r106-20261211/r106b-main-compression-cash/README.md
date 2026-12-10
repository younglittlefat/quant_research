# r106b-main-compression-cash：Root 阴性实账复盘

18 个 V1 定义与 6 个精确 V2 重放均完成；V2 为 0/6 通过，无入围，不执行 V3。中央 open 状态保留为无入围档案，不强行解盲或追加预算。

Root 核验 24 个原成功运行、180 条账户角色行、1440 张账表引用，用时 15.80s。角色行包含复用 Base，不代表新计算数或独立策略数。

V1/V2 为 2018–2024 已曝光历史窗口、互不相交的资产半池。账户从100,000元空仓起步；下表为实际扣费净CAGR（252交易日年化），不是相对Base的年化差。日期年化另保留于JSON。只读既有Rust engineering回执，未提交新账户。

[原始审计引用](audit-ref.json) · [完整账户复核NAS引用](account-review-ref.json) · [逐次提案原文](../r106b-main-compression-cash-proposer-log.md)

最佳V1净年化 4.80%、最大回撤 -15.74%，双成本 1.49%、延迟 3.24%；未达25%目标。

| V1 trial | 净CAGR | Base CAGR | 最大回撤 | 双成本 CAGR | 延迟 CAGR | 邻居 CAGR | 实仓 / 现金 | V2 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| a73a964d | 4.80% | -11.27% | -15.74% | 1.49% | 3.24% | 4.77% | 28.30% / 71.70% | fail / 0.24% |
| 6a9c4990 | 3.65% | -11.27% | -13.78% | 0.91% | 3.20% | 3.42% | 20.87% / 79.13% | fail / 0.33% |
| 8c4a1e76 | 3.55% | -11.27% | -21.23% | 0.06% | 4.51% | 3.56% | 27.60% / 72.40% | fail / 3.76% |
| 92226a0f | 2.95% | -11.27% | -11.08% | 1.73% | 0.40% | 2.72% | 10.12% / 89.88% | fail / -0.67% |
| 1e1f92d4 | 1.72% | -11.27% | -24.41% | -3.31% | 0.67% | 1.87% | 41.32% / 58.68% | fail / -5.99% |
| 61d609ef | -0.59% | -11.27% | -26.29% | -5.51% | -1.58% | -0.83% | 44.48% / 55.52% | fail / -5.98% |
| 7c0ff038 | -4.78% | -11.27% | -42.82% | -10.42% | -5.67% | -4.11% | 50.31% / 49.69% | 未提交 |
| e21ef0ca | -7.63% | -11.27% | -50.14% | -17.89% | -7.95% | -8.28% | 92.63% / 7.37% | 未提交 |
| fcead663 | -7.81% | -11.27% | -50.76% | -18.06% | -8.06% | -8.46% | 92.44% / 7.57% | 未提交 |
| 66a569f4 | -7.94% | -11.27% | -53.56% | -17.89% | -5.45% | -9.93% | 89.38% / 10.63% | 未提交 |
| 760120ba | -11.49% | -11.27% | -57.61% | -21.32% | -6.67% | -7.39% | 77.70% / 22.30% | 未提交 |
| d868fbc8 | -13.65% | -11.27% | -68.83% | -22.71% | -14.65% | -9.83% | 91.76% / 8.24% | 未提交 |
| 9255f908 | -20.89% | -11.27% | -82.48% | -29.35% | -20.69% | -18.63% | 87.62% / 12.38% | 未提交 |
| fba28f04 | -23.58% | -11.27% | -85.79% | -37.01% | -26.81% | -25.53% | 85.40% / 14.60% | 未提交 |
| 064e2761 | -23.95% | -11.27% | -84.85% | -35.80% | -22.00% | -23.31% | 82.48% / 17.52% | 未提交 |
| 7f9907ba | -23.95% | -11.27% | -84.85% | -35.80% | -22.00% | -23.31% | 82.48% / 17.52% | 未提交 |
| a5806d88 | -29.92% | -11.27% | -91.50% | -35.69% | -31.46% | -31.78% | 77.17% / 22.83% | 未提交 |
| cd1b9266 | -31.48% | -11.27% | -92.74% | -35.50% | -32.71% | -30.04% | 67.06% / 32.94% | 未提交 |

## 全部候选经济复盘

逐标的和逐年金额为账本P&L归因，不是独立重算账户。费用为服务账本cost口径，滑点另展示且可能已体现在成交价中，不能重复扣除。C2标记用于解释集中度。

### a73a964d830141c98e81a97196c3a1e4

A higher breadth threshold reduces exposure to weakly supported coil releases while the surviving amount-confirmed releases benefit from wider cross-sectional dispersion.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 8, "volatility_target": 1, "weight_cap": 0.35}`。

净年化4.80%，相对固定Base差+16.07pp，回撤-15.74%；实仓28.30%，现金71.70%。双成本及延迟均保持正年化（双成本1.49%，延迟3.24%）。精确V2 319fd19f712a460188dbaf2e27c06eb4：净年化0.24%、Sharpe 0.0765，threshold fail。

成交794笔；账本费用16,881.81元，滑点28,455.78元；C2=observed，C9=observed。
标的贡献最高：002432.SZ +7,818.92元；600452.SH +4,923.57元；000938.SZ +4,844.55元；最低：002186.SZ -2,942.78元；600649.SH -2,310.18元；601007.SH -2,185.95元。
年度贡献最高：2022 +10,851.67元；最低：2019 -4,793.18元。

实际公式：
```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.45 * (X['return_rank'] - 0.53) + 0.30 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    event = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    score = where(X['breadth_percentile'] > 0.72, event, -0.10 - abs(event))
    return fillna(score, -999.0)
```

### 6a9c499033ae4cc09d31fc0d95a2b388

Confining amount-confirmed coil releases to the upper range of past-state breadth reduces costly exposure changes and retains dispersion-sensitive follow-through.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 8, "volatility_target": 1, "weight_cap": 0.35}`。

净年化3.65%，相对固定Base差+14.92pp，回撤-13.78%；实仓20.87%，现金79.13%。双成本及延迟均保持正年化（双成本0.91%，延迟3.20%）。精确V2 617349bb3fbd4e96a9bb0d0964bcef2f：净年化0.33%、Sharpe 0.0816，threshold fail。

成交588笔；账本费用12,277.63元，滑点20,655.47元；C2=observed，C9=observed。
标的贡献最高：000893.SZ +4,330.72元；603171.SH +3,971.71元；600606.SH +3,353.03元；最低：002186.SZ -2,183.55元；601007.SH -2,007.60元；603001.SH -1,904.30元。
年度贡献最高：2018 +9,506.56元；最低：2023 -2,871.20元。

实际公式：
```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.45 * (X['return_rank'] - 0.53) + 0.30 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    event = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    score = where(X['breadth_percentile'] > 0.82, event, -0.10 - abs(event))
    return fillna(score, -999.0)
```

### 8c4a1e76dd7f4f1a9956fea34f8e4613

A compression release supported by traded amount and accelerating medium-horizon rank sustains follow-through when market breadth is elevated and returns are differentiated.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 8, "volatility_target": 1, "weight_cap": 0.35}`。

净年化3.55%，相对固定Base差+14.82pp，回撤-21.23%；实仓27.60%，现金72.40%。双成本及延迟均保持正年化（双成本0.06%，延迟4.51%）。精确V2 b98ee3f413e644919a9af33a4a71aaf0：净年化3.76%、Sharpe 0.3730，threshold fail。

成交781笔；账本费用15,783.87元，滑点25,877.95元；C2=observed，C9=observed。
标的贡献最高：000812.SZ +9,719.29元；000938.SZ +4,844.55元；000541.SZ +4,584.57元；最低：002309.SZ -4,507.09元；601007.SH -2,936.27元；000758.SZ -2,347.99元。
年度贡献最高：2021 +19,500.18元；最低：2019 -10,829.73元。

实际公式：
```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.40 * (X['return_rank'] - 0.53) + 0.35 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    event = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    medium = X['return_20_rank']
    trend = 0.60 * (medium - shift(rolling_mean(medium, 5), 2)) + 0.40 * (medium - 0.48)
    confirmed = minimum(event, trend + 0.40 * event)
    score = where(X['breadth_percentile'] > 0.72, confirmed, -0.10 - abs(confirmed))
    return fillna(score, -999.0)
```

### 92226a0fc1e045ad85d6241db1fd6e5a

Sustained above-normal breadth reduces sensitivity to one-session breadth spikes while preserving dispersion-sensitive selection of amount-confirmed coil releases.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 8, "volatility_target": 1, "weight_cap": 0.35}`。

净年化2.95%，相对固定Base差+14.22pp，回撤-11.08%；实仓10.12%，现金89.88%。双成本及延迟均保持正年化（双成本1.73%，延迟0.40%）。精确V2 96242542db9348a28a38edd1ae3c4d62：净年化-0.67%、Sharpe -0.0830，threshold fail。

成交286笔；账本费用5,782.57元，滑点9,438.61元；C2=observed，C9=observed。
标的贡献最高：000938.SZ +4,238.98元；603019.SH +4,039.74元；000893.SZ +3,937.02元；最低：002411.SZ -1,827.66元；600615.SH -1,608.49元；600688.SH -1,582.10元。
年度贡献最高：2020 +8,440.33元；最低：2019 -2,134.89元。

实际公式：
```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.45 * (X['return_rank'] - 0.53) + 0.30 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    event = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    breadth = X['breadth_percentile']
    support = 0.40 * breadth + 0.60 * rolling_mean(breadth, 4)
    score = where(support > 0.72, event, -0.10 - abs(event))
    return fillna(score, -999.0)
```

### 1e1f92d445da47ecad08f1e43059c6b7

The combination of broad participation and widely differentiated returns identifies supportive conditions for selecting amount-confirmed coil releases.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 8, "volatility_target": 1, "weight_cap": 0.35}`。

净年化1.72%，相对固定Base差+12.99pp，回撤-24.41%；实仓41.32%，现金58.68%。至少一项摩擦压力年化非正（双成本-3.31%，延迟0.67%）。精确V2 29a8959d926c427c9ab431b282b150d7：净年化-5.99%、Sharpe -0.3604，threshold fail。

成交1153笔；账本费用21,438.25元，滑点35,227.53元；C2=flagged，C9=observed。
标的贡献最高：002432.SZ +7,446.59元；000938.SZ +4,238.98元；603019.SH +4,039.74元；最低：000018.SZ -5,789.85元；002221.SZ -3,016.26元；002590.SZ -2,713.13元。
年度贡献最高：2021 +22,335.66元；最低：2022 -10,403.84元。

实际公式：
```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.45 * (X['return_rank'] - 0.53) + 0.30 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    event = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    support = 0.65 * X['breadth_percentile'] + 0.35 * X['dispersion_percentile']
    score = where(support > 0.60, event, -0.10 - abs(event))
    return fillna(score, -999.0)
```

### 61d609ef4a88477fb4c286c3ccac0976

Requiring above-normal market breadth concentrates amount-confirmed releases from quiet ranges in conditions supportive of follow-through.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 8, "volatility_target": 1, "weight_cap": 0.35}`。

净年化-0.59%，相对固定Base差+10.68pp，回撤-26.29%；实仓44.48%，现金55.52%。至少一项摩擦压力年化非正（双成本-5.51%，延迟-1.58%）。精确V2 e718af41da48449a9ab59786f9225319：净年化-5.98%、Sharpe -0.3803，threshold fail。

成交1243笔；账本费用21,967.49元，滑点36,187.98元；C2=flagged，C9=observed。
标的贡献最高：002432.SZ +6,329.60元；600606.SH +3,902.24元；000938.SZ +3,633.41元；最低：600182.SH -4,536.56元；000620.SZ -2,802.19元；002590.SZ -2,713.13元。
年度贡献最高：2021 +8,652.36元；最低：2019 -10,971.62元。

实际公式：
```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.45 * (X['return_rank'] - 0.53) + 0.30 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    event = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    score = where(X['breadth_percentile'] > 0.58, event, -0.10 - abs(event))
    return fillna(score, -999.0)
```

### 7c0ff038ad8448b6857ec12c1b1e13db

An upswing in the relative return-volatility rank after a quiet setup marks a transition when positive returns and elevated traded-amount ranks confirm an upward release.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 8, "volatility_target": 1, "weight_cap": 0.35}`。

净年化-4.78%，相对固定Base差+6.48pp，回撤-42.82%；实仓50.31%，现金49.69%。至少一项摩擦压力年化非正（双成本-10.42%，延迟-5.67%）。未使用V2预算复测，不能宣称通过。

成交1450笔；账本费用23,436.25元，滑点38,037.90元；C2=flagged，C9=observed。
标的贡献最高：000812.SZ +7,219.32元；000620.SZ +5,807.09元；002389.SZ +4,882.99元；最低：002433.SZ -9,825.27元；600083.SH -5,395.21元；601600.SH -3,482.13元。
年度贡献最高：2021 +12,820.94元；最低：2022 -14,862.24元。

实际公式：
```python
def f(X):
    volatility = X['vol_ratio_5_20']
    prior = shift(rolling_mean(volatility, 5), 3)
    range_quiet = 0.53 - shift(rolling_mean(X['intraday_range_rank'], 5), 3)
    transition = 0.45 * (rolling_mean(volatility, 3) - prior) + 0.30 * (0.50 - prior) + 0.25 * range_quiet
    confirm = 0.45 * (rolling_mean(X['amount_ratio_5_20'], 3) - 0.52) + 0.35 * (rolling_mean(X['return_rank'], 3) - 0.52) + 0.20 * (X['cluster_rel_return_rank'] - 0.50)
    event = minimum(transition, confirm)
    score = where(X['breadth_percentile'] > 0.52, event, -0.10 - abs(event))
    return fillna(score, -999.0)
```

### e21ef0ca75cb4c0c926142289824b3cc

An unusually quiet recent range and volatility profile precedes stronger entries when current return, amount and cluster-relative ranks jointly improve the release score.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 8, "volatility_target": 1, "weight_cap": 0.35}`。

净年化-7.63%，相对固定Base差+3.64pp，回撤-50.14%；实仓92.63%，现金7.37%。至少一项摩擦压力年化非正（双成本-17.89%，延迟-7.95%）。未使用V2预算复测，不能宣称通过。

成交2604笔；账本费用35,253.36元，滑点57,080.73元；C2=flagged，C9=observed。
标的贡献最高：002432.SZ +5,212.62元；002498.SZ +4,621.54元；600965.SH +3,819.87元；最低：000018.SZ -4,962.73元；600824.SH -3,503.17元；600814.SH -3,066.73元。
年度贡献最高：2021 +14,364.14元；最低：2018 -30,432.06元。

实际公式：
```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.45 * (X['return_rank'] - 0.53) + 0.30 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    score = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    return fillna(score, -999.0)
```

### fcead6631341445e84d58a3e5eaa3e16

An unusually quiet recent range and volatility profile precedes stronger entries when current return, amount and cluster-relative ranks jointly improve the release score.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 8, "volatility_target": 0.5, "weight_cap": 0.35}`。

净年化-7.81%，相对固定Base差+3.46pp，回撤-50.76%；实仓92.44%，现金7.57%。至少一项摩擦压力年化非正（双成本-18.06%，延迟-8.06%）。未使用V2预算复测，不能宣称通过。

成交2604笔；账本费用35,073.97元，滑点56,799.89元；C2=flagged，C9=observed。
标的贡献最高：002432.SZ +5,212.62元；002498.SZ +4,621.54元；600965.SH +3,819.87元；最低：000018.SZ -4,962.73元；600824.SH -3,451.59元；600814.SH -3,066.73元。
年度贡献最高：2021 +14,347.85元；最低：2018 -30,448.91元。

实际公式：
```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.45 * (X['return_rank'] - 0.53) + 0.30 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    score = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    return fillna(score, -999.0)
```

### 66a569f45a4441f3a05f808d3290ffa8

A completed amount-confirmed impulse from a narrow range remains actionable when relative strength and recent traded-amount participation survive the confirmation interval.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 8, "volatility_target": 1, "weight_cap": 0.35}`。

净年化-7.94%，相对固定Base差+3.33pp，回撤-53.56%；实仓89.38%，现金10.63%。至少一项摩擦压力年化非正（双成本-17.89%，延迟-5.45%）。未使用V2预算复测，不能宣称通过。

成交2571笔；账本费用30,635.40元，滑点49,555.31元；C2=flagged，C9=observed。
标的贡献最高：001896.SZ +5,003.78元；000868.SZ +4,433.89元；600007.SH +4,266.95元；最低：000018.SZ -4,687.02元；002515.SZ -2,794.82元；002652.SZ -2,663.84元。
年度贡献最高：2021 +19,603.90元；最低：2018 -37,773.97元。

实际公式：
```python
def f(X):
    prior_range = shift(rolling_mean(X['intraday_range_rank'], 7), 4)
    prior_volatility = shift(rolling_mean(X['volatility_rank'], 7), 4)
    quiet = 0.65 * (0.53 - prior_range) + 0.35 * (0.53 - prior_volatility)
    amount = X['amount_ratio_5_20']
    impulse = 0.55 * (shift(rolling_mean(X['return_rank'], 2), 1) - 0.53) + 0.45 * (shift(rolling_mean(amount, 2), 1) - 0.52)
    relative = X['cluster_rel_return_rank']
    follow = 0.65 * (rolling_mean(relative, 2) - shift(rolling_mean(relative, 6), 3)) + 0.35 * (rolling_mean(amount, 2) - 0.51)
    score = minimum(quiet + 0.50 * impulse, minimum(impulse + 0.30 * follow, follow + 0.30 * quiet))
    return fillna(score, -999.0)
```

### 760120ba285c4f36a932b0aecb263e92

A quiet range and contracted relative return volatility followed by sustained traded-amount confirmation and cluster-relative acceleration support a breakout beyond its first session.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 8, "volatility_target": 1, "weight_cap": 0.35}`。

净年化-11.49%，相对固定Base差-0.23pp，回撤-57.61%；实仓77.70%，现金22.30%。至少一项摩擦压力年化非正（双成本-21.32%，延迟-6.67%）。未使用V2预算复测，不能宣称通过。

成交2251笔；账本费用25,370.11元，滑点40,552.28元；C2=flagged，C9=observed。
标的贡献最高：600522.SH +4,055.58元；000868.SZ +3,990.50元；600007.SH +3,378.46元；最低：000606.SZ -6,914.97元；600836.SH -5,839.41元；600575.SH -4,181.06元。
年度贡献最高：2021 +10,410.80元；最低：2018 -42,203.12元。

实际公式：
```python
def f(X):
    relative = X['cluster_rel_return_rank']
    recent = rolling_mean(relative, 3)
    advance = recent - shift(rolling_mean(relative, 6), 3)
    range_quiet = 0.52 - shift(rolling_mean(X['intraday_range_rank'], 6), 3)
    volatility_quiet = 0.52 - shift(rolling_mean(X['vol_ratio_5_20'], 6), 3)
    setup = 0.60 * range_quiet + 0.40 * volatility_quiet
    participation = rolling_mean(X['amount_ratio_5_20'], 3) - 0.52
    impulse = rolling_mean(X['return_rank'], 3) - 0.52
    release = 0.40 * advance + 0.35 * participation + 0.25 * impulse
    score = minimum(setup + 0.60 * release, release + 0.25 * setup)
    return fillna(score, -999.0)
```

### d868fbc80821467091a8e0fbc3131598

Selectivity on independently positive compression, traded-amount surge and upward impulse margins improves the quality of narrow breakout entries.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 5, "volatility_target": 1, "weight_cap": 0.2}`。

净年化-13.65%，相对固定Base差-2.38pp，回撤-68.83%；实仓91.76%，现金8.24%。至少一项摩擦压力年化非正（双成本-22.71%，延迟-14.65%）。未使用V2预算复测，不能宣称通过。

成交1605笔；账本费用28,816.64元，滑点46,065.29元；C2=flagged，C9=observed。
标的贡献最高：002243.SZ +7,228.37元；000683.SZ +4,128.25元；600971.SH +3,605.45元；最低：000018.SZ -8,271.21元；600978.SH -3,860.62元；002740.SZ -3,587.36元。
年度贡献最高：2020 +8,647.11元；最低：2018 -25,841.70元。

实际公式：
```python
def f(X):
    tight = 0.50 - shift(rolling_mean(X['intraday_range_rank'], 8), 1)
    calm = 0.43 - shift(rolling_mean(X['volatility_rank'], 8), 1)
    compression = 0.6 * tight + 0.4 * calm
    amount = X['amount_ratio_5_20'] - 0.63
    relative = X['cluster_rel_return_rank']
    impulse = 0.55 * (X['return_rank'] - 0.57) + 0.45 * (relative - shift(rolling_mean(relative, 4), 1))
    event = minimum(compression, minimum(amount, impulse))
    score = where(X['vol_scaled_return'] > 0.0, event, -0.10 - abs(event))
    return fillna(score, -999.0)
```

### 9255f9084a5347db8d17621e40eef1a8

An improving medium-horizon rank approaching leadership after a compressed range persists when recent traded amount and cluster-relative strength confirm the change.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 5, "volatility_target": 1, "weight_cap": 0.35}`。

净年化-20.89%，相对固定Base差-9.62pp，回撤-82.48%；实仓87.62%，现金12.38%。至少一项摩擦压力年化非正（双成本-29.35%，延迟-20.69%）。未使用V2预算复测，不能宣称通过。

成交1622笔；账本费用17,128.45元，滑点26,824.41元；C2=flagged，C9=observed。
标的贡献最高：000966.SZ +5,118.33元；000812.SZ +3,402.87元；000990.SZ +2,668.48元；最低：600855.SH -4,752.39元；603306.SH -4,422.71元；000611.SZ -3,106.37元。
年度贡献最高：2021 +4,476.37元；最低：2018 -60,489.28元。

实际公式：
```python
def f(X):
    medium = X['return_20_rank']
    prior = shift(rolling_mean(medium, 5), 5)
    transition = minimum(medium - 0.50, 0.60 - prior) + 0.55 * (medium - prior)
    compression = 0.50 - shift(rolling_mean(X['intraday_range_rank'], 7), 3)
    amount = rolling_mean(X['amount_ratio_5_20'], 3) - 0.52
    relative = rolling_mean(X['cluster_rel_return_rank'], 3) - 0.50
    confirmation = 0.45 * amount + 0.30 * relative + 0.25 * compression
    score = minimum(transition, confirmation + 0.20 * transition)
    return fillna(score, -999.0)
```

### fba28f04e68344ab829c73c76745d6f5

A sudden increase in cluster-relative rank after a quiet stretch gains predictive value when range expands upward and trading amount confirms the move.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 5, "top_k": 5, "volatility_target": 1, "weight_cap": 0.35}`。

净年化-23.58%，相对固定Base差-12.31pp，回撤-85.79%；实仓85.40%，现金14.60%。至少一项摩擦压力年化非正（双成本-37.01%，延迟-26.81%）。未使用V2预算复测，不能宣称通过。

成交3057笔；账本费用42,736.74元，滑点68,498.86元；C2=flagged，C9=observed。
标的贡献最高：600178.SH +6,710.90元；600396.SH +5,917.58元；600668.SH +3,833.60元；最低：600165.SH -11,757.93元；002666.SZ -4,448.86元；002763.SZ -3,925.24元。
年度贡献最高：2021 +11,876.28元；最低：2018 -38,277.58元。

实际公式：
```python
def f(X):
    relative = X['cluster_rel_return_rank']
    jump = relative - shift(rolling_mean(relative, 5), 1)
    prior_range = shift(rolling_mean(X['intraday_range_rank'], 5), 1)
    expansion = X['intraday_range_rank'] - prior_range
    release = 0.45 * (X['return_rank'] - 0.52) + 0.35 * (X['amount_ratio_5_20'] - 0.50) + 0.20 * expansion
    early = 0.60 * jump + 0.40 * (0.52 - prior_range)
    score = minimum(early + 0.25 * release, release + 0.25 * early)
    return fillna(score, -999.0)
```

### 064e2761cb29403ea42f58454613ed0a

An unusually quiet recent range and volatility profile precedes stronger entries when current return, amount and cluster-relative ranks jointly improve the release score.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 5, "top_k": 8, "volatility_target": 1, "weight_cap": 0.35}`。

净年化-23.95%，相对固定Base差-12.68pp，回撤-84.85%；实仓82.48%，现金17.52%。至少一项摩擦压力年化非正（双成本-35.80%，延迟-22.00%）。未使用V2预算复测，不能宣称通过。

成交4757笔；账本费用42,787.33元，滑点63,791.55元；C2=flagged，C9=observed。
标的贡献最高：600178.SH +5,219.59元；600166.SH +3,967.36元；600396.SH +3,808.42元；最低：600165.SH -5,820.12元；600182.SH -3,786.46元；000159.SZ -2,768.61元。
年度贡献最高：2020 +4,337.26元；最低：2018 -29,385.67元。

实际公式：
```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.45 * (X['return_rank'] - 0.53) + 0.30 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    score = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    return fillna(score, -999.0)
```

### 7f9907babb394abe825a40d69e03910b

An unusually quiet recent range and volatility profile precedes stronger entries when current return, amount and cluster-relative ranks jointly improve the release score.

构建：`{"mode": "long_only", "rebalance_step": 5, "top_k": 8, "volatility_target": 1, "weight_cap": 0.35}`。

净年化-23.95%，相对固定Base差-12.68pp，回撤-84.85%；实仓82.48%，现金17.52%。至少一项摩擦压力年化非正（双成本-35.80%，延迟-22.00%）。未使用V2预算复测，不能宣称通过。

成交4757笔；账本费用42,787.33元，滑点63,791.55元；C2=flagged，C9=observed。
标的贡献最高：600178.SH +5,219.59元；600166.SH +3,967.36元；600396.SH +3,808.42元；最低：600165.SH -5,820.12元；600182.SH -3,786.46元；000159.SZ -2,768.61元。
年度贡献最高：2020 +4,337.26元；最低：2018 -29,385.67元。

实际公式：
```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.45 * (X['return_rank'] - 0.53) + 0.30 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    score = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    return fillna(score, -999.0)
```

### a5806d88b3a148e29cf3835174ec4a92

A rising 20-session return rank after a compressed range identifies transition into leadership when supported by current volume and a constructive longer-horizon rank.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 5, "top_k": 8, "volatility_target": 1, "weight_cap": 0.35}`。

净年化-29.92%，相对固定Base差-18.65pp，回撤-91.50%；实仓77.17%，现金22.83%。至少一项摩擦压力年化非正（双成本-35.69%，延迟-31.46%）。未使用V2预算复测，不能宣称通过。

成交4840笔；账本费用36,519.79元，滑点46,628.18元；C2=flagged，C9=observed。
标的贡献最高：600606.SH +2,510.23元；600556.SH +2,509.37元；600178.SH +2,473.52元；最低：002763.SZ -2,541.76元；002681.SZ -2,307.99元；002666.SZ -2,281.41元。
年度贡献最高：2021 +6,736.50元；最低：2018 -49,415.31元。

实际公式：
```python
def f(X):
    medium = X['return_20_rank']
    lift = medium - shift(rolling_mean(medium, 5), 2)
    trend = 0.6 * (medium - 0.50) + 0.4 * (X['return_60_rank'] - 0.45)
    confirm = 0.65 * (X['vol_ratio_5_20'] - 0.50) + 0.35 * (0.53 - shift(rolling_mean(X['intraday_range_rank'], 5), 1))
    score = minimum(lift + 0.35 * trend, confirm + 0.35 * lift)
    return fillna(score, -999.0)
```

### cd1b92665b97437ead2c2f946b0d3aad

A compressed setup that sustains elevated return and participation ranks for several sessions has more durable follow-through when the current volatility-scaled return remains positive.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 5, "top_k": 10, "volatility_target": 1, "weight_cap": 0.2}`。

净年化-31.48%，相对固定Base差-20.21pp，回撤-92.74%；实仓67.06%，现金32.94%。至少一项摩擦压力年化非正（双成本-35.50%，延迟-32.71%）。未使用V2预算复测，不能宣称通过。

成交5250笔；账本费用36,311.83元，滑点39,200.29元；C2=flagged，C9=observed。
标的贡献最高：600178.SH +2,235.31元；600072.SH +1,878.75元；600313.SH +1,784.46元；最低：000524.SZ -2,255.34元；002870.SZ -2,080.30元；600361.SH -1,994.97元。
年度贡献最高：2021 +4,224.38元；最低：2018 -54,578.19元。

实际公式：
```python
def f(X):
    prior_range = shift(rolling_mean(X['intraday_range_rank'], 8), 3)
    impulse = rolling_mean(X['return_rank'], 3) - 0.52
    volume = rolling_mean(X['vol_ratio_5_20'], 3) - 0.50
    signed = X['vol_scaled_return']
    confirm = 0.50 * impulse + 0.30 * volume + 0.20 * (X['return_20_rank'] - 0.50)
    score = minimum(confirm + 0.45 * (0.50 - prior_range), 0.10 * signed)
    return fillna(score, -999.0)
```

## 六个V2真实账户

| trial | 净CAGR | 回撤 | Sharpe | 实仓 | 双成本 | 延迟 |
|---|---:|---:|---:|---:|---:|---:|
| 29a8959d926c427c9ab431b282b150d7 | -5.99% | -43.08% | -0.3604 | 39.34% | -10.33% | -5.04% |
| 319fd19f712a460188dbaf2e27c06eb4 | 0.24% | -22.94% | 0.0765 | 28.55% | -3.32% | 0.02% |
| 617349bb3fbd4e96a9bb0d0964bcef2f | 0.33% | -19.45% | 0.0816 | 18.95% | -1.98% | -0.25% |
| 96242542db9348a28a38edd1ae3c4d62 | -0.67% | -14.29% | -0.0830 | 9.34% | -1.95% | -1.64% |
| b98ee3f413e644919a9af33a4a71aaf0 | 3.76% | -16.56% | 0.3730 | 28.64% | 0.07% | 2.15% |
| e718af41da48449a9ab59786f9225319 | -5.98% | -44.13% | -0.3803 | 43.21% | -10.87% | -5.24% |

## 范围与限制

批内V1 Base摘要完全一致；净年化-11.27%，实仓47.34%、现金52.66%。这是固定流动性账户，不能当作充分投资的指数。
各批C5=558是本批534起点加24次查询，不是全lane累计总数。参数/门控变体不等于独立机制。
`vol_ratio_5_20`是收益波动率比的横截面排名，`amount_ratio_5_20`是成交额比的横截面排名；均在[0,1]，不是原始比值，0.5也不能证明原时间序列比值等于1。
C路未准入按PIT分类剔除货币/纯债ETF的池，仍用原全市场池。C路部分量能解释与实际字段不符；B路原日志保留两项早期解释及纠正。阴性只约束实际测试公式，不证明所有趋势或量能机制无效。
门控开关可能不改变实际目标或汇总表现，不据此计作独立成功。全部历史保持已曝光，没有前瞻确认或实盘替代资格。
