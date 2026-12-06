# 工程脚本使用范围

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
