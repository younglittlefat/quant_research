# AER242：五项收益前冻结机制

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Nine actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.

## 长债亏损且黄金上涨时才从债核拨出黄金

AER241-05固定用黄金替换三成十年债目标，普通和高成本略胜Base但T+2反转，且风险封顶后的现金抬升显著。黄金若只在长债近期亏损而黄金同期为正时承担债核的部分风险，可避免其他日无必要的黄金与现金拖累；价格条件也可能滞后或错失黄金提前保护。

形成日T收盘以保留的十进制总收益计算511260和518880各最近20日复利收益；仅当长债严格小于0且黄金严格大于0时，把当日实际Base的511260目标30%转为518880，其他Base资产原始目标保持。否则原始目标为完整Base。matched按AER241-05冻结公式每日固定替换30%长债目标；两角色各自用完整44列最近63日协方差对Base预测方差只向下封顶。该条件是事前价格防御状态，不是通胀观测。

历史应用：AER241-05固定黄金由债核融资，普通/成本/T+2相对Base为+0.293/+1.321/-0.058pp，但新规则段现金44.331%且普通有效成交仅9；AER240-01条件黄金来自非债风险袖，不能当此债核规则的父账户。本次不改30%大小或载体，改为债券亏损与黄金上涨共同成立才承担替换，直接父AER241-05 information规则在同来源重放；旧窗口全曝光且低事件/功效风险保留。

## 五次连续风格落后确认后的宽中盘逆向持有

AER241-04即刻按20日相对落后切换，原账三情景各62次主导实持切换，比固定沪深300多115笔成交及1105元普通费用，三情景均输控制。对同一逆向方向设置连续形成日确认，可能避免短暂排序反复触发换仓；迟滞也可能错过真正的风格回归。

形成日T收盘同AER241-04计算159919与510500最近20日复利收益。候选仅当同一落后方向连续5个已就绪形成日成立，才切换到当期落后者；其余日期维持上一选择，初始选择159919，同值打断连续计数。matched为AER241-04每个形成日即时选落后者的冻结精确父公式。两者各乘实际Base当日总目标，再以完整44列最近63日协方差对Base预测方差只向下封顶；不事后按收益或费用调确认期。

历史应用：AER241-04虽比已曝光AER239-05顺势少亏，却相对固定159919三情景-1.044/-2.885/-0.744pp，持仓主导各切换62次。旧顺势失败不证明逆向有效；本项只问逆向父的过度换仓是否可由状态持久性改善，而不是换临近收益阈值或调整20日窗口。精确父同源目标重放，旧原目标文件身份另存。

## 金融ETF二级成交额相对扩张分配券商与银行

银行与券商同属金融权益，但券商收入和风险偏好更受市场交易活动影响。券商ETF相对银行ETF的二级成交额扩张可能先反映投资者对券商弹性的需求，于是增加券商权重；ETF成交额只是资金交易活跃代理，不是券商业绩、基金申赎或真实订单簿，拥挤也可能带来回撤。

形成日T收盘读取512880券商与512800银行每日raw_amount（千元），计算两基金最近20日成交额均值之比与此前43日均值之比，再将这两个比值相除。相对扩张严格>1时券商/银行原始袖权重70/30，否则30/70；matched固定两者各半。风险袖取实际Base目标总和，两角色独立按完整44列最近63日协方差对Base预测方差只向下封顶。二者均应达到100股真实新买和持有，不把成交额误作上市公司成交收入。

历史应用：AER227-03用银行与券商自身价格领导切换，相对固定银行失利；AER241-02同指数双载体的成交扩张加振幅惩罚没有增益。本项使用银行/券商二级成交额相对加速，在两种不同金融盈利敏感度间调风险，而不是同指数选交易场所或用价格追涨；旧两项均限制代理可信度，固定各半是本次最小去信号控制。

## 低相关时才分配恒生风险的内地港股地域袖

恒生与沪深300承受不同地域和汇率风险，只有历史联动足够低时加入恒生才可能改善地域分散；联动估计不稳定且港股拖累、汇率与交易费用会抵消预测风险收益。

形成日T收盘从159919沪深300与159920恒生各最近63日十进制总收益计算Pearson相关；严格低于0.5时当日Base总目标等额投两只，否则全投159919。matched始终全部投159919。两个角色按完整44列同窗口协方差与实际Base预测方差只向下封顶，原生100股与执行成本不变。0.5是事前分散相关界，不根据本窗口候选收益调参。

历史应用：AER240-05固定沪深300/恒生70/30问地域常设分散，但三情景均输Base；早期地区领先/传染问题使用相对价格方向，不检验相关条件何时使地域分散有风险价值。这里用联动强弱选择是否承担恒生，不重命名固定比例为新机制；必要控制为不加港股的固定沪深300，旧固定分散账户作为已曝光强参照另按SHA读取。

## 消费与医疗ETF收盘位置相对需求分配

主要消费与医疗行业的价格需求来源不同；若连续收于日内区间较高位置的一方反映更持续的当日买盘，适度偏配可能优于静态行业分散。日内收盘位置仅是已观察价格形态，不是实际买卖价差或开盘深度，且可能在反转时追涨亏损。

形成日T收盘对159928主要消费与512170医疗各取最近20个交易日的(close-low)/(high-low)平均，零价差分母防零1e-8；消费均值严格较高时其原始目标为Base总目标70%、医疗30%，否则消费30%、医疗70%。matched固定消费/医疗各半。双方均按完整44列最近63日协方差对Base预测方差只向下封顶，两个载体各需真实新买及正持有。

历史应用：AER228-05以消费/医疗静态各半检验行业需求分担；AER241-01六行业下行共损矩阵相对全协方差父仅两情景微胜而T+2反转。这里问两类需求行业的已观察收盘位置能否改善同篮子固定分散，既不以日内振幅充当执行价差，也不只换静态持有载体；历史仅为有界检索，固定各半是必要控制。
