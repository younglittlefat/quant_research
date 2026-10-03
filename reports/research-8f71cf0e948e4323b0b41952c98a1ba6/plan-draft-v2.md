# FIRE77 收益前完整草案 v2

中央run `research-8f71cf0e948e4323b0b41952c98a1ba6`；2026-10-02T20:33:00.399068+00:00起步时钟保持，独立worktree `D:/git/quant-research-fire-ten-20261002-09`，GPT-6.1-sol/xhigh。前驱completed FIRE76，五份最新复盘与五个实际campaign plan/result已逐SHA从NAS核回，分别见session `history-entry-originals.json`及`history-previous-campaign-originals.json`。不存在另登记trial，不能把campaign缺省键说成未读原件。本稿、来源审计和私有实现尚待父最终审读；当前零目标、零排序、零候选账户。

目标是寻找可替代真实每日部署Base `bank_fire_i9a3_exdiv_reentry_margin_veto` 的方案：提款后净财富、实际净实付覆盖和可承受风险一起考察。前八轮40项最高普通10.058%仍低于真实Base16.643%，多数风险更差。FIRE76净递延税抵消只有同池局部收益/回撤优势，2024/25转负、净实付弱、全期仍落后Base；不当作确认方向。当前Base是组合价值与正式资格强制对照。原完整2019起点、首发PIT、独立功效/未来确认缺口不放宽。

五项按两项历史实质变体（01、05）、两项不同来源问题探索（02、03）、一项灵活（04）安排。new表示本轮读到的原文尚未见此精确定义，不是学术首创或完整历史证明；检索未命中/缺SHA保持未知。旧控制、单边重包装、窗口/阈值变化不作为独立新机制。本轮五项都完整比较；撤回租入草案因每形成0—5只覆盖不足，未生成目标/账户，不占数量。

## 配置与原合同

每形成60会话；同cohort2022-01-04—2025-12-31，969会话，100万元独立空仓。本轮各候选及必要控制股票40%（十只各4%，每行业最多2只）、511010 35%、511260 15%，总目标90%，约10%当时NAV保留现金。十只等权提供可解释的个股现金贡献，行业上限缓和一行业事件；40%股票承担增长/付款风险，两国债50%缓和提款时售股依赖，10%目标现金尝试提供执行和提款流动性，可能损失收益。选择发生在收益/目标之前，不因历史收益调整。50%债配只是事前可证伪取舍，不能归为选股信号增量。

总目标0.90留下的是当时NAV约10%，受整手/成交等影响，绝非始终固定8万元+2万元。原提款每年首年4万元年增2%，原生储备阈值独立为max(0,80000−当日应付)，现金目标不保证无储备不足或强卖。事前同配置不保证实际暴露相同；按订单/现金/持仓/NAV核结果。收盘固定8万元观察另列，原生reserve_breach和强卖不混同。

实际中央mandate见`mandate-before-targets.json`：仅PIT沪深主板流通市值上70%及两债，8000积分，60会话、最大gross1.0，100股整手、正常10bps最低5元、ADV1%、T+1开盘；双费2倍、T+2延迟。原公共原生模型14个正数量持仓槽保持，零市值正数量也占槽。真实Base黄金/日频carry仅其原角色。候选源lot过滤close×100<=38000，是4%期初4万元配额留2千元价格执行空间的研究设计，不保证涨价或后期NAV下行时买得满。

## 来源与共同池（尚未排名）

来源审计`source-audit-v2.json`及`source-common-pool-v2.parquet`保存17形成的每只实际代码/行业、字段与各自时点；`input-detail-v1.json`含逐形成零平台容量与代码升序样例；`source-inventory.json`、`source-reuse.json`、`source-supplement-v1.json`绑定原件SHA。原cash76-annual SHA `0097b648dc34d0a6e119b4693cb8d10419894960eab800fe335d94f097bba69e`，本轮frame-v4 SHA `2fd660619428ece04d8dcf1eb1e3968640eddd6c3a9c80f1e9035a125b01c46c`。复用实际已取得的8000积分权限来源，新增请求0；当前vendor修订版不是已认证首发PIT。

基础池复用实际主板/流通市值/流动性/三年完成实付门，无缺值补0。02—04用每形成实际行业名排除银行、证券、保险、非银金融、多元金融和信托，这是研究范围，非扩写全局合同。上年资产CNY>0、own visible<形成日、恰当年财报日期−一年；当年财报age<=550日。每份现金流own max(ann,f_ann)可见且严格早于形成，次实际交易日可用<=形成；恰上年独立公告/可用时点核对。02/03工业comp_type=1，保留有符号字段。04沿原p_cash真实财报来源，并非把cash76的公告日套给旧数据。

官方cashflow44原HTML SHA `25351d6d487c1f33edf87ecb0d0f1823677d4b52940bfd9e70c7966394c82faa` 已从NAS核回。`source-semantics77-v2.json`精确HTML行：c_recp_return_invest取得投资收益收到的现金；invest_loss投资损失；loss_fv_chg公允价值变动损失；c_paid_for_taxes支付的各项税费。全金额为同表CNY；新CFO对前版同CNY CFO逐形成非零比率中位数1.0。此前substring找invest_loss误中uncon_invest_loss，保留旧输出，精确行更正只影响解释，未有目标/收益。

