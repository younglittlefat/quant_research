# Round6：Base 接入检查与13条历史原件核对

本子任务完成R6-1的只读接入检查与R6-4的精确历史核对，没有启动或继续旧Round5研究时钟，没有写入任何lane的经济账本或重跑市场研究。工作区为`D:/git/quant-research-r6-onboarding`，起点`154700b1e9235ad6f340fbe7502f7d44a354a187`。

## 实现与接口

既有`tools/research/round5-onboarding/prepare.py`增加`check_base_readiness(mandate, workspace, *, window=None, representative_ref=None)`，FIRE/股票接入脚本可以直接复用。仍用既有`validate_mandate`、`execution.provider_call/prepare`、`validate_representative`和真实RunStore读取，不初始化、不import-history、不回放账户。

返回四个独立结果：合同字段及Base角色合法；冻结目标可读；真实Base经公共execution.prepare与原生preflight；代表账户七步交付回读。最后一步除现有代码身份/引擎/本金外，还核对Base目标、来源、费用、延迟、账户身份及完整交易日日历。只有四步全部通过才ready；只给一个自报passed或其他策略/日期的代表回执不能通过。代表范围明确是正常Base，不宣称已经完成候选的11/14原生角色、提款或正式资格。

prepare的旧`central_init_ready`不再照抄草案布尔值；原草案角色支持程度单列`draft_contract_supported`。新增可选`--readiness-input`，内容为lane到`mandate_ref`、可选`representative_ref`和`window`的映射。没有冻结正式mandate和真实代表回执，ready保持false。脚本仍不执行中央接入；已初始化lane另列真实事件序号、账本SHA、mode、lease和pending，避免将当前账本误报成空。

`fsta_contract.py`沿用原历史research_base角色、资本、模型和14角色合同；新增`--representative`并复用上述检查，输出独立ready，不把目标表读取成功表述成接入完成。前置说明改为读取当前中央状态，已有合同修订/继续，禁止重复初始化。源v3已解决的权益裁决没有重做，provider和公共引擎均未在本子任务改动。

## 验证与真实观测

基线原onboarding两组10项通过；变更后同两组加专属6项，共16项通过（`tests.xml`）。新测试包括真实ETF引擎回放、完整代表delivery归档/读回后才ready；其他Base/日历和缺归档步骤被拒；StockResearch真实preflight触发缺黄金与5万元国债整手不足；历史恢复拒绝任何与旧SHA不同的字节。这些都是工程fixture，不计研究候选。

真实FSTA只读命令使用旧已核验原源：1亿元、2017-01-03—2026-06-09、2288会话、8626目标行，合同/目标/实际preflight均passed，无本代码的代表回执则ready=false，账户重放0。详见`fsta-base-readiness.json`。真实默认prepare完整读取三lane已发表的各15项旧决策及原件，三个central_init_ready均false，中央写入0，详见`readiness.json`。

本次实现测试曾有两种fixture错误：错误引用`core.timing`（实际为`core.admission`）；断言猜测了整手错误文案（实际为`required sleeve cannot be implemented at declared capital`）。修正fixture后通过，没有更改原拒绝条件。检查函数同时将导入等异常保留为相应阶段failed，避免丢失操作失败上下文。

初次只读观测中EMN为空，第二次已由独立EMN owner初始化为sequence1；两个原始观测保留，最终报告采用后一观测SHA而非宣称空账本。FIRE当时sequence5/waiting_data，无lease/pending；FSTA sequence2/broad_search，无lease/pending。这些是带观测时点的状态，后续应再读中心。

## 13条历史缺口

只查原AER10条run/logical/SHA和趋势3个准确run/logical，不全库下载。查询旧document/blob_ref、同SHA引用、qr_object/qr_source、原路径及既有共享迁移路径；不把未命中当创新。原搜索选中243篇、实际搜索233篇；修复后同词法查询选中243篇、搜索235篇，仍明确覆盖不全。

- I112复盘mechanism_cards：共享归档路径找到原CSV，SHA与旧`4b910af05910d9ceae3f88cbd984c1854183e1b4426197721c0ba8157a08c176`完全一致。补存CAS并登记，legacy_document已按旧身份读取成功。
- I57复盘mechanism_cards：找到LF版原件，32025字节、21个LF；保留它的SHA `911e77ab6dbc45a122faad392fe4867d4231c3d7cea12739d6cd1595b8561c7a`。仅恢复CRLF后32046字节，完整SHA恰与旧`bff2323788fea9d0258bf3767de99e50f5962cfe73706b212dac1a39d8fad630`一致；保留输入、转换说明和恢复字节，没有改源文件、正文或旧索引。
- 其余8条AER仍无精确旧字节；3条趋势的`research_item_contracts.json`在对应run根本没有登记该名称及SHA，旧summary/coverage/checklist可读，但不改名冒充合同。保留11条缺口，不能称全历史恢复。这些精确条目及探查结果见`history-repair.json`与支持归档；后续仅有原字节新证据才继续恢复。

恢复使用现有stage/register/legacy_document，无需修改central.py增加本地目录猜测或模糊fallback；旧索引和旧失败记录不改。恢复不会重新打开原策略、改经济结论或产生新研究数量。

## 命令、归档与后续边界

命令均先设置`PYTHONPATH=D:/git/quant-research-r6-onboarding/src`和UTF-8，解释器为`D:/git/quant-research/.venv/Scripts/python.exe`：

```text
python -m pytest tests/test_round6_onboarding.py tests/test_round5_onboarding.py tests/test_round5_fsta_onboarding.py -q --junitxml=reports/round6-onboarding/tests.xml
python tools/research/round5-onboarding/fsta_contract.py --workspace D:/git/quant-research-r6-onboarding --snapshot-root D:/quant-research-cleanup/20260919/round5-onboarding-snapshots --output artifacts/round6-onboarding/fsta-live
python tools/research/round5-onboarding/prepare.py --workspace D:/git/quant-research-r6-onboarding --output artifacts/round6-onboarding/readonly-final
python tools/research/round6-onboarding/history_repair.py
```

支持材料使用现有NAS内容对象和MySQL operational_review发布，逐SHA独立回读；回执位于`receipts/implementation.json`。包含变更源码、测试、精确SQL探查、两个实际命令原件、LF/CRLF恢复输入、全部缺口和旧观测。账户测试留工程fixture，不发布到五lane经济状态。worktree保留供父任务整合，本子任务不清理。

下一步独立审查父任务公共Round6提交，另附QA报告和回执；不将本报告覆盖为未来状态。余11条历史缺口如无精确原件，转Round7明确未完成项；不为凑修复数量重建正文。
