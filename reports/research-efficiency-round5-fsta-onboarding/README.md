# Round5 FSTA 中央接入准备

本次只补 FSTA 已证实的中央接入缺口，没有设计候选、回测账户或写入中央账本。continuity 的 target/benchmark 词汇新增 `research_base`；它只表示可用于研究比较的原始研究 Base，不等于 `research_champion` 或 `deployed`。

最终草案在 [mandate.json](drafts/mandate.json)、[history.json](drafts/history.json) 和 [validation.json](drafts/validation.json)。入口引用均为仓库相对路径，合入 main 后仍指向稳定的 `tools/research/round5-onboarding/provider.py` 与 `fsta_qualification.py`。当前恢复快照只读核验为：source identity `18470675…8433`、manifest `85c53e4e…3af0`、94 标的、2288 交易日、113 形成、8626 目标行、最大 gross 1；没有账户重放。

mandate 保留 1 亿元、2017-01-03 至 2026-06-09、20bps 正常成本、50bps 压力成本、T+1/T+2、14 个原生角色、5 张原生表及原资格门。内部 trials/attempts/time/data/storage 上限显式为 `null`，所有实际用量仍须累计。旧 FSTA02-01 至 FSTA02-15 的关闭决策和全历史曝光均保留；Round5 新项固定为 descriptive/exploratory，不能塞进旧 15 项 Holm family，也不能由当前桥自动转成确认或部署证据。

资格桥要求原生 14 角色、逐账户 audit、形成覆盖、主收益风险门、50bps、T+2、reverse/random、固定分段、recent 2y、2% ADV 和来源时点证据。普通 continuity 三场景账户缺少这些证据时会明确失败。旧 family 无法自动适配新的候选 family，因此 multiplicity 与 independent-sample 保持未确认；`deployment_allowed` 恒为 false。

中央初始化仍由父任务在完整 Round5 代码合入 main 后执行：

1. 将当前 cleanup 中的快照保留在原路径，或按相同 manifest SHA 投影到耐久 main artifact 路径；不重复下载 706MB 归档。
2. 在最终 main runtime 上重跑 `fsta_contract.py`，使 provider、qualification 和 runtime identity 对应最终代码，并检查生成的 mandate SHA。
3. 再核对 FSTA ledger 仍为空、published history 仍为 15 条关闭决策，然后用 `mandate.json` 创建唯一 lane ledger，并用 `history.json.import_history` 导入轮次说明。ledger 创建本身会加载 published decisions，并保守标记全部既往时间已曝光。
4. 后续研究必须走现有 FSTA 原生 14 角色 campaign；描述性结果可比较和复盘，但不能取得确认或部署资格。

FIRE 的四条公司行动裁决及 2019 窗口、EMN 缺少可认证 Base 均未改动，继续作为各自独立验收的真实阻塞。

本分支草案 mandate SHA 为 `a5e7d4af65cb740bc83ba6da7e62a711dae4b91617f71bd4110d8e32fef01a56`。`test_round5_fsta_onboarding.py`、原 onboarding、continuity、central storage 和 round delivery 的组合测试为 **40 passed, 10 skipped**；`git diff --check` 与三个接入模块的 `py_compile` 均通过。

父级复核更正：原资格桥额外要求`first_vintage_certified`，未找到FSTA全lane原门槛依据，已删除这一新增推断。`POLICY`与旧评审只对相应财务/成员数据保留版本限制；具体候选的`point_in_time_certified`仍须自身证据。上述草案保留原SHA，不能直接作为当前合同执行，初始化使用最终main重新生成的版本。
