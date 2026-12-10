# r106d-aer17-trend-cash：Root 实账验收

**本轮未达到净年化严格超过25%的目标。** 18个V1候选最佳净年化18.94%；6个精确V2重放均通过，3个正式入围者的6个V3检验均完成。

Root逐一verify/readback：30运行、108账户角色行、1140张账表引用（含复用Base），只读验收14.12s。复用现有ETF账本核对现金、应收、持仓估值、费用及P&L；所有窗口独立50,000元空仓起账。

[原审计引用](audit-ref.json) · [全账户复核NAS引用](account-review-ref.json) · [最终窗口概要](summary.json) · [逐次原提案](../r106d-aer17-trend-cash-proposer-log.md)

## 冻结锁定与窗口限制

中央排序按超额CAGR带下沿、超额Sharpe、定义摘要、trial ID决胜。正式锁定顺序为`5829d20a / feca49e4 / 912e52fb`；Agent按延迟反馈给出的建议次序不是冻结排序。`d017c4dd`虽为真实V1收益最高者，未入围，未追加V3。

AER17为固定命名池，asset_split=false；V2与V1使用同一池/窗口，是带噪门槛重放，不是独立半池验证。V1、早期、近期全部保持contaminated_retest。V3窗口各自空仓起账，禁止将三段净值连乘冒充跨12年连续账户。

| 正式入围 | 窗口 | 净CAGR | Base CAGR | 最大回撤 | 实仓 | Holm p |
|---|---|---:|---:|---:|---:|---:|
| 5829d20a | V1 | 17.29% | 3.74% | -32.33% | 92.35% | - |
| 5829d20a | V3-Early | 54.33% | 6.80% | -17.92% | 81.59% | 0.000367708 |
| 5829d20a | V3-Recent | 6.67% | 7.02% | -17.76% | 86.62% | 1 |
| feca49e4 | V1 | 18.85% | 3.74% | -27.70% | 92.53% | - |
| feca49e4 | V3-Early | 52.10% | 6.80% | -17.93% | 83.23% | 0.002895 |
| feca49e4 | V3-Recent | 12.22% | 7.02% | -15.00% | 82.36% | 1 |
| 912e52fb | V1 | 18.84% | 3.74% | -27.70% | 92.32% | - |
| 912e52fb | V3-Early | 48.38% | 6.80% | -17.93% | 81.56% | 0.002895 |
| 912e52fb | V3-Recent | 12.24% | 7.02% | -15.00% | 82.33% | 1 |

V1为2018-01-02至2024-12-31；Early为2015-01-05至2017-12-29；Recent为2025-01-02至2026-12-07。早期净年化48%–54%并不满足冻结V1目标。近期三项Holm p均为1；`5829d20a`近期也未跑赢同窗Base。V3原合同仅计算普通账户，未观察V3双成本/延迟，不能借用V1压力值补格。

## 全部18个V1候选

CAGR按252交易日年化。手续费总额已包含最低佣金和滑点，不再次扣除。

