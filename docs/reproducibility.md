# 归档、恢复与独立复现

0.6.0已增加NAS内容寻址证据与MySQL中心状态；当前入口见[统一存储操作](unified-storage-usage.md)，本次迁移及真实恢复验收见reports/storage-v1。以下各版本的D盘ZIP和哈希继续保留为独立副本，不因新增NAS位置而重写历史归档。新中心目录快照仅覆盖qr_表，不能冒充全旧数据库备份。

工程在D:/git/quant-research，数据不进入Git。0.3.0起按lane发布：原四lane仍为second-pass-v1，新增FSTA为fsta-round02。以下旧恢复流程保持有效，不以新wheel冒充旧执行版本。

## 0.3.0：FSTA独立归档与恢复

本轮归档为D:/bt_shared_data/quant_research/fsta-round02/evidence.zip，包含FSTA各版本快照及补充来源、正式计划与27文件执行源码、112账户/560表、15项复盘及75窗口、0.3.0wheel、依赖版本、工具和轻量文档。FSTA重放自足；旧四lane账户仍用原归档恢复。精确ZIP和wheel哈希、文件数与实际恢复结果以reports/fsta-round02中的archive_manifest、archive_restore_manifest、package_verification、archive_restore_verification为准。

```powershell
./.venv/Scripts/python.exe tools/archive_fsta.py --verify-only
./.venv/Scripts/python.exe tools/archive_fsta.py --restore-to D:/quant-fsta-restored
./.venv/Scripts/python.exe -S D:/quant-fsta-restored/tools/verify_fsta_package.py --evidence-root D:/quant-fsta-restored --dependencies D:/git/quant-research/.venv/Lib/site-packages --output D:/git/quant-research/reports/fsta-round02/manual_restore_verification.json
```

恢复目标必须为空。该验证关闭site及editable注入，逐文件核对执行代码、来源和目标，再重放修正Base和06候选的全部五张表。正式运行结束后才从0.2.0更新版本字符串到0.3.0；原运行源码完整保留，验证只允许__init__.py这一明确的版本字符串差异，其余计算代码哈希全部匹配。新发布记忆由实际登记文件字节哈希绑定。

这是同机独立目录/ZIP恢复，不是异机灾备。Python和依赖仍从明确的本机目录加载，requirements-replay.txt只是版本清单，未包含全部离线安装包。未来如果源服务修订，恢复本次输入仍可研究，但不能保证恢复所有历史首发财报版本。归档中的文档/工具属于打包时快照，最终验收和清理回执在Git；勿用其覆盖main。

清理只移除已验证的恢复副本、性能剖析临时文件、构建/字节码缓存和一次性探针。正式快照、账户、研究底稿、wheel和ZIP均保留。

## 0.2.0当前恢复方式

初版ZIP保持不变；second-pass-v1/evidence.zip是增量证据归档，包含完整v3快照、本次微观底稿/2份诊断账户、0.1/0.2 wheel、依赖锁定及执行工具/测试。其回执记录依赖的初版ZIP哈希。Git保存最新文档、60卡和轻量索引。恢复全链需先恢复初版，再将增量归档恢复到另一个空目录，核验后按同相对路径组合；不允许盲目覆盖不同哈希文件。

```powershell
./.venv/Scripts/python.exe tools/archive_artifacts.py --release second-pass-v1 --verify-only
./.venv/Scripts/python.exe tools/archive_artifacts.py --release second-pass-v1 --restore-to D:/quant-review-restored
./.venv/Scripts/python.exe tools/final_audit.py
./.venv/Scripts/python.exe -S tools/independent_replay.py --output reports/second-pass-v1/independent_replay.json
```

final_audit由0.2.0读取历史证据，对照原wheel代码身份。independent_replay只从原wheel执行，提取目录含wheel哈希，避免混装。新研究runner不会把原0.1.0计划当当前版本恢复；同公式重开必须有真实证据合同。原FIRE研究数字可历史重现，但新版研究准入会拒绝未实现国债的50,000元配置。

本次临时产物清理及实际恢复记录见reports/second-pass-v1/cleanup_manifest.json、archive_restore_verification.json与package_verification.json。已完成恢复验证的restore-check目录是可清理副本，原ZIP和回执保留。以下保留初版操作背景；0.1.0命令仅在明确冻结版本下用于历史计算，不作为新版入口。

本次已完成：增量ZIP 4628文件、1134999506字节，SHA-256为03c32759c168294ea6805a4359acc5813ce74cae57c6d649826f6ce5e1545f9f；逐文件实际恢复通过。恢复的0.2.0 wheel运行24测试及示例通过，哈希57c1c6b5bcbcba4c0d90502b84f536d678de1cb5b005811551c3a71073682c6c。两个restore-check副本和可重建缓存/准备目录已清理；原ZIP仍在。归档tools是证据生成时的快照，最终报告文字与其生成器以Git提交为准；不要用归档中的tools覆盖main源码。

## 已保存的内容

独立本地归档路径为 D:/bt_shared_data/quant_research/initial-v1/evidence.zip，准确文件哈希、大小、文件数见 [归档清单](../reports/initial-v1/archive_manifest.json)。归档包含 artifacts 下所有准备/来源/历史、原始和修正快照、旧版及有效账户、冻结定义、复盘和验证记录，并包含 0.1.0 wheel 与依赖锁定表。ZIP 内 ARCHIVE_CONTENTS.json 对每个成员列出 SHA-256 和字节数；归档完成后读取每个成员重新计算哈希，未使用硬链接作归档。

