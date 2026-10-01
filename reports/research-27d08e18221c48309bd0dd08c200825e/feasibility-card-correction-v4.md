# FIRE61 原生campaign守门分类关联更正（账户前）

`study_v3.py execute --limit 1`在`guard_campaign`报`mechanism classification required`：`feasibility-v3.json`把研究分工的`historical_improvement`、`independent`、`proposal_family_variant`、`flexible`直接放入中心机制分类字段，而该字段只接受`new|variant|...`。失败发生在公共守门读取卡片阶段，`campaign/`没有创建任何账户文件/子目录；`target-preflight-v3.json`和七步代表回执已通过，候选原生账户与收益仍为0。保留原卡、代码、错误栈与计时，不回写或冒充首次成功。

`execute_cardfix_v4.py`只把02/04/06/07的中心机制类映射为`variant`、03映射为`new`，把原研究分工值原样放`research_allocation_label`，生成只读冻结`feasibility-v4.json`。它仍调用原冻结`study_v3.py`的`adapter()`、原相同目标/实施预检、scope及代表验证；公式、名单、控制、经济账户无变化。该分类投影不重新计算目标或账户。首比较之后立即复盘。
