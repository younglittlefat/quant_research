# r106a-main-steady-cash：Root 阴性实账复盘

18 个 V1 定义与 6 个精确 V2 重放均完成；V2 为 0/6 通过，无入围，不执行 V3。中央 open 状态保留为无入围档案，不强行解盲或追加预算。

Root 核验 24 个原成功运行、180 条账户角色行、1440 张账表引用，用时 23.96s。角色行包含复用 Base，不代表新计算数或独立策略数。

V1/V2 为 2018–2024 已曝光历史窗口、互不相交的资产半池。账户从100,000元空仓起步；下表为实际扣费净CAGR（252交易日年化），不是相对Base的年化差。日期年化另保留于JSON。只读既有Rust engineering回执，未提交新账户。

[原始审计引用](audit-ref.json) · [完整账户复核NAS引用](account-review-ref.json) · [逐次提案原文](../r106a-main-steady-cash-proposer-log.md)

最佳V1净年化 9.17%、最大回撤 -20.59%，双成本 7.05%、延迟 14.26%；未达25%目标。

| V1 trial | 净CAGR | Base CAGR | 最大回撤 | 双成本 CAGR | 延迟 CAGR | 邻居 CAGR | 实仓 / 现金 | V2 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 3f084300 | 9.17% | -16.01% | -20.59% | 7.05% | 14.26% | 9.73% | 37.51% / 62.49% | fail / -9.42% |
| 0fb1f59a | 7.53% | -16.01% | -26.28% | 4.91% | 11.92% | 3.10% | 37.86% / 62.14% | fail / -9.50% |
| e0f994f3 | 6.48% | -16.01% | -26.18% | 4.42% | 10.99% | 4.38% | 37.84% / 62.16% | fail / -9.52% |
| f3177dec | 6.48% | -16.01% | -26.18% | 4.42% | 10.99% | 4.38% | 37.84% / 62.16% | fail / -9.52% |
| 66da5f90 | 3.66% | -16.01% | -29.71% | 1.72% | 8.54% | 3.32% | 36.95% / 63.05% | fail / -9.94% |
| 584f9b5e | -3.76% | -16.01% | -54.90% | -7.38% | -2.20% | -1.99% | 82.48% / 17.52% | 未提交 |
| 2af6e2d4 | -5.17% | -16.01% | -52.12% | -8.52% | -3.91% | -7.24% | 37.57% / 62.43% | 未提交 |
| 5d6871db | -5.17% | -16.01% | -52.12% | -8.52% | -3.91% | -7.24% | 37.57% / 62.43% | 未提交 |
| 3ee6fa11 | -5.93% | -16.01% | -64.18% | -9.87% | -3.30% | -7.20% | 82.84% / 17.16% | 未提交 |
| eb262716 | -5.93% | -16.01% | -64.18% | -9.87% | -3.30% | -7.20% | 82.84% / 17.16% | fail / -10.61% |
| d6e26fac | -6.62% | -16.01% | -57.52% | -11.00% | -4.52% | -4.42% | 86.77% / 13.23% | 未提交 |
| f5cc026e | -7.28% | -16.01% | -53.69% | -9.14% | -5.12% | -7.77% | 25.33% / 74.67% | 未提交 |
| e36f5e29 | -9.02% | -16.01% | -68.50% | -12.96% | -5.74% | -7.58% | 86.04% / 13.96% | 未提交 |
| b7a1193e | -9.91% | -16.01% | -72.36% | -16.68% | -8.92% | -12.94% | 83.11% / 16.89% | 未提交 |
| 83082643 | -12.02% | -16.01% | -83.68% | -15.93% | -12.24% | -11.00% | 80.09% / 19.91% | 未提交 |
| 30adb4d8 | -13.52% | -16.01% | -82.30% | -16.39% | -16.26% | -14.30% | 81.64% / 18.37% | 未提交 |
| 582e438d | -14.76% | -16.01% | -72.90% | -18.76% | -13.43% | -14.46% | 82.72% / 17.28% | 未提交 |
| ae81e653 | -14.84% | -16.01% | -72.74% | -16.50% | -11.63% | -14.36% | 79.50% / 20.50% | 未提交 |

