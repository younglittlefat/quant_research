# EMN Round6 具体恢复建议

此建议对应 Round5 N=0、M=0、R=0 的未完成事实；不预授权生产变更，不认定旧 frontier 为 champion，也不把研究角色当作部署资格。

后续更正：两组分红的发行人裁决及v3在仓库已有，父任务实际加载通过；下面“重新裁决”建议被“核验复用v3”取代，避免重复工程。research_base无需再次索取角色授权，短cohort可在看收益前按真实可用范围明确冻结；未认证的控制仍不能擅自升级。最终方案见[整合Round6](../../docs/research-efficiency-round6-requirements.md)。

| 问题 | 具体文件/改法 | 验收证据 |
| --- | --- | --- |
| Base角色及可执行入口缺失 | 沿用 `continuity/contracts.py::validate_mandate` 已支持的 `research_base`；在本轮专用 provider 中引用真实历史frontier/研究Base原件，或者恢复经过认证的同合同主板Base。不得另造默认等权控制或空仓Base | 明确strategy_id、reference_refs、目标形成规则、资金/窗口/执行/来源与原账户引用；角色只按原证据认定 |
| EMN42非主板覆盖缺口 | 若选此恢复路径，在新快照补齐全部213只缺失证券的原始行情、停牌/涨跌停、公司行动和可知时点；保留原快照与每个源SHA。可按既有安全凭据查询真实数据，不从历史收益反造目标 | 不丢股票、不重归一；全部目标至退出生命周期的报价和企业行动实际可用；仍在Tushare8000积分授权边界内 |
| 50只目标与股票adapter不匹配 | `lanes/adapters.py::StockResearch.replay` 的12槽位与固定2022起点不能当作EMN42合同。只增加明确冻结的原生执行参数/适用桥，并在父任务协调后改公共实现 | 50只目标的实际持仓/现金/订单与原规则对应；短窗从规定资金空仓起账，不把旧资金缩放 |
| 交易单位与市场规则未适用 | `markets/cash_account.py::replay` 买卖及容量步长固定100股；若纳入非主板需按原始冻结规则补必要的适配，而非直接删减目标 | 真实板块原规则下最小订单、增量、T+1、限价/容量、费用和企业行动审计；代表账户完整表比较 |
| 两组分红源冲突 | `adapters/market_inputs.py::stock_actions` 继续拒绝重复权益；在新来源裁决文件核验002307与600188发行人实施公告，明确正确金额与唯一权益，生成新快照，保留四条原始行及其SHA | 仅受影响路径重算；不修改冻结旧快照，不用`drop_duplicates`无证据吞错 |
| 资金默认易混用 | `lanes/capital.py` 的非趋势默认5万元不能自动承担EMN52的100万元；用中央mandate `initial_cash=1000000` 显式注入Context，既有其他lane默认不改 | 候选与Base账户从100万元独立空仓起账，表级审计一致 |
| 旧资格不能由角色推断 | 在专用qualification provider引用EMN52原评价器与合同：行业0.15、paired beta gap0.1、conditional log-cap gap0.5、ADV0.010001、stress增益非负、long-only residual；描述性比较和晋级分列 | 原函数实际计算回执；未运行就标未执行，不用来源数/成交数代替功效 |
| 空ledger与旧曝光 | 真实provider准备好后才 `research init`；沿用 `research import-history` 导入15条published decisions及相关EMN42/52曝光，不从零开始 | 中央handoff返回真实Base、历史、合同；随后task能建立session及原时钟 |
| 五候选/全部复盘尚未交付 | 按公共skill从可用输入精确检索、冻结新方向与同cohort；候选逐个执行全部必要账户和经济复盘 | `task-progress`: N≥5、M>0、R=M、没有未绑定结果；NAS/MySQL及异目录回读通过后才能成功closeout |

这不是要求为所有lane新增通用框架。若能恢复已认证同合同主板Base，优先复用既有股票模型与100万元空仓账户，避免把EMN42跨板块执行迁移变成当前轮次的无界前置工程。若不能恢复，明确保留本轮未完成事实，而不是选择更弱控制或删除不兼容证券凑齐5个回测。