| V1 | 净CAGR | 最大回撤 | 双成本 | 延迟 | 邻居 | 实仓 / 现金 | V2 |
|---|---:|---:|---:|---:|---:|---:|---|
| d017c4dd | 18.94% | -31.89% | 17.61% | 20.05% | 9.31% | 93.53% / 6.45% | pass / 18.94% |
| feca49e4 | 18.85% | -27.70% | 17.56% | 18.85% | 10.94% | 92.53% / 7.45% | pass / 18.85% |
| 912e52fb | 18.84% | -27.70% | 17.56% | 19.00% | 10.95% | 92.32% / 7.66% | pass / 18.84% |
| 5829d20a | 17.29% | -32.33% | 16.01% | 17.83% | 8.49% | 92.35% / 7.64% | pass / 17.29% |
| 5745634a | 16.95% | -27.69% | 15.58% | 17.29% | 7.15% | 98.18% / 1.80% | pass / 16.95% |
| 484798d2 | 15.22% | -27.07% | 13.98% | 16.34% | 10.32% | 92.52% / 7.47% | pass / 15.22% |
| f3225877 | 13.87% | -24.11% | 12.92% | 16.10% | 6.04% | 69.09% / 30.91% | 未提交 |
| 1a9fab3c | 12.64% | -31.06% | 11.44% | 14.98% | 8.62% | 91.14% / 8.84% | 未提交 |
| ec4a57f2 | 11.51% | -37.40% | 10.32% | 10.91% | 10.02% | 91.70% / 8.29% | 未提交 |
| 480dd2de | 10.95% | -24.09% | 9.87% | 11.53% | 9.44% | 87.61% / 12.38% | 未提交 |
| 3aadc94a | 9.33% | -33.62% | 8.35% | 8.23% | 6.54% | 74.99% / 25.00% | 未提交 |
| 33335a00 | 8.88% | -29.76% | 7.92% | 7.55% | 5.48% | 84.83% / 15.11% | 未提交 |
| b9222879 | 7.73% | -30.68% | 6.67% | 7.59% | 7.50% | 91.75% / 8.24% | 未提交 |
| f6e94c07 | 5.70% | -22.53% | 5.12% | 8.73% | -0.33% | 45.67% / 54.33% | 未提交 |
| 40e58d72 | 4.91% | -32.10% | 4.30% | 6.42% | -0.55% | 48.06% / 51.93% | 未提交 |
| b9a9caa0 | 2.19% | -26.91% | -0.02% | 0.86% | 2.70% | 47.33% / 52.67% | 未提交 |
| 575f95e1 | -0.84% | -55.95% | -4.90% | -0.91% | -3.02% | 90.94% / 9.06% | 未提交 |
| 073e1975 | -2.90% | -50.96% | -4.81% | -0.90% | -1.96% | 43.57% / 56.43% | 未提交 |

### d017c4dd9562456284382b1949d2f4ef

Use signed trend alone as the matched control for the additional twenty-step deterioration hurdle.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 0.5, "weight_cap": 1}`。

普通净年化18.94%，回撤-31.89%；双成本17.61%、延迟20.05%。实仓93.53%、现金6.45%；成交153笔，费用含滑点8,486.56元，C2=observed，C9=observed。
标的贡献最高：513100.SH +32,942.31元；510900.SH +31,176.74元；512690.SH +15,739.16元；最低：512000.SH -15,520.78元；510880.SH -5,881.51元；159920.SZ -5,384.43元。
年度贡献最高：2020 +37,837.20元；最低：2023 +5,460.14元。

```python
def f(X):
    return fillna(X['vol_scaled_return'], -999.0)
```

### feca49e41a39402e844372659aabb11c

Raise the volatility target on the deterioration exit to test whether its defensive cash timing remains useful at higher exposure.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

普通净年化18.85%，回撤-27.70%；双成本17.56%、延迟18.85%。实仓92.53%、现金7.45%；成交151笔，费用含滑点7,288.49元，C2=observed，C9=observed。
标的贡献最高：513100.SH +29,188.14元；513500.SH +26,804.28元；512010.SH +26,244.16元；最低：512000.SH -13,033.68元；512690.SH -4,522.14元；510500.SH -2,958.29元。
年度贡献最高：2020 +36,718.29元；最低：2018 -5,941.83元。

```python
def f(X):
    s = X['vol_scaled_return']
    return fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)
```

### 912e52fb4f704865bf32dd9aacb421a0

Exit a positive signed trend once it falls below its own trailing mean, testing protection against leadership deterioration.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 0.5, "weight_cap": 1}`。

普通净年化18.84%，回撤-27.70%；双成本17.56%、延迟19.00%。实仓92.32%、现金7.66%；成交151笔，费用含滑点7,269.65元，C2=observed，C9=observed。
标的贡献最高：513100.SH +29,188.14元；513500.SH +26,795.29元；512010.SH +26,239.77元；最低：512000.SH -13,028.10元；512690.SH -4,513.27元；510500.SH -2,958.29元。
年度贡献最高：2020 +36,718.29元；最低：2018 -5,941.83元。