## 全部候选经济复盘

逐标的和逐年金额为账本P&L归因，不是独立重算账户。费用为服务账本cost口径，滑点另展示且可能已体现在成交价中，不能重复扣除。C2标记用于解释集中度。

### 3f0843005b3346bd87c05128b06663ee

Joint variant of directional path efficiency and broad participation: take the weakest 20/60-window signed net-to-absolute volatility-scaled movement ratio, scale by slow cluster strength and low crowding, and require both slow rank leadership and above-neutral smoothed breadth. This tests whether path efficiency improves the successful joint directional/breadth mechanism.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 8, "volatility_target": 1, "weight_cap": 0.2}`。

净年化9.17%，相对固定Base差+25.18pp，回撤-20.59%；实仓37.51%，现金62.49%。双成本及延迟均保持正年化（双成本7.05%，延迟14.26%）。精确V2 d2b99f9b9e1c44f29aa54be3b738f1f7：净年化-9.42%、Sharpe -0.4856，threshold fail。

成交504笔；账本费用13,434.04元，滑点22,078.49元；C2=observed，C9=observed。
标的贡献最高：002291.SZ +18,156.91元；000818.SZ +11,450.80元；002868.SZ +9,980.39元；最低：002096.SZ -8,986.55元；000537.SZ -6,981.28元；000753.SZ -5,518.58元。
年度贡献最高：2019 +37,220.60元；最低：2023 -13,806.50元。

实际公式：
```python
def f(X):
    v = X['vol_scaled_return']
    a = rolling_mean(v,20) / (0.01 + rolling_mean(abs(v),20))
    b = rolling_mean(v,60) / (0.01 + rolling_mean(abs(v),60))
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    m = rolling_mean(X['breadth_percentile'],20)
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    p = where(r > 0.5,d,-1.0)
    s = where(m > 0.5,p,-1.0)
    return fillna(s,-999.0)
```

### 0fb1f59aafb84431ab85a257655974a8

Strict cluster-confirmation variant of joint directional persistence and broad participation: in addition to medium/long rank leadership and positive breadth, require slow cluster-relative leadership above neutral. This tests whether within-cluster agreement provides incremental protection beyond its continuous score scaling.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 8, "volatility_target": 1, "weight_cap": 0.2}`。

净年化7.53%，相对固定Base差+23.55pp，回撤-26.28%；实仓37.86%，现金62.14%。双成本及延迟均保持正年化（双成本4.91%，延迟11.92%）。精确V2 0e0f750592ba4dcb89b6b88533653a4b：净年化-9.50%、Sharpe -0.4447，threshold fail。

成交514笔；账本费用12,966.77元，滑点21,346.61元；C2=flagged，C9=observed。
标的贡献最高：002201.SZ +24,676.24元；002291.SZ +17,107.61元；000818.SZ +16,288.03元；最低：002096.SZ -8,986.55元；000537.SZ -6,981.28元；002470.SZ -6,086.12元。
年度贡献最高：2019 +58,505.88元；最低：2023 -11,695.75元。

实际公式：
```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    m = rolling_mean(X['breadth_percentile'],20)
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    p = where(r > 0.5,d,-1.0)
    q = where(c > 0.5,p,-1.0)
    s = where(m > 0.5,q,-1.0)
    return fillna(s,-999.0)
```

### e0f994f38fe44e29b0650dc9bf608949

