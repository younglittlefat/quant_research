# Round6：未执行 campaign 的显式修复关联

源码提交：`de7ff7b435970846e3a0bddc74d3f663737f190d`。实际工作区为`D:/git/quant-research`，Python为`D:/git/quant-research/.venv/Scripts/python.exe`，`PYTHONPATH=D:/git/quant-research/src`。本次仅修复公共交付登记，不重放FIRE已有成功账户，不由本执行者写入FIRE中央经济状态。

## 问题及最小修复

FIRE旧campaign已登记5项，但在账户前因缺少37个证券载体而preflight失败，尚无workload和账户。修复来源后，同5项新campaign完成N/M/R=5/5/5及全部经济复盘；旧5项仍留在unbound_results，导致ready=false、复盘率为空。

新增`session.link_campaign_repair(ledger, *, old_plan_ref, new_plan_ref, failure_ref, reason)`，明确把旧批次关联到其替代批次。只有相应新item已有完整、真实可比较结果，旧item才解除无workload阻塞；没有后继结果时仍阻塞，未复盘仍由原M/R门控制。关联不增加候选数、不授予晋级资格，也不改写旧计划和失败。

初次登记必须读取仍在场的旧run目录，拒绝任何已登记comparison/trial、workload、账户目录/文件或账户执行日志。旧summary必须显示全部原item未交付、零完成及明确失败原因，`limit_or_incomplete`不能充当失败证明。两计划须已在同一任务登记，实验定义、公式、strategy keys、完整交易日日历、资金、角色/情景、统计和研究口径保持一致。Base功能及经济config不变；已说明的来源snapshot/source identity和冻结代码路径/依赖可以因修复而改变。循环及同一旧计划的第二后继被拒绝。本轮不支持已部分执行campaign的此类关联。

## 冻结证据与退休恢复

API将旧run的完整文件SHA清单冻结为session内`campaign-repairs/<hash>.json`（`unexecuted_ref`），保存原计划、新计划、旧`delivery-summary.json`及明确修复原因。真实CentralStore路径会stage/register所有原件并逐SHA resolve，随后保存既有session。没有新增经济账本或状态机。

每次progress继续验证proof内全部原件；旧目录仍存在时，还核对当前文件清单，拒绝事后新增workload或账户。目录退休后按冻结引用通过CAS验证，不把“本地路径不存在”当作零执行。原计划、原失败及全部旧文件引用仍进入最终closeout证据。首次登记时目录已丢失且没有本入口冻结的proof，则拒绝关联。

## 验证

9项新增针对性用例，加18项既有campaign/retry回归，共27个不同用例通过。新增用例包含真实preflight失败、新5项真实账户及完整复盘；关联前仍有5个unbound，关联后N/M/R保持5/5/5、ready=true、复盘率100%。随后将整个原fixture目录退休，逐SHA模拟CAS回读全部原件和账户，得到相同结果；故意移走冻结失败对象后拒绝恢复。另覆盖未完成后继、改公式、改窗口、减角色、缺失败证据、真实部分账户不能抹除、追加workload、循环、第二后继和首次原目录缺失。

- `D:/git/quant-research/artifacts/research-efficiency-round6/campaign-repair-first.xml`：`pytest tests/test_campaign_repair.py -q`，当时8项，8 passed，17.70秒。
- `D:/git/quant-research/artifacts/research-efficiency-round6/campaign-repair-regression.xml`：`pytest tests/test_campaign_repair.py::test_missing_original_cannot_be_asserted_unexecuted tests/test_campaign_delivery.py tests/test_round_delivery_retry.py -q`，新增第9项与18项既有回归，19 passed，46.10秒。

恢复验证为工程fixture，不能替代FIRE实际中央调用回执；该实机调用由唯一FIRE owner执行并另行登记。根任务统一归档本次说明、源码、测试与XML；不重复发布已完成的旧公共QA归档。
