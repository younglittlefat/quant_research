# I77-D01 可执行重建开发交付

2026-11-15。用户批准当前原生真实Base、各cohort独立正常成本Base影子收益、下一交易会话执行及新经济身份。授权原件位于 `research/legacy-top10-migration-20261115/aer/executable-reconstruction-authorization.json`。历史收益代理的审计见[原定义报告](../legacy-top10-review-20261115/aer-i77-d01-audit.md)。本次完成纯信号与输入适配开发，Root负责真实账户、中央登记和最终采用。

## 收益前冻结定义

- 价格和宏观历史从2017-08-24开始。lifecycle及其Z252始终使用该固定历史，窗口包含当日，保留旧min_periods、ddof=0和NaN分支。
- Shibor ON/1M/3M、margin rzye/rqye、north_money、1Y收益率先对真实价格交易网格reindex再ffill。lifecycle权益价格也ffill。四ETF的21/63/126日动量成本分差使用原始未填价格、`pct_change(fill_method=None)`，忽略缺分数。这两种源语义分别保留。
- 每个cohort的真实Base正常账户独立以50,000元空仓起账，正常5bps、一个交易会话延迟。影子收益取真实 `daily_equity.daily_return`，完成当日收盘估值后才提供给23:59信号。年度之间不借用影子收益或净值。
- `active_loss=min(shadow_return-equity_return,0)`。只有该cohort的active-loss Z252和后续severity rank从本cohort首日起算。`severity=固定历史lifecycle_z252+本cohort Z252(-active_loss)`。原severity缺值填0、rank前62日填0的数学分支保留，最初49日active-loss Z尚未成熟。action为真时原0.10底权重仍可能触发。
- `desired=clip(0.10+0.40*rank252,0,0.50)`，action为假时为0。成本路由恒用原5bps估计，`edge=cost_edge_5bps+0.25*score_gap`，严格 `edge>0.001`。门不满足时，仅当desired低于上日原始desired才保留当日desired，其余归0。
- relief高态替代腿为510300，否则为511010。`target=(1-admitted)*当前真实Base目标+admitted*替代腿one-hot`。保留Base现金，省略事后风险缩放与重新归一化。公共账户引擎在下一交易会话执行并计实际费用、现金、订单、持仓与NAV。
- 正常、成本、延迟三情景共用同一正常成本影子及同一冻结目标。压力情景只改变实际费用/时滞。旧3/5/10bps收益代理核对继续作为历史恢复证据。

上述各项由Root在实现前确认，包含固定历史lifecycle与独立影子初始化的细化。新CID沿Root正式登记，不继承旧代理收益或旧成本曲线的经济身份。

## 实现与接口

| 文件 | 内容 |
| --- | --- |
| `src/quant_research_signals/aer_cost_router.py` | lifecycle、独立shadow-dependent admission、纯prepare、成本门候选、同底仓未过滤父策略 |
| `src/quant_research_signal_runtime/aer_cost_router.py` | 最小源留存、仅缺失close的官方观察扩展、已完成Base账户影子投影、公开view引用 |
| `src/quant_research_signal_runtime/aer_provider.py` | 新prepare专用shadow/cohort/native Base/目标身份检查及显式纯模块导入，21增1删 |
| `tests/test_aer_cost_router.py` | 纯公式、因果、初始化、缺值差异、公开adapter及合成shadow投影 |
| `tests/engineering/aer_cost_router_validation.py` | Git维护的独立同源公式oracle和旧保存代理exact核对，运行信号计算 |

冻结输入view新增 `router_close/shibor/margin/hsgt/yields/shadow/shadow_contract/router_source`。既有 `returns/observed` 输入继续由公共AER协议绑定，实际Base宽表仍由 `native_base_ref` 在 `aer_provider.freeze_declaration` 中统一派生。

