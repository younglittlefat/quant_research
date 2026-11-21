# Quant Research

- [研究看板与机器提速：使用、口径及验收](docs/research-framework/observatory-performance-20261113.md) — 本机入口 `http://127.0.0.1:8788`，按现有中心证据查看五条 lane。

2026-11-07 原生3840补录已按用户要求退役：四个补录任务在中央标记为 retired，账户、结果、失败和时钟全部保留，不计完成；其文档只作历史，不约束任何研究。见[收敛记录](docs/research-framework/mainline-convergence-20261106.md)第3.2节。

2026-10-31 原生3840任务已按用户要求暂停：机器核验闭合2548/3840，剩余1292。FIRE047的9格M/N、Root及PUBLIC已保存，原生闭合尾部未完成、不加数。进度、剩余、决策和恢复方法见 [当前交接](docs/native-3840-handoff.md) 与 [唯一状态](reports/native-period-status.json)。本批后台任务均已停止并禁用；不自动恢复。以下日期段落保留历史时点，不代表当前进度。

2026-10-15T09:26:27.662720+08:00 本阶段仍为原生480定义/3840格，当前关联1848、余1992；股票84格均缺真实每日Base，已知可验收账户上限1764，Gap2024未currentaccepted。185项定向QA后四lane已实际完成缓存代表七步和同经济runtime接续：AER181/FIRE52/趋势89/股票68，FSTA36完成保持；原run/start/经济定义/资金/历史/失败/曝光不变，新增资金及覆盖0。AER89scope/444角色保存源值读完，1240条诊断false为读器漏原缺整列补列，待定点补核；股票四码46必要报价已由原SQL19条和保存尾部27条恢复，仍待单位/ADV及权益与真实Base准入。全历史PUBLIC复核已保留中断并移批次收尾，未取得新PUBLIC进度或给Gap加数；当前趋势89元数据相等仅为轻量实际读。157份证据及Main前图已NAS异目录回读；四处pytest缓存119521B移D盘cleanup，同D释放0、永久删除0。仅做quant_research原生阶段，Backtesting恢复及imported75延后不自动开始，其余周期、资本、真实Base、控制、1872、科学门和生产保持。 [实际接续、源恢复及更新前原文](reports/all-lane-period-coverage-20261006/native-progress-actual-runtimes-and-source-recovery-20261015/README.md)。以下旧段保留其原时点。

独立的量化研究框架：以较少的公共概念，把研究假设转成可复现、可比较、可追溯的证据。

版本0.6.0。已发布的五lane快照包括自适应ETF iter196、FIRE40、趋势42、中大盘EMN53及非银金融FSTA第2轮，共75项深度机制卡和375个双账户代表窗口；3项观察、2项待修执行合同、70项关闭，部署晋级0。后续真实持续研究状态集中在NAS MySQL，证据进入NAS哈希归档；通过中心 handoff 与 storage search 查询。本 worktree 的趋势跟踪标准回测本金已按用户要求统一为人民币100,000元；独立17窗口比较见下方入口。旧数据采集桥接位于tools，安装包与冻结回放不依赖旧工程。

- [开发计划与进展](docs/development-plan.md)
- [趋势10万元完整历史复测](reports/trend-history-capital-v1/final-review.md) / [近一年／两年验证](reports/trend-risk-recent-v1/README.md) / [主干接手](reports/trend-mainline-merge-v1/README.md) / [资金与历史边界](docs/trend-capital-usage.md)
- [0.6统一存储需求与验证](docs/unified-storage-requirement.md) / [操作入口](docs/unified-storage-usage.md) / [迁移结果](reports/storage-v1/README.md)
- [0.5持续研究需求](docs/continuous-research-requirement.md) / [接手、广域探索与操作](docs/continuous-research-usage.md)
- [0.4性能实测与失败预测复盘](reports/optimization-v1/README.md) / [缓存、机制记忆和预测验证用法](docs/optimization-usage.md)
- [架构与设计决策](docs/architecture.md)
- [迁移、研究与验收合同](docs/migration-contract.md)
- [四lane深度复盘与实操改进](reports/second-pass-v1/README.md)
- [新增FSTA研究与深度复盘](reports/fsta-round02/README.md) / [本次需求与进度](docs/fifth-lane-requirement.md)
- [五项架构验收](docs/architecture-acceptance.md)
- [其他 agent 速查与接手](docs/agent-handoff.md) / [深度复盘现状与计划](docs/deep-review-plan.md)
- [数据准入](docs/data-access.md) / [归档与复现](docs/reproducibility.md)

