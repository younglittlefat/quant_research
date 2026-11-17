# AER255 开发交接

2026-11-18。已实现[最终收益前需求](requirements.md)，新模块为 `src/quant_research_signals/aer_core.py`，纯prepare同模块；新增合成测试 `tests/test_aer_independent_core.py`。没有改部署模块、provider、adapter或账户引擎，没有提交或中央写入，没有生成真实候选目标/账户。

五个具名入口分别为model_participation、trend_participation、style_leadership、weak_market_recovery、core_relative_risk。各入口可传 `role='constant_attack'` 生成本候选同步source门、20日相位的主控制；`independent_core` 单独用自身63日source/risk时钟，不等待趋势126日。每个角色只用本raw与真实Base的非零载体并集估计风险，控制不影响candidate就绪；MODEL显式17只权益与当前UNIVERSE_CODES一致。

全部输出保留每日targets，decisions只含raw采用/计划更新及最终目标真实变化。恢复日额外采用raw，原t0相位不变。sRaw<=1e-14和sBase=0均最终现金；未知来源/风险也现金。raw20日低频与安全层实际换手明确分开。

参与声明保留TEN/GOLD holding；单E政策的E为new_trade，恒定控制E为holding。LEADER候选保留核心holding，explanation给出三风格至少2只实买/实持、raw及主导切换；Root须把对应 `group_contract` 放进原evaluation gate。现有 `candidate_group_check` 可直接消费新receipt的risk_ready、selected、raw_weights；合成正例通过、少一条实持腿的反例失败。不能仅凭explanation当作已执行组校验。恒定三风格控制三腿均声明holding。

测试环境：本仓库src，D:/miniconda3/envs/backtesting/python.exe -B，PYTHONHASHSEED=20261020，OMP/MKL/OPENBLAS/NUMEXPR四线程变量均1。命令：

```text
python -B -m pytest tests/test_aer_independent_core.py tests/test_signal_no_tools.py tests/test_signal_preparation.py -q --disable-warnings --maxfail=1
```

28项通过、17.39秒。随后新增针对实际公共组检查的合成测试，单独通过1项、1.13秒；金融模块未再修改。合计29项不同检查。它们覆盖五公式手算、边界0/同分、独立现金预热、控制时钟、当前资格中断/恢复相位、活跃Base缺窗、无关列、独立风险cap/双零风险、五政策物理前缀/未来扰动、全现金前缀receipt稳定、纯prepare保留历史、原账户事件日，以及原纯信号无IO/脚本桥边界。

首次运行保留一个工程失败：未来才首次发生资格丢失时，cash_reason列在全表出现、前缀没有，导致receipt schema不等；修复为全日固定字段与数值dtype，并新增“整个前缀尚未ready”的反例。没有真实账户或旧金融结果受影响。该失败及最终源码SHA保存在NAS `aer/prestudy/implementation-checks.json`。

NAS `aer/prestudy/candidate-drafts.json` 含五份经现Experiment构造器校验的完整定义草案、主控制/机会成本入口、participation、组合同及历史/来源引用；它不是正式注册计划或来源通过标记。effective_events、实际cap后资本、public prepare和账户均明确未执行，不能拿1665来源行数当事件数。

Root后续需完成：完整真实Base流、最终active-union/source与首正目标资本检查、全部实际角色公开prepare、真实代表全表、最终源码提交/冻结、完整八周期和原情景串行比较及每候选即时复盘。原fixed/TEN附加参考继续复用原具名函数和完整44风险/Base预热；新模块不复制旧定义。若真实风险压仓使核心低于一手、条件不触发或风格组无实际切换，保留实现失败和资格缺口，不删必要腿凑候选。

Root集成：真实Base1665日已完成，其中1456日续算3544.724秒、CPU3419.156秒，前209日验证417.427秒另列。五政策经公共adapter合成检查目标、回执及事件exact（2.978秒）。纯prepare将同一eligible面板同时投影到旧控制的panels键，供原`bond_bad_gold_response(role='fixed'/'ten')`读取；没有复制或改变其完整44列协方差、来源条件和Base回退。此次投影后29项测试全通过，17.48秒。真实目标/资本及金融账户仍待运行。
