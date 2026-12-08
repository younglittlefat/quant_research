# 工程脚本使用范围

在仓库根运行 `git config core.hooksPath ops/githooks` 启用提交钩子。`ops/verify_gate.ps1` 默认按改动路径检查，提交时使用 `-Staged`；单独修改 Markdown 只检查文档编码和本地链接。Rust 服务构建和发布前运行 `ops/verify_gate.ps1 -Full`，覆盖核心文档、金融模块清单、Python 回归和离线 Rust 测试。

## 四条研究线的 Rust 通用订单回归

默认入口的全新执行同时断言安装无需签名密钥、新回执使用 `qr-backtest-result-v2`。固定样例覆盖 113 户和 929 张账表。归档、离线回执替换和历史读回用例见[本版验收](../../reports/rust-backtest-migration-20261205/keyless-receipts.md)。

重复登记、轻量提交、按引用下单、最终 NAS 回读次数、损坏对象拒绝发布及查询回退的测试映射见[服务修复记录](../../docs/research-framework/rust-order-service-simplification.md)。Windows 离线 Cargo 入口见[Rust 构建说明](../../rust/backtest-service/README.md)。AER 冻结样例使用原 C889 数值线程及哈希种子，工程入口会在需要时用原进程配置启动样例。

工作目录为主仓库，将 `PYTHONPATH` 指向本工作树的 `src` 和仓库根。Windows PowerShell 可用 `$env:PYTHONPATH="$(Resolve-Path src);$(Resolve-Path .)"`。趋势使用 `PYTHONHASHSEED=0`，AER 冻结样本使用 `20261020`，在启动 Python 前设置。

| 运行范围 | 命令与验证内容 |
| --- | --- |
| 本机，合成数据 | `cargo test --offline --locked --manifest-path rust/backtest-service/Cargo.toml`。预先安装 Cargo.lock 对应的工具链和依赖。覆盖资金回放、独立审核、签名证明、行情复用、账户隔离和时间精度。带 `#[ignore]` 的真实冻结样本按各自说明显式启用。 |
| 本机，历史失效模式 | `python -m pytest -q tests/test_four_lane_order_regression.py tests/test_compare_signed_books.py tests/test_formed_research_orders.py tests/test_submit_orders_client.py tests/test_trend_deployed.py tests/test_provider_binding.py`。覆盖真实 Base 的行情工作量、资金隔离、时间可见性、提交超时、验签消费和失败计时。[全仓历史索引](../../reports/rust-backtest-migration-20261205/project-history-test-audit.md) |
| 隔离工程 MySQL，无金融账户 | `cargo test --locked --manifest-path rust/backtest-service/Cargo.toml --bin qr-backtest a_bad_new_job_does_not_block_the_next_submission -- --ignored`。使用可创建临时工程表的现有服务连接。测试创建唯一前缀，验证并发幂等、唯一 owner、过期更新和审核／封存失败的不可披露性，成功后清理该前缀的表。 |
| 现存工程签名，只读 | `python tests/engineering/r85_order_regression.py reports/rust-backtest-migration-20261205/r85-runs.json`。从受信安装、独立签名和 NAS 实物复算 R85 八个周期。四线单例用 `python tests/engineering/four_lane_order_regression.py LANE --release INSTALL --run RUN_ID`。LANE 取 `trend`、`fire`、`aer`、`dividend`。[冻结运行与结果](../../reports/rust-backtest-migration-20261205/r85-wall.md) |
| 四线正常工程入口 | 在独立的工程安装启动服务及 worker，将上项 `--run RUN_ID` 替换为 `--fresh-output NEW_ENGINEERING_NAS_DIR --order-trial NEW_TRIAL`。测试重新形成、登记、提交、验签读回并逐表核对。可用 `--max-wall-seconds N` 检验固定负载预算。每个新计时样本使用新试验 ID 和工程输出目录。输出包括客户端各阶段及失败尝试、worker 阶段墙钟、账户和账表数。 |

在 Windows 上给全新工单增加 `--profile-output NEW_LOCAL_DIR`，沿用工程性能脚本采样。目录中的 `client-tree.json` 记录客户端进程树峰值 RSS 和客户端自身 CPU 秒数，`cpu-smb-samples.jsonl` 记录整机 CPU 与共享 NAS 的流量、操作数及延迟。常驻服务和 worker 的阶段时长从作业事件单列。生产采用的权限核验沿服务部署入口执行。

