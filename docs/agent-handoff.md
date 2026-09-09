# 研究速查与接手入口

当前主干 main；初版研究提交 52c5a93778a584562a917212d564c614c7fda19e。后续文档/查询改进不改变该次冻结计算源码。

以下轮次表示新工程初版发布，不宣称它们仍是正在独立演进的旧backtesting工程的全局最新轮次。

**先看结论，再按子项定位证据。** 本页是导航，数值与决策的权威来源是 reports/initial-v1/research_summary.json、decision_index.json；叙述解释在 [研究总报告](../reports/initial-v1/README.md)。无需先阅读完整开发日志、旧平台 harness 或全部账户。

| 用户名称 | Lane ID | 当前结果入口 |
| --- | --- | --- |
| 自适应 ETF | adaptive_etf_rotation | [iter196](../reports/initial-v1/adaptive_etf_rotation.md) |
| FIRE | bank_fire_cashflow | [fire_iter40](../reports/initial-v1/bank_fire_cashflow.md) |
| 趋势跟踪 | trend_following | [iter42](../reports/initial-v1/trend_following.md) |
| 中大盘股 | equity_market_neutral | [EMN53](../reports/initial-v1/equity_market_neutral.md)；本轮为多头残差研究 |

## 一条命令查询

从新工程根目录执行，查询工具仅使用 Python 标准库，无需数据库或市场数据：

```powershell
python tools/research_status.py
python tools/research_status.py --lane bank_fire_cashflow
python tools/research_status.py --item F40-04
```

默认输出四 lane 的继承轮次、完成数、观察/关闭数量和报告路径；按子项输出原指标、决策、失败门槛、重开条件、账户身份及详细证据路径。工具只读取既有权威文件，不生成第二套结论。当前入口针对 initial-v1 发布，不会假装已自动发现尚未注册的后续轮次。

## 去哪里查证

1. 经济判断：逐 lane Markdown、method_results.csv 和 decision_index.json。
2. 逐项诊断：artifacts/review/initial-v1/子项ID 下的 review.json、episodes.json、instrument_pnl.parquet、holding_lifecycles.parquet。
3. 原生账户：artifacts/runs/initial-v2/对应lane/items/子项ID/result.json 指向共享 _accounts 中的目标、订单、持仓、现金、分红及净值。有效快照为 artifacts/snapshots-v2。
4. 归档与恢复：reports/initial-v1/archive_manifest.json 和 [复现说明](reproducibility.md)。代码/摘要在 Git；完整市场数据和账户不在 Git。仅 clone 工程的 agent 可以查结论，逐笔验证还需恢复归档。

查询返回的 present 只说明文件存在，不证明哈希完整；正式复核使用源/账户审计。不要读取 initial-v1 执行中的三份旧 E53-08 账户作为最终结果，发行人重复分红已由 initial-v2 替代。

已知恢复入口缺陷：已完成result的账户manifest缺失时，CLI可能仍显示verified checkpoint；缺失恢复要以完整性审计为准。该路径已单独复现，尚未修复，详见架构验收中的新增P0。

## 接手时必须保留的结论边界

- 所有研究是重复使用历史的探索；当前供应商财务版本不能当作已恢复首发 PIT。
- 观察项不代表通过统计或部署门槛；不得把匹配研究控制当作原部署 Base。
- FIRE 国债配置未满足最小交易单位；本轮现金账户表现不能证明计划中的股债比例已经落地。
- ETF 冻结文案「收盘前」与代码23:59截止不同，本轮按晚间形成、次日开盘解释。
- 已完成全量账户审计、标准化诊断和部分重点机制分析，**尚未完成60项逐项深度机制复盘**。计划见 [深度复盘计划](deep-review-plan.md)。
- 新研究先查询关闭/观察定义及重开理由；check_research_memory.py 是独立检查工具，直接CLI尚未强制调用。

## 其他工程中的 agent

新工程内的 AGENTS.md 已指向本入口。本机其他工程的 agent 可通过绝对路径 D:/git/quant-research/docs/agent-handoff.md 接手；未访问该路径时，不会自动知道新框架结果。旧 backtesting 的 MySQL current-state/公共 reader 尚未发布这四个新轮次；不能说它们已经能从旧入口自动速查。本次未向其他 agent 发送消息，也未修改旧系统状态。