```python
def f(X):
    s = X['vol_scaled_return']
    return fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)
```

### 5829d20ad9674fb8aa8539d8017e8f26

Raise the signed trend hurdle as breadth weakens relative to its trailing mean, allowing strong positive trends to retain exposure while weak trends go to cash.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 0.5, "weight_cap": 1}`。

普通净年化17.29%，回撤-32.33%；双成本16.01%、延迟17.83%。实仓92.35%、现金7.64%；成交151笔，费用含滑点7,694.10元，C2=observed，C9=observed。
标的贡献最高：513100.SH +30,077.89元；512010.SH +26,549.12元；510900.SH +24,272.74元；最低：512000.SH -14,168.22元；510880.SH -5,385.70元；159920.SZ -4,861.86元。
年度贡献最高：2020 +34,670.76元；最低：2018 +1,591.88元。

```python
def f(X):
    s = X['vol_scaled_return']
    b = X['breadth_percentile']
    weakness = maximum(0.0, rolling_mean(b, 20) - b)
    hurdle = weakness * maximum(0.0, rolling_mean(s, 20))
    return fillna(s - hurdle, -999.0)
```

### 5745634adc0d4b3c9c61a5d67743e49b

Turn off the cash gate on the deterioration score to isolate the effect of withholding capital when all scores are nonpositive.

构建：`{"mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 0.5, "weight_cap": 1}`。

普通净年化16.95%，回撤-27.69%；双成本15.58%、延迟17.29%。实仓98.18%、现金1.80%；成交161笔，费用含滑点6,922.83元，C2=observed，C9=observed。
标的贡献最高：513100.SH +26,380.66元；513500.SH +24,652.39元；512010.SH +23,788.05元；最低：512000.SH -12,068.20元；512690.SH -5,057.48元；515000.SH -4,208.72元。
年度贡献最高：2020 +29,441.74元；最低：2018 -7,023.38元。

```python
def f(X):
    s = X['vol_scaled_return']
    return fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)
```

### 484798d21089424b9572ef663bfb7d96

Give extra within-seat priority to stronger relative agreement across both return horizons after requiring the same signed deterioration hurdle.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 0.5, "weight_cap": 1}`。

普通净年化15.22%，回撤-27.07%；双成本13.98%、延迟16.34%。实仓92.52%、现金7.47%；成交147笔，费用含滑点6,757.92元，C2=observed，C9=observed。
标的贡献最高：512010.SH +32,164.65元；513100.SH +25,780.34元；510900.SH +24,255.76元；最低：512000.SH -34,854.32元；512100.SH -9,229.93元；510180.SH -2,425.90元。
年度贡献最高：2020 +30,134.34元；最低：2018 +430.67元。

```python
def f(X):
    s = X['vol_scaled_return']
    q = minimum(s, s - rolling_mean(s, 20))
    agreement = minimum(X['return_20_rank'], X['return_60_rank'])
    return fillna(q * (0.5 + 0.5 * agreement), -999.0)
```

### f3225877d714438782934ad76ed3bdb5

Override a signed trend only when breadth falls and volatility rises together, testing a stress exit in place of a blanket low-volatility condition.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 0.5, "weight_cap": 1}`。

普通净年化13.87%，回撤-24.11%；双成本12.92%、延迟16.10%。实仓69.09%、现金30.91%；成交113笔，费用含滑点4,608.50元，C2=observed，C9=observed。
标的贡献最高：512010.SH +26,301.80元；513100.SH +24,841.81元；510900.SH +16,188.91元；最低：512000.SH -11,482.24元；159915.SZ -7,014.82元；159920.SZ -3,048.44元。
年度贡献最高：2020 +26,511.91元；最低：2018 -6,524.56元。