Git 保存代码、开发进展、研究定义、汇总/逐项报告和归档回执。本地 Git 提交与 ZIP 共同构成初版交付。旧工程没有被迁入新源码依赖链，只有一次性来源桥接工具需要旧环境。

.gitattributes 保留字节，禁止检出时自动转换 LF/CRLF；已验证21个计算源码的Git blob与冻结计划哈希全部相同。继承代码的行尾及末尾空行保留，避免纯格式变化改变已冻结计算身份；普通行尾空格仍检查。

本机 D 盘归档不等于异机灾备；本次没有设置备份调度。依赖版本锁定在 requirements-replay.txt，没有归档整套操作系统/Python；再次安装依赖需要既有缓存或相应安装源。当前供应商版本的原始公告修订限制仍然存在。

## 校验与恢复

使用已安装本工程的 Python，从工程根目录校验：

```powershell
./.venv/Scripts/python.exe tools/archive_artifacts.py --verify-only
```

恢复到一个不存在或完全空的目录，工具先检查 ZIP 总哈希和每个成员，再解压并检查实际文件；不会覆盖已有目录内容：

```powershell
./.venv/Scripts/python.exe tools/archive_artifacts.py --restore-to D:/quant-research-evidence
```

若归档已移动，用 --archive 指明路径。归档名称/位置可变，字节身份必须与提交回执一致。工具默认禁止覆盖现有归档，重新研究应使用新发布目录。

## 回放

按 README 安装初版版本后，可直接使用恢复目录的快照，在新的输出目录重算：

```powershell
./.venv/Scripts/quant-research.exe run --lane all --snapshots D:/quant-research-evidence/artifacts/snapshots-v2 --out D:/quant-research-replay/initial-v1
```

全部 60 项是本轮的原样复现，不构成新研究轮次，也不能重置样本外资格。若在原工程使用原有效输出目录，运行器会验证冻结计划及各表哈希并读回。改变公式、来源、资本、费用或计算代码属于新身份，不能覆盖旧计划。

本次独立安装包验证命令：

```powershell
./.venv/Scripts/python.exe -S tools/independent_replay.py
```

它假定原工程的 artifacts/snapshots-v2、artifacts/runs/initial-v2 与 dist wheel 已恢复，先隔离旧工程和当前 src，再验证并重放五个案例。具体数值、导入位置和文件表见 artifacts/verification/independent_replay.json。

本次还实际将 ZIP 的12,300个文件恢复到独立的 D:/bt_shared_data/quant_research/initial-v1/restore-check，全部文件再次哈希一致，并以恢复出的 wheel、快照和账户重复验证这5个案例，全部通过。回执见 [归档恢复验证](../reports/initial-v1/archive_restore_verification.json)。异地目录复现命令：

```powershell
./.venv/Scripts/python.exe -S tools/independent_replay.py --evidence-root D:/bt_shared_data/quant_research/initial-v1/restore-check --output reports/initial-v1/archive_restore_verification.json
```

## 重新生成报告

tools/closeout.py 只读有效账户，重新生成逐项比较、180 个诊断窗口及生命周期；不计算新信号，也不调整参数。tools/reference_comparisons.py 生成部署参照，tools/final_audit.py 检查全部最终身份/表及公司行动修正。整轮恢复后的完整性验收以 final_audit 为准；不能只看 CLI 的 checkpoint 提示。它们默认使用当前工程的本轮目录，迁移工程位置后须恢复相同相对结构。

**发布归档中的文件保持冻结。** 重算验证可以产生新的本地耗时回执，不应把新耗时混写进原归档或声称原历史被改变。需要发布后续结果时创建新的发布名及清单。

## 0.4工程优化的独立恢复包

`D:/bt_shared_data/quant_research/optimization-v1/evidence.zip`保存本次完整五遍FSTA基准、五lane选定回归案例、实际快照、0.3/0.4wheel和学习日志，共1431文件。全部旧研究及微观窗口仍使用对应旧归档；本包不取代它们。SHA256和每成员核查以reports/optimization-v1/archive_manifest.json为准。

```powershell
./.venv/Scripts/python.exe tools/archive_optimization.py --verify-only
./.venv/Scripts/python.exe tools/archive_optimization.py --restore-to D:/quant-optimization-restored
./.venv/Scripts/python.exe -S tools/verify_optimization.py --evidence-root D:/quant-optimization-restored --dependencies D:/git/quant-research/.venv/Lib/site-packages --output D:/quant-optimization-restored/acceptance/verification.json
```

恢复目录须不存在或为空；验证输出需新的acceptance目录。学习日志中的证据路径相对恢复根目录；可用`learning status --journal <恢复目录>/reports/optimization-v1/learning --evidence-root <恢复目录>`读取。其OPT-P01所引事前需求保持字节冻结，后续进展另记development-plan，不能改写原预测依据。

本次已实际解压并再次核对全部1431文件，从恢复wheel通过50项测试和五lane代表回放，另直接读取恢复的热缓存run，70表精确一致；共享缓存目录不参与恢复。结果分别保存在archive_restore_manifest.json、restore_verification.json和restored_cache.json。验证目录已作为临时副本清理；回执中的绝对路径记录当时位置，不承诺该临时目录永久在线。

归档先固定数据、安装包及当时证据；最终恢复/清理回执、更新后的文档和清理工具通过本版Git提交保存，不反向改写ZIP。依赖仍来自本机锁定目录，未完成跨机器或全依赖离线演练。
