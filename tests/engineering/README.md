# 工程脚本使用范围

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
