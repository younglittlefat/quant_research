# EMN42-B1 因果重建定义审计

2026-11-15。已完成源码与来源审计、最小原生实现和13项定向工程验证。正式冻结、八 cohort 账户和中央登记由 Root 执行。

## 授权与身份

NAS `research/legacy-top10-migration-20261115/emn/causal-reconstruction-authorization.json` 批准另立可执行身份，删除未来20交易日退出可用性筛选，形成时仅使用可见信息。原五年度结果保留历史诊断身份。来源实际修订快照和首次发布版本的证据边界继续披露。

## 原定义

- `iter41_report_rc_revision_core.py::aggregate_for_formation` 取 `report_date < formation`。最近窗是 `[formation-60自然日, formation)`，前窗是 `[formation-120自然日, formation-60自然日)`。每只股票按所有来源行的 EPS 算术均值相减，不先按机构、作者、预测季度去重，也不筛相同预测年度。
- 截面 z 使用 pandas groupby mean/std，`ddof=1`，无 winsor。EPS 差的 z 覆盖有该值的 midcap 股票，ret60 的 z 覆盖有 ret60 的整个 midcap 池。仅最终分数有限者进入选择。零标准差形成缺值。
- 按分数降序、代码升序取最多50只，按实际入选数等权。不足50时原公式允许按实际 N 形成。完全无有限分数时原研究脚本跳过该形成日。
- midcap 在资格过滤后按流通市值降序名次301至1800。市值优先 `stock_daily_basic.circ_mv`，缺失才取 panel 值。要求 SH/SZ、非BSE、252个历史观察、20日平均成交额至少20000千元、正市值、正复权收盘和形成日非停牌。
- 旧资格还用未来20交易日 `exit_adjusted_close > 0` 和非空 `fwd_ret_20`。这些未来字段在新实现全部移除，不能从 cohort 末尾逆向裁20日。
- 旧市值排名 `method='first'`，上游 SQL 无明确 ORDER BY。新身份需明确流通市值并列按代码升序。
- 原冻结 protocol 的所有账户均50持仓槽。1500名等权 midcap 参考保留完整目标列表，每个目标1/1500，由相同现金、手数、持仓槽、ADV限制决定可成交部分。不得预先截断或重归一。

## 形成日资格与历史来源

已有 `research_emn52_namechange` 14206行、5902代码，字段含 source_hash、name、start_date、end_date、ann_date。快照中同代码、开始日、公告日未见异名冲突。除689009.SH的首条记录缺公告日外，其余公告日不晚于生效开始日。历史名称应按形成日可见且已生效的最新开始日选择，不能借未来记录的 end_date 提前清除旧名称。

`instrument_basic` 当前有5842只股票，其中325只带退市日期。应按上市日期和退市日期判断当时生命周期，不使用当前 `status='L'`。2020-01-02 的日 panel 中，164只满足原观察数、流动性和价格条件的股票在当前 instrument_basic 已标 D，且退市日期晚于当日。日 panel.status 也出现 D，不能把其物化字段宣称为历史状态。

2020-01-02/2026-09-08 两个抽查日有26个 panel 代码缺 instrument_basic。25个是2026新上市、观察数低于252，300114.SZ在2020有1220个观察且旧代码历史名称表也缺记录。其61个形成日2020-01-07至2025-01-17均能影响301至1800名所需横截面。工程 `300114-membership-impact.json` 逐日列示假设普通上市股的序位，未计算EPS目标或收益。