Joint variant of directional persistence and broad participation: rank by the weakest 20/60-window volatility-scaled drift scaled by slow cluster leadership and low crowding, require slow medium/long rank leadership, and accept it only under positive smoothed market breadth. This combines two economically distinct cash conditions without adding offsets.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 8, "volatility_target": 1, "weight_cap": 0.2}`。

净年化6.48%，相对固定Base差+22.49pp，回撤-26.18%；实仓37.84%，现金62.16%。双成本及延迟均保持正年化（双成本4.42%，延迟10.99%）。精确V2 6b259b4725cd4c88b864899ecefcd734：净年化-9.52%、Sharpe -0.4529，threshold fail。

成交513笔；账本费用12,569.08元，滑点20,638.31元；C2=flagged，C9=observed。
标的贡献最高：002201.SZ +23,132.89元；002291.SZ +15,594.54元；000818.SZ +15,015.71元；最低：002096.SZ -8,295.28元；000537.SZ -6,981.28元；002429.SZ -5,607.27元。
年度贡献最高：2019 +50,115.17元；最低：2023 -11,400.18元。

实际公式：
```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    m = rolling_mean(X['breadth_percentile'],20)
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    p = where(r > 0.5,d,-1.0)
    s = where(m > 0.5,p,-1.0)
    return fillna(s,-999.0)
```

### f3177decb6644c36944017636ef7ba29

Joint variant of directional persistence and broad participation: rank by the weakest 20/60-window volatility-scaled drift scaled by slow cluster leadership and low crowding, require slow medium/long rank leadership, and accept it only under positive smoothed market breadth. This combines two economically distinct cash conditions without adding offsets.

构建：`{"mode": "long_only", "rebalance_step": 20, "top_k": 8, "volatility_target": 1, "weight_cap": 0.2}`。

净年化6.48%，相对固定Base差+22.49pp，回撤-26.18%；实仓37.84%，现金62.16%。双成本及延迟均保持正年化（双成本4.42%，延迟10.99%）。精确V2 226bcfbf751242e5984a24f6fdb3bed0：净年化-9.52%、Sharpe -0.4529，threshold fail。

成交513笔；账本费用12,569.08元，滑点20,638.31元；C2=flagged，C9=observed。
标的贡献最高：002201.SZ +23,132.89元；002291.SZ +15,594.54元；000818.SZ +15,015.71元；最低：002096.SZ -8,295.28元；000537.SZ -6,981.28元；002429.SZ -5,607.27元。
年度贡献最高：2019 +50,115.17元；最低：2023 -11,400.18元。

实际公式：
```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    m = rolling_mean(X['breadth_percentile'],20)
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    p = where(r > 0.5,d,-1.0)
    s = where(m > 0.5,p,-1.0)
    return fillna(s,-999.0)
```

### 66da5f90bf5243a9950663135a418d0a

Joint variant of directional persistence and broad participation: rank by the weakest 20/60-window volatility-scaled drift scaled by slow cluster leadership and low crowding, require slow medium/long rank leadership, and accept it only under positive smoothed market breadth. This combines two economically distinct cash conditions without adding offsets.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 10, "volatility_target": 1, "weight_cap": 0.2}`。

净年化3.66%，相对固定Base差+19.67pp，回撤-29.71%；实仓36.95%，现金63.05%。双成本及延迟均保持正年化（双成本1.72%，延迟8.54%）。精确V2 492ea603d9f04446b54dc2747e603d03：净年化-9.94%、Sharpe -0.5230，threshold fail。

成交637笔；账本费用11,000.04元，滑点18,038.29元；C2=flagged，C9=observed。
标的贡献最高：002201.SZ +16,825.50元；002291.SZ +11,909.43元；000818.SZ +10,543.75元；最低：002096.SZ -6,221.46元；002429.SZ -4,205.45元；000537.SZ -3,989.30元。
年度贡献最高：2019 +41,953.83元；最低：2022 -9,249.48元。

实际公式：
```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    m = rolling_mean(X['breadth_percentile'],20)
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    p = where(r > 0.5,d,-1.0)
    s = where(m > 0.5,p,-1.0)
    return fillna(s,-999.0)
```

### 584f9b5e490d446e9236959de1a1dd8f

