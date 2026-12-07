# 统一存储操作入口（0.6.0）

本页用于研究/回测证据与正式状态。普通AGENTS、README、需求和开发/审阅记录由Git保存；文档链接、SHA或过去归档不触发再次归档。只有实际冻结为研究/回测输入的文档才随证据包执行对应NAS流程。

正式记忆与持续研究状态以NAS MySQL为权威，证据以NAS哈希对象为权威。Git报告和安装包JSON是版本快照；SQLite仅用于工程演练。旧历史不要求先导入新表：统一查询直接读取旧research_artifact/result表并保留其来源与口径限制。

## 数据实际放在哪里

连接现有NAS MySQL的`qlib_data`数据库。约20.40GB指NAS文件对象的字节数，不是写入MySQL的正文体积；文件实际位于`\\FNOS\quant\backtesting_archive\quant_research\objects\sha256`（2026-12-07 已由 `\\FNOS\backtesting_archive` 迁移至 `/vol5/1000/quant/backtesting_archive`），由`BT_ARCHIVE_ROOT`映射。

| 内容 | MySQL表 | 2026-09-10回读结果 |
| --- | --- | --- |
| 新框架正式决策与版本 | `qr_record`、`qr_head` | 各3行；`memory/published`一份JSON内含75项决策，正文180,160字节；另2项为迁移登记 |
| NAS文件目录 | `qr_object` | 21,689行，仅SHA256、字节数和URI；文件在NAS |
| 原路径到文件版本 | `qr_source` | 34,555行；一个路径可保留多个哈希版本 |
| 持续研究/学习事件 | `qr_stream`、`qr_event` | 1条流、4事件，目前只有`learning:optimization-v1`；尚未启动真实lane流 |
| 旧研究原文与文件引用 | `research_artifact_run/document/blob_ref` | 本次切换document引用17,578条、blob_ref引用17,643条；不是这些表的全库行数 |
| 旧研究结构化指标及比较条件 | `research_result_run_contract/item/window/metric/gate/source_map`等 | 保留在旧表，未复制为新框架结论，也未改原指标 |

35,221条旧引用指向12,703个不同旧文件；与`qr_source`的来源路径/版本记录不是一一对应关系。20.40GB冻结口径为21,688对象、20,398,744,666字节；本次实时目录多了0.6发布ZIP，合计21,689对象、20,418,780,204字节。数字和验证命令见[发现性审计](../reports/storage-v1/discovery-audit.json)。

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

2026-09-11：旧库检索补充策略合同、研究合同和机制卡，不再只查 summary／decision_index。关键词按字面处理，`_`、`%` 不是通配符；外置正文从 NAS 哈希归档验字节后检索。每次最多选择 512 份指定名称文档，单对象 1 MiB、累计尝试对象 16 MiB；同哈希只读一次。`searched_logical_names`、`external_scan` 和 `results_truncated` 给出范围、缺口与截断。缺失／损坏／未解析文档逐项保留，数据库或网络异常仍报错；空关键词只列登记引用，不扫描 NAS。`eligible_scope_complete` 只描述指定外置文档范围，不能证明全历史或同义词覆盖。此次“月末”召回 R12，但仍有 10 份旧文档未在当前 NAS 目录登记，见[历史检索复盘](../reports/aer-history-search-review.md)。

2026-09-11起，指定 `--lane` 的 storage search 另返回 `continuity_context`：已登记 lane 的最新模式、Base/账本身份、阻塞/下一步、预算和最近诊断。该上下文不是关键词命中的策略结论，也不替代原始发布判断；它用于防止仅凭旧冻结报告忽略新的 Base 阻塞。没有 lane 流时为 null，数据库失败不降级。自适应 ETF 已登记真实接入诊断，真实资格仍未通过。

报告中只有旧相对路径时，可先查版本，再按本轮所引哈希读取：

```powershell
quant-research storage source --name quant-research:reports/second-pass-v1/items/E53-04.md
quant-research storage object --sha256 HASH
```

同路径有多个版本时不能猜最新。object命令先校验实际字节，再返回可读路径。NAS对象地址为`bt-archive://quant_research/sha256/前2位/次2位/完整哈希`，不同操作系统配置不同根，身份不随盘符变化。

## 在backtesting中接手

在隔离 worktree 中开发时，复用虚拟环境只复用解释器和依赖；editable 安装仍可能指向原主目录。2026-09-11 USDA 历史核对中已实际遇到此偏差，原查询和纠正后查询均保留。先显式选择当前 worktree 源码，再核对模块位置；不要仅以当前目录或 Git 分支证明执行了该版本：

```powershell
$env:PYTHONPATH = 'D:/git/quant-research-worktrees/aer-iter197/src'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
& D:/git/quant-research/.venv/Scripts/python.exe -B -c "import quant_research.adapters.central as m; print(m.__file__)"
& D:/git/quant-research/.venv/Scripts/python.exe -B -m quant_research.cli research handoff --lane adaptive_etf_rotation --compact
& D:/git/quant-research/.venv/Scripts/python.exe -B -m quant_research.cli storage search --lane adaptive_etf_rotation --query USDA
```

模块路径必须位于本次 worktree 的 `src`。环境设置只作用于当前进程及子进程；切换工作区时同步调整，不修改共享环境的安装来代替版本绑定。

在本机任意工作目录（包括`D:/git/backtesting`）可使用已安装新框架的解释器，不需要切目录或把新代码复制进旧工程：

```powershell
& D:/git/quant-research/.venv/Scripts/python.exe -B -m quant_research.cli storage search --lane equity_market_neutral --query E53-04 --limit 2
& D:/git/quant-research/.venv/Scripts/python.exe -B -m quant_research.cli storage source --name quant-research:reports/second-pass-v1/items/E53-04.md
& D:/git/quant-research/.venv/Scripts/python.exe -B -m quant_research.cli storage object --sha256 d6e463dc7d64805706027ab4db5c7f73b02178c8e241da341d73d2983da6984f
```

这三步依次获得结论和证据路径、源路径对应的历史哈希、已验哈希的NAS文件位置。查询中的`evidence/detail`可能仍是冻结的相对路径；不应拼接当前工作目录，而应加上`quant-research:`命名空间后使用`storage source`。关键词检索可能返回相关项，精确结论还须核对`item_id`和版本。

backtesting原有`query_repository`、`ResearchArtifactReader`及history gate读取`research_artifact_*`/`research_result_*`，已迁移的旧文件可通过原接口读取，但它们尚未自动合并`qr_`新决策。旧工程agent查历史时，必须另外执行上面的中心检索；旧查询未命中不代表新框架没有做过。仅有文档路由与可调用入口，不能声称旧harness已自动执行跨框架去重。旧工程的`doc/research_artifact_mysql_repository.md`同步提供此路由。

2026-09-10实测：新工程同时命中新旧记录约0.56秒；在旧工程调用中心入口约0.58秒，返回相同E53-04决策哈希；按源路径查对象及验哈希约0.47/0.51秒；原reader读取迁移后CSV约0.41秒。均为本机单次调用，包含Python启动，不是吞吐或P95承诺。8个公开CLI探测完成，原CLI不包含E53-04这一边界也已核实。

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