### 通用性能反例与 Rust 资源治理

| 性能反例 | 回归测试与观测 |
| --- | --- |
| 核数多就开满线程，RAM 紧张或 CPU 繁忙时仍扩并发 | Rust `resource_governor::tests` 中的 `unbounded_core_count_respects_hard_ceiling`、`low_available_ram_clamps_to_single_worker`、`high_memory_load_clamps_to_single_worker`、`high_cpu_busy_throttles_workers` 和 `corrupt_or_missing_telemetry_fails_safe_to_one` 覆盖限额边界及遥测失效。Windows 优先级由 `windows_background_priority_succeeds` 验证。 |
| 单线程仍创建子线程，并行完成顺序改变账户、失败或账表顺序 | `governed_map_preserves_order_and_inline_single_worker` 检查执行线程和首个失败索引。`parallel_order_replay_and_audit_match_single_worker_exactly` 用 ABBA 顺序重放 9 格、6 户，逐字比较 Parquet、账户清单、审核和最终回执。 |
| 每次请求都启动 PowerShell | Python `test_persistent_http_client_avoids_powershell` 计数实际本地 HTTP/1.1 连接，四次操作共用一条连接。 |
| 固定轮询间隔 4 秒 | `test_adaptive_backoff_completes_fast_job_in_under_point_six_seconds` 用模拟时钟检查短作业在 0.2 秒被发现及长作业的退避上限。 |
| 逐 cohort 提交后等待 | `test_pipeline_submits_all_eight_cohorts_before_polling` 断言首次轮询时八个作业均已提交。 |
| 49 个删事件场景均提交完整资金账 | `test_c1_shortlist_keeps_worst_return_and_drawdown_from_49_events` 用独立逐事件计算确认前三个筛查事件保留最差收益和最深回撤。 |

Python 反例集中在 `tests/test_performance_anti_patterns.py`。四线脚本可在 `with ServiceClient() as client` 中调用 `client.submit_and_wait_batch(spec_paths, tables=True)`，从 `ops.backtest_service.service_client` 导入客户端。该调用沿日常 Rust 安装登记并排队，通过现有验签入口核对归档。C1 的逐事件收益替换用于筛查，资金账结论以选中事件的服务验签结果为准。

复测合成批次的 ABBA 耗时、实际线程数与文件摘要时，运行下列命令。

```powershell
ops/backtest_service/cargo.cmd test --offline --locked --manifest-path rust/backtest-service/Cargo.toml --bin qr-backtest worker_orders::tests::parallel_order_replay_and_audit_match_single_worker_exactly -- --exact --nocapture
```

### 趋势研究的机器墙钟反例

从中央结案回执的 `wall_breakdown.by_category_seconds.machine` 取得整轮分母，从 `exclusive_machine_stages` 选择要复测的步骤。第 86、87 轮的分母、资金角色数和合格标准见[趋势探索记录](../../docs/research-framework/trend-offensive-30-30.md)。

| 失效场景 | 回归和复测 |
| --- | --- |
| 同一周期、同一执行情景共用行情，仍按角色生成整份行情文件 | `tests/test_trend_order_market_input.py` 覆盖本金、周期及情景变化。运行 `python tests/engineering/trend_order_market_input_ab.py STUDY continuous` 可检查每份投影与冻结输入逐字相等，并比较耗时。 |
| 同一行情只需截止日，仍为每个角色读取和解析整个输入 | `tests/test_formed_research_orders.py` 中的 `test_repeated_trend_roles_parse_only_distinct_market_inputs`。运行 `python tests/engineering/trend_formation_cutoff_timing.py STUDY continuous` 可按旧、新、新、旧复测已冻结输入。 |
| 多个比较在同一次交付中重复逐文件核验共同的 Base 与控制 | `tests/test_session_workload_operation.py` 覆盖共同文件读数和损坏后的整批拒绝。[原账 A/B 及复现命令](../../reports/trend-delivery-evidence-20261207/README.md) |
| 查看同一周期三个已完成比较时，多次校验同一服务范围及成功作业 | `tests/test_account_projection_signatures.py` 核验操作内复用、完整账表读取和多份复盘冲突。 |
| 候选同时充当另一候选的直接控制，重复创建资金账目录 | Rust `trend_order_aliases_share_one_audited_book_and_keep_every_role` 检查九个角色格、六个物理账户及逐角色回执，覆盖订单或形成记录不一致的反例。 |

