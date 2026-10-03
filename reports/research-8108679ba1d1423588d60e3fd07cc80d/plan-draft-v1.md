# AER254 五项完整方向草案v1（目标/收益前待审）

第10/10中央AER254，2历史改进+2独立经济问题探索+1灵活（均保守known-family variant）。真实44ETF Base、50000元空仓、609已曝光形成日2021-07-01至2023-12-29、100份整手最低5元。普通5bpsT+1；成本20bpsT+1为3bps佣金与最低5元取高+17bps不利滑点；延迟5bpsT+2。最终全44Cov63独立向下cap<=当日Base风险且gross<=1，cap后不补债。所有角色同本项source/riskready，初始不足及中途失格精确当日Base回退；首次共同ready为t0，每t0+20k采用raw，更新日失格置pending、下个ready采用当时统计、原相位不改；每日重新riskcap，固定机会成本同ready。12目标/12有效、42活动、1pp80%功效、普通年化+1pp/Sharpe+.1/风险不增、成本延迟/PIT首发/开盘容量/部署历史等价/未来252新日保持。来源更新、采用日、目标事件、有效成交、持仓切换和功效分列；T2原额外功效未执行即明示。holding只需新规则正目标与延迟实持，不误作首个正目标必买；new_trade严格首正资本/原账检查。组无法预定单腿时私有组验证全部三景不少2腿新买实持和真实切换，不以holding规避。首项完整六复盘交父全文核后才02，之后逐项自主串行。目标/收益尚未生成，本草案待父统一方向反馈。

## 1. 债券坏日的黄金二阶组合偏离配置

TEN511260/GOLD518880真实63会话小数总经济收益；B={s:rTEN_s<0}、其补集各min8。对x=rGOLD-rTEN，hB=clip(-meanB(rTEN*x)/meanB(x*x),0,.1)，分母<=1e-28事前h=0。information raw=(1-hB)TEN+hB GOLD，matched同公式以全部63日求hU；parent精确AER253-04 c=meanB(rGOLD),u=mean63(rGOLD),c-u>0=>G10/T90否则TEN；fixed G10/T90、gold全GOLD、ten全TEN。它最小化债坏日组合收益平方E_B[((1-h)T+hG)^2]，不是负部平方、中心化Cov、前瞻保险或保证上涨；约束10%沿用父预算上界，不收益后优化比例。每20会话更新，两腿shared63observed/currenteligible及完整44risk，失败所有角色原Base回退。信息和无条件/parent动态GOLD new_trade、TEN holding，fixed两腿holding、单腿holding；核实际黄金新买/实持和有无状态。

经济问题：AER253-04三景胜冻结控制，但c-u仅识别条件平均相对优势，不能度量黄金自身二阶风险或坏日组合残差；收益混有更多TEN和更少现金。本项把同一10%预算下的组合坏日二阶偏离作为配置目标，对无条件二阶与精确父分别检验风险配置增量；不以其正收益为理由追加滤波。

历史/分类：AER253-04有限正线索、5有效/~49%功效及2023对matched负保持。AER247-04是CN80/商品20负部平方排序且目标0差零账户；AER251-04三资产全63最大单日LP，与本TEN坏日二阶权重不同。known conditional risk family variant；不宣称全历史新颖或父已具资格。

失败/重开：若三景不胜无条件二阶/精确父/固定预算/TEN的净风险收益，或现金/期限暴露足以解释增量，则关闭本二阶配置替代提议；最小重开需未曝光同定义坏日共动、原净账、事件功效/PIT容量未来确认，不改窗口/边界。

## 2. 剥离共同商品价格共动后的相对修复

三商品159980有色/159981能化/159985豆粕与TEN；截至T真实最近83会话，ell_i,s=log1p(r_i,s)，x_s=三商品ell等权均值（含自身，描述性共同价格代理）。前63日每腿OLS ell_i=alpha_i+beta_i*x，X秩2 tol1e-12且x方差>1e-28；后20日e_i,s=ell_i-alpha_i-beta_i*x。information选后20 mean(e)最低者10%+TEN90，matched精确AER253-05最低sum20 ell原反转，momentum最高sum20 ell；代码升序破同分。fixed三商品各1/30+TEN90，ten100。所有83observed/当前eligible、rank失败共享Base回退；20采用相位。prior63不含后20，残差不是外生意外或因果库存。动态TENholding，三商品组事前不能指定赢家，公共required仅TEN，私有至少2商品新买/实持及真实轮选/主导切换；固定四腿holding。

