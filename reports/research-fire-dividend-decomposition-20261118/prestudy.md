# FIRE80 分红分解准备与工程交付

本阶段完成历史核查、Root确认的[收益前定义](requirements.md)、纯实现、合成反例及真实来源特征覆盖。未生成真实候选目标，未计算本轮收益，未执行账户或写中央状态。中央任务为 `research-fire-dividend-decomposition-20261118`，第80轮；正式prepare、合同修订、冻结、提交、账户和经济复盘仍由Root负责。

## 历史应用与分类

读取本轮 `fire/prestudy/search-{dividend,bfi21,decomposition,yield}.json`、前轮 `next-direction-focused-originals.json` 与 `next-direction-original-contracts.json` 的相关原文。搜索有词法、外置对象及截断边界，不能证明全历史新颖性。五项均标variant，属于同一分红/价格家族，不把旧2/2/1建议变成五个独立机制的虚构分类。

| 精确历史 | 本轮应用 |
| --- | --- |
| [前轮真实可执行结果](../three-lane-base-replacement-followup-20261117/README.md) | D1七年度0/7胜Base，B2仅2020 +0.028个百分点；连续D1年化8.437%、回撤7.534%，B2为9.090%/6.815%，真实Base为9.945%/6.067%。保留负证据，不用旧名义return-overlay结果替代真实账户。 |
| I21合同，CAS SHA `9cbefc4924ad44f06efe26391d4ab7defb4991c9d62cc747585535aff8181854`，92,450 bytes | 已验原字节。C1为aggregate税后pay-date yield高于中位数转5%分红ETF；C2为paid-years/5−CV门转5%ETF；C3为aggregate cut ratio>15%转5%债；C5为未来可见60日现金低于q25转债。本轮不重复这些组合层ETF/债券开关。 |
| I14B3真实复盘，CAS SHA `0aa2f10ab4a1718ef6a277226d01f0bf6ccafca9821b485f667407be7cd47b1f`，2,670 bytes | 已验原字节并读取。旧策略用高于中位数股息率、拨备及资本门和20日急跌过滤；年化较Base低0.23个百分点、波动高0.03、回撤高0.69。本轮改用明确财政现金、同股基、现金机械还原及银行内预算，仍为相关家族变体，不能只把“避免高息陷阱”当新颖主张。 |
| I38合同，SHA `a03c16fac215f2cbddcebc74f95ef396b68f7cab3d46ef5cbdceb61c13b2d9dc` | 原文包含税界延后、订单队列、期指/期权及组合风险政策；没有据此把新分红排名冒充其执行优化。 |
| I39合同，SHA `80aae9d44cb47067e2843579f25f1e544c86c83385da7baeb6d08278904e2f0c` | 已读七项原登记，但该原件用“Frozen preparation formula”引用准备层，不含完整评分细节；不据此宣称排除了所有等价定义。 |

检索decomposition的I12命中是容量/成本分解CSV，Root此前已按原格式读取，不是股息增长分解证据。旧D1的last4公告与B2的vendor股息率变化保留在原函数中，不因新源去重改写历史定义。

## 字段、时点和实际不足

本轮view及六份数据文件均按真实SHA/bytes读取。详细分红投影实际15列、2,735行，其中1,174实施记录，对应625个 `(code,end_date)` 真实财政事件组。549组双记录不能累计为两次派息；625组的登记、除息、支付、股票上市日期及送转比例组内分别唯一。现金字段有六组0/NaN差异，近期两组为002936的2020、2022年纯送转、pay_date为空；旧2000浦发的实施公告日期差一天。原Root审计 `source-dedup-audit-v1.json` 保留。