shadow contract记录cohort/window/正常费用与延迟、空初始持仓、真实账户identity、manifest/daily_equity引用、原生Base引用及投影SHA。运行时先对保存账户全表做RunStore SHA/行列回读，核audit passed和实际account_window，再用调用方已获得的公共Base prepare结果重建account_identity，沿原保存computation_files逐字段exact核source/execution_sources/session/receipt/目标/日历/窗口。它另核保存完整目标与该cohort原生真实Base目标exact。公开freeze再次核shadow与cohort/native Base及目标身份相等。合成单测覆盖成功投影和audit/source/window拒绝。

## 当前来源原件

所有下列相对NAS路径均位于 `//FNOS/backtesting_archive/quant_research`。

最终建议来源为 `research/legacy-top10-migration-20261115/aer/router-sources-final/manifest.json`，SHA `7c6f78eeb069d6ef58913c93d818c78520a38e1e0b4fcc85a227a1f8072b2bd0`，5,882 bytes。复用原生Base源 `f1d7490960e3fe93b4712c02772d1dd3f39da454bda723a18572367860ae3ad7` 的510300/511260原值，窄SQL留存其余两个ETF及必要宏观。2020—2026的价格日期与共享官方日历exact相等。

原DB来源 `aer/router-sources/manifest.json` 的SHA为 `7326c86476864a1fba1d808901ecde90424e340253b326a8691b3bc26d76df1e`。511880在2025-01-06—2026-01-28有109个缺价单元，511260在2018-08-17有1个。官方有界fund_daily回复留在 `aer/official-gap-probe`。

- 511880返回259行。150个已有报价逐值相等，109个缺失close补齐，已有非缺失单元改写数0。回复SHA `51752f68002c012dc1d4fb5f50989deea3bd0ff286cc1a49a0e053bc007cfdb5`。
- 511260单日官方回复成功但0行，原缺值保留。回复SHA `c00e44bf4c713992fad0f34f55e9b513ae27aec73931b4f2efb79e379ac24f85`。该缺口位于标准起账前，原动量不足分数分支保留。
- final来源与DB来源的lifecycle、lifecycle Z和action全日exact相同。score_gap/cost_edge在110日变化。成本门仅2026-04-03及2026-08-05变化，其中只有04-03具有action。固定任一真实shadow时，desired及shadow统计全部相同，目标变化仅可能发生在04-03且desired为正并未下降时。实际cohort目标差异需接收Root生成的真实shadow后计算。

宏观沿旧合法ffill规则保留最近观察，收益率物理末日2026-06-09、margin末日11-06等事实保留在源manifest。原始首次发布/修订PIT限制继续存在。官方缺口扩展补的是实际观察close。上述输入本身不替代最新执行Snapshot或来源采用判断。

final manifest的准备源码引用为Git模块的冻结字节副本。较早DB manifest的准备源码当时指向工作文件，其原SHA字节已exact恢复留在 `router-sources/preparation-source-retained.py`，原manifest字节保持。NAS中的这些文件是已纳入Git产品代码的冻结证据副本，重跑工程入口在Git。

## Root生成影子的最小公开调用

先使用本任务已冻结、绑定当前真实原生Base及正确执行Snapshot的 `base_provider`，按各年度/continuous真实窗口生成正常Base账户。使用既有公开准备与账户入口，下面的 `request` 沿Root当前合同与正常clock。

```python
from quant_research.continuity import execution
from quant_research import runner
from quant_research.adapters.storage import RunStore
from quant_research.core.experiment import canonical_hash
from quant_research_signal_runtime import aer_cost_router

prepared = execution.prepare(base_provider, request, workspace, role='base')
identity = runner.account_identity(
    prepared['adapter'], prepared['targets'], prepared['details'],
    cost=1, delay=1, withdrawal=False,
)
account_id = canonical_hash(identity)
store = RunStore(account_root)
runner.execute_account(
    prepared['adapter'], store, store, account_id, identity,
    prepared['targets'], prepared['details'],
    cost=1, delay=1, withdrawal=False,
)
shadow_ref = aer_cost_router.freeze_shadow(
    account_root, account_id, identity=identity, cohort=cohort, window=window,
    base_config=base_config, prepared_base=prepared,
    destination=shadow_destination, workspace=workspace,
)
```