### 已复现的金融反例

以下用例随默认 Cargo 测试运行。可在仓库根目录用 `ops/backtest_service/cargo.cmd test --offline --locked --manifest-path rust/backtest-service/Cargo.toml --bin qr-backtest --test aer_ledger_audit_check` 集中运行。

| 输入条件 | 手算预期 | 回归用例 |
| --- | --- | --- |
| 趋势持有 5,000 股，每股派 0.5 元，周六付款 | 周五应收 2,500 元，周一现金增加 2,500 元，净值持平，周二不再付款 | `weekend_dividend_becomes_cash_at_the_next_open` |
| 同一证券同日除息，分别每股派 0.1 和 0.4 元 | 两笔合计 2,500 元，交换输入顺序金额相同。完全重复的条款或除息日才登记的输入被拒绝 | `dividends_with_one_ex_date_preserve_each_entitlement_in_any_order`、`duplicate_dividend_and_ex_date_purchases_cannot_create_entitlements` |
| ETF 同一开盘先买后卖，多笔卖单竞争隔夜份额 | 当天新买份额锁定。可卖份额随每笔成交扣减，次日可卖余下持仓 | `etf_partial_sales_consume_only_settled_board_lots` |
| ETF 持 500 份卖 1 份或 150 份；另一个账户拆分后将 150 份全部卖出 | 前两单分别成交 0、100 份，未成交不扣费；拆分零股可随整仓卖出 | `etf_partial_sales_consume_only_settled_board_lots`、`odd_lot_partial_sale_is_blocked_but_a_full_sale_after_a_split_is_allowed` |
| FIRE、红利形成的卖出目标遇到退市，行情仍有开盘价 | 400 股成交量为零，缺收盘价时市值归零，现金和净值均为 5,994.96 元。独立审核拒绝按残留报价成交的账表 | `delisted_target_sale_cannot_convert_a_stale_open_to_cash` |
| 退市日及以后仍有 10 元的残留收盘价 | 400 股按零估值，净值为 5,994.96 元，下一交易日 50% 仓位的买单为 200 股 | `delisted_close_cannot_fund_the_next_target` |
| 同一证券同日有 1.5 倍和 2 倍两条拆股记录 | 回放前拒绝有歧义的输入，单条有效拆股记录可接受 | `ambiguous_same_session_splits_are_rejected_before_replay` |
| 分红的登记日或除息日在窗口内，却缺少对应交易会话 | 输入被拒绝。单独将付款日设在周末仍可正常结算 | `dividends_require_record_and_ex_sessions_but_allow_weekend_payment` |
| 拆股生效日在窗口内，却缺少对应交易会话 | 回放前拒绝该事件，避免撤销拆股前订单的同时遗漏份额调整 | `a_split_inside_the_window_requires_an_effective_session` |
| 红利账户扣税日有正现金，但不足一分钱 | 账户完成回放，当日扣税为零，应付税款 100 元继续结转 | `subcent_cash_carries_deferred_dividend_tax_into_the_next_session` |
| ETF 拆分后持有 101 份，现金 10,005 元，以每份 100 元申买 99 份，现金不足以支付全款及费用 | 成交和费用均为零，保留原现金及 101 份持仓。空仓申买也不会产生负持仓 | `unaffordable_formed_etf_odd_lot_cannot_become_a_sale` |
| ETF 的 100 份持仓按 0.001 缩股，向下取整为零，随后缺报价 | 缩股流水保留，持仓数归零，净值等于现金。目标和订单账表均通过独立审核 | `reverse_split_to_zero_removes_holdings_and_their_quote_requirement` |
| 股票在 100 元时清仓，之后以 10 元重新买入，当日缺收盘价 | 与首次建仓缺价相同，回放报告估值缺口。独立审核拒绝沿用 100 元旧价产生的虚假浮盈 | `closed_stock_position_cannot_supply_a_stale_mark_on_reentry` |
| FIRE 为月度提款补现金时，优先卖出的科创板持仓为 298 股，目标补款金额不足 200 股市值 | 首单按该板最低数量卖出并成交 200 股，逐月提款缺口为零，备用金无违约 | `fire_reserve_sale_meets_the_board_minimum_and_funds_withdrawals` |