Directional efficiency of persistent leadership: normalize 20/60-window net volatility-scaled direction by absolute movement over the same windows, take the weaker horizon, then scale by slow cluster agreement and low crowding while requiring medium/long rank leadership. This tests persistent direction per unit path travel rather than raw drift amplitude.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 8, "volatility_target": 1, "weight_cap": 0.2}`。

净年化-3.76%，相对固定Base差+12.25pp，回撤-54.90%；实仓82.48%，现金17.52%。至少一项摩擦压力年化非正（双成本-7.38%，延迟-2.20%）。未使用V2预算复测，不能宣称通过。

成交1094笔；账本费用17,207.68元，滑点28,077.15元；C2=flagged，C9=observed。
标的贡献最高：002291.SZ +11,173.90元；000818.SZ +7,633.87元；002487.SZ +6,967.00元；最低：000611.SZ -8,705.45元；002037.SZ -5,567.34元；002496.SZ -5,158.55元。
年度贡献最高：2021 +38,339.45元；最低：2022 -33,631.01元。

实际公式：
```python
def f(X):
    v = X['vol_scaled_return']
    a = rolling_mean(v,20) / (0.01 + rolling_mean(abs(v),20))
    b = rolling_mean(v,60) / (0.01 + rolling_mean(abs(v),60))
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    s = where(r > 0.5,d,-1.0)
    return fillna(s,-999.0)
```

### 2af6e2d420c44bef95ddf90585a29b46

Participation-dependent steady leadership: invest only when smoothed market breadth is above its neutral percentile and slow medium/long-horizon leadership agrees with cluster-relative strength. The cash decision tests whether broad participation makes sustained leadership economically investable.

构建：`{"mode": "long_only", "rebalance_step": 20, "top_k": 8, "volatility_target": 1, "weight_cap": 0.2}`。

净年化-5.17%，相对固定Base差+10.84pp，回撤-52.12%；实仓37.57%，现金62.43%。至少一项摩擦压力年化非正（双成本-8.52%，延迟-3.91%）。未使用V2预算复测，不能宣称通过。

成交574笔；账本费用9,022.61元，滑点14,746.26元；C2=flagged，C9=observed。
标的贡献最高：002157.SZ +14,936.28元；000818.SZ +11,816.06元；600975.SH +9,086.63元；最低：002827.SZ -5,521.46元；002708.SZ -4,338.09元；000537.SZ -3,989.30元。
年度贡献最高：2019 +19,813.77元；最低：2022 -26,568.70元。

实际公式：
```python
def f(X):
    a = rolling_mean(X['return_20_rank'],10)
    b = rolling_mean(X['return_60_rank'],20)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    m = rolling_mean(X['breadth_percentile'],20)
    r = minimum(a,b) - 0.5 + 0.2 * (c - 0.5) - 0.15 * maximum(t - 0.5,0.0)
    s = where(m > 0.5,r,-1.0)
    return fillna(s,-999.0)
```

### 5d6871db86ac4fe5b1ca1ff97272b2ec

Participation-dependent steady leadership: invest only when smoothed market breadth is above its neutral percentile and slow medium/long-horizon leadership agrees with cluster-relative strength. The cash decision tests whether broad participation makes sustained leadership economically investable.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 8, "volatility_target": 1, "weight_cap": 0.2}`。

净年化-5.17%，相对固定Base差+10.84pp，回撤-52.12%；实仓37.57%，现金62.43%。至少一项摩擦压力年化非正（双成本-8.52%，延迟-3.91%）。未使用V2预算复测，不能宣称通过。

成交574笔；账本费用9,022.61元，滑点14,746.26元；C2=flagged，C9=observed。
标的贡献最高：002157.SZ +14,936.28元；000818.SZ +11,816.06元；600975.SH +9,086.63元；最低：002827.SZ -5,521.46元；002708.SZ -4,338.09元；000537.SZ -3,989.30元。
年度贡献最高：2019 +19,813.77元；最低：2022 -26,568.70元。

实际公式：
```python
def f(X):
    a = rolling_mean(X['return_20_rank'],10)
    b = rolling_mean(X['return_60_rank'],20)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    m = rolling_mean(X['breadth_percentile'],20)
    r = minimum(a,b) - 0.5 + 0.2 * (c - 0.5) - 0.15 * maximum(t - 0.5,0.0)
    s = where(m > 0.5,r,-1.0)
    return fillna(s,-999.0)
```

