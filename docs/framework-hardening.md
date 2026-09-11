# 框架复盘实施与验收

2026-09-11 开始。用户授权实施复盘八项、验证后本地提交；主 agent 完成。
范围与验收依据：[复盘实施方案](../reports/aer-cohorts-v1/framework-retrospective.md)。

原 MySQL lane 保持 paused，24 项预算用尽；此次开发不启动候选研究、不增加预算。
起点代码 bd7809e；中心 lane head 为 af594560ee6d91cae3fec6350c228970e7c05ecc7c7e565f5188362d840dcf67。
研究代码变化后必须显式冻结新运行版本；旧证据和失败仍按原身份恢复。

| 阶段 | 内容 | 进度 |
|---|---|---|
| M1 | 工作阶段、总额度内分配、复盘门禁、选题字段 | 已实现，21 项针对性验证通过 |
| M2 | 来源与成交时钟、运行前身份、封存与发布恢复 | 待实施 |
| M3 | 逐来源回执与共用入口、lane skill 路由与判断 | 待实施 |
| M4 | compact handoff、临时产物生命周期、历史文档归档 | 待实施 |

验证针对：伪装工程的候选、跨版本预算、缺复盘、冻结身份错配、停牌估值与成交、发布故障恢复、逐来源失败保留及越界清理。
工程 fixture 与真实冻结来源验收分别记录；均不算候选超越 Base。
不重试此前被自动审批拒绝的五个临时目录删除。

M1 初次针对性验证：21 passed（continuity 与 workflow hardening）。
旧 trial 无 stage 时显示 legacy_unclassified，不推断为开发成果；保守计入新分配上限，原总消耗不变。
新真实计划要求 stage 和研究选题卡；开发候选同样冻结 Experiment/provider，不能以 diagnostic 规避查重。
