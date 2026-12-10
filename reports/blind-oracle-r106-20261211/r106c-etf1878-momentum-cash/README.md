# r106c-etf1878-momentum-cash：Root 阴性实账复盘

18 个 V1 定义与 6 个精确 V2 重放均完成；V2 为 0/6 通过，无入围，不执行 V3。中央 open 状态保留为无入围档案，不强行解盲或追加预算。

Root 核验 24 个原成功运行、216 条账户角色行、3024 张账表引用，用时 15.01s。角色行包含复用 Base，不代表新计算数或独立策略数。

V1/V2 为 2018–2024 已曝光历史窗口、互不相交的资产半池。账户从100,000元空仓起步；下表为实际扣费净CAGR（252交易日年化），不是相对Base的年化差。日期年化另保留于JSON。只读既有Rust engineering回执，未提交新账户。

[原始审计引用](audit-ref.json) · [完整账户复核NAS引用](account-review-ref.json) · [逐次提案原文](../r106c-etf1878-momentum-cash-proposer-log.md)

最佳V1净年化 2.63%、最大回撤 -58.03%，双成本 -2.95%、延迟 -1.40%；未达25%目标。

| V1 trial | 净CAGR | Base CAGR | 最大回撤 | 双成本 CAGR | 延迟 CAGR | 邻居 CAGR | 实仓 / 现金 | V2 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 07561bf9 | 2.63% | 0.17% | -58.03% | -2.95% | -1.40% | -5.04% | 96.05% / 3.95% | fail / 2.52% |
| 6a6e879f | 2.63% | 0.17% | -58.03% | -2.95% | -1.40% | -5.04% | 96.05% / 3.95% | fail / 2.52% |
| bcf3b452 | 2.52% | 0.17% | -33.99% | -0.31% | 0.45% | -5.04% | 48.14% / 51.86% | fail / 2.52% |
| 5794d742 | 2.33% | 0.17% | -55.09% | -3.04% | 1.85% | -0.58% | 94.83% / 5.17% | fail / -4.32% |
| 6f044077 | 2.33% | 0.17% | -55.09% | -3.04% | 1.85% | -0.58% | 94.83% / 5.17% | fail / -4.32% |
| cbda3d96 | 0.57% | 0.17% | -56.39% | -4.88% | -3.08% | -4.65% | 95.83% / 4.17% | fail / -2.15% |
| 93915c9b | -1.16% | 0.17% | -46.81% | -6.39% | -3.04% | -6.60% | 94.30% / 5.70% | 未提交 |
| ca96cb7a | -3.26% | 0.17% | -24.57% | -5.02% | -1.13% | -9.24% | 99.78% / 0.22% | 未提交 |
| 2df0656b | -3.41% | 0.17% | -49.73% | -13.03% | -0.61% | -9.13% | 96.21% / 3.79% | 未提交 |
| 648c4dd0 | -3.41% | 0.17% | -49.73% | -13.03% | -0.61% | -9.13% | 96.21% / 3.79% | 未提交 |
| f703bd53 | -5.04% | 0.17% | -60.08% | -10.12% | -5.43% | -5.78% | 96.97% / 3.03% | 未提交 |
| 93c4072b | -11.83% | 0.17% | -80.44% | -20.03% | -9.08% | -14.41% | 96.56% / 3.44% | 未提交 |
| a2b38b1f | -13.07% | 0.17% | -79.08% | -17.66% | -13.01% | -8.72% | 96.06% / 3.94% | 未提交 |
| 8f0a3e2d | -15.68% | 0.17% | -76.86% | -23.83% | -8.27% | -9.27% | 97.85% / 2.15% | 未提交 |
| 06e1876a | -15.81% | 0.17% | -75.28% | -24.19% | -12.99% | -13.97% | 95.89% / 4.11% | 未提交 |
| 20b287d5 | -17.25% | 0.17% | -81.80% | -24.57% | -10.43% | -9.93% | 96.39% / 3.61% | 未提交 |
| b6151093 | -17.25% | 0.17% | -81.80% | -24.57% | -10.43% | -9.93% | 96.39% / 3.61% | 未提交 |
| 1678db38 | -18.69% | 0.17% | -76.49% | -26.81% | -7.13% | -6.86% | 94.06% / 5.94% | 未提交 |

