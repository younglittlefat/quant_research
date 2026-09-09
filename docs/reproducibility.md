# 归档、恢复与独立复现

工程在 D:/git/quant-research，数据不进入 Git。初版发布名 initial-v1，有效执行为 initial-v2，输入使用 snapshots-v2。首次运行保存的 initial-v1 和原始 snapshots 留作来源修正证据，不删除或冒充有效最终结果。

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
