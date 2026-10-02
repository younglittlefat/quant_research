# FIRE73 收益前冻结计划

中央 `research-4d4f36dbb67c48f2b42c3bfbf5176a46` / 第73轮 / 本批5/10，起点2026-10-02T13:37:58.139522 UTC；父统一方向审读已放行，按此字节冻结，冻结时未调用候选排名、目标或收益。前驱FIRE72已completed、无lease/pending；1872长期参考继承，旧参考重算0。

本轮目标是争取改善真实每日部署Base的提款后财富、可承受风险与实际净付款。原Base为bank_fire_i9a3_exdiv_reentry_margin_veto，原2019全窗、首发PIT、独立功效与未来确认门不改。969会话2022-01-04—2025-12-31、100万元空仓、60会话形成、原费用/ADV/100股整手/14实际正数量槽、第一年提款4万元其后每年增2%、8万元储备规则保留。股票30%（十股各3%）和511010/511260为49%/21%是本轮共同的可证伪设计：此前50%股票实现风险远大于Base，更多国债资本可能缓冲提款与价格风险，但会牺牲上涨参与和现金股息；不把该比例设为未来要求。原始价格一手成本≤27000元的收益前筛选服务3万元名义预算，不保证提款/坏阶段全部可成交。

实际共同来源：来源帧、当前原native开盘/收盘/量和原Tushare金额、原native报告融资余额rzye、已完成现金事件、原供应商年度income/cashflow/balance。金额源千元×1000为CNY，rzye为CNY，余额变化是无量纲，价格为log收益；同源SHA字段核对沿用FIRE72的45原行审计，不把融资借减还与余额差的不闭合猜作强平/清算/同一借款人周转。财务为当前修订版，有披露/可用时点而无首发PIT认证。

来源审计 `artifacts/research-sessions/<run>/source-final-audit.json` 覆盖每候选17真实形成日的最终源池：01/05有效信用池764—1293只（共同暖机214/440），02/03有效价格池1076—1575只（暖机214/440），04财务池214—1522只。来源计数不是独立事件、成交、功效或目标干预。每源池至少40只、同业最多2名可容十股。日度形成前一会话截止120会话（不是自然日）；≥90有效日、≥60真实连续相邻对；01的下降/非下降左端各≥15，03共同池弱/非弱左端各≥15，05下降≥15。缺价、停牌及权益除权会话按原源排除，信用mask之后重新算连续对。

01/02/03/05前两形成共享历史已付率暖机，真实新规则首次信号2022-07-06；04从首形成2022-01-04生效。T+1/T+2按原引擎开盘延迟，implementation v2只声明两国债holding，因股票机制规定每期截面十名而不事前固定某只股票；仍核其真实选中、买卖、切换和持仓。

每候选比较candidate/control/parent/extra/risk五角色各五情景（普通/双费/T+2/提款/双费提款）以及普通reverse；真实Base五情景，共31角色/候选。新risk是第四必要控制，不计新机制。停止规则是完成至少五个不同完整比较及所有已产生账户的经济复盘；来源或执行失败保存真实失败并只修受影响路径，不为收益低跳过后续强控制。先代表七步、公共preflight、原生campaign；首比较立即人读+中央经济复盘并等父首项反馈。

记g_t=log(open_t/close_t-1)、h_t=log(close_t/open_t)、r_t=g_t+h_t；b_t=rzye_t/rzye_t-1−1。所有日度配对严格真实连续会话，右端≤形成前一会话。`resid`沿原行业、log市值、logADV、beta、vol回归，`raw`直接按原值排序；同分代码升序、reverse只反主分数，不反代码。

|候选/分工|candidate|control|parent|extra|risk|实质改变和边界|
|---|---|---|---|---|---|---|
|01 历史改进|resid[E(r_next\|b_left<0)−E(r_next\|b_left≥0)]|resid E(r_next)|resid E(r_left\|b_left<0)|raw−Var(r_next)|resid−E(r_next\|b_left≥0)|FIRE72-03是同日价格条件均值；本项检验报告状态是否含后续价格差，使用非负状态为内部参照。差值两侧都可能驱动，不只称下降后韧性；parent为在新池/30%/pair mask下适配的直接旧公式，旧真实FIRE72结果分列。|
|02 历史改进|raw−Cov(h_left,g_next)|raw−Cov(g_left,h_left)|resid−Cov(g_left,h_left)|raw−Var(h_left+g_next)|raw−Var(r_next)|FIRE72-04同日抵消不识别跨收盘的信息消散；本项检验连续交易时段日内→次日隔夜的偏移，区别同日位置。第三控制检验跨会话桥接低风险，第四为普通原值全日低风险；不声称已排除全日serial机制或已实现隔夜PnL。|
|03 独立探索|raw[E(r_next\|peer_left<0)−E(r_next\|peer_left≥0)]|raw E(r_next)|raw[E(r_left\|peer_left<0)−E(r_left\|peer_left≥0)]|raw−Var(r_next)|raw[E(r_next\|r_left<0)−E(r_next\|r_left≥0)]|FIRE67-03同日共损/FIRE63-01债券弱日/70全日自相关属于亲缘，不能改名；本项为共同股票池价格状态领先响应，第四控制排除仅自己下跌后的均值回归。|
|04 独立探索替代|raw(oper_cost−c_paid_goods_s)/旧资产|raw−c_paid_goods_s/旧资产|raw+oper_cost/旧资产|raw供应商应付余额/旧资产|raw CFO/旧资产|FIRE58-05是Δ客户实收−采购实付、59-02是实收扣四经营付款、57-03是收入/营业成本增量。本项同年现金与应计成本范围差，不是这些旧控制改名或换分母；期间/类别不一致可能全解释差额。|
|05 灵活历史族扩展|raw负最长连续b<0会话数|rawΣ有效log(1+b)|raw负下降日比例|raw−Var(r)|raw负平均abs(b)|早期累计余额趋势和连续daily veto不是本规则的120会话最大下降串截面；新定义回答下降是否成串而非净方向/次数/幅度。无效/零/正变动中断串；来源没有连续日veto命题，以累计、比例和幅度三控证伪。|