第三轮四项新增用例均在修复前失败、修复后通过。最终运行默认 Cargo 套件，共 471 项通过、0 项失败、92 项按配置跳过。[原始反例与测试日志归档](../../reports/rust-backtest-migration-20261205/cleanup-recovery.md#第三轮金融反例)

2026-11-06基线33文件、5709物理行。当前研究入口为src/quant_research_signal_runtime/workflow.py，经research batch-*公开命令调用。当前回归执行tests/test_*.py。以下历史阶段工具按所属报告的冻结版本与输入恢复，阶段SHA检查对应当次实验。

| 文件 | 分类 | 用途与保留依据 |
| --- | --- | --- |
| composition_accounts.py | 历史阶段工具 | Full existing independent N on representative saved books; zero replays. |
| composition_batches.py | 历史阶段工具 | Batch only compatible admitted readers; no financial transforms live here. |
| composition_benchmark.py | 历史阶段工具 | Three frozen AB/BA/AB pairs, including input loading and public validation. |
| composition_closeout.py | 历史阶段工具 | Archive actual engineering evidence, not ordinary Git documentation. |
| composition_cost.py | 历史阶段工具 | Conservative, actual-caller amortisation of maintained calculation functions. |
| composition_cost_reconcile.py | 历史阶段工具 | Count an unchanged shared function once across frozen module file versions. |
| execution_b3.py | 当前工程核验 | B3/EP同负载执行测量：冻结FSTA请求，独立NAS工程根与空账户缓存，零中央写入，逐账户与生产账表exact；自动固定性能核并记录放置，全机同一时间只许一个计时；步骤见[执行性能记录§5.1](../../docs/research-framework/execution-performance-20261107.md) |
| legacy_cell_timing.py | 当前工程核验 | 旧冻结provider lane（EMN、趋势、FIRE、AER）的同负载计时：保存代表的provider与请求定一个cell，prepare一次后按campaign逐账户作业重放到独立NAS工程根与空缓存，零中央写入；可在git archive取出的旧src与当前src上分别运行，compare逐表exact；`--processes N`经与campaign相同的账户worker并行（EP-8，第二阶段代码），`--substitute trend-src`只在工程计时中把趋势引擎换成`markets/trend_account.py`（身份仍写冻结引擎，账本不作研究证据）；与execution_b3共用全机计时互斥锁，见[执行性能记录§5.1与§8](../../docs/research-framework/execution-performance-20261107.md) |
| trend_pilot.py | 当前工程核验 | 趋势有限试点：以第61轮归档的请求、账户与评价为oracle，freeze为每个角色冻结`signal_trend_provider_v1`，targets在隔离工程中对照原provider的目标、决策日、回执、实施声明与形成轨迹，run在独立NAS工程根中跑一个试验的compute与evaluate（A为归档provider，B为新provider），compare逐账户8张表与评价exact；与execution_b3共用全机计时互斥锁，见[趋势试点记录](../../docs/research-framework/trend-pilot-20261108.md) |
| composition_golden_metadata.py | 当前工程核验 | 保存账户实施元数据反例，test_signal_metadata调用 |
| composition_inputs.py | 历史阶段工具 | Recover frozen data references; all B-side transformations live in src. |
| composition_inventory.py | 历史阶段工具 | Read-only discovery of the actual tools calculations; no research execution. |
| composition_isolated.py | 当前工程核验 | Run only frozen src and admitted data. Invoke with python -s -B after restore. |
| composition_macro.py | 历史阶段工具 | Frozen macro providers versus the public src input/preparation/recipe path. |
| composition_memory_probe.py | 历史阶段工具 | Preflight the actual Windows simultaneous-tree counter before timed pairs. |
| composition_native.py | 历史阶段工具 | Native signal-only differential oracle. Saved account books are never replayed. |
| composition_regression.py | 历史阶段工具 | Retain the earlier 48 native-definition behaviours without rewriting evidence. |
| composition_release.py | 历史阶段工具 | Freeze real source/specification evidence with the existing archive API. |
| composition_report.py | 历史阶段工具 | Derive acceptance from frozen measurements; unknown gates cannot pass. |
| composition_validate.py | 历史阶段工具 | Exact comparisons against frozen source and saved accounts, never rerun NAV. |
| signal_adoption.py | 历史阶段工具 | Frozen signal-adoption evidence. No research task or account replay is run. |
| signal_adoption_ab.py | 历史阶段工具 | Case-specific original and src calls, shared by validation and paired timing. |
| signal_adoption_accounts.py | 历史阶段工具 | Independent checks of original saved accounts, with no account execution. |
| signal_adoption_finalize.py | 历史阶段工具 | Bind the integration to saved golds and a restored src-only release. |
| signal_adoption_measure.py | 历史阶段工具 | Final adoption measurements, reusing the original/public validation entry. |
| signal_audit.py | 当前工程核验 | 保存账表的独立工程核验 |
| signal_benchmark.py | 历史阶段工具 | Frozen paired protocol: sequential fresh processes, same inputs/roles per lane. |
| signal_current_market.py | 当前工程核验 | 历史命令包装，来源组装复用runtime.market.assemble_market |
| signal_family_inputs.py | 历史阶段工具 | Freeze selected existing AER definitions without rebuilding financial inputs. |
| signal_inventory.py | 历史阶段工具 | Read-only historical discovery; write only this experiment's engineering evidence. |
| signal_materialize.py | 历史阶段工具 | Recover the fixed engineering input set using verified NAS objects and API. |
| signal_native.py | 历史阶段工具 | Native strategy differential harness; never dispatches a funded account. |
| signal_p1.py | 历史阶段工具 | P1 real AER differential checks. Golden files are read-only original accounts. |
| signal_provider_integration.py | 当前工程核验 | 冻结provider的工程代表核验，监控实现复用runtime.observation |
| signal_report.py | 历史阶段工具 | Summarise the fixed experiment; never rerun or select faster measurements. |
| signal_source_extension.py | 当前工程核验 | 有限FSTA来源版本扩展的工程检查 |

36个脚本全部登记（2026-11-06基线后新增execution_b3.py、legacy_cell_timing.py与trend_pilot.py）。原阶段命令及证据由对应报告定位，当前公共入口直接调用src。文件移动和历史冻结副本在维护量中分别记录。

### 动态 ETF 性能反例与 R89 金样

`tests/engineering/test_dynamic_etf_performance_regressions.py` 覆盖 P1 共享行情体积、P2 冻结包读取次数、P4 批量委托进程数与订单一致性、P5 补充角色与空户估值。P3 在 Rust worker_orders 单元测试中检查解码次数、可用并发和账表字节。相关源码的普通门禁和 `ops/verify_gate.ps1 -Full` 运行这些反例。

运行 `python tests/engineering/dynamic_etf_r89_benchmark.py <独立工程输出目录> all --check` 执行 P6。输出目录名须以 `eng-perf-r89-<当前构建 SHA 前 12 位>` 开头，新一组定时使用独立后缀。每个周期分别保存服务回执、8 张逐户对账结果和机器计时。轻量诊断引用相同 cohort 的已核主运行。

### 动态 ETF 批研究入口

P7–P10 在 `test_dynamic_etf_performance_regressions.py` 随工程门禁运行。P7 用 SQLite session 和本地 CAS 对照逐条与合批登记，P8 核对被动引用、未命中回退、调度顺序和准备重叠，P9 比对串并行形成、物理截断和面板访问，P10 计数单次报告的验哈希和 Parquet 解码。

已有完整的核验回执时，运行 `python tests/engineering/dynamic_etf_report_benchmark.py <已核研究轮目录> <仓库外的新输出目录>`。命令用原冻结包准备一次行情，分别生成无缓存和有缓存报告，逐文件核对字节，记录实际解码和验哈希次数。

需要复用被动户时，在冻结规格的 `passive_references` 中按 cohort 填入原服务的 `run_id`、`trial_id`、`definition_sha256` 和 `artifact`。准备阶段取回原计划、角色、情景、输入行情和目标权重。Rust 核账再从已完成作业和原始日收益账表核对比较。回执中的账户数是本作业实际计算的户数，报告另列引用来源。安装元数据 `passive_reference_builds` 列出获准跨构建复用的来源 SHA，空列表仅允许本构建。

在已领取的趋势任务中运行 `python -m ops.backtest_service.dynamic_etf_round <冻结规格.json>`。入口核对活动任务与轮号，通过默认 Rust 服务出账和回读，沿中央研究 API 登记复盘并结案。工程金样使用上一节的 P6 命令。

| 规格字段 | 内容 |
| --- | --- |
| `task_id`、`round_id`、`round_number`、`proposal_ref`、`contracts` | 活动任务、唯一轮次标签、轮号、原提案和冻结合同路径及摘要 |
| `source_sha256`、`market` | 整包 SHA，packet、opening、splits、cash、payments 的 CAS 引用，post_split_cash 及无目标账户的 empty_account_quote_symbol |
| `periods`、`period_plan` | 九组独立起止日、官方交易日历、截止日、分段与既有曝光说明；连续账户使用 continuous_2020 |
| `candidate_ids`、`direct_controls`、`passives`、`grids` | 对应顺序的候选和直接对照，以及全池等权、流动性前二十的形成频率 |
| `signals[候选]` | function、source_sha256、lookback、step、changes_only、parameters、neighbors、lineage、formula、mechanism、hypothesis、classification、reopen_condition。formula 逐字引用提案中的机制行 |
| `effective_search_count`、`historical_returns_ref`、`historical_search_ref`、`prospective_records`、`neighbor_cagr_floor` | 历史检索冻结的有效试验数、历史代表收益矩阵及其冻结的有效数量和证券并集、前瞻记录及邻域标准 |

纯信号函数来自 `quant_research_signals`，接收关键字参数 `price, opens, closes, amount, eligible, prior, control` 及冻结参数，返回等权席位的证券集合。输入截止当次形成日，每个 cohort 从空席位开始。W2 用普通连续户日历 CAGR 和未取整的 C3 标准误选择补充作业。单标正贡献份额超过 50% 且通过 W2 的候选另做剔除复测。

## 方案 B 个股动态批研究

在已有的活动趋势任务上运行 `python -m ops.backtest_service.dynamic_stock_round FROZEN_SPEC.json`。工程验收运行 `python -m pytest -q tests/engineering/test_dynamic_stock_round.py tests/engineering/test_dynamic_stock_engine.py`，仅使用合成行情与本地 Rust 工程 fixture。

冻结协议沿用个股 `packet`、`source_sha256`、`face_values`、`periods`、`candidate_roles`、`control_roles`、`base_roles`、`controls` 及中央交付字段。每个 `roles` 声明冻结 `function`、模块文件的 `source_sha256`、`lookback`、`step`、`slots`，可带 `changes_only`、`parameters` 和 `market_factor: "anonymous_equal_weight"`。`signals` 保存同名候选的提案公式、假设、邻域、谱系和复盘字段。每一周期配同频的 `equal` 与 20 席 `liquidity` 基准，两者均声明 `screen_limit_up: true`。同历实盘回执在 `incumbents` 中按 cohort 冻结。

信号按具名参数领取截止形成收盘的 `price`、未复权 `open/high/low/close`、`amount`（千元）、`turnover_rate`（百分数）、`circ_mv`（万元）、当日布尔 Series `eligible` 和 `buy_blocked_limit_up`。可选因子使用前一日合格池，成员缺终值时返回 NaN。函数返回席位代码，目标权重固定为 `1/slots`。`control` 默认由角色组确定。`prior_basis: "previous_target"` 指本 cohort、本角色上次目标席位。需要按实际成交持仓续持的 TS94-04 留待独立协议扩展。

对照世界逐次读取月度行情，比较全量目标与因子摘要；前缀世界从空席位重放，按每个形成日的物理窗口独立重算因子。服务从原包再次形成，比较冻结目标后由 Rust 定量。报告列出同频分数份额全池、两种 10 万元实账、实盘比较和 W2/C2 服务补测。报告内 `stage-timing.json` 截至中央比较登记，收尾墙钟另见中央 `final_timing`。

现有个股合同从 `periods` 的起始会话空仓起账，当天收盘首次形成，普通情景下一会话开盘执行。5,482 股离线容量样例使用 282 个源会话、277 日回看、八个数值面板、两个并行信号和五个执行会话。包含源包生成、四个形成世界及普通世界执行行情打包的 Python 进程实测峰值为 703 MiB。整轮多 cohort 服务的总工作集须按实际运行计量。