### 3ee6fa116a924cf08f85265007a08ffb

Persistent volatility-scaled direction: the weakest 20/60-window average volatility-scaled return supplies an economically directional zero, with cluster agreement and low crowding scaling its strength; slow rank leadership must also exceed neutral. This distinguishes positive directional persistence from merely winning relative ranks in falling markets.

构建：`{"mode": "long_only", "rebalance_step": 20, "top_k": 8, "volatility_target": 1, "weight_cap": 0.2}`。

净年化-5.93%，相对固定Base差+10.08pp，回撤-64.18%；实仓82.84%，现金17.16%。至少一项摩擦压力年化非正（双成本-9.87%，延迟-3.30%）。未使用V2预算复测，不能宣称通过。

成交1117笔；账本费用18,517.10元，滑点29,799.97元；C2=flagged，C9=observed。
标的贡献最高：002201.SZ +17,244.83元；002291.SZ +12,292.36元；000818.SZ +11,816.06元；最低：000611.SZ -9,462.01元；600527.SH -5,572.80元；002096.SZ -5,530.19元。
年度贡献最高：2021 +38,771.47元；最低：2022 -41,051.73元。

实际公式：
```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    s = where(r > 0.5,d,-1.0)
    return fillna(s,-999.0)
```

### eb262716e2e845128784377356c3ff32

Persistent volatility-scaled direction: the weakest 20/60-window average volatility-scaled return supplies an economically directional zero, with cluster agreement and low crowding scaling its strength; slow rank leadership must also exceed neutral. This distinguishes positive directional persistence from merely winning relative ranks in falling markets.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 8, "volatility_target": 1, "weight_cap": 0.2}`。

净年化-5.93%，相对固定Base差+10.08pp，回撤-64.18%；实仓82.84%，现金17.16%。至少一项摩擦压力年化非正（双成本-9.87%，延迟-3.30%）。精确V2 11faa851450b496ba82a60f1f0374de9：净年化-10.61%、Sharpe -0.2874，threshold fail。

成交1117笔；账本费用18,517.10元，滑点29,799.97元；C2=flagged，C9=observed。
标的贡献最高：002201.SZ +17,244.83元；002291.SZ +12,292.36元；000818.SZ +11,816.06元；最低：000611.SZ -9,462.01元；600527.SH -5,572.80元；002096.SZ -5,530.19元。
年度贡献最高：2021 +38,771.47元；最低：2022 -41,051.73元。

实际公式：
```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    s = where(r > 0.5,d,-1.0)
    return fillna(s,-999.0)
```

### d6e26faceb6e49bab5175d2daf99522d

Directional efficiency of persistent leadership: normalize 20/60-window net volatility-scaled direction by absolute movement over the same windows, take the weaker horizon, then scale by slow cluster agreement and low crowding while requiring medium/long rank leadership. This tests persistent direction per unit path travel rather than raw drift amplitude.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 5, "volatility_target": 1, "weight_cap": 0.2}`。

净年化-6.62%，相对固定Base差+9.40pp，回撤-57.52%；实仓86.77%，现金13.23%。至少一项摩擦压力年化非正（双成本-11.00%，延迟-4.52%）。未使用V2预算复测，不能宣称通过。

成交704笔；账本费用16,408.23元，滑点26,554.04元；C2=flagged，C9=observed。
标的贡献最高：002487.SZ +12,192.25元；002700.SZ +10,414.28元；002868.SZ +8,223.23元；最低：000611.SZ -14,001.40元；002691.SZ -8,458.98元；000056.SZ -7,637.28元。
年度贡献最高：2021 +51,441.50元；最低：2022 -32,991.48元。

实际公式：
```python
def f(X):
    v = X['vol_scaled_return']
    a = rolling_mean(v,20) / (0.01 + rolling_mean(abs(v),20))
    b = rolling_mean(v,60) / (0.01 + rolling_mean(abs(v),60))
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    s = where(r > 0.5,d,-1.0)
    return fillna(s,-999.0)
```

