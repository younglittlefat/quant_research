# 研究速查与接手入口

2026-09-11 框架复盘补充：严格完成口径为3个开发诊断、0个完整候选评价，清理仍有5个测试目录／13.84MB。[复盘及具体实施方案](../reports/aer-cohorts-v1/framework-retrospective.md)现逐项列出代码／skill／文档分工、目标文件、验收、依赖和预算边界。仅完善文档；八项建议尚未实施，原lane保持paused，未追加预算。

2026-09-11 最新：真实 Base 的原30账户和补齐行情后的30账户已核对；A01／A02／A12同风险开发功效均不足，全窗口候选收益N/A。159948停牌来源与估值／禁止开盘成交修复完成，失败预算保留。RESEARCH-RECOVERY-22已完成42账户／294表NAS恢复及新进程同任务验收；原24项预注册预算用尽，中心状态paused、无lease、无待执行试验。最新[研究与来源复盘](../reports/aer-cohorts-v1/source-and-funding-review.md)；先读中心handoff确认lease及最终暂停状态，下文是较早阶段记录。

2026-09-11 当前：A12 同风险信息诊断功效不足（1.91%/5.01%），全窗口候选收益 N/A，已回广域检索；发现并独立补取 501300 的 109 条真实缺失行情，SOURCE-REPLAY-13 逐日前缀重建运行中。原 Base 保留，补齐数据作为额外参照。最新 [研究复盘](../reports/aer-cohorts-v1/research-review.md)及 research-release.json；先读中心 lease，勿重复启动。

2026-09-11 最新进度：实际函数 1,262 日重建完成，30 个原生 Base 账户及真实导入持仓账核对通过；26/39 个旧 Cohort 可映射。NAS 210 表恢复和新进程同任务/预算核对通过。COHORTS-10 的版本拒绝、10R1 的序列化失败及失败预留均保留，10R2 接入验收完成。后续为 A12 信息/风险辨识，开发功效不足不得计算全窗口候选收益。详见 [Base 复盘](../reports/aer-cohorts-v1/base-review.md)及中心 research handoff；下文较早进度为历史记录。首发、开盘执行、未来确认及影子缺口仍保留。

2026-09-11：adaptive_etf_rotation 已从 waiting_data 恢复到原 MySQL lane。[逐日前缀诊断](../reports/aer-cohorts-v1/README.md)八日期成功、最新完整决策与真实捕获一致；FULL-09 正执行完整当前规则重建，后续计算各 Cohort 原生账户。历史首发输入及开盘容量缺口仍保留，尚无候选替代资格。先用 research handoff 检查有效 lease，不能重复启动、初始化或重置预算。旧[接入诊断](../reports/aer-continuous-v1/README.md)是上一阶段冻结结论；下文“尚未启动”专指当时版本。其他 lane 未因此启动。

0.6.0起，正式查询与状态以[统一存储入口](unified-storage-usage.md)为准。`quant-research storage search`同时查询新记忆和backtesting历史；`research handoff --lane LANE`读取跨工作区共享状态；`learning status --name optimization-v1`读取中心预测。包内JSON、下面的旧发布报告以及`research_status.py --offline`均为冻结快照。真实lane仍未启动。迁移/恢复/缺口以reports/storage-v1为准。

main / 0.6.0。最新正式决策在MySQL，reports/latest.json保留冻结发布登记：原四lane为second-pass-v1，新FSTA为fsta-round02。五lane共75项完整复盘，3观察、2执行阻塞、70关闭，部署0。四lane编号196/40/42/53保留；FSTA第2轮继承旧v2/v3/v4同一次经济研究。不宣称这些是独立演进的旧backtesting的全局最新轮次。

0.5已具备单agent持续研究协议，包含广域再探索、跨轮账本、固定账户评价和未来确认；真实lane尚未由用户选定。先读[持续研究操作](continuous-research-usage.md)，以research handoff接手，不凭聊天记录继续微调。启动试点前核对Base、旧工程最新轮次及lane执行资格。工程验证和剩余边界见[交付报告](../reports/continuity-v1/README.md)，原75项研究判断未改。