经济问题：原最弱20三景输固定篮子/TEN；弱势可能是共同商品价格风险暴露高，而非个别价格过度下跌。先剥离各自过去共同beta，再评价随后20偏离，检验相对修复是否比raw弱势有净增量；beta不稳、展期及基础差异会破坏恢复。

历史/分类：精确AER253-05原反转与momentum保留；AER248-02是行业相对CN前63回归/后20残差持续选择，方向及共同代理不同但属于已知投影族。原负结果不改判为未实施，本式known price-projection family variant，不用载体变化证明首创。

失败/重开：若三景不胜raw反转/momentum/固定篮子/TEN或不能真实轮选，不支持共同风险剥离后的修复；最小重开独立未曝光同三商品收益与净执行，不换因子、符号、比例或窗口寻优。

## 3. 美国名义期限曲线形状与小黄金债核配置

T23:59已available的最新22个不同US底层日y5_nominal/y10_nominal finite，最新基础/available均age<=10calendar日，原US日期+2calendar日20:00保持。s=y10-y5（pp）；information s_last-s_first<0=>GOLD10/TEN90，否则TEN；matched y10_last-y10_first<0=>同10/90，否则TEN。fixed10/90、gold全GOLD、ten全TEN。22观察跨度21差分，不拼中国日收盘同步、不以美债收益率当中国债券carry或同期限融资平价。shared63risk及GOLD/TEN observed/currenteligible，每20采用；GOLD dynamic new_trade/TENholding，固定holding。

经济问题：较长对中期限的名义报价差缩小可能含未来名义增长/政策路径预期变化，黄金小预算是否在中国国债核心中提供配置价值；与10y水平下降控制区分曲线形状和共同水平。美中政策、实际利率/通胀和FX遗漏使机制容易失效，不主张因果或曲线可信预测。

历史/分类：AER249-04实际利率方向G10/T90三景输静态/TEN；A196-04 breakeven利润映射、AER251-05美国real/breakeven风险投影均已有。已知利率宏观族variant；本问题是名义10y-5y形状增量，以名义水平竞争规则和固定机会成本证伪，不转用旧正控制改名。

失败/重开：若不胜名义水平/固定/TEN，或没有黄金真实新增/实持及状态变化，关闭该跨市场期限形状配置；重开只用独立合法同定义曲线与ETF报价、原时点风险科学门，不事后改坡度窗口/符号。

## 4. 内地与恒生ETF的滞后相对再定价

CN159919/HK159920与TEN。64真实会话产生63对，y_s=rHK_s-rCN_s；information训练OLS y_s=a+b*rCN_(s-1)+c*rHK_(s-1)，X秩3 tol1e-12；预测q=a+b*rCN_T+c*rHK_T。matched训练y_s=a+d*y_(s-1)秩2并用y_T预测；price后20 sumlog1p(HK)-sumlog1p(CN)>0选HK否则CN。info/matched q>0选HK10/TEN90，否则CN10/TEN90（0选CN），fixed CN5/HK5/TEN90、cn及hk分别10/TEN90、ten全TEN。训练响应仅至T、lag严格前一会话、不用未来或海内外未同步close；这只是上市ETF滞后投影，可含FX/NAV迟报。shared64observed/当前eligible、rank不满足所有角色Base回退，每20采用；动态TENholding、CN/HK组至少2真实新买/实持及轮选，固定holding。

经济问题：单腿价格趋势/同时共动无法区分上一会话不同市场成分对下一相对价格的扩散；两条滞后回报允许共同与相对成分不同载荷，用自身相对价差自回归和raw相对趋势控制增量。估计误差/异步NAV/ETF折溢价可能主导，不能叫格兰杰因果已证明。

历史/分类：A196-11跨境休市、A196-12相关拥挤、AER247-02两地GMV与AER249-05 FX调整趋势已研究，保原边界；本式前一会话预测下一已发生相对回报的可实施模型问题，known cross-market pricing family variant，非全历史新颖认证。

