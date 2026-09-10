# 统一存储操作入口（0.6.0）

正式记忆与持续研究状态以NAS MySQL为权威，证据以NAS哈希对象为权威。Git报告和安装包JSON是版本快照；SQLite仅用于工程演练。旧历史不要求先导入新表：统一查询直接读取旧research_artifact/result表并保留其来源与口径限制。

## 连接与查询

安装本工程及声明依赖。复用现有MYSQL_HOST、MYSQL_PORT、MYSQL_USER、MYSQL_PASSWORD、MYSQL_DATABASE环境机制；BT_ARCHIVE_ROOT指定本机访问NAS归档的根。凭据不得写进命令、提交或报告。新工程源码不导入backtesting；只有历史迁移工具使用其Git和数据库既有表结构。

```powershell
quant-research storage status
quant-research storage search --lane adaptive_etf_rotation --query funding
quant-research memory --query receivables_quality
quant-research learning status --name optimization-v1
quant-research storage document --run RUN_ID --name decision_index.json
```

storage search同时返回中心新记忆和旧库命中、旧库登记run数与最近更新时间。它是有界词法检索，不能证明历史全覆盖或机制新颖；命中指标必须核对Base、cohort和原文，不产生跨口径排名。DB不可达直接报错；显式`quant-research --offline memory`只读包内冻结快照，不更新正式状态。

报告中只有旧相对路径时，可先查版本，再按本轮所引哈希读取：

```powershell
quant-research storage source --name quant-research:reports/second-pass-v1/items/E53-04.md
quant-research storage object --sha256 HASH
```

同路径有多个版本时不能猜最新。object命令先校验实际字节，再返回可读路径。NAS对象地址为`bt-archive://quant_research/sha256/前2位/次2位/完整哈希`，不同操作系统配置不同根，身份不随盘符变化。

## 持续研究与交接

```powershell
quant-research research init --lane trend_following --input mandate.json --workspace D:/git/quant-research
quant-research research handoff --lane trend_following
quant-research research direction --lane trend_following --input direction.json
```

上例只展示调用方式，不表示已选择真实试点。正式lane全局唯一，无论当前工作区在哪里，任务版本、预算、样本暴露和租约都在同一MySQL事件链。新方向必须实时查询旧历史并保存检索结果和研究者的memory_application；未知历史仍保持未知。

`--ledger PATH`只接受purpose=engineering_fixture，不能建立正式研究。测试用MySQL表命名空间与生产qr_表隔离；测试内容不会成为真实研究。

provider、数据和评价文件引用按SHA256归档。完成账户评价时，先把整组尝试目录归档成artifact_bundle，再将其引用和结果一起写入中心事件。网络或归档失败不能提交完成状态。重新接手前恢复所需代码/输入；当前代码或依赖身份与冻结版本不符时仍拒绝执行，不因存储迁移重置身份。

```powershell
quant-research storage restore --sha256 ARTIFACT_BUNDLE_HASH --out D:/research-restored
quant-research research learn --lane trend_following --input learning_trial.json
```

learning命题仍须在首次尝试前登记；中心learning流复用原来的先预测、后观察、带理由修订规则。原optimization-v1的4个事件保持字节语义和原始时间，3个命题中1反证、2待验证。

## 发布、恢复和迁移边界

- `tools/publish_research.py`正式发布先冻结报告、更新中心版本，再导出本地报告投影；使用预期中心版本防止覆盖其他工作区更新。显式offline仅供历史fixture验证。
- `storage export --out NEW_PATH`导出qr_六张表的一致性快照，不能写到已有文件。完整旧qlib_data备份仍由现有MySQL备份流程负责。
- 本轮迁移回执在reports/storage-v1；完整原路径清单、复制清单和中心快照另保存在D:/bt_shared_data/quant_research/storage-v1及NAS对象中。原始正式文件和旧ZIP保留为独立副本。
- 旧引用只有在目标字节核验成功后才切换；旧表的内容、研究结论、公式、指标、轮次不改。缺失或哈希冲突保持原引用，并记录为证据缺口。
- 恢复以快照截止时点及对象清单为准。目录存在、SQL备份成功和对象可读是不同检查，不能互相替代。
