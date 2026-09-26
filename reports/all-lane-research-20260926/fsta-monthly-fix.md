# FSTA 原月末执行口径的实现检查修复

FSTA 第9轮在收益前、零campaign/零账户时，真实原生六类目标均通过native preflight，却被通用实现检查拒绝。原 `fsta_definitions.POLICY.rebalance` 明确要求历史Base月末日期并保留T+1/T+2执行日，原合同 execution.description 也明确“历史月末权重账户”。旧合同构造器把名义持有期21写成 constraints.holding_sessions=[21,21]，通用检查误把它当作每两次形成必须恰隔21交易日；原113形成实际间隔14—23日。原科学资格评价器并无固定21日科学门。

修复仅针对FSTA、v2、原[21,21]名义摘要：从已准入snapshot.base_targets读取原月末序列，要求来源identity一致，并与账户真实日历的月末序列逐日一致；按原生规则排除T+1/T+2不可执行的末尾部分月。候选及必要控制的新规则实际decisions和真实目标日期必须与该原序列精确匹配；不扩大成任意14—23日区间。回执新增 source identity、原POLICY哈希与完整序列哈希，原constraints哈希仍保存。v1与其他lane既有校验保持。候选资金、资产池、费用、数据时点、原科学门和中央经济mandate不改。

金融整体/银行是原本就有的必要控制，资产池本就不同于94只非银候选。它们仍使用同一公共prepare_check，但资产范围来自已准入financial_targets的准确经济角色，并逐形成日核对PIT成员；不能将42只银行加入候选池，也不能用角色例外伪造候选通过。此处不改公共资产检查逻辑。

验证：旧实现先实际复现失败，fixture为1 failed/10 deselected；新实现扫描、py_compile后定向88 passed in 61.24s。88含此前77项，只新增11项不同月末回归，不能相加。覆盖春节等非21日间隔、准确月末、末尾部分月、漏月、错日、源日期/identity缺失或变更、资产越界、v1、其他lane和真实目标缺失。原生已准入FSTA源六方向共113形成各自通过native和implementation校验，账户回放0；回执见receipts/fsta-calendar-real-probe.json。该回执根字段source_constraints_sha256命名较宽，存的是完整经济mandate哈希；每角色实际检查约束哈希另在implementation.constraints_sha256，金融/银行按原控制角色池区分。

真实旧lane probe、失败和源码由FSTA报告保留。本次修改公共runtime仅continuity/implementation.py；五lane再次同经济合同续接并逐项证明累计消耗、曝光、确认、trial与轮次未变，见receipts/fsta-monthly-runtime.json。前四个completed task与冻结账户不改写，FSTA继续当前research-0569e0df063a4635a2c1510dca665e11。既有AER/FIRE/趋势258角色的日期修复兼容验收及股票55角色父验收保留；本次新增分支仅适用于FSTA，未重复经济回测。生产配置留待最终独立SHA核验。