```python
def f(X):
    s = X['vol_scaled_return']
    q = minimum(s, s - rolling_mean(s, 20))
    b = X['breadth_percentile']
    v = X['volatility_percentile']
    stressed = where(b < shift(b, 5), v - shift(v, 5), 0.0)
    return fillna(where(stressed > 0, -abs(q), q), -999.0)
```

### 1a9fab3c2eaf451fa637318a256dbf94

Use a longer signed trend reference to test whether the deterioration exit is stable to the baseline horizon at the same trading cadence.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 0.5, "weight_cap": 1}`。

普通净年化12.64%，回撤-31.06%；双成本11.44%、延迟14.98%。实仓91.14%、现金8.84%；成交147笔，费用含滑点6,006.49元，C2=observed，C9=observed。
标的贡献最高：513100.SH +23,560.62元；510900.SH +18,290.62元；512690.SH +10,756.21元；最低：512000.SH -11,438.36元；510880.SH -8,627.51元；512100.SH -5,020.68元。
年度贡献最高：2020 +20,983.46元；最低：2018 -4,742.86元。

```python
def f(X):
    s = X['vol_scaled_return']
    return fillna(minimum(s, s - rolling_mean(s, 60)), -999.0)
```

### ec4a57f2adcf4cf4aafeefa7331a2da0

Compare short and long signed trend averages to keep the deterioration exit while reducing the impact of transitory daily changes.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 0.5, "weight_cap": 1}`。

普通净年化11.51%，回撤-37.40%；双成本10.32%、延迟10.91%。实仓91.70%、现金8.29%；成交147笔，费用含滑点5,307.58元，C2=observed，C9=observed。
标的贡献最高：510500.SH +22,607.03元；513500.SH +18,623.32元；512880.SH +14,316.34元；最低：512690.SH -42,196.29元；159915.SZ -14,165.94元；159920.SZ -1,861.81元。
年度贡献最高：2020 +23,314.74元；最低：2022 -7,651.86元。

```python
def f(X):
    s = X['vol_scaled_return']
    fast = rolling_mean(s, 5)
    slow = rolling_mean(s, 20)
    return fillna(minimum(fast, fast - slow), -999.0)
```

### 480dd2de74e1470f923a9512ffb579e2

Admit two concentrated seats under the same signed deterioration hurdle to test whether diversification improves the one-seat result.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 2, "volatility_target": 0.5, "weight_cap": 0.5}`。

普通净年化10.95%，回撤-24.09%；双成本9.87%、延迟11.53%。实仓87.61%、现金12.38%；成交267笔，费用含滑点4,902.38元，C2=observed，C9=observed。
标的贡献最高：513100.SH +15,405.32元；513500.SH +15,387.04元；512010.SH +12,728.98元；最低：512000.SH -6,817.11元；512100.SH -4,633.43元；515000.SH -2,921.71元。
年度贡献最高：2020 +22,988.75元；最低：2018 -7,222.65元。

```python
def f(X):
    s = X['vol_scaled_return']
    return fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)
```

### 3aadc94a72a749a7b2855fdbfde78891

Require both current and five-step lagged signed trend to be positive, targeting directional persistence and holding cash on disagreement.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

普通净年化9.33%，回撤-33.62%；双成本8.35%、延迟8.23%。实仓74.99%、现金25.00%；成交122笔，费用含滑点4,152.48元，C2=observed，C9=observed。
标的贡献最高：159920.SZ +25,068.51元；512690.SH +19,002.30元；513100.SH +8,818.89元；最低：512010.SH -9,252.57元；512880.SH -8,734.51元；510050.SH -5,465.18元。
年度贡献最高：2020 +24,814.63元；最低：2018 -14,813.15元。

```python
def f(X):
    s = X['vol_scaled_return']
    lag = shift(s, 5)
    return fillna(where(s > 0, where(lag > 0, s + lag, -abs(s)), -abs(s)), -999.0)
```

### 33335a0052134565bbb2a9fef2132db8

Allocate only when short and long signed averages agree; the weaker horizon sets conviction and prevents a strong single horizon from masking disagreement.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 0.5, "weight_cap": 1}`。

