# FSTA Round5 独立研究验收

本轮在中央任务 `research-8ef0d833e7d749808dce7ce10e0007a9` 中，按冻结的 2017-01-03 至 2026-06-09 同 cohort、1 亿元资金、`fsta_nonbank_equal_weight_control_v1` research Base，完成五个经济机制不同的探索候选。结论是：**没有候选具备替代 research Base 或部署资格**。`FSTA05-02` 稳定换手参与是本轮探索性领先方向，但它未达到原 `1pp` 年化超额、`0.1` Sharpe 差、`2% ADV20` 容量和 Holm 显著性门槛。

## 实际交付

- 中央进度：`N/M/R = 5/5/5`，经济复盘覆盖率 `100%`，无未绑定结果。
- 每项同一完整 cohort：`2288` 个交易日、`113` 个 formation、`8626` 行 Base 目标，所有 formation 均形成实际目标干预。
- 每项保留 14 个原生角色：candidate/control/reverse、20bps 主路径、50bps 压力、T+2 延迟、5bps、10bps、固定种子 random、全金融、银行。
- 每项另绑定 5 个真实 research Base 费用/延迟情景。Base 目标、资金、日历、执行和状态身份与对应 control 完全一致时才引用同一账户。
- 共 `70` 个原生角色引用和 `25` 个 Base 情景引用；它们对应 `42` 个唯一 campaign 账户身份，全部在本轮首次真实回放并逐表回读、审计。Base 别名不增加候选数，也不增加唯一账户数。
- 另有 `1` 个不计入 N/M/R 的代表账户：当前实现复现旧 `FSTA02-01`，与历史账户逐表精确一致，完成 prepare/replay/audit/comparison/report/archive/readback 七步。

## 候选结果

下表收益、波动、回撤和 Sharpe 均来自相同 20bps、T+1 主账户；差值均为候选减 Base，回撤差按绝对值计算，正数表示恶化。

| 候选 | 年化收益 / Base | 年化超额 | 波动差 | 最大回撤差 | Sharpe 差 | 50bps / T+2 超额 | 最大成交/ADV20 | 结论 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| FSTA05-01 日内收盘区间需求持续性 | -4.7383% / -3.5491% | -1.1891pp | -0.1506pp | +1.9237pp | -0.0488 | -1.5384pp / -1.0409pp | 8.04% | 明显落后，否决 |
| FSTA05-02 稳定换手参与 | -2.8455% / -3.5491% | +0.7037pp | -0.2231pp | -0.2794pp | +0.0255 | +0.1995pp / +0.7549pp | 12.28% | 探索领先，未过主门/容量/多重性 |
| FSTA05-03 经营规模与市值韧性 | -3.1628% / -3.5491% | +0.3863pp | -0.2664pp | -2.1082pp | +0.0125 | +0.3993pp / +0.4863pp | 7.25% | 收益与 Sharpe 不足，近两年为负，容量失败 |
| FSTA05-04 子行业下行防御 beta | -3.1892% / -3.5491% | +0.3599pp | -0.6494pp | -1.5540pp | +0.0078 | +0.1567pp / +0.4007pp | 11.04% | 风险改善但收益门、容量、多重性失败 |
| FSTA05-05 资产扩张动能 | -3.3617% / -3.5491% | +0.1875pp | +0.0340pp | -0.5412pp | +0.0077 | +0.1419pp / +0.1744pp | 9.65% | 收益/波动/容量失败，且年报版本仅条件可用 |

三段归因显示稳定换手在 2017-2019、2020-2022、2023-结束分别取得 `+0.7150pp`、`+0.2986pp`、`+1.0936pp` 年化超额，近两年为 `+1.0151pp`。它在 5/10/20/50bps 和 T+2 下均保持正超额，也同时胜过反向和随机控制；但总体效应与 Sharpe 改善不足，最大单标的日成交达到前序 ADV20 的 `12.28%`，区块 bootstrap 的 Holm 校正 p 值为 `0.274863`。因此它只能作为未来独立窗口的待确认方向，不能晋级为 Base。

其余候选的详细三段和年度盈亏归因、5/10/20/50bps、T+2、现金、换手、费用、反向/随机控制、容量和正式失败原因见各自目录：

- [FSTA05-01 经济复盘](candidates/FSTA05-01/review.md)
- [FSTA05-02 经济复盘](candidates/FSTA05-02/review.md)
- [FSTA05-03 经济复盘](candidates/FSTA05-03/review.md)
- [FSTA05-04 经济复盘](candidates/FSTA05-04/review.md)
- [FSTA05-05 经济复盘](candidates/FSTA05-05/review.md)

## 科学边界

五个候选均使用已经暴露的历史窗口，统计身份是 descriptive/exploratory。旧 15 项决策及 `history_complete=false` 未知用量全部保留，本轮没有把候选改名成确认性新样本。FSTA 的调整价连续单位模型、无股数整手与分红税部署声明边界保持不变；本轮没有降低资格门或修改生产策略。

资产扩张使用年报 `max(ann_date,f_ann_date)+1` 个交易日并限制最新报告年龄不超过 550 日，但数据源仍是当前版本数据库，不能建立首发版本确认。该限制只约束这个财务候选，没有扩成全 lane 的无证据 `first_vintage_certified` 硬门。

## 运行与证据

- 固定代码基线：`8d320213d4efbb49baef57ac609385b0a2a10f19`
- 稳定输入 identity：`1847067567812d81242b8d5871308f0ebffa5bdec258baa2d8c61ae95ec08433`
- 中央 mandate SHA：`d008db144acfcf6a6b975f37fdc094872c0fa8f5f94ab60fffd4f5873324c683`
- 代表账户回执 SHA：`db196572c66accbf2d90c12f076126ee05ffa3ce115269db8e7c26d02650a251`
- 冻结 campaign id：`4722605683b4bfd156dc8ad73648f4c59983dfb6ab777c0658c70d1640095cde`
- 测试：`python -m pytest -q tests/test_campaign_delivery.py tests/test_fsta_migration.py`，`20 passed in 30.31s`；研究驱动通过 `py_compile`。
- 最终中央 closeout、NAS/MySQL 回执及异目录回读写入 `receipts/`；账户原件保留在任务 artifacts，并由 closeout 的逐文件证据引用进入内容存储。