01 raw quotes close人民币元/股、amount千元×1000为CNY，native close/volume与raw匹配；120实际会话截止前一交易日，停牌当天及邻接、公司行动除权日无效，至少90有效。最终共同pool迭代重建leave-one-out当日有效股票中位数peer，每端共同mask、当日至少20其他有效peer，own/peer方差>0。有效日期不是120全齐，分母按每只实际90—120有效，报告各端尾频率。

05历史cash_per_share CNY/股，record<=ex<=pay且pay<形成；恰前三完整日历年每年已实际正支付。按记录日至形成间已知share_ratio行动乘积(1+ratio)换成形成单位，相关行动可用日<=形成，除以形成close得到三维现金率。已付现金不是税后率或未来保证。本轮pool年度向量重建与原F65 cash_min逐值一致要求由实现准备前验证。

共同池数量：01 214—1575（前两形成预热），02 190—1318，03 126—1038，04 214—1511，05 178—1334；每项最小行业容量44，足够十槽。财报字段零/正/负、差额异号/相抵及年度弱年分布均在逐形成审计，不用来源行数当有效成交/功效。

## 五项精确公式、对照及证伪

所有主分/控制均原值不做beta、市值或行业残差。每项逆向仅主排序相反；常规同分代码升序、行业最多2。源可用条件对本项所有角色一致。除05逐槽外所有角色直接top10，不看收益再换同分。

01：负联合下四分位频率。对相同有效mask的own logreturn y和最终peer b分别用numpy.nanquantile(q=.25,method='linear')；主分−count(y<qy且b<qb)/n，严格<，与分位点同值不入尾。两端边际尾频率、同值数分别保存，离散/大量0可能改变实际边际频率；不是渐近尾部依赖系数。必要control为−mean(max(−y,0)×max(−b,0))同mask连续共同下行二阶幅度；parent为−cov(y,b)/var(b)低beta；extra为−var(y)原值低方差。前两形成120窗不足，所有角色共同paid_yield预热；新规则2022-07-06目标起。问题：连带风险若主要取决于相对各自分布的共处低位，序位可能与连续幅度不同；控制解释差异即削弱这个精确定义。与F67共损、F69负日冲击、F70固定股票组合二阶目标、F76混合三阶矩的关系保持variant；同mask连续控制是本轮匹配对照，不是旧残差父原样复算；不能只称“不是阈值变化”证明新颖性。

02：−|C+S|/A，C为当年c_recp_return_invest>=0，S为signed invest_loss，A恰上年总资产。control C/A、parent−S/A、extra直接CFO/A、gross−(|C|+|S|)/A。问题是现金收到投资收益与间接调节之间部分列示差额，若低差额只是投资业务极少，低毛规模会解释；低差额不代表完整投资应计、现金转换率、可分配利润或更高兑现。每形成双零0—1、非零精确C+S抵消9—40；零主分平台实际9—41只、行业可容8—27，后15个形成都足够10槽。主分零时选股按代码/行业规则，代码破同分没有经济优先含义，因此可能实质筛选平台。原C/A和低毛控制不可移除；若平台差异/个别股主导，只描述该实现而非连续兑现增量。

03：−|FV_t−FV_t−1|/A，signed loss_fv_chg两年恰财报期；所有角色至少一年的FV非零，收益前排除双年0。此共同池变更有业务动机：在实际列示公允价值业务中问重估调节的年际稳定性，不把“没有该业务”当低风险。旧包含双0草案/sourceaudit失败原件保持；现池每形成126—1038行，双零0、恰相等0—2、其余有变化，异号46—426。control−|FV_t|/A、parent−|invest_loss_t|/A、extraCFO_t/A。问单独非现金重估调节跨年的不稳定是否带来退休财富风险，不是股票市价波动/FV净资产价值，更不是税风险。F75 residual为CFO−NP−DA−prov_depr_assets的未解释余额，F76税净抵消是D+L的同年相抵；本项跨年同一有符号FV字段且在活跃业务池，相邻会计类机制但不是这两个定义重命名。金额仍混合业务规模/成长，staticFV及invest_loss强控制不能完美排除；结果差则关闭精确定义，不能否定全部FV问题。

04：−|T_t−T_t−1|/A，T为实际支付各项税费>=0；control−T_t/A、parent−|CFO_t−CFO_t−1|/A、extraCFO_t/A。问题是税费现金支付规模的年际突变是否导致现金缓冲压力；T含VAT等，不是所得税率/所得税不确定性。自身成长、营运时点、政策或支付重分类均可能解释。对照用于区分低税额和经营现金稳定，未排除规模/行业解释据实报告。FIRE58-04 payroll/tax经营收款局部余量特征邻近，但此为单独税费支付年度变化，两年独立时点，非把原水平换分母；历史缺证保持未知。

