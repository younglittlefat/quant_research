# 五条实盘策略信号迁移验收 · 2026-12-08

2026-12-07 形成的五个目标已由 quant-research 工作树计算。使用 12 月 7 日收盘账本，还原次日开盘前的五本账；使用 12 月 8 日成交后的快照，另测盘中重复调度。两次隔离交易入口均返回 dry_run，盘前检查 go，零 blocker、零 warning。

## 目标与委托

表中权重同时适用于旧版和迁移版，逐票最大绝对差为零。开盘委托与原信号逐笔同向、同股数。FIRE 开盘限价校验使用 09:36 留存报价，按卖出 518880.SH 200 份（7.702）、买入 601398.SH 100 股（9.01）、601939.SH 100 股（12.18）、601988.SH 100 股（7.25）生成四笔模拟计划。成交后重算五条策略均无剩余单。

| strategy_id | 旧版及迁移版目标权重 | 形成日 | 开盘试跑 | 成交后试跑 |
| --- | --- | --- | --- | --- |
| bank_income_v2_equal_weight | 601939.SH 0.475；601288.SH 0.475 | 2026-12-07 | 无单 | 无单 |
| bank_fire_i9a3_exdiv_reentry_margin_veto | 511010.SH 0.195；511260.SH 0.075；518880.SH 0.21；601229.SH 0.0720449766；601288.SH 0.034993268；601398.SH 0.0686920438；601939.SH 0.1222400553；601988.SH 0.0720296564 | 2026-12-07 | 四笔 validated | 无单 |
| adaptive_etf_rotation_top1 | 511260.SH 1.0 | 2026-12-07 | 无单 | 无单 |
| aer228_05_gold_bond | 511260.SH 1.0 | 2026-12-07 | 无单 | 无单 |
| t43_crossasset_opening | 非形成日，延续本账空仓 | 2026-12-07 | 无单 | 无单 |

五条信号的 signal_provider 为 quant_research_signals，repaired_clock 与 repaired_version 均为 pre_open_v2。quant_research_commit 记录工作树基线 ca09dafa42afd5d4ecced50eb319cda9c3d85535。本次代码待 Root 提交，实际实现按模块 SHA-256 和 signal_source_sha256 查验。生产 latest_ready.json 为行情就绪标记，信号产物为相应运行的 result_snapshot.json。

| live 模块 | 实际 SHA-256 | 对照生产运行 ID |
| --- | --- | --- |
| banks.py | 39261fce7d5ee1fe0c8e1ab87b81ffb9e577b2c76e9afef5600198169729893d | 2f56313b42e844efb9ad5422d4de58b7 |
| fire.py | bfaff84064c275042d79e3ad10b064d54e811c088cc46437cda35953242e083c | 4213f95c020740829aad50ae468e9163 |
| top1.py | 613ef23b32053e583c455a6744a7f368d69647030fed95a3314ff185764036f0 | ed6fe9b096734f00b37744cded94ed6f |
| aer228.py | e2382224fbc03739e0d1ec7331656265e55a0280180754154c2dc7d7a2c8d953 | ca09acd5317d465e9b872c0059a8d84c |
| t43.py | 7075a1133b82ae399d71a9044c2708dafe00282314cac0af0ff5404c0c65beb3 | 1cf569ae9ca745f688ea0961367d34d3 |

## 验证证据

- Top1 使用 25 张逐一验 SHA 和长度的 C889 冻结源表。20 日标签的终点为第 20 个影子收益区间结束的交易日，须严格早于评分日、形成日和复制价格起点。2020-01-15、16、17 首个有效指令前均为空仓。2023-02-03 为 510300.SH 75%、512100.SH 25%。四个变更日期复算全部匹配。
- AER228 在同一风险批次验证收益与观察掩码的 parquet 字节后读取，609 日冻结覆盖层精确比较通过。12 月 7 日风险批次 e9aaf709a8f31766d86529867bd95c23524cc7a65e76dd554dbe729f64378f2b。
- FIRE 只用已公告实施且过去五个自然日实际发生的除息；融资余额按形成日向前取可见记录。1 月 5 日零权重 511270.SH 缺报价，沿用 2025-12-31 完整模型目标，每只正权重标的须有形成日报价。2026-01-05 与 09-29 两个审计端点逐票完全相等。
- 银行按 2021-12-31 冻结名册的可见日期和排名选前两名，每票 47.5%，前收折百股，月末净调仓及随后两个交易日追赶。T43 的 20 日调度按 2020-01-02 起算，锚点前价格用于 252 日动量和 63 日风险。T43 本次持仓为空，上一次形成日为 2026-11-11。
- 冻结的 10:10 券商回执和五本账逐股一致。八票分别为 511010 300、511260 700、518880 6800、601229 2100、601288 1800、601398 1900、601939 2900、601988 2500。511260 的 Top1、AER228、FIRE 分别为 300、300、100。五份生产快照与复制件逐字节相等。交易 YAML 的 SHA-256 为 5b9fc8ed6e12f68c6ddf8faeb325471c697547d415e714b5c8944bc80ca38b85。
- 试跑输入取自早盘运行 ths_auto_trade_20261208_093505_037db049 的 pre_open 回执及 10:10 运行 ths_auto_trade_20261208_101001_4c9cc6ba。生成阶段以服务端只读 MySQL 事务取数，禁用建表初始化。开盘最终复测使用留存持仓、当日委托和行情，拦截 UI 库导入、网络连接及下单入口，只在临时目录写出结果。
- 过程偏差保留。首次只读连接拦住了默认建表初始化；首次回放混用了成交后委托回执，重复委托守卫生效。另一次有单试跑中，执行器在 execute=False 时仍发起持仓复查，出现 pywinauto 初始化提示，随即终止试跑进程。未确认该次是否完成客户端读取，未进入下单分支。最终有单复测将这次内部读取也绑定到文件，四笔计划均通过。首次全量门禁因 PowerShell 重定向把 Rust warning 视为异常，最终以独立进程原生 stdout/stderr 重跑。