复用同口径已完成Base账户时直接从已核manifest取得account_id/identity并投影。`base_config`必须带本次 `native_base_ref/execution_codes` 及原日历、决策、批回执引用。影子投影读取保存账户，不回放账户。可复用正常Base作为最终真实比较角色。

## 公开freeze模板

```python
from quant_research_signal_runtime import aer_provider

view = aer_cost_router.input_references(source_ref, shadow_ref, workspace=workspace)
view['references'].update(returns=returns_ref, observed=observed_ref)
view['formats'].update(returns={'format': 'parquet'}, observed={'format': 'parquet'})

# definition为Root收益前冻结的新CID完整Experiment字段。
common_spec = dict(
    definition=definition, parameters={}, roles=['information'],
    clock={'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1'},
    limitations=view['limitations'],
    preparation='quant_research_signals.aer_cost_router.prepare',
    preparation_parameters=dict(execution_codes=execution_codes, window=window, cohort=cohort),
)
cohort_declaration = dict(
    native_base_ref=native_base_ref, base_config=base_config, window=window, view=view,
    specifications={
        'candidate': dict(common_spec, mechanism='quant_research_signals.aer_cost_router.cost_admitted'),
        'control:parent': dict(common_spec, mechanism='quant_research_signals.aer_cost_router.unfiltered_parent'),
    },
)
# scope/source_release/execution_admission_ref沿Root本任务冻结范围。
config['cohorts'][cohort] = cohort_declaration
config['source_refs'].extend([source_ref, shadow_ref, authorization_ref])
providers = aer_provider.freeze_declaration(config, workspace=workspace, destination=provider_destination)
```

最少比较沿本次协议使用真实Base、同底仓同状态未过滤父策略和简单股债参照。候选函数无费用/延迟参数，固定5bps路由估计和同一shadow引用自然贯穿所有执行压力情景。研究请求各角色仍须使用当前正式合同的评价/来源/完整N。

## 验证与保留失败

Root复查后最终定向回归40通过，9.85秒，覆盖本次16项机制/边界/绑定/合成投影用例、21项既有AER provider及3项无tools边界。回执为 `tests/legacy-top10-migration-20261115/aer/shadow-review-junit.xml`。此前37通过回执 `delivery-junit.xml`保留。Ruff F821/F401/F811通过，`git diff --check`通过。

最终代码、来源与回执引用总表位于 `tests/legacy-top10-migration-20261115/aer/delivery.json`，SHA `4efcae59c6968b3c304e2938e39bfc261c7f5f8a5f00b343a8921272fcb16cf9`，1,971 bytes。

独立同源lifecycle oracle在2,237个实际历史日期逐字段exact，旧3/5/10bps诊断共37,494值exact。最终回执为 `tests/legacy-top10-migration-20261115/aer/formula-oracle-final/receipt.json`。工程驱动未导入旧工程，也没有调用账户。

最初pytest留下2个求和浮点断言失败和3个NAS父目录缺失fixture错误，`initial-junit.xml`保留。求和断言改成原运算顺序逐目标exact，金融公式未因此改动。较早同源oracle把ffill价格共用于成本分差，在来源复查中发现与iter66原公式不符，已分开原始gap与ffill生命周期并新增专门反例，旧oracle原件保留，最终回执绑定修正后源码。旧proxy恢复审计中最早CSV parser/费用运算顺序失败另保留在原审计目录。

真实shadow生成、cohort目标与控制公开freeze、账户补测及中央交付由Root接续。此阶段没有查看新策略账户收益，没有执行真实账户，也没有写中央状态或提交。
