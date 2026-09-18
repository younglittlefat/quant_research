# 第三轮：实现已验证，独立研究待验收

旧docs先行整理并提交`904dd34`，见[原位归档记录](../docs-organization-20260918/README.md)。本次实现复用现有session、trial、publication和NAS/MySQL，补齐一轮范围、交付完整性、文档发现与最终回执；未改变账户引擎、策略公式或生产信号。

## 实现与边界

- M1：task/continue已有输入保存简短`round_scope`，经济登记前要求范围；结案要求逐项结果，并核对任务开始后的正式trial均有关联交付、没有pending lease/trial/reflection。范围变更保留中心session旧版本，由报告说明原因。
- M2：继续使用现有有效mandate及`target/benchmarks/strategy_id/reference_refs`。公共skill明确部署与研究最佳对象、同cohort资金与费用；没有新增Base注册表。
- M3：delivery核对trial及parent身份，结案保留合同哈希和范围；公共skill要求最新历史、资格与建议一致。代码不推断经济创新，也不将研究完成解释为替代合格。
- M4：原handoff、lease及`resume-publish`保持；只补本次结案回执尾部，复用已冻结结果。没有统一恢复框架。
- M5：收齐`reports/<run_id>`及显式任务目录的Markdown和delivery结果引用；Git只检查该任务起点后变动的docs，要求用途、状态和保留理由。文件NAS回读与MySQL回读通过后结案；最终回执关联任务结束状态、计时摘要和原钟，原冻结摘要不改写。单agent自行闭环，子任务存在时由父任务整合授权报告。
- 存储搜索补现有operational_review中的文档身份和旧版本，最多500条匹配记录，返回覆盖／截断；本地全文仍用rg。current是登记时快照，当前规范仍查Git和合同。

## 开发验证

42项公共任务、研究工作流、原发布恢复及冻结日志兼容测试通过；真实MySQL存储共13个不同测试通过，包括新增文档旧版本检索和实际结案／时钟回读。原协调fixture第一次因未填写新增round_scope而被拒绝，补齐范围后该项通过。另一次组合命令引用不存在的测试文件，0测试执行；更正为实际文件后完成上述42项。原失败不计通过。

对真实旧文档执行新检索入口，找到AER黄金数量原方案并从NAS按SHA回读，与保留文件字节一致。正式经济账本在开发前保持：[状态快照](before-state.json)。AER序列1552、trend序列3265，均沿用原合同；开发本身没有新经济trial。

未修改账户引擎，未为报告或搜索改动重跑36账户。新候选账户路径是否触发，由下述独立研究如实记录。未做L1—L4或新增数据库／调度／评分系统，不设必须提速的验收条件。

## 独立验收安排

按[已授权A1—A3](../../docs/research-efficiency-round3-proposals.md)选择`adaptive_etf_rotation`，原因是已有正式合同、真实研究路径与完整历史可查。代码提交后，从该固定main提交创建干净worktree，gpt-5.6-sol / xhigh仅收到一句研究目标和工作区环境入口。主agent不预给候选、脚本或答案，独立研究结束后做交付、资格、干预和异目录检索回读复核。

此处尚未宣称独立流程通过、策略可替代或整轮提速；结果将按真实证据更新。