## 全部候选经济复盘

逐标的和逐年金额为账本P&L归因，不是独立重算账户。费用为服务账本cost口径，滑点另展示且可能已体现在成交价中，不能重复扣除。C2标记用于解释集中度。

### 07561bf9512440e49fe5b1b9257e6012

Persistent rank leadership rather than a single observation, confirmed by bounded persistent volume, reduces transient winner switching; step 20 is a construction choice within this persistence hypothesis.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化2.63%，相对固定Base差+2.46pp，回撤-58.03%；实仓96.05%，现金3.95%。至少一项摩擦压力年化非正（双成本-2.95%，延迟-1.40%）。精确V2 314f395526cb4b59ba5cc5e751695f69：净年化2.52%、Sharpe 0.2392，threshold fail。

成交152笔；账本费用6,272.04元，滑点52,226.34元；C2=flagged，C9=observed。
标的贡献最高：516150.SH +66,405.19元；515700.SH +48,059.44元；512300.SH +33,113.73元；最低：159930.SZ -45,067.62元；159939.SZ -24,589.96元；512810.SH -24,124.89元。
年度贡献最高：2020 +108,012.95元；最低：2022 -77,634.70元。

实际公式：
```python
def f(X):
    m = 0.65 * rolling_mean(X['return_60_rank'], 10) + 0.35 * rolling_mean(X['return_20_rank'], 5) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### 6a6e879f5fe9431bba80772ffcee71ac

Persistent rank leadership rather than a single observation, confirmed by bounded persistent volume, reduces transient winner switching; step 20 is a construction choice within this persistence hypothesis.

构建：`{"mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化2.63%，相对固定Base差+2.46pp，回撤-58.03%；实仓96.05%，现金3.95%。至少一项摩擦压力年化非正（双成本-2.95%，延迟-1.40%）。精确V2 2e3498af7d8448b68849f930a2b9798e：净年化2.52%、Sharpe 0.2392，threshold fail。

成交152笔；账本费用6,272.04元，滑点52,226.34元；C2=flagged，C9=observed。
标的贡献最高：516150.SH +66,405.19元；515700.SH +48,059.44元；512300.SH +33,113.73元；最低：159930.SZ -45,067.62元；159939.SZ -24,589.96元；512810.SH -24,124.89元。
年度贡献最高：2020 +108,012.95元；最低：2022 -77,634.70元。

实际公式：
```python
def f(X):
    m = 0.65 * rolling_mean(X['return_60_rank'], 10) + 0.35 * rolling_mean(X['return_20_rank'], 5) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### bcf3b452d7f146ad9ed69d17269de2ff

Persistent rank leadership rather than a single observation, confirmed by bounded persistent volume, reduces transient winner switching; step 20 is a construction choice within this persistence hypothesis.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 1, "weight_cap": 0.5}`。

净年化2.52%，相对固定Base差+2.35pp，回撤-33.99%；实仓48.14%，现金51.86%。至少一项摩擦压力年化非正（双成本-0.31%，延迟0.45%）。精确V2 cbf414d7b71b4093917953766ac6bfc1：净年化2.52%、Sharpe 0.2331，threshold fail。

成交156笔；账本费用2,787.67元，滑点23,063.30元；C2=flagged，C9=observed。
标的贡献最高：516150.SH +25,120.19元；515700.SH +18,926.34元；512300.SH +14,527.43元；最低：159930.SZ -17,172.28元；159939.SZ -10,444.65元；512810.SH -8,877.14元。
年度贡献最高：2020 +49,692.94元；最低：2022 -30,183.18元。

实际公式：
```python
def f(X):
    m = 0.65 * rolling_mean(X['return_60_rank'], 10) + 0.35 * rolling_mean(X['return_20_rank'], 5) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### 5794d742792c47d7bb08e2da6171be05

A leader must sustain both medium and shorter-horizon rank strength: the weaker smoothed horizon sets leadership and bounded volume persistence provides confirmation; nonpositive combined evidence leaves cash.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化2.33%，相对固定Base差+2.16pp，回撤-55.09%；实仓94.83%，现金5.17%。至少一项摩擦压力年化非正（双成本-3.04%，延迟1.85%）。精确V2 01dfac88c4ae4c6aabf18f4dbd9eddc6：净年化-4.32%、Sharpe 0.0286，threshold fail。

成交146笔；账本费用4,659.50元，滑点38,789.31元；C2=observed，C9=observed。
标的贡献最高：515700.SH +31,036.89元；516150.SH +27,485.11元；515630.SH +26,852.47元；最低：159805.SZ -18,550.03元；159991.SZ -18,403.91元；159974.SZ -15,408.28元。
年度贡献最高：2021 +34,744.52元；最低：2022 -74,070.17元。

实际公式：
```python
def f(X):
    m = minimum(rolling_mean(X['return_60_rank'], 20), rolling_mean(X['return_20_rank'], 20)) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### 6f04407797af40d3b8d5f7798d15a658

A leader must sustain both medium and shorter-horizon rank strength: the weaker smoothed horizon sets leadership and bounded volume persistence provides confirmation; nonpositive combined evidence leaves cash.

构建：`{"mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化2.33%，相对固定Base差+2.16pp，回撤-55.09%；实仓94.83%，现金5.17%。至少一项摩擦压力年化非正（双成本-3.04%，延迟1.85%）。精确V2 94aaa4b47f7f465a8fb8e4ccf3c8f22e：净年化-4.32%、Sharpe 0.0286，threshold fail。

成交146笔；账本费用4,659.50元，滑点38,789.31元；C2=observed，C9=observed。
标的贡献最高：515700.SH +31,036.89元；516150.SH +27,485.11元；515630.SH +26,852.47元；最低：159805.SZ -18,550.03元；159991.SZ -18,403.91元；159974.SZ -15,408.28元。
年度贡献最高：2021 +34,744.52元；最低：2022 -74,070.17元。

实际公式：
```python
def f(X):
    m = minimum(rolling_mean(X['return_60_rank'], 20), rolling_mean(X['return_20_rank'], 20)) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### cbda3d969df04a5eb88011a3fa18118f

Smoothed price leadership and persistent volume rank the winners only when their own smoothed signed vol_scaled_return is positive; an ineligible asset receives a negative score, creating an economically interpretable cash state without ranking by low volatility.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化0.57%，相对固定Base差+0.40pp，回撤-56.39%；实仓95.83%，现金4.17%。至少一项摩擦压力年化非正（双成本-4.88%，延迟-3.08%）。精确V2 2bf7733bccea44a38c97481052e364b5：净年化-2.15%、Sharpe 0.0946，threshold fail。

成交152笔；账本费用5,448.18元，滑点45,360.84元；C2=flagged，C9=observed。
标的贡献最高：516150.SH +55,760.09元；515700.SH +40,351.13元；512480.SH +27,172.40元；最低：159930.SZ -37,832.29元；159939.SZ -23,104.83元；512810.SH -20,269.85元。
年度贡献最高：2020 +81,137.19元；最低：2022 -65,105.89元。

实际公式：
```python
def f(X):
    m = 0.65 * rolling_mean(X['return_60_rank'], 10) + 0.35 * rolling_mean(X['return_20_rank'], 5) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = where(rolling_mean(X['vol_scaled_return'], 20) > 0.0, m + 0.2 * p, -1.0)
    return fillna(s, -999.0)
```

### 93915c9be50b43a8bcc8ba8e4ec33465

Medium-horizon price leaders with persistent relative volume participation outperform equally strong leaders without participation; rolling volume ratio is bounded so it cannot dominate price leadership.

构建：`{"mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化-1.16%，相对固定Base差-1.33pp，回撤-46.81%；实仓94.30%，现金5.70%。至少一项摩擦压力年化非正（双成本-6.39%，延迟-3.04%）。未使用V2预算复测，不能宣称通过。

成交147笔；账本费用4,875.33元，滑点40,627.43元；C2=flagged，C9=observed。
标的贡献最高：516150.SH +44,055.08元；513050.SH +30,009.53元；512480.SH +22,220.13元；最低：515050.SH -22,482.03元；159945.SZ -20,063.50元；159973.SZ -18,519.95元。
年度贡献最高：2020 +31,345.60元；最低：2022 -34,795.59元。

实际公式：
```python
def f(X):
    m = 0.65 * X['return_60_rank'] + 0.35 * X['return_20_rank'] - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 5) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### ca96cb7a2ad546859eb14ff2bd9b3502

