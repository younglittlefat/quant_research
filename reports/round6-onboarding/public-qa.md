# Round6 公共流程独立实机验收

本验收仅检查工程流程，不新增市场研究、不计入任何lane候选、不写五条lane的经济事件流。工作区为`D:/git/quant-research-r6-onboarding`；执行Python为`D:/git/quant-research/.venv/Scripts/python.exe`，`PYTHONPATH`固定为本工作区`src`。

接入开发提交`e9eb2b7`后合入公共修复`3eb1874`、EMN交易单位`bec1c4e`及确定性修复`c9df020`、FIRE原生桥`cae008f`；本地对应头为`3786422`。独立反例修复`c41a4d1`合入后的实际验证头为`b9fca13933f6549f9159a7db02f91b5ceb0d8115`。

## 实际发现及修复

1. **一次候选重试被计为两次交付。** 真实候选首次只完成一部分账户，再以新token/root重试。同一trial有两个comparison spec时，合法的result-only登记只带trial_id，后续复盘登记带candidate_id，计时汇总把它们分开，实际1个候选得到2。新增`tests/test_round6_independent_qa.py`复用真实retry账户流程，首跑失败断言`2 == 1`；原XML保留为`independent-retry-first.xml`。根任务最小修复只为同trial中唯一candidate_id补充计时身份，不猜comparison_id，不给未完成账户首次收益时间。修后该真实反例和相关16项回归共17项通过。

2. **搜索的简洁输出仍超过5 MB。** 真实MySQL命令`storage search --lane adaptive_etf_rotation --query 月末 --limit 8 --out .../search-full.json`的stdout为5,147,185字节，完整文件为5,152,684字节。原因是返回的`continuity_context.last_outcomes`仍包含完整finding/账户明细；原mock单测只有一个mode，未覆盖该输入。第一次QA脚本只断言stdout小于完整文件，检查过弱，原脚本保存为`public-qa/public_qa.first.py`，原大输出和完整结果均保留。根任务授权本子任务修复后，`3260ca14ffe4c92d74c612942d838f7841a5289f`仅将带`--out`的屏幕last_outcomes摘要为trial_id/status/finding_status；完整文件及无`--out`行为不变。新增真实AER finding形状回归通过，实际补验stdout降为1,851字节。完整文件前后均为5,152,684字节，未裁剪任何历史。

搜索完整结果修复前后SHA均为`f5bcdd60d57fd9f25c36200301bb05fc0ffdc1cb82d4631be6cf33fa5bb2c91b`。实际补验命令为`python tools/research/round6-onboarding/public_qa.py --search-recheck`，仅重跑失败的搜索路径，没有重放已通过的结案恢复。补验同时通过小于20KB及小于完整文件10%的断言；原大输出、修后stdout和各自精确路径/SHA均归档。

## 真中央归档及原目录退休恢复

`python tools/research/round6-onboarding/public_qa.py`使用真实CentralStore/NAS与独立MySQL流`fixture:round6-public-qa-2fd72a9fa335`。`engineering_fixture`的源数据为既有确定性工程输入；零账户执行，零市场研究。完整原目录关闭后移到同QA目录内`-retired`，绝对源/目标均先验证位于专属目录内；未重写冻结路径和SHA。

在新空目录，从MySQL取回既有session，建立本地投影，不调用task/continue；通过NAS对象恢复原closeout、result与clock。三者逐字节匹配；完整结果bundle再异目录恢复。重复closeout两次返回同一回执，`already_published=true`，MySQL session revision和fixture账本均不变。原目录保持不存在、新目录没有timing.jsonl、原时钟task_started/task_finished各1、账户重放0。`public-qa/central-qa.json`保留全部代码flow_identity、回执、中央revision、对象SHA与路径映射。

这只证明工程结案恢复，不表示任何lane研究通过、候选达标或晋级。SQLite文件仅是既有测试helper生成的输入脚手架，实际验收使用的状态与结案权威为MySQL。

## 针对性验证

统一命令前缀为`D:/git/quant-research/.venv/Scripts/python.exe -m pytest`，均显式设置本工作区`PYTHONPATH`和UTF-8。

- `tests/test_round6_independent_qa.py tests/test_round6_output.py tests/test_round_delivery.py tests/test_round_delivery_aer.py tests/test_round_delivery_retry.py -q --junitxml=artifacts/round6-onboarding/independent-final.xml`：17 passed，42.60秒。
- `tests/test_campaign_delivery.py::test_five_native_items_count_without_duplicate_trials_and_require_all_reviews tests/test_campaign_delivery.py::test_interrupted_native_item_keeps_review_denominator_and_resumes tests/test_round6_emn_units.py tests/test_fire_reference.py -q --junitxml=artifacts/round6-onboarding/native-final.xml`：9 passed，12.90秒。

- `tests/test_round6_independent_qa.py::test_search_out_keeps_real_shaped_large_findings_in_file_only tests/test_round6_output.py -q --junitxml=artifacts/round6-onboarding/search-fix.xml`：3 passed，0.49秒。其中旧输出2项在修复后重复核验，新大finding用例1项；三组共27个不同用例、29次通过执行。

原生campaign实际5个不同item得到N/M/R=5/5/5，runner结果和后续复盘共用身份，计时交付数为5；中断后仅候选账户存在时N/M/R=0/1/0，首次可比较收益时间为空，复盘后R=1，恢复复用已存在账户。另包含真实AER低活动的完整描述性账户、原资格失败分离、合法trial重试不加候选且保留旧attempt复盘分母、EMN显式交易单位和旧默认行为、FIRE本金来源。没有全库重跑。

## 归档与边界

由既有`publish.py public-qa`收集本报告、原失败XML/大输出、修后测试XML/实际搜索、中央恢复回执、代码和精确路径映射；发布NAS内容哈希与MySQL operational_review后全量异目录恢复。最终回执为`receipts/public-qa.json`，单独保存以避免报告与自身归档SHA循环依赖。原接入/历史修复报告及74文件归档保持冻结。

未发现需要扩展状态机或增加基础设施的理由。这次QA发现并修复的是重试交付计数和搜索stdout两项问题；原目录退休后的中央结案恢复原本已通过，不将其误报为另一个新修复。历史11条真实缺口仍保留；市场研究结果与替代资格由各lane独立验收，不由这些工程fixture代替。