### f5cc026e35fa4b23aebe446576aff8a5

Variant of participation-dependent leadership: require smoothed breadth above neutral both now and ten observations earlier before accepting slow medium/long leader scores with cluster confirmation and a crowding penalty. This tests sustained market participation and does not introduce breakout timing.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 8, "volatility_target": 1, "weight_cap": 0.2}`。

净年化-7.28%，相对固定Base差+8.73pp，回撤-53.69%；实仓25.33%，现金74.67%。至少一项摩擦压力年化非正（双成本-9.14%，延迟-5.12%）。未使用V2预算复测，不能宣称通过。

成交385笔；账本费用6,034.37元，滑点9,907.04元；C2=flagged，C9=observed。
标的贡献最高：000818.SZ +10,216.24元；600211.SH +8,264.02元；600975.SH +8,130.14元；最低：002827.SZ -5,521.46元；000537.SZ -3,989.30元；000683.SZ -3,620.47元。
年度贡献最高：2020 +22,074.21元；最低：2021 -30,287.85元。

实际公式：
```python
def f(X):
    a = rolling_mean(X['return_20_rank'],10)
    b = rolling_mean(X['return_60_rank'],20)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    m = rolling_mean(X['breadth_percentile'],20)
    p = minimum(m,shift(m,10))
    r = minimum(a,b) - 0.5 + 0.2 * (c - 0.5) - 0.15 * maximum(t - 0.5,0.0)
    s = where(p > 0.5,r,-1.0)
    return fillna(s,-999.0)
```

### e36f5e298baf4b93bfc49bf40382cf30

Persistent volatility-scaled direction: the weakest 20/60-window average volatility-scaled return supplies an economically directional zero, with cluster agreement and low crowding scaling its strength; slow rank leadership must also exceed neutral. This distinguishes positive directional persistence from merely winning relative ranks in falling markets.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 5, "volatility_target": 1, "weight_cap": 0.2}`。

净年化-9.02%，相对固定Base差+6.99pp，回撤-68.50%；实仓86.04%，现金13.96%。至少一项摩擦压力年化非正（双成本-12.96%，延迟-5.74%）。未使用V2预算复测，不能宣称通过。

成交716笔；账本费用15,932.86元，滑点25,883.68元；C2=flagged，C9=observed。
标的贡献最高：002291.SZ +15,380.73元；002487.SZ +12,192.25元；603229.SH +8,991.55元；最低：000611.SZ -14,001.40元；002691.SZ -8,458.98元；603200.SH -8,320.95元。
年度贡献最高：2021 +43,267.91元；最低：2022 -45,592.11元。

实际公式：
```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    s = where(r > 0.5,d,-1.0)
    return fillna(s,-999.0)
```

### b7a1193e897d404e951b93192569c686

Persistent volatility-scaled direction: the weakest 20/60-window average volatility-scaled return supplies an economically directional zero, with cluster agreement and low crowding scaling its strength; slow rank leadership must also exceed neutral. This distinguishes positive directional persistence from merely winning relative ranks in falling markets.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 10, "top_k": 8, "volatility_target": 1, "weight_cap": 0.2}`。

净年化-9.91%，相对固定Base差+6.10pp，回撤-72.36%；实仓83.11%，现金16.89%。至少一项摩擦压力年化非正（双成本-16.68%，延迟-8.92%）。未使用V2预算复测，不能宣称通过。

成交1920笔；账本费用28,278.87元，滑点45,477.86元；C2=flagged，C9=observed。
标的贡献最高：002201.SZ +13,896.14元；002487.SZ +12,023.85元；002006.SZ +11,168.44元；最低：002715.SZ -5,693.57元；000611.SZ -5,103.48元；603238.SH -4,651.79元。
年度贡献最高：2021 +43,961.77元；最低：2022 -49,160.32元。

实际公式：
```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    s = where(r > 0.5,d,-1.0)
    return fillna(s,-999.0)