[Tushare分红接口](https://tushare.pro/document/2?doc_id=103)明确税前cash_div_tax为人民币元/股；新分解不fallback税后cash_div。官方工商银行[2024分配公告](https://static.cninfo.com.cn/finalpage/2025-03-29/1222948916.PDF)及[历次分红](https://www.sh.icbc.com.cn/ICBCLtd/投资者关系/股票及分红/历次分红情况/)确认中期0.1434加末期0.1646才是全年0.3080。年末记录不能单独当全年DPS。非标准财政end_date只出现在2017前，未纳入本轮年度篮子；真实事件仍保留在源审计及适用股基路径。

Root在目标和收益前确认了closure代理、现金unknown排除、股票ex-date股基、exact锚点、五种政策和level控制。source v1另外暴露长期沿用老现金问题：002936在缺年时可一直使用2019年现金。Root据此确认 `Y>=formation.year−2`；缺年不补0，不认定企业正式停派，也不跨缺年寻找最近三次。原v1与修订v2均保留。

closure代理不证明全年无遗漏；留存“实施”不是历史首发证据，当前42银行名单也不等于历史可得银行全集。Q*仅为加回已派现金的价格特征，不是账户总回报；FIFO税、现金到达、送转可卖时点和不主动认购配股政策由普通引擎处理。未改变真实原价损益。

## 实现、验证和覆盖

仅新增 `src/quant_research_signals/fire_dividend.py`、`tests/test_fire_dividend_decomposition.py` 及本目录两份Markdown。新prepare调用原 `bank_selection_features` 保留D1/B2原列；五个具名政策和具名level控制均复用 `fire._inside_bank_allocation`，不复制账户或资金循环。没有修改provider、adapter、engine、deployed或旧fire公式，没有新NAS runner。

最终定向测试为31 passed / 5.07秒：新分解测试、原银行重建测试及pure no-tools测试。日志位于 NAS `tests/three-lane-new-research-20261118/fire-dividend/pytest-delivery.log`。覆盖年度改半年/末期、重复/unknown现金、有效日期冲突、付款与实施可见、同日现金+送转、exact锚点缺价、日历前锚不钳到首日、财政新鲜度/缺年、未来实施及真实前缀、五评分经济差异、同分、空集合、银行预算守恒和旧D1/B2合成目标/回执exact。

原失败保留：第一轮22过1失败是测试把第三年尚未成熟的两会话前缀也要求已拨款，修正断言后通过；真实整表前缀核对又发现旧D1两列各53格预期差异。后者来自旧父仅用ann_date、新前缀用max(ann,imp)，新候选不读取这两列。新分解/价格列在2023-06-30物理前缀2,056行全部exact；完整同source的所有旧列另核exact，未修改旧父或宣称整表满足新实施时点。

真实覆盖证据在 NAS `research/three-lane-new-research-20261118/fire/prestudy/`：`source-feature-coverage-v1.json`、`source-feature-coverage-v2.json`、`source-feature-final-verification.json`。最终源码 SHA为 `49efbb93441b8f85ae9cb897f61aa242bd09501c6fb7a1d09bb809ba76f012f1`，最终纯prepare 2.957秒；这是来源已冻结条件下的单次观测，不是全轮提速或配对A/B。

| 指标 | 实际观察 |
| --- | --- |
| 截止与形成 | 源至2026-11-17，94个完整月末，最新形成2026-10-30 |
| 来源事件 | 625个实施财政事件组；2018—2025共310个已完成年末付款代理且年度正现金完整 |
| 新规则覆盖 | 3,736银行月格，共同合法2,894；52格因财政年过旧排除；共同首次合法2020-05-29 |
| 可用cash-year状态 | 增长及绝对贡献各265个 `(bank,fiscalY)`，无减配收入及跌价联合政策各218，三年现金底247 |
| 最新形成 | 42家观测；共同合法41，无减配收入/跌价27，三年现金底41 |

这些cash-year状态是来源更新身份，不是独立公告、目标干预、成交、活动收益日或功效块。月×银行格子只反映覆盖；Root仍须运行原活动/功效评价。2020早期以及未成熟银行保留原Base，后续新规则执行期需单列，不能把Base预热收益当机制增量。

## 五份Experiment草案与接线

NAS `fire/prestudy/drafts/draft-handoff.json` 是可复用索引，SHA `f7f7d80c43a05bcee040cbc6750224146d0af4dede7436525d8431bf0da1b661`，9,850 bytes。每项单独保存原 `Experiment` schema及原feasibility schema，5份Experiment构造、5份`assess_feasibility`及5个具名函数签名绑定已通过；没有冻结provider或生成目标。索引首次组装漏pandas import，已只恢复索引，保留已写的五份草案，失败在索引内记录。

| item | mechanism | level控制 |
| --- | --- | --- |
| FIRE80-01 | `dividend_growth_banks` | `level_income_banks(three_years=False)` |
| FIRE80-02 | `dividend_growth_contribution_banks` | 同上 |
| FIRE80-03 | `uncut_income_banks` | 同上，去G否决 |
| FIRE80-04 | `uncut_discount_banks` | 同上，联合政策参照，不单独作因果分离 |
| FIRE80-05 | `dividend_floor_banks` | `level_income_banks(three_years=True)`，同三年完整集合 |

全部module前缀为 `quant_research_signals.fire_dividend`，preparation为 `fiscal_dividend_features`。机制参数只传start/end，level另传three_years。输入view为 `sources/fire-signal-inputs-1117/view.json`；执行snapshot为 `sources/fire-execution-1117` 的stocks/fire，真实Base为 `bank_fire_cashflow/base-ref.json`。草案索引包含这些原件的SHA/bytes、官方七年度及连续start/end。

signal arms为candidate、equal_bank、reverse；建议campaign角色为candidate、deployed、control:equal_bank、control:reverse、control:level_income、control:announced_parent、control:momentum_parent。所有非reverse角色五种家庭情景，reverse只普通。旧D1使用原20%、旧B2原10%，两者是额外历史父，不篡改为同20%或新财政现金规则。所有控制/情景/cohort不增加新候选数。

start为各cohort首个官方会话，end为账户最后会话；end对信号目标排他，账户该日仍可执行前日目标并估值。2026及连续end均为2026-11-17，不能为了“含17日信号”传超出已准入calendar的下一日。两会话前缀与全局月末相位保留。函数产生implementation v2、required_instruments=[]，因为没有单个银行是必须入选载体；真实持有/成交、目标差异、资格、费用/延迟/提款、额外Base参考及中央完整交付尚待Root公开入口验证。

当前判断是输入支持五项可执行、可证伪的家族变体。没有新账户结果，不能判断收益、替代资格或主张研究已完成。最小下一步是Root按实际生效合同修订42银行/月末选股/每日银行内拨款范围，完成public prepare和目标盲检，提交并冻结后依原batch流程逐项账户及经济复盘。