Own-cluster relative leadership adds information to medium-horizon absolute-universe rank leadership; the cluster-relative term is secondary and no anonymous cluster identity is selected.

构建：`{"mode": "long_only", "rebalance_step": 10, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化-3.26%，相对固定Base差-3.42pp，回撤-24.57%；实仓99.78%，现金0.22%。至少一项摩擦压力年化非正（双成本-5.02%，延迟-1.13%）。未使用V2预算复测，不能宣称通过。

成交273笔；账本费用1,766.72元，滑点4,870.46元；C2=flagged，C9=observed。
标的贡献最高：512010.SH +10,079.51元；159941.SZ +5,473.17元；159916.SZ +1,817.86元；最低：159933.SZ -8,025.93元；512600.SH -7,977.93元；511680.SH -5,843.49元。
年度贡献最高：2024 -155.30元；最低：2018 -17,718.30元。

实际公式：
```python
def f(X):
    s = 0.5 * X['return_60_rank'] + 0.3 * X['return_20_rank'] + 0.2 * X['cluster_rel_return_rank'] - 0.5
    return fillna(s, -999.0)
```

### 2df0656bb13f469d8d8dbbf02012afdf

Medium-horizon price leaders with persistent relative volume participation outperform equally strong leaders without participation; rolling volume ratio is bounded so it cannot dominate price leadership.

构建：`{"mode": "long_only", "rebalance_step": 10, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化-3.41%，相对固定Base差-3.57pp，回撤-49.73%；实仓96.21%，现金3.79%。至少一项摩擦压力年化非正（双成本-13.03%，延迟-0.61%）。未使用V2预算复测，不能宣称通过。

成交286笔；账本费用6,326.50元，滑点52,680.84元；C2=flagged，C9=observed。
标的贡献最高：513050.SH +22,532.23元；516150.SH +19,637.30元；513090.SH +15,766.01元；最低：515050.SH -17,169.77元；512660.SH -14,816.14元；512600.SH -12,365.59元。
年度贡献最高：2023 +14,757.31元；最低：2018 -31,227.82元。

实际公式：
```python
def f(X):
    m = 0.65 * X['return_60_rank'] + 0.35 * X['return_20_rank'] - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 5) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### 648c4dd0e1c94c34aa5f27f1dbca8980

Medium-horizon price leaders with persistent relative volume participation outperform equally strong leaders without participation; rolling volume ratio is bounded so it cannot dominate price leadership.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化-3.41%，相对固定Base差-3.57pp，回撤-49.73%；实仓96.21%，现金3.79%。至少一项摩擦压力年化非正（双成本-13.03%，延迟-0.61%）。未使用V2预算复测，不能宣称通过。

成交286笔；账本费用6,326.50元，滑点52,680.84元；C2=flagged，C9=observed。
标的贡献最高：513050.SH +22,532.23元；516150.SH +19,637.30元；513090.SH +15,766.01元；最低：515050.SH -17,169.77元；512660.SH -14,816.14元；512600.SH -12,365.59元。
年度贡献最高：2023 +14,757.31元；最低：2018 -31,227.82元。

实际公式：
```python
def f(X):
    m = 0.65 * X['return_60_rank'] + 0.35 * X['return_20_rank'] - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 5) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### f703bd53f57348c4b897bd8fc672f882