```

### 83082643a01947819392dd619607c27f

Stable leadership path: penalize repeated short-lag changes in medium-term return ranking while rewarding slow multi-horizon and cluster agreement and avoiding crowding. Rank-path stability, rather than a single lagged minimum, identifies steady leaders.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 8, "volatility_target": 1, "weight_cap": 0.2}`。

净年化-12.02%，相对固定Base差+3.99pp，回撤-83.68%；实仓80.09%，现金19.91%。至少一项摩擦压力年化非正（双成本-15.93%，延迟-12.24%）。未使用V2预算复测，不能宣称通过。

成交1156笔；账本费用16,411.41元，滑点25,887.64元；C2=observed，C9=observed。
标的贡献最高：002157.SZ +13,237.02元；002147.SZ +10,280.85元；000818.SZ +10,216.24元；最低：000611.SZ -10,984.28元；600146.SH -6,605.20元；601969.SH -6,491.95元。
年度贡献最高：2019 +35,289.37元；最低：2022 -65,060.60元。

实际公式：
```python
def f(X):
    r = X['return_20_rank']
    a = rolling_mean(r,20)
    b = rolling_mean(X['return_60_rank'],20)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    q = rolling_mean(abs(r - shift(r,5)),20)
    s = 0.5 * (a + b) - 0.5 + 0.2 * (c - 0.5) - 0.5 * q - 0.15 * maximum(t - 0.5,0.0)
    return fillna(s,-999.0)
```

### 30adb4d8b9bd4d49be81137f5e38077a

Leadership endurance: the weakest current versus ten-observation-lagged slow return ranking is rewarded, with slow cluster confirmation and crowding discount. This tests survival of leadership rather than its instantaneous level or a breakout event.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 8, "volatility_target": 1, "weight_cap": 0.2}`。

净年化-13.52%，相对固定Base差+2.50pp，回撤-82.30%；实仓81.64%，现金18.37%。至少一项摩擦压力年化非正（双成本-16.39%，延迟-16.26%）。未使用V2预算复测，不能宣称通过。

成交1174笔；账本费用19,185.73元，滑点29,405.44元；C2=flagged，C9=observed。
标的贡献最高：002157.SZ +20,119.71元；002147.SZ +16,756.12元；603378.SH +12,823.44元；最低：000611.SZ -9,462.01元；603655.SH -7,917.86元；600146.SH -7,276.39元。
年度贡献最高：2019 +41,879.30元；最低：2022 -76,993.84元。

实际公式：
```python
def f(X):
    a = rolling_mean(X['return_20_rank'],10)
    b = rolling_mean(X['return_60_rank'],20)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    p = minimum(minimum(a,shift(a,10)),minimum(b,shift(b,10)))
    s = p - 0.5 + 0.2 * (c - 0.5) - 0.15 * maximum(t - 0.5,0.0)
    return fillna(s,-999.0)
```

### 582e438dc3c14d03958a887378799df8

Weakest-link multi-horizon leadership: require slow 20/60 return-rank and cluster-relative agreement, penalizing crowded turnover above its rank midpoint. Sustained consensus is the mechanism; positive score means all leadership components clear a common neutral threshold after crowding.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 8, "volatility_target": 1, "weight_cap": 0.2}`。

净年化-14.76%，相对固定Base差+1.26pp，回撤-72.90%；实仓82.72%，现金17.28%。至少一项摩擦压力年化非正（双成本-18.76%，延迟-13.43%）。未使用V2预算复测，不能宣称通过。

成交1246笔；账本费用13,578.22元，滑点20,409.10元；C2=observed，C9=observed。
标的贡献最高：002291.SZ +6,967.07元；002565.SZ +6,796.20元；002623.SZ +6,007.60元；最低：000611.SZ -5,679.21元；600546.SH -5,632.93元；002861.SZ -4,298.54元。
年度贡献最高：2021 +9,727.67元；最低：2018 -43,069.90元。