## 后端与任务

配置检查退出 0，五个 ID 与上表一致，blockers=[]、warnings=[]。后端重载前检查七任务状态，signals 与 trade 均为空闲。重载后 /api/health 返回 status=ok；运行中的配置 API 逐策略返回与试跑相同的源码 SHA。fetch_live() 返回 available，银行、FIRE、Top1、AER228 四条为 live_evidence，T43 为 configured。EMN42 仅影子，auto_trade_allowed=false；旧趋势 enabled=false。

| Windows 任务后缀 | 状态 | 12 月 9 日上海时间 | 当前下一触发 | 上次返回 |
| --- | --- | --- | --- | ---: |
| after-close | Ready | 22:30 | 2026-12-08 22:30 | 0 |
| backend | Ready | 08:50,22:20 | 2026-12-08 22:20 | 0 |
| pcf | Ready | 08:35 | 2026-12-09 08:35 | 0 |
| refresh | Ready | 22:30 | 2026-12-08 22:30 | 0 |
| signals | Ready | 09:00 | 2026-12-09 09:00 | 0 |
| trade | Ready | 09:35,09:50,10:10,13:05 | 2026-12-09 09:35 | 0 |
| wake | Ready | 08:55,22:25 | 2026-12-08 22:25 | 0 |

已核动作路径、隐藏启动器摘要、解释器、作业名和模式。12 月 9 日 09:00 生成的是 12 月 8 日收盘信号，依赖今晚实际刷新。09:35 为首个交易时点。

## 测试与变更

backtesting 每日信号、调度、开盘、持仓和执行相关用例 252 passed，4 项 NumPy warning 来自旧趋势 fixture。迁移专测 15 passed，完整门禁通过文档、金融清单、Python（144 passed）和 Rust（502 passed、0 failed、92 个按原配置 ignored）四阶段。复核时在仓库根设置 QR_LIVE_DEPLOYMENT_REPLAY=1，再以部署解释器运行 pytest -q tests/test_live_signal_migration.py 或执行 ops/verify_gate.ps1 -Full；回归直接验读 NAS 冻结输入及 12 月 7 日收盘分账。


- quant-research 修改：`ops/daily/run.py`、`ops/daily/schedule.json`、`src/quant_research/continuity/financial_core_scope.json`、`src/quant_research/continuity/financial_identity.py`、`src/quant_research_signal_runtime/aer_deployed.py`、`src/quant_research_signal_runtime/fire_deployed.py`、`src/quant_research_signals/aer_deployed.py`。

- quant-research 新增：`src/quant_research_signals/live/__init__.py`、`src/quant_research_signals/live/aer228.py`、`src/quant_research_signals/live/banks.py`、`src/quant_research_signals/live/fire.py`、`src/quant_research_signals/live/t43.py`、`src/quant_research_signals/live/top1.py`、`tests/test_live_signal_migration.py`、`reports/live-signal-migration-20261208/README.md`。

- backtesting 修改：`backtesting/test/test_bank_equal_weight_signal_engine.py`、`backtesting/test/test_daily_signal_api.py`、`web_api/services/bank_equal_weight_signal_engine.py`、`web_api/services/daily_signal_bootstrap.py`、`web_api/services/nominated_aer228.py`、`web_api/services/nominated_t43.py`、`web_api/services/research_top1_daily_signal_engine.py`、`web_api/services/research_top1_signal_adaptive_etf.py`、`web_api/services/research_top1_signal_bank_fire.py`、`web_api/services/research_top1_signal_prices.py`。

- backtesting 新增：`web_api/services/quant_research_live.py`。

## 回退

1. 先查看七项计划任务，选 signals 和 trade 都空闲的窗口。保存目标文件的现场差异。如 Root 已提交迁移，分别回退对应提交。两仓均未提交时，以下两步仅作用于上节的迁移文件。
2. backtesting 对上列修改文件逐一执行 git restore --source=5a4cfa147974f1335fb1abe0a22fb58a69a8e454 -- 文件路径，将新增的 quant_research_live.py 移至备份目录。quant-research 对上列修改文件逐一执行 git restore --source=ca09dafa42afd5d4ecced50eb319cda9c3d85535 -- 文件路径，将新增的 live 包与测试移至备份目录，保存验收报告。有后续改动的文件逐项合并回退。保留交易 YAML、分账快照、现金流、券商持仓及 EasyTrader 既有修改。
3. 在 backtesting 用部署解释器执行 -m automation.ths_trader.scripts.auto_trade_daily_signals --check-config --scheduler-config config/local/daily_signal_scheduler.yaml --config signal_generator/config/easytrader.runtime.json，核五个 ID、零 blocker、零 warning。
4. 再核实 signals 和 trade 空闲，从 quant-research 用同一解释器执行 -B ops/daily/run.py backend --apply。读取 /api/health、/api/daily-signals/config、fetch_live()，核七项任务的下一触发时间。

[修订账本](../live-repaired-ledgers-20261208/README.md) · [信号时钟审计](../live-deployed-strategies-audit-20261208/README.md)
