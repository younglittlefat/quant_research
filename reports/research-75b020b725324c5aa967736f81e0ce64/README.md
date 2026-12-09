# R95 沪深 A 股趋势研究

五个候选中 5 个未达到方案 B。相对 family_mix 可点名 0 个，相对 t43 可点名 0 个。TS95-05 连续户年双边换手为 3.71 倍，直对为 21.10 倍。两者日历净 CAGR 分别为 -1.029% 和 -14.824%。

## 方案 B 与实盘 A+C

| 候选 | 未通过或缺证的方案 B 项目 | family_mix 可点名 | t43 可点名 |
| --- | --- | --- | --- |
| TS95-01 | continuous, independent_years, cost, delay, excess, neighborhood, loo | False | False |
| TS95-02 | continuous, independent_years, cost, delay, excess, early, neighborhood, loo | False | False |
| TS95-03 | continuous, independent_years, cost, delay, excess, early, neighborhood, loo | False | False |
| TS95-04 | continuous, independent_years, cost, delay, cost_vs_control, excess, early, neighborhood, loo | False | False |
| TS95-05 | continuous, independent_years, cost, delay, excess, early, neighborhood, loo | False | False |

按未舍入账户值逐项判断。独立年度户按交易会话数加权。已曝光窗口均为开发历史。

## 连续账户

| 角色 | 日历 CAGR | 累计净收益 | 最大回撤 | 50 bps CAGR | +1 日 CAGR | 年双边换手 | 换手预算 | 预算判定 | 成交笔数 | 正权重零请求席位 | 其中空仓零手席位 | 有请求未成交原因 | 对直对累计净差 | C3 SE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Passive-equal-10 | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000 | — | — | 0 | 599421 | 599421 | {"below_min_notional": 1} | — | — |
| Passive-equal-20 | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000 | — | — | 0 | 299261 | 299261 | {"below_min_notional": 1} | — | — |
| Passive-liquidity-10 | -7.978% | -43.793% | -51.776% | -8.685% | -7.736% | 5.530 | — | — | 995 | 2601 | 2002 | {"adjacent_reversal_cooldown": 83, "below_min_notional": 34, "lot_cash_or_t1": 66} | — | — |
| Passive-liquidity-20 | -6.842% | -38.804% | -49.731% | -7.249% | -6.092% | 3.985 | — | — | 714 | 1214 | 1003 | {"adjacent_reversal_cooldown": 34, "below_min_notional": 10, "lot_cash_or_t1": 26} | — | — |
| TS95-01 | -4.950% | -29.656% | -64.589% | -9.292% | -4.344% | 18.886 | ≤12 | fail | 1159 | 52 | 19 | {"adjacent_reversal_cooldown": 19, "below_min_notional": 8, "lot_cash_or_t1": 1} | 14.234% | 58.631% |
| TS95-01-control | -8.001% | -43.890% | -69.925% | -11.440% | -5.977% | 14.596 | — | — | 968 | 139 | 11 | {"adjacent_reversal_cooldown": 14, "below_min_notional": 4, "lot_cash_or_t1": 6, "stock_price_limit": 1} | — | — |
| TS95-02 | -22.554% | -82.986% | -84.520% | -22.738% | -23.421% | 13.012 | ≤12 | fail | 662 | 152 | 125 | {"adjacent_reversal_cooldown": 3, "below_min_notional": 2, "lot_cash_or_t1": 5, "stock_price_limit": 3} | 7.423% | 23.779% |
| TS95-02-control | -28.702% | -90.408% | -90.732% | -28.400% | -27.527% | 7.002 | — | — | 376 | 280 | 218 | {"adjacent_reversal_cooldown": 12, "below_min_notional": 1, "suspended": 1} | — | — |
| TS95-03 | -9.042% | -48.147% | -72.027% | -13.423% | -10.451% | 18.620 | ≤12 | fail | 1176 | 74 | 65 | {"adjacent_reversal_cooldown": 3, "below_min_notional": 1, "suspended": 1} | 31.933% | 43.319% |
| TS95-03-control | -20.772% | -80.080% | -80.795% | -23.092% | -19.038% | 16.235 | — | — | 1051 | 123 | 105 | {"adjacent_reversal_cooldown": 5, "below_min_notional": 1, "lot_cash_or_t1": 8, "suspended": 2} | — | — |
| TS95-04 | -26.076% | -87.676% | -88.997% | -29.770% | -21.375% | 21.599 | ≤12 | fail | 1058 | 430 | 359 | {"adjacent_reversal_cooldown": 10, "below_min_notional": 3, "delisted": 55, "lot_cash_or_t1": 17, "stock_price_limit": 8, "suspended": 4} | 1.019% | 9.734% |
| TS95-04-control | -26.990% | -88.694% | -89.576% | -29.623% | -22.780% | 19.953 | — | — | 1003 | 461 | 363 | {"adjacent_reversal_cooldown": 10, "below_min_notional": 5, "slippage_stock_price_limit": 1, "stock_price_limit": 2} | — | — |
| TS95-05 | -1.029% | -6.919% | -58.349% | -2.833% | -2.670% | 3.710 | ≤8 preferred, ≤10 | pass | 184 | 30 | 4 | {"adjacent_reversal_cooldown": 41, "below_min_notional": 5, "lot_cash_or_t1": 22, "stock_price_limit": 1} | 60.188% | 99.202% |
| TS95-05-control | -14.824% | -67.106% | -80.051% | -20.497% | -14.694% | 21.103 | — | — | 781 | 10 | 10 | {"adjacent_reversal_cooldown": 1, "lot_cash_or_t1": 15, "stock_price_limit": 3, "suspended": 1} | — | — |