实际公式：
```python
def f(X):
    a = rolling_mean(X['return_20_rank'],10)
    b = rolling_mean(X['return_60_rank'],20)
    c = rolling_mean(X['cluster_rel_return_rank'],10)
    t = rolling_mean(X['turnover_rank'],20)
    s = minimum(minimum(a,b),c) - 0.5 - 0.15 * maximum(t - 0.5,0.0)
    return fillna(s,-999.0)
```

### ae81e65351134f45b99adb42fc79620c

Variant of signed-direction persistence: use positive multi-horizon volatility-scaled direction as an eligibility condition, then rank eligible assets by weakest-link slow medium/long and cluster-relative leadership with a crowding penalty. This separates directional cash timing from drift-amplitude ranking.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 8, "volatility_target": 1, "weight_cap": 0.2}`。

净年化-14.84%，相对固定Base差+1.18pp，回撤-72.74%；实仓79.50%，现金20.50%。至少一项摩擦压力年化非正（双成本-16.50%，延迟-11.63%）。未使用V2预算复测，不能宣称通过。

成交1208笔；账本费用12,504.45元，滑点18,746.95元；C2=flagged，C9=observed。
标的贡献最高：600078.SH +6,530.81元；002623.SZ +6,007.60元；000818.SZ +5,089.24元；最低：000611.SZ -6,814.05元；601003.SH -4,295.22元；002691.SZ -4,229.49元。
年度贡献最高：2021 +20,494.81元；最低：2022 -50,463.07元。

实际公式：
```python
def f(X):
    v = minimum(rolling_mean(X['vol_scaled_return'],20),rolling_mean(X['vol_scaled_return'],60))
    a = rolling_mean(X['return_20_rank'],10)
    b = rolling_mean(X['return_60_rank'],20)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(minimum(a,b),c) - 0.5 - 0.15 * maximum(t - 0.5,0.0)
    s = where(v > 0.0,r,-1.0)
    return fillna(s,-999.0)
```

## 六个V2真实账户

| trial | 净CAGR | 回撤 | Sharpe | 实仓 | 双成本 | 延迟 |
|---|---:|---:|---:|---:|---:|---:|
| 0e0f750592ba4dcb89b6b88533653a4b | -9.50% | -58.84% | -0.4447 | 37.34% | -11.45% | -5.40% |
| 11faa851450b496ba82a60f1f0374de9 | -10.61% | -69.99% | -0.2874 | 78.75% | -12.87% | -8.77% |
| 226bcfbf751242e5984a24f6fdb3bed0 | -9.52% | -60.31% | -0.4529 | 37.33% | -11.26% | -5.85% |
| 492ea603d9f04446b54dc2747e603d03 | -9.94% | -61.39% | -0.5230 | 35.70% | -11.80% | -6.32% |
| 6b259b4725cd4c88b864899ecefcd734 | -9.52% | -60.31% | -0.4529 | 37.33% | -11.26% | -5.85% |
| d2b99f9b9e1c44f29aa54be3b738f1f7 | -9.42% | -57.90% | -0.4856 | 37.43% | -11.91% | -5.80% |

## 范围与限制

批内V1 Base摘要完全一致；净年化-16.01%，实仓55.46%、现金44.54%。这是固定流动性账户，不能当作充分投资的指数。
各批C5=558是本批534起点加24次查询，不是全lane累计总数。参数/门控变体不等于独立机制。
`vol_ratio_5_20`是收益波动率比的横截面排名，`amount_ratio_5_20`是成交额比的横截面排名；均在[0,1]，不是原始比值，0.5也不能证明原时间序列比值等于1。
C路未准入按PIT分类剔除货币/纯债ETF的池，仍用原全市场池。C路部分量能解释与实际字段不符；B路原日志保留两项早期解释及纠正。阴性只约束实际测试公式，不证明所有趋势或量能机制无效。
门控开关可能不改变实际目标或汇总表现，不据此计作独立成功。全部历史保持已曝光，没有前瞻确认或实盘替代资格。