普通净年化8.88%，回撤-29.76%；双成本7.92%、延迟7.55%。实仓84.83%、现金15.11%；成交125笔，费用含滑点4,450.59元，C2=flagged，C9=observed。
标的贡献最高：512690.SH +23,274.59元；512880.SH +17,658.12元；510900.SH +13,240.14元；最低：510880.SH -17,338.04元；512000.SH -11,999.64元；515000.SH -9,416.14元。
年度贡献最高：2020 +27,930.67元；最低：2022 -4,344.59元。

```python
def f(X):
    s = X['vol_scaled_return']
    fast = rolling_mean(s, 5)
    slow = rolling_mean(s, 20)
    return fillna(minimum(fast, slow), -999.0)
```

### b9222879e1874a9dbc0d78062e703cb8

Reinforce the current signed trend with its trailing mean to favor persistent trends through daily noise.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 2, "volatility_target": 0.5, "weight_cap": 0.5}`。

普通净年化7.73%，回撤-30.68%；双成本6.67%、延迟7.59%。实仓91.75%、现金8.24%；成交270笔，费用含滑点4,635.89元，C2=flagged，C9=observed。
标的贡献最高：513100.SH +12,295.21元；512010.SH +12,007.83元；513500.SH +9,051.61元；最低：515000.SH -10,385.54元；512000.SH -7,241.93元；510880.SH -5,052.96元。
年度贡献最高：2020 +23,987.19元；最低：2018 -6,374.11元。

```python
def f(X):
    s = X['vol_scaled_return']
    return fillna(s + 0.5 * rolling_mean(s, 20), -999.0)
```

### f6e94c0786b54b13ae9555f799a26459

Confirm signed trend with improving breadth instead of an absolute breadth threshold, testing entry during developing participation and cash during deterioration.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 0.5, "weight_cap": 1}`。

普通净年化5.70%，回撤-22.53%；双成本5.12%、延迟8.73%。实仓45.67%、现金54.33%；成交75笔，费用含滑点2,513.37元，C2=flagged，C9=observed。
标的贡献最高：512010.SH +26,353.23元；510900.SH +9,825.98元；513100.SH +4,031.58元；最低：512000.SH -6,275.39元；588000.SH -6,270.99元；159915.SZ -4,871.40元。
年度贡献最高：2020 +10,108.35元；最低：2023 -4,785.83元。

```python
def f(X):
    s = X['vol_scaled_return']
    b = X['breadth_percentile']
    return fillna(where(b > shift(b, 5), s, -abs(s)), -999.0)
```

### 40e58d72c1de4113985173172e9a8492

Allocate to positive signed trends only when breadth state exceeds volatility state, testing whether participation should clear a hurdle that tightens as volatility rises.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 20, "top_k": 1, "volatility_target": 0.5, "weight_cap": 1}`。

普通净年化4.91%，回撤-32.10%；双成本4.30%、延迟6.42%。实仓48.06%、现金51.93%；成交80笔，费用含滑点2,735.65元，C2=flagged，C9=observed。
标的贡献最高：159915.SZ +10,362.92元；512690.SH +10,057.18元；510050.SH +7,724.41元；最低：512000.SH -10,121.76元；588000.SH -5,048.97元；512880.SH -4,967.78元。
年度贡献最高：2020 +26,321.14元；最低：2021 -5,708.09元。

```python
def f(X):
    s = X['vol_scaled_return']
    b = X['breadth_percentile']
    v = X['volatility_percentile']
    return fillna(where(b > v, s, -abs(s)), -999.0)
```

### b9a9caa02f8c4dec963efdfaa02460eb

Require above-midpoint breadth before allocating to a positive signed trend, testing whether broad participation improves follow-through.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 5, "top_k": 2, "volatility_target": 1, "weight_cap": 0.5}`。