0.4增加按机制和失败层的跨lane召回、显式共享账户缓存及追加式预测验证。安装包可执行`quant-research memory --query receivables_quality`；在工程根目录执行`quant-research learning status --journal reports/optimization-v1/learning`查看已反证/待验证命题。[操作说明](optimization-usage.md)给出完整用法，[实测和复盘](../reports/optimization-v1/README.md)保留性能预测的反例。历史75项decision原样保留，标签只作索引。FSTA后续容量研究没有在0.4中运行。

先读[深度总报告](../reports/second-pass-v1/README.md)。安装包并配置现有环境后，可从任何目录查询中心；仅有标准库时加`--offline`读取Git冻结报告：

```powershell
python D:/git/quant-research/tools/research_status.py
python D:/git/quant-research/tools/research_status.py --item E53-04
python D:/git/quant-research/tools/research_status.py --lane bank_fire_cashflow
python D:/git/quant-research/tools/research_status.py --item FSTA02-06
```

| Lane | 深度报告 | 本次预算判断 |
| --- | --- | --- |
| adaptive_etf_rotation | [iter196](../reports/second-pass-v1/adaptive_etf_rotation.md) | 01/02/12观察，其余关闭 |
| bank_fire_cashflow | [FIRE40](../reports/second-pass-v1/bank_fire_cashflow.md) | 04/13待修执行合同，其余关闭；原15项股债配置均不合格 |
| trend_following | [iter42](../reports/second-pass-v1/trend_following.md) | 15项关闭，01/06冗余记忆合并 |
| equity_market_neutral | [EMN53](../reports/second-pass-v1/equity_market_neutral.md) | 15项关闭；04持续性控制后仅0.36pp，12仅新机制线索 |
| financial_sector_tactical_allocation | [FSTA第2轮](../reports/fsta-round02/README.md) | 15项关闭；06/05/13保留方向线索，不达经济/容量门槛 |

FSTA数字和判断权威来源为reports/fsta-round02/research_summary.json及decision_index.json。其112账户560表、75窗口在artifacts/runs/fsta-round02及artifacts/review/fsta-round02，来源snapshots-fsta-v4。单项速查提供trace命令；复现必须使用本轮归档wheel/运行源码身份。下文60项及旧wheel说明专指原四lane。

数值权威来源是reports/initial-v1/research_summary.json的原生回测指标；最新专家判断与原标签并列保存在reports/second-pass-v1/decision_index.json。每项items/ID.md解释机制、支持/反证、五类微观场景和重开条件。速查直接读取注册发布；仅clone工程也能读结论。

详细路径为artifacts/review/second-pass-v1/ID：summary、decision_trace、candidate/control_lifecycles、daily_attribution、五类窗口全部订单/持仓/形成信息。窗口案例的真实入场形成时刻已核对，不能拿窗口前随手找到的排名冒充买入原因。微观极值是收盘资产路径，盘中真实MFE/MAE不可观察；不足尾端的1/5/20/60日路径为缺失。

原生账户仍在artifacts/runs/initial-v2，来源是snapshots-v2；原0.1.0 wheel负责历史重现。snapshots-v3修正新增两组发行人权益，270个原现金账户经540次登记持仓检查证明不受影响。新研究不能换目录重开旧公式；runner已强制执行负结果准入，重开须有真实证据和机制审查。新版本恢复时缺少manifest、表、哈希不符或角色缺失都会拒绝。

全部60项完成本次深度复盘；3观察、2执行阻塞、55关闭、0统计/部署晋级。当前修订财报不能恢复首发PIT；所有历史样本已重复查看。FIRE国债未成交、现金储备过大；EMN是多头残差，beta接近1。观察/深度完成不是科学通过。

正式完整性检查用tools/final_audit.py及发布验证回执；速查中的present只说明文件存在。归档位置、增量关系和清理清单见[恢复说明](reproducibility.md)。后续研究方向及停止规则见[下一步合同](../reports/second-pass-v1/next-contracts.md)。

本机其他工程的agent可直接访问本页绝对路径；未读取本页时不会自动知晓。旧backtesting的MySQL公共reader未写入本轮结果，本次未修改旧状态或向其他agent发消息。新工程AGENTS已路由本入口，无需先加载旧平台harness。