05：每槽s，已选三维历史现金率和V_s，候选x_i；选使min(V_s+x_i)最高的可用股，首槽V_0=(0,0,0)，同主分以该股三年均值高者、再代码升序；选后累加V，行业<=2，每槽都按此重复至10。逆向每槽primary最低，但相同均值高/代码规则。行业容量>=10保证本规则可完成；十股等4%使共同因子0.04不改主序。非全局最优，也不保证未来现金。parent=逐股min(x_i)即F65-02同公式在本池/40%重建，control=三年均值、extra=TTM已付率。候选第一槽与parent可能同选，后槽允许依已选组合补弱年；源池min(sum)与sum(min)差额、弱年份分布已只读核验，真正greedy排名待准入。旧F65-05 `_quarter_names`是固定Q1→Q4→Q3→Q2四槽回溯再全年率补6，与本逐槽年度现金目标不同；分类variant而非新机制，旧账户不重演或升级。

## 精确历史、执行与停止

本轮先中央storage search主题，并读NAS exact原件。联合分位/共尾/尾部依赖/co-exceedance/copula及字段检索未命中不证明没有旧定义；F67 plan-v3 SHA `ce8efeafb312035f7ba0a67685c41038dd861e13b13d7d0ba35646492aa3bbc1`、F70 plan-v2 SHA `631b942a563346391511b917deb09be9255914816c8354d644166e28910a4329`、F75 plan SHA `3eb1e853c7618a1e4d4fc6d6404987920bfd8fbe7ea9665024168df0038e7fc6`、F76 plan SHA `159dc25d4cb1d2e25389fca4e3a43705088c7d32e3f3afe8b743e6d0204e61c0`。F65 finalplan SHA `f0f2bb0bad44519b34ef3432e182d8b8d6b163d294d0d6dd86f4ff4604d5d099`，02复盘 `229fed0ba582111755a88296f011efddc8f40b4c38ede786c6d4f978f37f0591`，05复盘 `1b9b9dd12fc74b2428fe23acd14a71e23bd16000b5bf76b89cef0e2a51dc2534`，policy_v3 `e8619f3a7bc1ced6e6327d60051567d8d36910507774bb475719349efaabad71`。确切回读路径在session `history-focused-originals.json`（每SHA独立目录）；旧SHA缺证与当前MySQL投影分列，不覆盖同logical_name旧字节。

代表真实Base七步validate_delivery已通过并登记`receipts/representative.json`；只验证执行路径不赋科学资格。父最终审核后冻结plan/code/来源，逐角色prepare_check，14槽/总仓位/延迟/必需载体implementation v2声明全部核对。两债holding为必需，股票逐形成可选名称，无固定个股要求；每角色新规则正目标与延迟后实际持有调用公共inspect_participation。01从2022-07-06目标；02—05从2022-01-04。不要把控制角色Base预热残留写成目标声明。

每必要普通角色五情景（普通、双费、T+2、提款、双费提款），逆向普通一项；Base五项仅identity精确匹配可复用原账户。01/03/04/05各21非Base+5Base，02为26非Base+5Base；合135角色情景、110非Base参与核验。所有已产生账户按原订单/现金/持仓/NAV与全期/新规则期v2摘要复盘。首项完成立刻复盘/登记/父验收再后四。

公共原12目标形成差门、活动与功效分开；来源发布不作目标干预上界。独立功效未运行；原native singleton Holm1不冒充本轮五项家族检验，五原p用公共Holm只做已暴露描述并保留累计曝光。先完成五项，不因早期负收益跳过其他独立问题；有实现失败保留全部账户/旧证据，只修受影响路径，不收益后调参/删股/加回。各项若必要简单控制足以解释、真实Base财富/风险/实付未改善则不升级精确定义。即使局部领先也仍需原完整2019/PIT/独立确认，生产不变。

计划绑定、N>=5、M>0、R=M、reference_matrix_ready与整体ready且父核验通过后，结束自行开始的阶段，原生closeout并真实归档/异目录回读。日志从起步实际保存；未捕获的早期只读工具输出时钟保持未知；源读已超过30分钟，继续理由是首次必须排除重复机制和源/同分混淆，下一步是冻结并完整经济比较，不扩充不必要数据工程。封存自己writer退出后的stdout另登记resolve，不能把运行中文件当稳定封存。只提交本轮reports/tools，Git干净、停止写入后父保全。

收益前v2更正：04来自FIRE58 original provider-manifest.json的cashflow_vip原页，source_frame.py annual筛report_type=1/12月31日、max(ann,f_ann)、次会话可用；按代码/财报期精确联结当前与移一年prior。来源未请求comp_type，本轮不声称04按1筛选该字段。tax-source-audit-v1.json与tax-source-row-matches-v1.parquet逐共同池回原页绑定页SHA/行，不能借cash76公告时点。study原v1保留，本轮source_detail_ref改为input-detail-v1.json，旧FIRE76审计仅upstream_ref。

05的三年mean二级同分不同于F65-02父的代码同分。目标后trace应标出mean是否改变选择；发生时组合机制与二级同分混淆分列，不把全差异归于跨年互补。F65-02父仍原主分同分代码，不因对齐事后改其算法。02 gross四强控完整五情景、贡献/机器/人读复盘保留。