连续户两个全池等权被动角色均为零成交。10 万元分摊到全池后，正权重目标未买到整手，资金保持现金。早段表另列同频理论收益。

## 独立年度户

| 角色 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | 会话加权年化 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Passive-equal-10 | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% |
| Passive-equal-20 | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% |
| Passive-liquidity-10 | 8.931% | -1.652% | -23.939% | -3.873% | -15.074% | 5.697% | -11.623% | -5.854% |
| Passive-liquidity-20 | 8.588% | -2.923% | -25.861% | -3.517% | -12.676% | 6.945% | -14.823% | -6.214% |
| TS95-01 | -3.603% | 11.360% | 18.134% | 4.744% | 0.209% | 55.500% | -42.127% | 6.862% |
| TS95-01-control | 3.196% | -15.858% | -27.257% | 30.623% | -27.808% | 73.999% | -43.687% | -0.474% |
| TS95-02 | -42.035% | -18.882% | 8.920% | -15.731% | -24.466% | 16.838% | -42.027% | -16.495% |
| TS95-02-control | -52.388% | -3.448% | -26.628% | -30.556% | -47.911% | 1.232% | -44.121% | -28.937% |
| TS95-03 | 11.171% | -13.880% | -38.254% | -2.971% | -28.864% | 2.502% | -31.982% | -14.399% |
| TS95-03-control | -29.223% | 12.974% | -44.260% | -32.456% | -25.875% | -7.027% | -44.587% | -24.104% |
| TS95-04 | -32.819% | 5.533% | -25.816% | -40.326% | -67.907% | -16.448% | -20.586% | -28.397% |
| TS95-04-control | -22.494% | 30.162% | -45.282% | -41.713% | -40.735% | 35.113% | 73.993% | -2.347% |
| TS95-05 | -3.334% | 29.769% | 38.930% | 4.550% | -4.120% | 29.658% | 5.076% | 14.469% |
| TS95-05-control | 2.376% | 52.495% | -5.686% | -24.115% | -22.954% | 2.935% | -15.517% | -1.308% |

