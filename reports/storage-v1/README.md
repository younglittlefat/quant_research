# 0.6.0 统一存储交付

日期：2026-09-10。研究判断保持75项、3观察、2执行阻塞、70关闭，未启动真实持续探索，也未变更生产。

## 结果

正式决策、预测和持续lane状态使用现有NAS MySQL的qr_六张表。旧历史保留在research_artifact/result表，由同一入口实时查询。文件证据进入NAS的quant_research哈希对象目录，Git保留代码、规则与冻结报告。SQLite仅接受工程fixture。

已登记约20.40GB对象；首次复制21,535个唯一对象，另从Git按原哈希恢复149个对象。目录总数还包括冻结清单、迁移回执、学习证据等，不能把各阶段对象数简单相加。详细口径见[migration-final.json](migration-final.json)。全部正式原文件和历史ZIP保留为独立副本。

| lane | 原外部引用 | 已归档切换 | 缺失或未识别 | 内容改变 |
| --- | ---: | ---: | ---: | ---: |
| 自适应ETF | 24,061 | 22,651 | 1,378 | 32 |
| FIRE | 5,422 | 5,414 | 0 | 8 |
| 趋势跟踪 | 3,804 | 3,750 | 0 | 54 |
| 中大盘EMN | 3,471 | 3,334 | 134 | 3 |
| 非银金融FSTA | 72 | 72 | 0 | 0 |
| 合计 | 36,830 | 35,221 | 1,512 | 97 |

1,609条剩余引用对应693个非空哈希，不是1,609个独立文件，也不表示整个run丢失；MySQL内联原文仍可查询。未用当前内容替换历史身份。完整缺口清单在`D:/bt_shared_data/quant_research/storage-v1/remaining-gaps.json`，NAS哈希与URI见最终迁移回执。原路径回滚表与复制回执也在该目录和NAS保存。

## 验证

- 源码74测试通过；最终隔离wheel75测试通过，含真实MySQL隔离表、跨工作区同lane、重复创建、租约互斥、token拒绝、预算、事务回滚、版本冲突、幂等发布，以及原文件移走后从NAS无后缀对象加载并执行provider。见[package-verification.json](package-verification.json)。
- 75决策、3命题、4原始事件逐内容一致；重复导入不改身份。1个命题仍反证、2个仍待验证。查询五lane均能找到旧历史并读取决策文档。
- 六表一致性快照在独立MySQL命名空间恢复，全部行一致；恢复4事件、75决策、21,687个对象记录、34,555个来源映射。该数字为快照截止时点，后续缺口回执另追加。详见[verification.json](verification.json)。
- FSTA正式ZIP从NAS恢复，1,204文件逐哈希一致；使用原0.3wheel重放控制组及FSTA02-06，10张账户表逐值一致。详见[historical_replay.json](historical_replay.json)。当前计算代码保持旧版本，不重算或改写研究结论。
- 旧框架公开reader对五lane各一份外部CSV读取通过。最初抽中旧空CSV出现EmptyDataError，故选用有内容的代表表检验读取兼容性；空文件字节未被擅自修改。

此次恢复使用同机Python依赖与隔离数据库表，未执行全qlib_data灾备或异机运行环境恢复。旧历史是有界词法检索，未命中不能证明机制新颖；NAS集中存储也不等于独立灾备。

## 接手与版本

使用[统一存储操作入口](../../docs/unified-storage-usage.md)。`storage search`查新旧研究，`storage source/object`按历史哈希找证据，`research handoff --lane`恢复全局状态。正式DB连接失败会报错；`--offline`只读冻结投影。

开发进度、验收与清理状态见[需求](../../docs/unified-storage-requirement.md)。本版在main提交，提交身份以包含本文的Git提交为准。尚未选择真实持续研究试点lane。

版本wheel、源码、报告、原URI回滚表、完整缺口及一致性目录快照封存到D盘和NAS，精确身份见[release.json](release.json)。清理仍受自动审批策略阻止：已核对13目标、10,816文件约0.974GB逻辑大小，但删除在执行前拒绝，0文件删除。见[清理回执](cleanup-receipt.json)；未绕过拒绝。