Persistent rank leadership rather than a single observation, confirmed by bounded persistent volume, reduces transient winner switching; step 20 is a construction choice within this persistence hypothesis.

构建：`{"mode": "long_only", "rebalance_step": 20, "top_k": 2, "volatility_target": 1, "weight_cap": 0.5}`。

净年化-5.04%，相对固定Base差-5.21pp，回撤-60.08%；实仓96.97%，现金3.03%。至少一项摩擦压力年化非正（双成本-10.12%，延迟-5.43%）。未使用V2预算复测，不能宣称通过。

成交307笔；账本费用4,555.37元，滑点37,714.07元；C2=flagged，C9=observed。
标的贡献最高：515700.SH +36,235.86元；516150.SH +23,354.79元；512300.SH +13,900.97元；最低：159930.SZ -17,931.09元；512810.SH -15,057.47元；159945.SZ -13,079.93元。
年度贡献最高：2020 +44,115.34元；最低：2022 -40,545.09元。

实际公式：
```python
def f(X):
    m = 0.65 * rolling_mean(X['return_60_rank'], 10) + 0.35 * rolling_mean(X['return_20_rank'], 5) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### 93c4072b6d1c4dacbcce2f05480923f8

Recent price leaders confirmed by persistent traded-amount expansion have stronger continuation; amount participation contributes a bounded secondary term and the explicit zero keeps weak combined scores distinguishable.

构建：`{"mode": "long_only", "rebalance_step": 10, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化-11.83%，相对固定Base差-12.00pp，回撤-80.44%；实仓96.56%，现金3.44%。至少一项摩擦压力年化非正（双成本-20.03%，延迟-9.08%）。未使用V2预算复测，不能宣称通过。

成交268笔；账本费用5,130.89元，滑点42,644.82元；C2=flagged，C9=observed。
标的贡献最高：159937.SZ +11,858.77元；513050.SH +11,242.74元；513750.SH +10,045.12元；最低：159930.SZ -14,929.50元；515050.SH -12,472.27元；512710.SH -10,655.11元。
年度贡献最高：2024 +10,345.86元；最低：2020 -21,840.32元。

实际公式：
```python
def f(X):
    m = 0.4 * X['return_60_rank'] + 0.6 * X['return_20_rank'] - 0.5
    p = minimum(maximum(rolling_mean(X['amount_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = m + 0.25 * p
    return fillna(s, -999.0)
```

### a2b38b1f53374ebd86de9e7e85815b4e

Persistent long-horizon leadership with volume confirmation can survive a modest short-horizon pullback; a small negative return_rank term avoids buying an immediate jump while long-horizon leadership remains dominant.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化-13.07%，相对固定Base差-13.24pp，回撤-79.08%；实仓96.06%，现金3.94%。至少一项摩擦压力年化非正（双成本-17.66%，延迟-13.01%）。未使用V2预算复测，不能宣称通过。

成交148笔；账本费用3,721.73元，滑点30,973.95元；C2=flagged，C9=observed。
标的贡献最高：512570.SH +22,854.97元；159824.SZ +22,221.26元；159981.SZ +17,384.97元；最低：159991.SZ -15,953.83元；159766.SZ -12,822.07元；512600.SH -11,946.93元。
年度贡献最高：2021 +34,777.51元；最低：2023 -38,812.78元。

实际公式：
```python
def f(X):
    m = rolling_mean(X['return_60_rank'], 20) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    r = X['return_rank'] - 0.5
    s = m + 0.2 * p - 0.1 * r
    return fillna(s, -999.0)
```

### 8f0a3e2d62344556bb22aa07df81ea22

Price leaders that persistently close near the upper end of their observed range continue more strongly; smoothed close position confirms momentum without a volatility-rank preference.

构建：`{"mode": "long_only", "rebalance_step": 10, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化-15.68%，相对固定Base差-15.85pp，回撤-76.86%；实仓97.85%，现金2.15%。至少一项摩擦压力年化非正（双成本-23.83%，延迟-8.27%）。未使用V2预算复测，不能宣称通过。

成交275笔；账本费用3,670.02元，滑点30,583.09元；C2=flagged，C9=observed。
标的贡献最高：159928.SZ +14,658.56元；513050.SH +10,135.86元；516100.SH +7,305.44元；最低：510680.SH -26,777.88元；159930.SZ -14,065.31元；512480.SH -12,497.46元。
年度贡献最高：2019 +10,341.02元；最低：2018 -38,679.74元。

实际公式：
```python
def f(X):
    m = 0.6 * X['return_60_rank'] + 0.4 * X['return_20_rank'] - 0.5
    p = rolling_mean(X['close_pos_in_range'], 5) - 0.5
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### 06e1876a4afe41008a69333e9c8f3676

Both volume and traded-amount persistence must confirm price leadership; taking the smaller bounded participation signal avoids rewarding an isolated participation spike and preserves an explicit combined-score zero.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化-15.81%，相对固定Base差-15.97pp，回撤-75.28%；实仓95.89%，现金4.11%。至少一项摩擦压力年化非正（双成本-24.19%，延迟-12.99%）。未使用V2预算复测，不能宣称通过。

成交286笔；账本费用5,247.14元，滑点43,686.13元；C2=flagged，C9=observed。
标的贡献最高：159928.SZ +20,018.17元；513050.SH +13,910.29元；517500.SH +8,997.90元；最低：515050.SH -20,597.55元；512600.SH -13,717.14元；512660.SH -11,632.52元。
年度贡献最高：2024 +292.23元；最低：2020 -28,331.86元。

实际公式：
```python
def f(X):
    m = 0.65 * X['return_60_rank'] + 0.35 * X['return_20_rank'] - 0.5
    v = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 5) - 1.0, -0.5), 0.5)
    a = minimum(maximum(rolling_mean(X['amount_ratio_5_20'], 5) - 1.0, -0.5), 0.5)
    s = m + 0.3 * minimum(v, a)
    return fillna(s, -999.0)
```

### 20b287d57b334223bf749b0461b4e693

Persistent medium-horizon price leadership: 65% return_60_rank plus 35% return_20_rank; score zero is an explicit numerical rank threshold of 0.5, not a claim about calibrated percentiles.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化-17.25%，相对固定Base差-17.41pp，回撤-81.80%；实仓96.39%，现金3.61%。至少一项摩擦压力年化非正（双成本-24.57%，延迟-10.43%）。未使用V2预算复测，不能宣称通过。

成交260笔；账本费用4,052.03元，滑点33,620.02元；C2=flagged，C9=observed。
标的贡献最高：512760.SH +20,265.89元；159928.SZ +13,366.38元；515700.SH +11,853.25元；最低：510680.SH -37,667.55元；512480.SH -18,396.03元；512600.SH -18,348.69元。
年度贡献最高：2019 +5,855.45元；最低：2018 -27,343.87元。

实际公式：
```python
def f(X):
    s = 0.65 * X['return_60_rank'] + 0.35 * X['return_20_rank'] - 0.5
    return fillna(s, -999.0)
```

### b6151093e3ce463fa320b7bd9d678620

Persistent medium-horizon price leadership: 65% return_60_rank plus 35% return_20_rank; score zero is an explicit numerical rank threshold of 0.5, not a claim about calibrated percentiles.

构建：`{"mode": "long_only", "rebalance_step": 10, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化-17.25%，相对固定Base差-17.41pp，回撤-81.80%；实仓96.39%，现金3.61%。至少一项摩擦压力年化非正（双成本-24.57%，延迟-10.43%）。未使用V2预算复测，不能宣称通过。

成交260笔；账本费用4,052.03元，滑点33,620.02元；C2=flagged，C9=observed。
标的贡献最高：512760.SH +20,265.89元；159928.SZ +13,366.38元；515700.SH +11,853.25元；最低：510680.SH -37,667.55元；512480.SH -18,396.03元；512600.SH -18,348.69元。
年度贡献最高：2019 +5,855.45元；最低：2018 -27,343.87元。

实际公式：
```python
def f(X):
    s = 0.65 * X['return_60_rank'] + 0.35 * X['return_20_rank'] - 0.5
    return fillna(s, -999.0)
```

### 1678db386d6f41c489b94c534270e15d

Positive signed vol_scaled_return defines economic eligibility while medium-horizon rank leadership scales conviction; the signed return zero determines the cash threshold and no volatility_rank penalty is used.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

净年化-18.69%，相对固定Base差-18.86pp，回撤-76.49%；实仓94.06%，现金5.94%。至少一项摩擦压力年化非正（双成本-26.81%，延迟-7.13%）。未使用V2预算复测，不能宣称通过。

成交315笔；账本费用4,211.01元，滑点35,056.45元；C2=flagged，C9=observed。
标的贡献最高：159916.SZ +12,314.66元；513050.SH +8,344.89元；512010.SH +6,274.25元；最低：510680.SH -24,457.13元；159941.SZ -16,626.85元；159945.SZ -10,777.51元。
年度贡献最高：2019 +6,426.25元；最低：2020 -37,285.22元。

实际公式：
```python
def f(X):
    p = 0.5 + 0.3 * X['return_60_rank'] + 0.2 * X['return_20_rank']
    s = rolling_mean(X['vol_scaled_return'], 5) * p
    return fillna(s, -999.0)
```

## 六个V2真实账户

| trial | 净CAGR | 回撤 | Sharpe | 实仓 | 双成本 | 延迟 |
|---|---:|---:|---:|---:|---:|---:|
| 01dfac88c4ae4c6aabf18f4dbd9eddc6 | -4.32% | -70.50% | 0.0286 | 98.28% | -9.64% | -4.65% |
| 2bf7733bccea44a38c97481052e364b5 | -2.15% | -62.51% | 0.0946 | 98.11% | -7.65% | 0.25% |
| 2e3498af7d8448b68849f930a2b9798e | 2.52% | -62.52% | 0.2392 | 98.21% | -3.20% | 4.01% |
| 314f395526cb4b59ba5cc5e751695f69 | 2.52% | -62.52% | 0.2392 | 98.21% | -3.20% | 4.01% |
| 94aaa4b47f7f465a8fb8e4ccf3c8f22e | -4.32% | -70.50% | 0.0286 | 98.28% | -9.64% | -4.65% |
| cbf414d7b71b4093917953766ac6bfc1 | 2.52% | -37.09% | 0.2331 | 49.12% | -0.39% | 3.12% |

## 范围与限制

批内V1 Base摘要完全一致；净年化0.17%，实仓78.58%、现金21.42%。这是固定流动性账户，不能当作充分投资的指数。
各批C5=558是本批534起点加24次查询，不是全lane累计总数。参数/门控变体不等于独立机制。
`vol_ratio_5_20`是收益波动率比的横截面排名，`amount_ratio_5_20`是成交额比的横截面排名；均在[0,1]，不是原始比值，0.5也不能证明原时间序列比值等于1。
C路未准入按PIT分类剔除货币/纯债ETF的池，仍用原全市场池。C路部分量能解释与实际字段不符；B路原日志保留两项早期解释及纠正。阴性只约束实际测试公式，不证明所有趋势或量能机制无效。
门控开关可能不改变实际目标或汇总表现，不据此计作独立成功。全部历史保持已曝光，没有前瞻确认或实盘替代资格。
