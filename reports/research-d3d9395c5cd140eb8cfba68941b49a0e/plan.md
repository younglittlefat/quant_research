# AER243：五项收益前冻结机制

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Eight actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.

## 保留真实债核的确认式风格逆向

AER242-02的五次确认已把宽中盘主导实持切换由62降为18且三情景胜即时逆向父，但全股风格预算经真实Base风险上限后现金约67%，普通和T+2仍输Base。若保留真实Base当日十年债核，仅把其余目标投向已确认的落后风格，可能减少现金机会成本；债核也可能压住风格回升收益。

沿AER242-02冻结20日相对复利收益和连续5次确认，初选159919；确认后选择相对落后的159919或510500。候选保留真实Base当日511260目标，所有其余Base目标合并分配到所选风格；matched直接复用AER242-02 information，全部Base总目标配置所选风格。两者各用完整44列63日协方差对真实Base风险只向下封顶；不调确认长度。

历史应用：AER242-02三情景胜AER241-04即时逆向，但对真实Base仅成本胜；本项改变债券核心的实际融资与现金，而不是近邻过滤阈值。直接父AER242-02 information冻结provider在同来源重放，原目标文件SHA仍独立。持债可能降低波动但真实现金和风险封顶需原账判断。

## 价格尚未跟随的金融ETF成交注意力

AER242-03以券商相对银行ETF成交额加速偏配券商，普通/成本胜固定各半、T+2微负。若成交注意力对应尚未体现在券商相对价格中的需求，偏配应主要发生在券商近期价格仍落后银行时；若是卖盘或迟滞，反而会损失。

保持AER242-03的63日券商/银行成交额比率：最近20日均值比除以前43日均值比>1。候选只在该状态且券商20日总收益严格低于银行时券商配70%、银行30%，其余日券商30%、银行70%；matched直接复用旧information成交额加速即券商70%、否则30%。两者用Base当日总目标及全44列63日协方差向下封顶。

历史应用：AER242-03的ETF二级市场成交额并非券商收入。原信号只问相对成交注意力，本项另问注意力是否尚未计入相对价格，强直接父为旧information而非旧固定各半；价格条件可能变成无依据逆势买入，必须三情景核实。

## 宽中盘隔夜与日间价格再定价差

同一ETF隔夜跳空若被当日收盘回吐，持有全天的可交易收益未必和跳空方向一致。两只宽基在过去20日的日间减隔夜价格变化差，或能区分交易时段内真正获得承接的风格；也可能只是原始报价的除权噪声与反转。

T收盘对159919、510500各取最近20个已核报价日，逐日计算log(raw_close/raw_open)-log(raw_open/raw_pre_close)，取均值；选择较高者承载真实Base当日总目标，相等选159919。matched固定159919承载相同总目标，不用时段差。两者均受完整44列63日Base协方差向下封顶；T+1/T+2才成交，绝非日内回转交易。

历史应用：A198检验跨资产日内与隔夜趋势共振并未获开发资格；这里检验同两只宽基的日间相对跳空吸收，既不选两段都正的资产，也不声称旧失败被推翻。AER242-02的风格逆向取总收益与连续状态，不是时段分解。历史检索有界，分类为本轮独立探索但不称学术首创。

## 权益受损状态下的国债久期需求

股票市场近期受损可能提高长久期国债的避险需求；权益平稳时较短久期可能减少利率风险。若国债收益与股市冲击关系不稳定，条件切换会付交易费而落后固定债券组合。

形成日T收盘取159919最近20日复利总收益；严格为负时，将Base当日总目标70%配十年债511260、30%配五年债511010，否则十年30%/五年70%。matched两债各50%固定；两角色各按全44列63日协方差不高于Base预测风险向下封顶。使用已见权益价格作状态，不当成未来国债收益。

历史应用：AER236-05按两债相对趋势选久期、AER240-03按两债逆方差分配，均是债自身价格/方差；本项用股票受损带来的跨资产保险需求决定久期，而不是改旧债趋势窗口。AER242-01黄金债跌条件失败不代表股损时国债期限的风险对冲无效。

## 消费医疗双行业下行损失预算

AER242-05的收盘位置偏配在成本情景反向，说明额外换仓的收益脆弱。若医疗与消费的下行损失规模不同，按已观察半方差分配或有组合保护价值；但交易、风险上限和行业负收益仍可能抵消。

形成日用159928消费与512170医疗最近63日收益的负部平方均值作半方差，各取倒数平方根并归一化，配置Base当日总目标到两行业；matched固定各半。两者独立受44列63日Base协方差向下封顶。无负收益样本不能假装零风险，触发数据不可用；不使用当前窗口账户收益调权。

历史应用：AER241-01的六行业下行共损矩阵三情景中T+2反向，AER242-05两行业收盘位置普通/T+2微有正差但成本反转。本项只在同两行业风险预算上检验半方差，不把旧六行业或价格位置重命名为新信号；本轮灵活历史变体，固定各半是直接去风险估计对照。
