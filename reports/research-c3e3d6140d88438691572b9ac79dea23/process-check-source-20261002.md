# FIRE66：来源、执行与更正回执

本轮中央任务 `research-c3e3d6140d88438691572b9ac79dea23` 只运行 `bank_fire_cashflow`。资金100万元，2022-01-04—2025-12-31 的969交易会话，17次60会话形成。真实部署Base、8%储备/提款、费用、T+2、容量、整手、资格和生产均未更改；长期1872格参考由中央继承，旧参考重算0。五项均在同一cohort独立空仓起账，普通/双费/延迟/提款/双费提款/反向及必要强控保留完整订单、持仓、现金和NAV。前驱FIRE65已completed，因此本轮从中央领取新task66而非续旧时钟。

收益前先精确 `storage search` 并按内容SHA取回F65全部五项、F65-01补注、F51-01、F64-04、F60-05、F54-02和F53-01。v1来源盘点与历史草案保留；v1第05题与F53-01现金源平衡权重重叠而撤回。披露滞后候选因为修订财报与多表最晚可见日混淆而撤回；税lot锁定候选因策略侧拿不到FIFO税基而撤回。v1事件盘点的拆股排除把不同事件行分别判断，v2改为同一行并排除同期其他现金事件；v3缩到三完整年且同一ex日前后各20交易会话。早期原始盘点、脚本、stdout/stderr、手动中止的首份source-audit尝试及最终成功源审均保留；不把失败或来源覆盖界说成零错误或全史独创。

[最终收益前计划](plan-v3.md)、[可执行来源审计](../../artifacts/research-sessions/research-c3e3d6140d88438691572b9ac79dea23/source-audit-executable-v1.json)、[五角色目标/实现预检](../../artifacts/research-sessions/research-c3e3d6140d88438691572b9ac79dea23/target-preflight-v1.json)、[整手价格代理诊断](../../artifacts/research-sessions/research-c3e3d6140d88438691572b9ac79dea23/target-only-diagnostics-v1.json)均形成于任何本轮账户收益之前，且由父任务核对冻结字节。代理诊断对25组“候选×角色”选择的100股形成收盘价与预留费，在92万元可投资名义代理下没有超额项；真实首提款、储备及实际买入另由原生账户验证。来源池逐形成日均满足原最少数与行业限制；现有供应商财报为修订版，不能认证首发PIT。

代表性100万元Base的七步准备、回放、保存、审计、比较、报告、NAS归档和异目录回读通过，回执在 `receipts/representative.json`；这只验证执行链，不给候选经济或正式资格背书。随后首项完整比较立刻经济复盘，再顺序做余四。五个完整候选的目标干预相对各自同池control分别为7、17、16、2、17个形成日；目标干预只说明目标不同，不能当实际成交、来源发布、统计功效或独立确认。campaign中的`minimum_interventions=12`是该入口自己的目标门；正式资格中的`switching`另定义为相对真实Base的双费与T+2收益差都非负。01虽然7<12，02/03/05虽目标差>=12，五项正式资格`switching`仍按原函数实际回执判断，不从目标数推断。独立功效未运行，历史窗口已暴露。

首项登记后的原判词把候选提款无强卖误扩为全部对照无强卖。旧[复盘](candidates/FIRE66-01/review.md)与原machine review原样留存，[关联更正v2](candidates/FIRE66-01/review-addendum.md)以真实提款订单纠正固定50%普通/双费强卖，另区分全期共同预热回撤与新规则执行后848会话切片。活动期诊断先试只覆盖候选与Base，随后v2补固定对照，原脚本/JSON及`artifacts/fire66-init/review-01-active*.stdout.txt`均保留；不是新候选或新账户。v2将campaign目标门误称正式资格切换门，[关联更正v3](candidates/FIRE66-01/review-addendum-v3.md)重新登记当前有效六项经济分析，三版原文均可核，不重算收益。此后各复盘逐角色核强卖，不再从候选0次推广所有对照。

FIRE66-04的共跌目标仅在2023-03-31、2025-03-27两次形成日与固定40/10债券control不同。原生订单显示2023-04-03/07-04、2025-03-28/06-27四次真正双向换债，增配债有正买入、另一债有负卖出，收盘权重顺序反转（T+2按原延迟）；父独立回执 `D:/git/quant-research-fire-ten-20261001-b-parent/reports/fire-ten-rounds-20261001-b/receipts/round-08/bond-switch-realization-check.json`。2024-12-24两债共同负收益分数同为零、代码按事前平手规则选择511010，不把反向不同目标称经济信号。静态35/15只做目标诊断，无账户收益主张。

对五项每个非Base角色及场景，再将冻结 `target-preflight-v1.json` 的目标/形成回执哈希与原生账户身份逐项对齐，调用公共 `inspect_participation` 读取新规则持仓/新信号买入；[105/105角色回执](../../artifacts/research-sessions/research-c3e3d6140d88438691572b9ac79dea23/all-role-native-participation-v1.json)全部passed，不重跑账户。这个检查证明必要资产的真实参与，不证明五机制有收益、原资格或功效。真实Base角色保留原例外。

第五项隔夜下行低排序相对同有效日日内/全日控制有历史局部净财富优势，同时风险、现金覆盖和真实Base机会成本有代价。尚未把完整持有损益拆成实际隔夜与日内来源，不能把账户财富优势直接归为“已减少实际开盘损失”；候选提款强卖0也没有该强卖路径上的正面事件检验。后续只能在未暴露样本、首发PIT及预注册对照下另行验证，不能把本轮收益后诊断倒充冻结证据。

全部原生账户与逐项经济复盘已完成，中央 `task-progress` 为 N/M/R=5/5/5、`ready=true`；账户库存130个角色路径、110个唯一账户manifest、1872格参考继承、旧参考重算0。`artifacts/fire66-init/`保留每次命令的原始stdout/stderr；关联更正和未知计时不删除或填造。正式替代、新认证Base和生产变更均为0。最终closeout、NAS三包与异目录回读见 `receipts/closeout.json` 和 `receipts/archive.json`；下一轮只从中央领取新task67。