## 开始使用

在工程根目录使用 Python 3.10。以下为 PowerShell：

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements-replay.txt
./.venv/Scripts/python.exe -m pip install -e '.[test]'
./.venv/Scripts/python.exe examples/first_research.py
```

示例是合成分红核算，不需要外部数据。正式查询复用现有MYSQL_*及BT_ARCHIVE_ROOT环境；显式`--offline`才读取Git冻结投影（该模式只需标准库）：

```powershell
python tools/research_status.py
python tools/research_status.py --item E53-04
python tools/research_status.py --item FSTA02-06
python tools/research_status.py --offline --item FSTA02-06
```

历史审查和新研究分开。以下检查旧账户，或隔离当前源码使用原0.1.0 wheel重放5个代表案例；需先恢复旧归档的snapshots-v2、initial-v2和wheel。

```powershell
./.venv/Scripts/python.exe tools/final_audit.py
./.venv/Scripts/python.exe -S tools/independent_replay.py --output reports/second-pass-v1/independent_replay.json
```

0.2.0不能冒用0.1.0旧计划继续运行。新研究先更新lane定义并说明实质差异，然后使用新输出目录、snapshots-v3及`--reopening`指向逐项重开合同；直接调用runner也会查重。同公式新目录不构成新证据。CLI支持`--initial-cash`，但原FIRE 50,000元的必需国债配置会被拒绝。

全新研究前先查旧结论，例如：

```powershell
./.venv/Scripts/python.exe tools/check_research_memory.py --formula 'equity_market_neutral:research_productivity:native-v1'
```

该已关闭定义在无新证据时返回退出码2。重开合同要求change_type、explanation、mechanism_review和真实文件path/sha256的evidence_refs；同key或同公式改名都会阻断，阈值文字变动仍须人工审查，不声称自动识别经济新颖性。

正式速查从MySQL取得最新记忆，原指标、原判断与深度判断同时保留。仅clone代码可显式离线读75项冻结结论；逐笔验证需按哈希恢复证据。结案后由tools/publish_research.py归档报告、提交中心版本并导出本地投影；不手工维护第二份权威状态。

FSTA与原四lane使用不同来源/执行语义。历史复现用`python -S tools/verify_fsta_package.py`（需恢复本轮归档）；新研究应先处理[后续合同](reports/fsta-round02/next-contracts.md)，再显式指定`--lane financial_sector_tactical_allocation --snapshots artifacts/snapshots-fsta-v4 --initial-cash 100000000`及真实重开证据。直接重跑已关闭公式会被拒绝。

## 实现与边界

每日实盘与数据更新使用 [Windows 每日调度](ops/daily/README.md)。其中列出实际任务、运行依赖、检查与回退方法。

core 管实验身份、比较及独立审计；markets 管原生现金/ETF及独立连续份额核算；lanes 管公式、目标与约束；adapters 管快照和持久化；CLI/runner 顺序执行。未复制旧 harness、平台发布和调度依赖。

本次再次核验396份旧账户的3312张表、180组目标和5份新版原生账户数值。缺失checkpoint、时点、重复权益、必需配置和负结果准入已修复；5份旧wheel隔离复现通过。发布测试与恢复记录见reports/second-pass-v1。财务首发版本、日频执行和FIRE原合同不合格等限制保留；未替换生产信号。

部分原生市场代码继承 AGPL-3.0-or-later 许可，见 LICENSE.md 与 docs/migration-source-manifest.json。