## 2015–2019 日历净 CAGR

| 候选 | 调仓会话 | 候选 | 同频理论全池 | 资金全池 | 资金前 20 | 早段门 |
| --- | --- | --- | --- | --- | --- | --- |
| TS95-01 | 20 | 11.629% | 0.278% | 0.000% | -12.394% | True |
| TS95-02 | 20 | -15.935% | 0.278% | 0.000% | -12.394% | False |
| TS95-03 | 20 | -5.827% | 0.278% | 0.000% | -12.394% | False |
| TS95-04 | 10 | -20.150% | -0.010% | 0.000% | -14.752% | False |
| TS95-05 | 20 | -9.235% | 0.278% | 0.000% | -12.394% | False |

## 连续户形成与成交

- TS95-02  {"priority_seat_observations": 500, "seat_observations": 504, "dates_with_priority_in_target": 84, "formation_dates": 84, "seats_different_from_control": 320}

- TS95-03  {"F_below_one": 602, "seat_observations": 672, "share": 0.8958333333333334}

- TS95-04  {"mean_shape_rank": 4.548611111111111, "mean_drift_rank": 70.12301587301587, "exposure_difference": 0.007773232725128643, "mean_cash_difference_cny": 1536.3809506512735}

- TS95-05  {"breakout_entries": 64, "new_target_entries": 70, "true_breakout_share": 0.9142857142857143, "fewer_exits": 348, "saved_annual_turnover": 17.39299485161091, "incremental_net_pnl_cny": 60187.51689085128}

## 全段 C1–C10

| 候选 | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 | C9 | C10 | C5 累计 N | C6 深度 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TS95-01 | flagged | flagged | flagged | flagged | unverified | observed | unobserved | observed | observed | observed | 321 | 0 |
| TS95-02 | flagged | observed | flagged | flagged | unverified | observed | unobserved | observed | observed | observed | 321 | 0 |
| TS95-03 | observed | flagged | flagged | flagged | unverified | observed | unobserved | observed | observed | observed | 321 | 0 |
| TS95-04 | flagged | observed | flagged | flagged | unverified | observed | unobserved | observed | observed | observed | 321 | 0 |
| TS95-05 | observed | flagged | flagged | flagged | unverified | observed | unobserved | observed | observed | observed | 321 | 0 |

## 已触发补测

五个候选均未触发补测。

## 形成、费用与账表

九窗四世界目标与物理前缀逐格通过。2024-01-02 至 2024-03-07 的 42 会话五候选正常、U6、U7 原生订单、成交、现金及持仓摘要相同。2022 诊断的 27 行订单经济条款相同。历法平移跨越过户费及印花税调整日，末日现金与净值各差 63.20946760950028 元。诊断原件 SHA-256 为 7a482dec1f303210fa765491d68e15c8a7453de9d8fc612494b317e21dc581c0。

主批 270 个新账户加 108 个逐户验证的 R94 被动账户，五候选九窗共 45 项复盘。主批新户零碎股 {'count': 34, 'shares_exact': '5917057185170539/281474976710656'}，含补测全部新户 {'count': 34, 'shares_exact': '5917057185170539/281474976710656'}。

## 服务回执

