# 框架复盘实施与验收

2026-09-11 开始。用户授权实施复盘八项、验证后本地提交；主 agent 完成。
范围与验收依据：[复盘实施方案](../reports/aer-cohorts-v1/framework-retrospective.md)。

原 MySQL lane 保持 paused，24 项预算用尽；此次开发不启动候选研究、不增加预算。
起点代码 bd7809e；中心 lane head 为 af594560ee6d91cae3fec6350c228970e7c05ecc7c7e565f5188362d840dcf67。
研究代码变化后必须显式冻结新运行版本；旧证据和失败仍按原身份恢复。

| 阶段 | 内容 | 进度 |
|---|---|---|
| M1 | 工作阶段、总额度内分配、复盘门禁、选题字段 | 已实现，21 项针对性验证通过 |
| M2 | 来源与成交时钟、运行前身份、封存与发布恢复 | 已实现；真实 2 Base／14 表相等，6 停牌日期通过 |
| M3 | 逐来源回执与共用入口、lane skill 路由与判断 | 已实现；skill 库存与文本检查通过，旧工程提交 7afef85c4 |
| M4 | compact handoff、临时产物生命周期、历史文档归档 | 已实现；原文归档、历史分类及复盘补注通过 |

验证针对：伪装工程的候选、跨版本预算、缺复盘、冻结身份错配、停牌估值与成交、发布故障恢复、逐来源失败保留及越界清理。
工程 fixture 与真实冻结来源验收分别记录；均不算候选超越 Base。
不重试此前被自动审批拒绝的五个临时目录删除。

M1 初次针对性验证：21 passed（continuity 与 workflow hardening）。
旧 trial 无 stage 时显示 legacy_unclassified，不推断为开发成果；保守计入新分配上限，原总消耗不变。
新真实计划要求 stage 和研究选题卡；开发候选同样冻结 Experiment/provider，不能以 diagnostic 规避查重。

## 改动与证据

- M1 提交 `82aee31`。工作分类与可选额度分配在 continuity 中实现；只追加旧分类注释，不修改原计划或计费。
- 成交资格是独立输入，原始 volume 保留。新时钟进入账户身份，固定审计拒绝违规成交及角色之间不同的执行输入。日线首笔口径继续可恢复。
- 身份预检在计划前运行、claim 再核对；持久化拒绝无序集合／非有限数值，时间字段规范化。CLI finish 与通用评价复用封存回执，恢复只发布已锚定结果，固定账簿核验及旧失败保留。
- 逐来源请求使用公共函数，PDF/HTML 内容有校验，每个请求立即保存回执；错误只记类型及 HTTP 状态，避免泄露 URL 查询凭据。run-sources 复用相同 claim／失败／归档／完成协议，缺来源不继续依赖回测。
- 新旧工程路由、选择卡、同风险控制、活动与功效区别等已写入原 lane skill，未复制旧 harness。原 skill 105 行；现有库存检查、UTF-8 检查与全部提交钩子通过。
- 交接和开发文档分别精简为当前入口；旧全文逐字节归档在同目录，旧相对链接仍有效。

| 归档原文 | 原字节 SHA256 |
|---|---|
| [交接历史](agent-handoff-history-20260911.md) | d4d918f143a3ecea7a97e0cbf431b421fcde953cfb380ee06b1ddc131c77c9f0 |
| [开发历史](development-history-20260911.md) | 23cff3331b90b9b878a0dc157c79839fd4f0878c5cb6b4c2bdc20d260847146d |

初次全回归 102 passed／1 failed，失败为旧协调 fixture 未提供新 stage，已明确为 source_check；复验通过。随后完整回归 104 passed（含隔离 MySQL），CLI／复盘和重解析点保护定向验证 10 passed。最终代码完整回归 **105 passed，89.08 秒，0 跳过**，命令为 `QR_MYSQL_TESTS=1 python -X utf8 -B -m pytest -q`。真实来源回归在最终代码上再次通过。沿用的 pandas concat 未来行为提示保留，当前固定依赖下数值与账目一致，未扩大为无关重构。

真实来源回归：[real-validation.json](../reports/framework-hardening-v1/real-validation.json)，由 `tools/verify_framework_hardening.py` 产生。原 Base 两种成本的完整 2021-07—2023-12 Cohort 共 14 表在排除不同运行身份字段后逐值一致，NAV 差异 0。停牌回归只证明六个已核实日期的输入处理，不能认证所有日期的 9:30 成交或容量。

中心追加了[24 条旧工作的分类投影](../reports/framework-hardening-v1/work-classification.json)：20 个工程计划、4 个开发研究计划（含 1 个中断尝试），已完成并复盘的独立母方向仍为 3，完整评价 0。原计划、结果、消耗、版本、样本、轮次和暂停原因逐项核对未变。

对 COHORTS-10／10R1 的缺字段追加了[后补复盘](../reports/framework-hardening-v1/legacy-reflection-backfill.json)，明确标记补写时间，保留原缺失状态与失败事件；10R1 关联原 10R2 修复证据。初次引用因本地报告已有新版本被哈希检查拒绝，随后使用 NAS 中原始哈希对象，未更改期望哈希或忽略冲突。最新[中心 handoff 投影](../reports/framework-hardening-v1/handoff.json)无缺复盘，仍为 paused、24 项用尽、确认 0/2；最终 lane head 为 `f56a3ecd007f1f4592b1e87b722c266afa52df06b8ea63a2d14a9f64f2c4af1b`。

## 限制与范围调整

封存回执必须已在中心锚定，恢复才可跳过重新评价；未锚定或损坏的结果仍需固定评价，不接受自报收益。来源语义仍依赖已核实原文；哈希及类型检查不能替代经济判断或历史首发证明。外围 provider 是可信且冻结的本地代码，不是针对恶意策略代码的安全沙箱。

临时管理只清理它新建并登记的测试目录。越界、未知归属、正式引用、重解析点或执行拒绝都保留；此前五目录的自动审批阻塞未绕过。新增生命周期测试创建的受管目录已按验证结果清理，系统 pytest fixture 仍按 pytest 自身保留规则管理。

后续用户明确授权搬移：2026-09-11 已将上述五个目录整体移至 `D:/quant-research-temp-20260911`，等待用户手动删除；1969 个普通文件共 13,842,580 字节，108 个符号链接未跟随，搬移前后清单与文件哈希一致。正式证据未移动。见[搬移回执](../reports/aer-cohorts-v1/temporary-transfer-20260911.json)，此前“保留”描述是搬移前的历史状态。

未批量改写旧冻结的 aer 一次性脚本，避免破坏历史恢复；新增来源 runner 和完成／发布入口已实际调用共用函数，后续研究脚本使用它们。真实研究预算和升级标准未改，仍无可替换部署候选。