深交所公司实施公告确认300114.SZ于2025-02-17变为302132.SZ，数量保持1比1且股息税持股期间连续。当前数据库302132.SZ的上市日为2010-08-27，历史名表也以新代码保存2010-08-27起的中航电测、2025-02-17起的中航成飞。因此可按公告恢复旧代码的历史名称和上市资料。源适配新增显式 `restore_symbol_metadata`，要求原件引用与1比1比例，区分代码有效期和真实退市日期。账户如实际持仓跨该次更名，仍需真实FIFO/持仓代码迁移支持，不得把更名当退市清零。原件已保存工程NAS `metadata-supplement/300114-302132-official-code-change.pdf`，SHA为`dd68049c48df826848f361fd9e7b23dd20b6805144a2e5bc36e54db638611488`。[深交所实施公告](https://disc.static.szse.cn/disc/disk03/finalpage/2025-02-15/cedb693a-f5ee-4463-9682-ea33d406b569.PDF)

689009.SH首条历史名称缺公告日，但其首次达到252个观察是2021-11-10，已晚于2021-04-19起的下一条有公告日名称。因此本次无需为首条名称填公告日期代理。详情见工程 `metadata-relevance-audit.json`。

工程 schema 与覆盖核验在 NAS `tests/legacy-top10-migration-20261115/emn/source-schema-audit.json`、`historical-membership-audit.json`。

## 来源版本边界

`tushare_report_rc` 有 report_key、report_date、create_time、created_at、updated_at，当前数据库2020年1月报告的采集/更新日期在2026年，源 create_time 在2022年。report_date 加日期过滤仅能表达申明的报告日期可见规则，无法认证当时首次发布的 EPS 版本。EPS 两窗直接按报告行计算会混合预测期，此点继承原公式并需披露。

`research_stock_daily_panel` 当前截至2026-09-08，来源尾段需要补齐至官方日历所验证的2026-11-13。不能用历史EPS前值填充未取得的 report_rc 尾段。

## 既有 Base 的差异

旧冻结定义的比较包括原每日保存 Base、原1500名 midcap 参考、候选和 Base 的 current-source 敏感性路径。旧公开 protocol 明确保留静态成员、未来退出资格和未经first-vintage认证的限制。

`daily/report_rc_b1_daily_signal.py` 已移除未来退出资格，但使用每日形成时钟、当前名称/当前存续过滤。其报告 visible_asof 为上一交易日，周末报告在下周一的可见性与原 formation-1自然日规则有差异。它在计算截面 z 后额外排除 entry_blocked_proxy，旧20日脚本仅记录该标记。此代理把复权收盘与原始涨停价比较，不能沿用为实际成交约束。每日 shadow 默认不足50只则 blocked/no instruction，旧20日按实际有限分数 N 等权。每日代码还有可选 LLM overlay，默认未提供。

它具有同样 EPS 和 ret60 公式，目标时间、动态池与源码身份均与原20日定义不同。当前 mandate 的 research_base 若绑定原有未来筛选 provider，只能保留其原受限身份，不能把它当作新因果实现的可执行 champion 证据。Root 需明确比较角色并冻结具体 Base 来源与时钟。

用户随后批准主比较改为同因果池、同百万资金和50持仓上限的简单可执行组合。最新 `main-base-causal-reference-authorization.json` 覆盖此前选择。旧非因果Base保留历史诊断身份。主参考按同日midcap池的流通市值降序、代码升序，固定选取 `floor((j+0.5)*N/50)` 的50个中央序位，每只2%，N不足50显式缺口。该参照不依赖EPS或ret60选股。

公式、主参考、控制、20日phase及执行规则在新目标计算前冻结到研究NAS `candidate-reference-formula-freeze.json`，SHA为`9bba76110d221c85e03f3d6c8d741092ae869366b46158304da317c2256b594a`。从旧 formation-plan 原件及保存25日实证，原anchor是2021-01-04，延伸2020首形成日是2020-01-07。原25日及扩展81日全都符合该phase。未倒扣20日的新尾段形成是2026-09-11、2026-10-19。证据在工程 `formation-phase-audit.json`。

## 实现边界

纯机制已置于 `quant_research_signals/report_revision.py`，输入归一化、显式代码元数据映射与有界窄读取置于 `quant_research_signal_runtime/emn_inputs.py`，新 provider 与现金账户薄适配置于 `emn_provider.py`。纯模块不含IO、数据库、旧工程或调度依赖。账户复用 src cash_account、TargetPolicy、audit_cash_account、cash_sources，按原合同50槽及A股板块手数执行。公共 role_batch 模块清单由 Root 接入。

四个角色为candidate、base、control:eps_removed、control:reverse。EPS去机制控制保留候选同有限分数资格子集，仅按`-0.2*z(ret60)`选股，明确保留报告覆盖限制。反向控制在同池取分数最低50名。初版沿旧通用EMN清单仅给反向控制普通情景，共十个账户意图。Root接入统一 `benchmark_trial_v1` 后，在收益前为反向控制也增加同样的双成本和T+2，所有角色完整三情景，共每cohort十二个、八周期96个账户。该补充只增加相同固定目标的执行压力结果，不改旧普通反向结果的定义，不放宽评价函数，也不扩展候选数。

`tests/test_report_revision.py` 的13项验证覆盖自然日边界、所有报告行均值、原groupby数值oracle、未来追加不影响过去、历史名称/退市时点、市值并列、50分层不依赖EPS/动量、缺分数无指令、尾段不可执行标志、重复报告拒绝、板块手数透传和有原件的代码元数据恢复。公共验证通过实际 frozen provider 依赖加载、`continuity.execution.prepare`和`ProviderCampaign`准备四角色，读取合成stock快照，确认十个账户意图。只在合成stub验证replay参数，没有执行真实账户或写中央状态。最新工程回执为 `pytest-final.xml`。

## 待完成

- Root将EMN provider加入共享role_batch模块清单，提交并绑定正式release/执行准入。
- 在冻结来源中应用有公告原件的300114/302132元数据映射。若所需真实账户跨更名持有该股票，补齐实际1比1代码迁移的持仓、FIFO税龄和账表核验。
- 补齐2026-09-08后的形成日行情特征、报告EPS和实际执行行情。源加载器缺失尾段会给出显式错误，不填造EPS。
- 正式八cohort账户、旧诊断身份分列、来源版本限制、经济复盘和NAS/MySQL登记由Root完成，当前工程测试不构成收益或资格结论。
