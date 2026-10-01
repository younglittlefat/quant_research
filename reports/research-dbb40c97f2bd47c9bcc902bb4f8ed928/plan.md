# AER244：五项收益前冻结机制

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Eight actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.

## 保留真实长债核后的金融注意力价量分配

AER243-02在银行/券商内部改善了直接父但三情景未持续胜真实Base；保留每日Base真实十年债核，只让非债剩余风险预算沿用原价量分配，能否在保持金融信号的同时改善组合坏期、现金和成本后的Base比较？

形成日T收盘沿AER243-02精确价量条件：512880/512800成交额均值比最近20日相对之前43日加速严格>1，且券商最近20日复利总收益严格落后银行时券商70%、否则30%。候选先保留真实Base当日511260目标，将其余Base总目标按券商/银行比例分配；matched为AER243-02旧information，全部Base总目标按相同价量条件投金融双ETF。两角色独立按44列63日协方差对Base预测风险向下封顶。

历史应用：精确父AER243-02 information三情景相对AER242-03父+0.145/+0.325/+1.236pp，银行净贡献差+899.67元被券商-725.96元抵消大部，且对Base普通/T+2仍负。本项改变真实融资袖，保留长债核，不声称价量预测已成立；旧冻结公式在同保留来源重放作matched，原目标文件字节身份另存。AER243-01已在宽基风格上保留债核，本项问金融注意力风险集中与债券机会成本，不将其改名为独立探索。

## 市场下跌日的消费医疗尾损预算

AER243-05双行业自身全日半方差预算仅微胜固定各半且显著输Base；若只用沪深300下跌日估计消费与医疗各自损失负担，是否更贴近组合需要防护的共跌场景？

T收盘取最近63日十进制收益；候选只在159919日收益<0的子集（至少10日）计算159928与512170各自负收益平方均值，取倒数平方根归一化分配真实Base当日总目标；matched精确复用AER243-05 information在全部63日计算同式。两角色同44列风险封顶。子集不足10日时不假定零风险而停止源就绪。

历史应用：直接父AER243-05 information使用所有63日的两行业半方差，三情景相对固定各半+0.348/+0.274/+0.241pp但对真实Base明显不足；AER241-01六行业下行共损矩阵在T+2反转。这里改变风险测量所针对的经济状态，不改窗口、行业或只调阈值；父原公式在同源重放，旧账户作为历史判断不计本轮。

## 宽基隔夜下行跳空风险的权益参与预算

隔夜不利跳空难以按前收补救；若沪深300过去20日隔夜负跳空平方均值超过日内负变动平方均值，减少次日权益参与、把预算给十年国债，是否比固定低权益配比提供可执行的坏期保护？

T收盘从159919原始开盘/昨收与收盘/开盘分别算最近20日报价日对数变化，取负部平方均值。隔夜负风险严格大于日内负风险时原始权益0%、十年债100%，否则权益10%、十年债90%；matched固定权益5%、十年债95%。两角色按真实Base总目标、完整44列63日协方差向下封顶。它只在T+1/T+2原始开盘实施，不假装日内可交易。

历史应用：旧MySQL research_item_contracts.json 原文SHA c51ba5bd48e393fdedbbd9b4dc79fe6213892a668e84972a301c77e6c8998d55：I105-A01在高近期gap绝对值z>1时将新增risk-on入场成交减半，A02延迟高上跳入场，A03下跳吸收后才全额入场，A04防御ETF自身高开保留部分防御腿，A05大gap反转后两日半额入场。旧五轮 research_item_contracts.json SHA 8c5ea84095f0c2bfaeeffe8a27f3a4d6bef00330599cce4b065792fc7ecd2286：D12为-sqrt(mean(g²))的非日内跳变幅度诊断，不可直接宣称收益。AER218-03用63日隔夜减日内水平做载体排序；AER233-05单日高开回落减半沪深300三情景胜单日上涨控制但未胜Base；AER234-03同指数载体相对弱势减半权益三情景输控制。跨lane TREND61 gap_risk用63日隔夜平方占比低值选资产，三情景输去选择/反向，窗口/资金/账户合同不同不可直接比较。本项共享已知隔夜风险家族，历史分类variant；本轮独立经济问题是把同一宽基的负跳空相对日内下行风险用于固定低权益/十年债预算，而非载体排序或对已有入场限速。旧证据削弱无条件隔夜安全主张，不称全球新颖。

## 宽中盘风格分歧驱动的权益风险袖

沪深300与中证500日收益差绝对值的近期扩张可能是风险偏好破裂而非胜者选择；风格分歧扩大时退出宽基权益、其余日参与少量权益，能否在固定低权益配比上改善真实坏期？

T收盘用159919和510500最近63日十进制总收益计算逐日绝对收益差，最近20日均值严格大于前43日均值时原始沪深300 0%、十年债100%，否则沪深30010%、十年债90%；matched固定沪深3005%、十年债95%。两角色按Base当日总目标和44列63日协方差向下封顶，不用未来收益或本账户盈亏。

历史应用：AER242-02以相对累计收益落后和五次确认在两个宽基间逆向选择，AER243-01再保留债核；本项不选风格赢家或调整确认阈值，而问跨风格日收益分歧是否提示降低整个权益风险袖。固定5/95为去分歧参照，真实Base始终另比；不把同一债券载体当成相同经济机制。历史检索有界。 AER233-05按单日高开回落减仓、AER234-03按同指数载体相对弱势减仓；本项取宽中盘两指数日收益差绝对值的20日相对43日扩张，问风格分歧是否预示整个权益袖的共同风险而非基金相对弱势或单日价格拒绝，仍不能称全球首创。

## 权益最坏四分位的国债期限保护

AER243-07按普通股债协方差选择国债期限，大多持十年债且高成本优势反转；在固定10%权益90%债券原始预算下，按权益历史最差四分位中哪只国债实际保护更好选期限，能否改善该精确父的坏期与费用稳健性？

T收盘最近63日159919日收益的25%分位数定义权益尾部日；比较这些同日511010和511260总收益均值，较高者承接原始90%债券预算，平手选五年，159919固定原始10%。matched为AER243-07 information同10/90预算，以63日股债协方差较低者选择期限。两角色按完整44列Base风险向下封顶；尾日不是独立市场事件数。

历史应用：精确父AER243-07 information对同10/90固定五年债普通/成本/T+2为+0.167/-0.127/+0.246pp，有效成交事件6<12且十年债行情可能解释增益。AER228-04与AER243-04按股票20日受损状态切久期是近邻；本项不是重开其相同状态，而是在历史最坏股市日比较债券条件保护，旧父原公式同源重放，不称独立探索。
