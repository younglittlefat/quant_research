# 趋势 Round8：五个完整候选与经济复盘

任务 `research-b76c3de5d36341a5af23b060435b9749`。N=5/5，M=5，R=5，经济复盘100%，正式替代0。

[收益前固定方案](plan.md)保留公式、历史差异与原资格。每角色10万元、空仓，2020-08-13至2026-09-08共1473会话；普通T+1、双倍滑点、T+2。真实部署Base为trend_current_default_family_mix，七资产父策略是增量机制对照。全年和滚动切片只是描述，不是新cohort或样本外。

| 候选 | 净年化% | 波动% | 最大回撤幅度% | 对Base年化差pp | 对父策略年化差pp | 佣金元 | 滑点元 |
|---|---:|---:|---:|---:|---:|---:|---:|
| [尾部损失预算趋势](candidates/tail_budget/review.md) | 5.901 | 5.189 | 5.144 | 5.363 | -0.048 | 1438.95 | 606.05 |
| [水下风险预算趋势](candidates/ulcer_budget/review.md) | 5.830 | 5.401 | 5.566 | 5.292 | -0.119 | 1588.86 | 662.60 |
| [成交承载倾斜趋势](candidates/liquidity_budget/review.md) | 3.742 | 4.588 | 5.270 | 3.204 | -2.207 | 1377.02 | 485.72 |
| [宏观趋势广度预算](candidates/breadth_budget/review-correction.md) | 3.569 | 3.619 | 3.321 | 3.031 | -2.380 | 1260.00 | 358.85 |
| [目标变动缓冲趋势](candidates/turnover_band/review.md) | 5.968 | 5.055 | 4.767 | 5.430 | 0.019 | 1363.69 | 596.97 |

Base净年化0.538%、波动7.281%、最大回撤幅度15.217%；父策略分别5.949%、5.092%、5.031%。完整75条角色/路径结果和实际成本见results.json及各候选表；控制与情景不凑候选数。

## 尾部损失预算趋势

用最近63日最差7个日收益的负均值之倒数分配正趋势资产，尺度为零时不配置；保留原63日完整协方差4.5%事前风险上限。它不是资格评价中的ES95，也不同于Round5对全部负收益取均方根。

尾部损失预算相对部署Base有较大历史优势，但相对直接父策略年化少0.048个百分点、波动及回撤略高；三条执行路径都未胜父策略。佣金少44.74元不足抵消资产分配损失，能源化工贡献比父策略少720.12元。没有证据表明这项风险尺度替换带来增量收益，应保留旧父策略作为研究参照，生产Base不变。

原固定资格失败：qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。

## 水下风险预算趋势

用最近63个价格在该窗口内相对累计最高价回撤的均方根之倒数分配正趋势资产；尺度为零不配置。它反映窗口内下跌深度及持续性，不使用未来回升或未来MAE，最终仍受原协方差风险上限。

水下风险预算相对父策略年化少0.119个百分点，波动5.401%和回撤幅度5.566%都高于父策略，且普通佣金多105.17元。黄金贡献多1118.23元被能源化工少2772.42元等抵消；2024至2026年相对父策略持续落后。关注回撤路径的分配规则在这段历史没有改善整体风险收益，不能因对部署Base领先而判成功。

原固定资格失败：qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。

## 成交承载倾斜趋势

原逆波动得分乘最近63日实际ETF人民币成交金额中位数的平方根，再归一化；这是成交水平的相对配置，不是活跃度变化确认或开盘容量认证。

成交金额水平倾斜普通净年化只有3.742%，比父策略少2.207个百分点；平均投入35.306%低于父策略40.384%，波动下降但回撤仍略高。日本ETF贡献比父策略少7999.70元，黄金多1576.62元无法抵消；佣金仅少106.67元，不能把净损益落差解释为交易节省。较活跃载体的配置没有提高该历史账户效用，且日成交额不能补足开盘容量认证。

原固定资格失败：qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。

## 宏观趋势广度预算

先取得已经通过原风险上限的父策略目标，再按符合正趋势且历史完整的资产数除以7缩减总仓位；这是整体留现金的参与度规则，不改变已入选资产的相对比例。

广度预算将平均投入从父策略40.384%降到27.290%，普通波动及回撤明显下降，但净年化也降到3.569%，比父策略少2.380个百分点、比去趋势控制少1.510个百分点。七只实际策略资产的净贡献均低于父策略，黄金少5468.88元、日本少4384.36元；这是留现金的收益风险交换，不是已识别出的额外趋势优势。佣金节省223.69元远小于损益减少，继续保留原对照与资格失败。

原固定资格失败：qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。

## 目标变动缓冲趋势

原20日形成时点先清零旧目标中不再合格的资产，并按当前协方差风险上限缩减；新目标与安全旧目标的全资产L1总差小于5个百分点就保留安全旧目标，否则更新。只有目标完全不变才跳过该次订单，退出及风险缩减仍可触发交易。5个百分点不是单资产阈值，也不保证实际费用一定下降。

目标缓冲普通净年化5.968%，本轮五项最高；比直接父策略仅多0.019个百分点，净损益多约145元，波动与回撤幅度略低，佣金少120元。真实调仓过滤有少量历史收益，但双倍滑点和T+2路径相对父策略仍分别略负，不能把普通收益差全归因于省佣金。原1pp效应功效仅8.857%，也没有超过此前同cohort相关冗余变体的普通年化6.123%；不足以升级Base或进入未来确认。

原固定资格失败：qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。

## 流程验收与归档

无额外参考矩阵的趋势lane正常从N=0开新任务，未继承旧候选。只调整中央运行位置到本worktree，经济mandate哈希保持；原部署Base七步代表账户验证通过。首个尾部风险候选的15条路径完成后，先读实际目标、订单、直接父策略和费用并完成六项经济复盘，才执行其余四候选；review-order.json和中心先后记录可核对。每个候选均独立复盘，不照抄首份经济结论。

每个正式trial已归档NAS，另目录恢复并逐成员哈希回读通过，receipts保留证明；公共结案批量登记沿用真实校验。缺失历史原件和未观测阅读时间保持未知。没有修改生产、降低控制/功效门槛、消费未来确认名额，也没有宣称全lane最优。当前历史版本、开盘容量、正式切换及未来确认的限制继续有效。

本轮人工复盘发现广度预算的旧稿将未持有资产的0元选为最大贡献变化；原数字无误但经济解释无效。前四项逐一检查只有此项受影响，已按实际参与资产补充[当前更正](candidates/breadth_budget/review-correction.md)及[更正关系](candidates/breadth_budget/explanation-correction.json)，明确七资产全为负差、香港ETF为负差最小；[原稿](candidates/breadth_budget/review.md)与旧review保留，新delivery关联原trial，账户零重跑、候选数不增加。后续报告生成同步限定实际持仓资产，没有新增公共自然语言评分架构。