失败/重开：若不能胜自身差价自回归/raw趋势/固定两地及单腿，或真实两载体轮换缺失，则关闭滞后投影实现；最小重开独立未曝光上市ETF/真实可知时点并排除NAV与FX的证据，原资格不变。

## 5. 融资借还循环强度与券商银行相对配置

T23:59可知SSE+SZSE融资来源最新83不同底层日；rzye>0、rzmre/rzche>=0 finite，最新基础/available年龄<=10日，原两完整内地会话后时钟保持。v_s=2*min(rzmre_s,rzche_s)/rzye_s，同金额单位相消，为借还循环强度；information最近20 v均值>此前63 v均值选券商512880，否则银行512800（0选银行）。matched最近20 sum(rzmre-rzche)>0选券商否则银行；该为不同净流竞争统计量，不宣称删除机制纯控。selected10%+TEN90，fixed券商5/银行5/TEN90、bank/sec单行业10/T90、ten全TEN；shared63risk及83source+三载体observed/currenteligible，每20采用。动态TENholding，券商/银行组至少2真实新买/实持/轮选，固定holding；金额不推算未观测佣金收入。

经济问题：净融资扩张把新增杠杆需求与借还活跃混在一起；借还同步循环可能关联券商交易服务活跃，而银行ETF代表不同金融中介敞口。相对于借还净流量，循环强度是否有净配置增量？总体市场交易、价格共动/单位覆盖和费用可能解释全部结果，v不是券商实际收入或融资约束冲击。

历史/分类：A196-06融资净流映射券商银行权益毛净负已关闭精确式，AER252-03是rzye/rqye余额构成变化、short_only为融券余额并非短贷；本式改变借还gross经济量而非方向反转/窗口寻优。known margin/intermediation family variant，不能利用旧净流关闭推断新gross必有效。

失败/重开：若三景不胜净流竞争规则/固定金融篮子/单行业/TEN，或新增轮选不能实施，则关闭循环代理配置；最小重开同定义独立未曝光合法借还数据及原净执行科学门，不以旧历史调强度阈值。

来源审计与原SHA：[{"path": "D:\\git\\quant-research-aer-ten-20261002-10\\artifacts\\research-sessions\\research-8108679ba1d1423588d60e3fd07cc80d\\draft-source-audit.json", "sha256": "7e153068a0fea0896833c73a90421c8b1c2d4395b398bf6e2b258c9d07242cb0"}, {"path": "D:\\git\\quant-research-aer-ten-20261002-10\\artifacts\\research-sessions\\research-8108679ba1d1423588d60e3fd07cc80d\\source-window-clock-detail.json", "sha256": "b36f621d04712cfd1386ad72b402280b9b511982657d9ae2655e77417b566a2d"}, {"path": "D:\\git\\quant-research-aer-ten-20261002-10\\artifacts\\research-sessions\\research-8108679ba1d1423588d60e3fd07cc80d\\source-restoration-v2.json", "sha256": "07a22373d2125933bf0c38d8394b537d449fa118c29d13b94aa4bded8623cc56"}, {"path": "D:\\git\\quant-research-aer-ten-20261002-10\\artifacts\\research-sessions\\research-8108679ba1d1423588d60e3fd07cc80d\\predecessor-links.json", "sha256": "e8a52bd36d2f8b3a43c20499b2e24e8bc1c4e5d56a65a4d9c7bf97f02d8fddb3"}]

实际来源：44return列与42报价码、36合同交集分列；9选中直接输入载体均609观测和0收益缺值，能化/豆粕原准入547/588日，其余609，故source-ready与最终risk-ready分别核。return63/64/83前缀分别547/546/527日，Treasury22已知609日；margin83在审计v1另加7日age为599日，此草案严格沿原10日，须收益前另核10日实际覆盖而不冒称599为原合同就绪。TEN一手最高12450.20元，名义90%不保证riskcap后有整手；冻结后逐角色首正new_trade资本与全部holding诊断、最终原账核验，资金不变。

精确原文NAS完整读取及中央有界检索进行中，完成回执在artifacts/history-readback.json；它不生成目标/收益，任何未命中不证明新颖。