普通净年化2.19%，回撤-26.91%；双成本-0.02%、延迟0.86%。实仓47.33%、现金52.67%；成交592笔，费用含滑点8,145.50元，C2=flagged，C9=observed。
标的贡献最高：512880.SH +8,023.15元；513100.SH +6,805.40元；510180.SH +5,703.36元；最低：512690.SH -11,684.29元；512100.SH -4,925.64元；510500.SH -2,938.63元。
年度贡献最高：2020 +13,147.92元；最低：2021 -6,216.91元。

```python
def f(X):
    s = X['vol_scaled_return']
    return fillna(where(X['breadth_percentile'] > 0.5, s, -abs(s)), -999.0)
```

### 575f95e14a4648c49a9b24c7c238c92a

Update the signed trend seat more frequently to test whether quicker entry and cash exits survive higher turnover and delayed fills.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 5, "top_k": 1, "volatility_target": 0.5, "weight_cap": 1}`。

普通净年化-0.84%，回撤-55.95%；双成本-4.90%、延迟-0.91%。实仓90.94%、现金9.06%；成交575笔，费用含滑点15,632.69元，C2=flagged，C9=observed。
标的贡献最高：512880.SH +20,202.54元；513100.SH +19,459.54元；510900.SH +4,381.92元；最低：512010.SH -19,536.91元；510880.SH -15,334.62元；512690.SH -10,241.94元。
年度贡献最高：2020 +24,826.95元；最低：2022 -14,744.91元。

```python
def f(X):
    return fillna(X['vol_scaled_return'], -999.0)
```

### 073e19754c364fdfba1d5d5a008900f1

Limit signed trend exposure to calm volatility states, testing whether high volatility weakens continuation and raises trading drag.

构建：`{"cash_gate": "positive_score", "mode": "long_only", "rebalance_step": 5, "top_k": 1, "volatility_target": 1, "weight_cap": 1}`。

普通净年化-2.90%，回撤-50.96%；双成本-4.81%、延迟-0.90%。实仓43.57%、现金56.43%；成交269笔，费用含滑点7,139.54元，C2=flagged，C9=observed。
标的贡献最高：513100.SH +9,963.94元；512880.SH +9,536.77元；510300.SH +4,429.01元；最低：512010.SH -15,308.65元；510880.SH -10,091.52元；159920.SZ -6,988.43元。
年度贡献最高：2020 +11,651.16元；最低：2021 -9,849.08元。

```python
def f(X):
    s = X['vol_scaled_return']
    return fillna(where(X['volatility_percentile'] < 0.5, s, -abs(s)), -999.0)
```

## 经济解释和结论边界

同一衰减退出公式，positive_score版本`912e52fb`净年化18.84%，off对照`5745634a`为16.95%；该匹配比较表明本次门控有增益，但仍不足25%。波动目标由0.5提高到1的`feca49e4`仅比它高约0.007pp，平均实仓约92.5%对92.3%；两者为参数变体，不能算两个独立机制。

简单有符号分数`d017c4dd`为18.94%；相同构建改5日步长的`575f95e1`降至-0.84%。该结果支持保留较低交易频率作对照，不支持盲目提高换手。带宽度门槛的正式入围者为17.29%，附加规则在本轮未带来稳定收益提升。

近期衰减退出两变体的最大正贡献均为510880.SH约12,990元，超过其各自约11,914/11,929元净增值，其他标的合计抵消部分收益。早期盈利分散在513500.SH、512010.SH、159915.SZ等载体；不能只用早期高收益宣传普适能力。完整逐标的/年度金额及C2保留NAS。

本批C5从565经24次查询到589，再加6次V3至595（沿原查询下界，不是独立机制数）。初始两波共10项INVALID_SUBMISSION未获trial ID、未消耗槽位，原拒绝载荷保留日志；后续同时纠正函数格式与prediction枚举，不能将拒绝原因只归咎于其中一个字段。

固定AER17池不声称可重建全市场历史分类，源到达/修订时点及真实开盘深度仍有既有缺口。本批未做2020连续实盘点名比较，不具备替代资格。R106四路探索全部完成，目标未达成。