| 窗口 | 运行 ID | Trial | 定义 SHA-256 | 归档 SHA-256 | 字节 |
| --- | --- | --- | --- | --- | --- |
| cash_start_2020 | 6a3c6b81c7a34bc0ab5671c27199cc3c | R95-cash_start_2020 | c97ebebf0034ca6d3cca04917bed9f9f3d5fee5e24bcac46b2ea866a3f2a5fcb | c455dfe881a9f05433cd0651e96a8ab4e63746a2617c970efa60ff3dad335887 | 109897 |
| cash_start_2021 | 714ad566f41e4fce96ee2226f00a064a | R95-cash_start_2021 | 872b80a543aab0fba952b7aea105266a86819c1ac66c16e37bc79fad8d70ea8c | 1ca3d8584af81eeb71505c06a5e64d1d55938f5cafbce64cc4039fb46c37428f | 109897 |
| cash_start_2022 | ed75f0ac3b5e422da6bfb8095b4ce419 | R95-cash_start_2022 | ec38162dab6b3f748ecc3bbb0427cfa4763556af3b2150f90dc598f65c31059a | d63069b1940c2b1bef27af212706e607c5627390ed0604b32242469f21c22793 | 109895 |
| cash_start_2023 | bd187ca0584a4f2d9ef77077ce78e96c | R95-cash_start_2023 | 1caf8d82f2d429bc2812b0656028b2dc4907270c693fad0200cf43c683c65eff | 4c2333148f8918aa07941a02c8d46347bd9e076f92fcc13e23379b6c5218a7aa | 109894 |
| cash_start_2024 | 43ca3b334e88432595132abcd7ed2a59 | R95-cash_start_2024 | 7169dfed517e29c40ecd763f335aa9b32d88a2b2dd97829c7132ecb1e6a12ddd | d42df7c0ed76922d802c69312ec8df4ffbe3c44ed9190c43e32c4b6168688559 | 109900 |
| cash_start_2025 | 42ae6894767343239d53051f081393bf | R95-cash_start_2025 | 755bb801eda502c64cffc82a8f8505563932fcf205184bd02828687d123fb9db | a259278992497e2cc939e561292f3a0b488f756d80997bece98e6bfb6dd62eaf | 109897 |
| cash_start_2026 | ab574b3228254cb9b293a95e43682700 | R95-cash_start_2026 | 186a1dbcdd176d68d64444a0fe52d5a59a90bce504c552fa0f0896d2c390dbdf | 8918a45d14ad0d4584d5329f102f8c9f722d7067e16b91918884b0afd26c4f0f | 109894 |
| continuous_2020 | fcea37bd66a94f02bcd1089998a01d40 | R95-continuous_2020 | 020ce18ce4bd170c51a2829197458c7efcebb6956e9e13b6261bbea683ace5e1 | 62211348f660793abf3512373d91726704dd34885c29a6e538e867b5ddc0f617 | 110033 |
| early_2015_2019 | b35e8be68e014d9da7b24c48e02048d0 | R95-early_2015_2019 | 1225eba63828b338b63d091b87eb693e170623cded027570d28c3e2c19fe864f | eda9da69a3e7185adae108027028a75d5b77b00cb11fa1fed910729e2b090e6c | 109991 |

[逐格账户与实盘压力](scorecard.json) · [逐项诊断](diagnostics.json) · [关口二核验](gate2-handoff.md) · [中央结案与墙钟](closeout.json)

## NAS 核验摘要

| 证据 | SHA-256 | 字节 |
| --- | --- | --- |
| stage12d-summary.json | 91075fc0c8b3077b0cd246e91934ccff00062e1a26a87777580056e54ee8a9f2 | 455521 |
| scorecard.json | 13b7d63500c14090e600c245019cb6993770ddc075cf033a5e8ca7252435e0c0 | 1011721 |
| diagnostics.json | 3fa408bd5910b642f6a0702779a0b22c3304039ed05cda1eae9a1b7cb6074674 | 149736 |
| stage12d-formation.json | 2dddf865e4a7b8c0dd2825975de7743a97324938946b00ffa54b59e8dbc6e684 | 9844 |

## 中央发布修复

原周期计划仅登记签字提案和特征审计。原收集器因缺少协议和目标索引直接引用而拒收。经用户授权，中央发布按派发前目标事件、九窗研究定义、原周期计划与作业创建时间核对追加关联。本次补登发生在收益已知后。原窗口、目标、账户及 Rust 构建保持原身份。关联凭据 SHA-256 为 6ce114ba125131728706122d6bf92c946b9c86a5142d458f7f1ee3569e443281。