03每个形成日先确定最终有效源池，整个120窗只在该固定池内用每个会话可见且有效的个股log收益等权中位数作状态，逐被评估股票留一，至少20个其他有效名字；不是同业指数或市值加权市场。配对要求自己和peer左右两端有效。`sources_v3.py`要求第二mask全部保留，现审计17形成无keep2排除，故参考池与最后源选股池相同；若以后变化触发断言，需收益前显式重审，不能默默循环改变定义。规模、行业和共同样本组成仍是未排除解释。

02 source诊断将保留每股两分量Var(h_left)、Var(g_next)、Var桥、Var(r_next)及精确cov恒等式容差；不将不同分母/时期的方差称匹配。01两个条件均值各自保留，05最长串、负频率、净log变化和平均绝对变化各自保留；这些是输入/解释诊断，不形成账户收益后调参。

04所有当前年营业成本、采购现金、CFO及供应商应付联到精确end_date，资产来自相邻上年末，逐字段核披露max(ann_date,f_ann_date)及下一native会话可用日。源码 `provenance_v4.py` 通过FIRE58归档manifest的income页和FIRE59原40现金页逐值核，详细 `financial-common-proof.parquet/json`；主表available不替代各字段available。现金field实际为c_paid_goods_s、income field为oper_cost（不替total_cogs）。前者含货款支付的增值税进项税，并包含采购/库存/预付等时点差；后者有员工/折旧/会计配比与成本分类，未桥接差额不能说供应商信用释放、采购效率或未来分红。官方字段：[Tushare现金流](https://tushare.pro/document/2?doc_id=44)、[营业利润表](https://tushare.pro/document/2?doc_id=33)、[财政部付款口径答复](https://www.mof.gov.cn/bd/mhwzzxly/hjs/202308/t20230820_3903152.htm)。

原稿04筛后17形成源池历史年已完成派息ex-to-pay全零已撤回；native全体14286个正现金股票事件另有52个非零lag，不能扩大为全native全零。withdrawn-payment-proof的snapshot_entry:null只是未定位该键，保留原件并关联withdrawn-payment-scope-correction；原normalizer对正现金使用唯一真实pay_date，未以ex_date补现金付款日。只能说明当前冻结native池没有此项变异，不能推论所有发行人真实支付均无延迟。零目标/零账户预筛不计候选。

原历史按中央history_ref取回FIRE72 trial/campaign交付和经济复盘原件；精确storage search、NAS按SHA取得原文见history-originals、history-extra-originals和history-final-originals。读取72-03/04未决低风险和末年集中、67-01负gap修复失败、67-03同日共损、70-04serial、51-01最长现金间隔、57-03/58-05/59-02现金/成本原文；早期融资原SQL正文/原文件SHA的差异沿前驱说明。检索有界、旧字节缺失和全文覆盖不全保留，不称学术新颖性。旧控制/重复/已关闭精确定义不计本五项。

全部真实原账NAV、订单、持仓、现金、税费、已付/应收分配、提款、固定8万元观察与原生max(0,80000−monthly_due)储备flag、实际强卖分别核。fee已入NAV不再扣；股份数量>0核槽，换股退市缺真实映射不当作真实全损，不事后删股/加回。解释组合价值与机制增量；财富/风险/净实付一项局部强不取得替代。来源首发PIT、2019起点、独立功效未执行/未来确认缺口仍列原资格门；旧窗和新规则切片不是新样本外。

现代表七步和来源阶段已完成；父方向等待已独立记时并实际关闭。N≥5、M>0、R=M、reference_matrix_ready及整体ready且全部自建阶段实际结束后closeout/NAS异目录回读，提交本轮reports/tools并交权，父核验后负责合入及保全worktree。

父收益前补明：04正成本control按候选正分量取+oper_cost，差额可能只偏好高营业成本；01risk按spread减项取负非下降条件均值。最终实现policy_v5.py，旧v1/v2/v3保留；全部来源/公式最终诊断另见source-final-audit.json，未选名单/目标/账户。

最终共同mask明列04新增CFO risk：必须有限/nonmissing、精确同年且自有fin可用日≤形成。03在建立留一peer参考池前同时要求自己r_left负/非负各至少15有效对，再算peer，第二peer条件mask要求全部保留；source-final-audit保存参考=最终池证明及自己/peer四组数量，未把事后排名断言当共同可用性证明。

最终05每形成日最长串原值15—22个级数，最大同分组占17.3%—23.6%；目标形成后记录选中边界的同分及代码排序可能驱动名单的限制，不改同分规则。03自身负/非负组至少36/35对，peer负/非负组各至少40对，最终参考池等于选股源池。04所有五个财务字段在完整共同池均有限，未留到排名再筛。

来源阶段继续价值复核：已解决直接父还原、原值/残差区分、跨会话桥恒等式、CFO自有日期及共同peer条件；支付延迟无变异已撤回并保留零账户证据。来源约30分钟仍有明确新增证据，现共同可用性和公式完成，剩余价值是冻结目标干预、真实账户及经济试验；若预检失败按既有流程保全并修受影响路径，不再扩来源步骤。最终仍未见本轮候选收益、未生成目标；原代表Base是必要执行验证。
