"""Frozen economic questions. Parameters are shared; independent drivers count once."""
from quant_research.core.experiment import Experiment, validate_campaign

ROUNDS = {'adaptive_etf_rotation':196, 'bank_fire_cashflow':40, 'trend_following':42, 'equity_market_neutral':53}
PREFIX = {'adaptive_etf_rotation':'A196', 'bank_fire_cashflow':'F40', 'trend_following':'T42', 'equity_market_neutral':'E53'}

# key, economic mechanism, signed feature, required source
ETF = [
 ('funding_duration','资金期限溢价与债券久期','(SHIBOR 3m-ON) × government-duration exposure','shibor'),
 ('funding_liquidity','融资收紧下的资产流动性迁移','20-session SHIBOR 1w change × cross-sectional log ADV','shibor'),
 ('valuation_rotation','大中盘估值差的配置补偿','inverse PE of corresponding domestic benchmark','valuation'),
 ('inflation_real','通胀补偿重估与实物资产','20-session US breakeven change × real-asset exposure','treasury'),
 ('demand_cycle','已公布制造业景气与周期利润','initial PMI minus 50 × cyclical-minus-defensive exposure','pmi_initial'),
 ('credit_absorption','融资偿还压力与金融中介盈利','20-session net margin financing / balance × financial exposure','margin'),
 ('currency_translation','未对冲海外资产的汇率传导','20-session local currency appreciation versus USD × regional exposure','fx'),
 ('creation_diffusion','一级申购向资产价格扩散','20-session sum of split-neutral fund creation fractions','shares'),
 ('redemption_absorption','赎回供给被二级市场吸收','negative fund flow × positive 20-session total return','shares'),
 ('nav_dislocation','本地基金公布净值偏离回归','negative market-price / available NAV dislocation, domestic funds only','shares'),
 ('upstream_transmission','实物商品与生产企业的利润传导','commodity-fund return minus producer-equity return × producer exposure','etf_quotes'),
 ('hedge_diversification','下跌共振变化后的分散化价值','negative 63-session correlation to domestic broad-equity return','etf_quotes'),
 ('liquidity_attention','成交扩散与价格发现','20-session log ADV growth times signed total return','etf_quotes'),
 ('downside_asymmetry','负收益尾部结构与风险补偿','negative mean of worst 20% returns over trailing 63 sessions','etf_quotes'),
 ('carrier_competition','同指数载体的流动性竞争','within-family log ADV advantage over other available carriers','etf_quotes'),
]
TREND = [
 ('creation_confirmation','申购确认趋势延续','creation_diffusion','shares'),
 ('redemption_resilience','赎回吸收后的趋势韧性','redemption_absorption','shares'),
 ('nav_trend_confirmation','净值增长与溢价推动的趋势区分','20-session change of available NAV, adjusted for declared splits','shares'),
 ('intraday_participation','盘中成交承接与隔夜跳空的延续差异','20-session log close/open minus log open/pre_close','etf_quotes'),
 ('turnover_confirmation','成交活跃度扩散是否支持持续趋势','liquidity_attention','etf_quotes'),
 ('crowding_exit','资金撤离和加速回撤的联合趋势失效','20-session creation fraction plus 20-session drawdown','shares'),
 ('cross_asset_confirmation','国内股票广度对独立资产趋势的确认','fraction of domestic equity families in positive 63-session trend × domestic exposure','etf_quotes'),
 ('duration_funding','资金条件与债券趋势持续性','negative 20-session SHIBOR change × duration exposure','shibor'),
 ('credit_confirmation','信用扩张对国内股票趋势的确认','credit_absorption','margin'),
 ('currency_confirmation','汇率收益是否支持海外ETF趋势','currency_translation','fx'),
 ('producer_confirmation','实物商品对生产企业趋势的领先确认','upstream_transmission','etf_quotes'),
 ('valuation_duration','估值久期与增长风格趋势失效','negative real-yield change × growth exposure','treasury'),
 ('inflation_confirmation','通胀补偿与实物资产趋势延续','inflation_real','treasury'),
 ('demand_confirmation','制造业需求扩张是否支持周期趋势','demand_cycle','pmi_initial'),
 ('hedge_break','股债等资产共振对趋势组合失效的预警','hedge_diversification','etf_quotes'),
]
STOCKS = [
 ('receivables_quality','应收占用与利润兑现','-accounts_receiv / total_assets','balance_detail'),
 ('supplier_credit','供应商信用的经营融资价值','accounts_pay / total_assets','balance_detail'),
 ('customer_funding','客户预付款与订单兑现','(contract_liab or adv_receipts) / total_assets','balance_detail'),
 ('research_productivity','研发支出转化为经营利润','operate_profit / revenue × rd_exp / revenue','income_detail'),
 ('pricing_power','毛利与企业定价能力','(revenue - oper_cost) / revenue','income_detail'),
 ('overhead_discipline','期间费用约束与股东回报','-(total_cogs - oper_cost) / revenue','income_detail'),
 ('minority_leakage','少数股东分配对上市股东收益的影响','n_income_attr_p / positive n_income','income'),
 ('recurring_earnings','扣非收益的可持续性','profit_dedt / abs(n_income_attr_p)','eps_supplement'),
 ('balance_resilience','财务杠杆与再融资脆弱性','-debt_to_assets','indicator'),
 ('construction_execution','在建工程与已投产资产的兑现','-cip / (fix_assets + cip)','balance_detail'),
 ('asset_productivity','资产使用效率与经营回报','revenue / total_assets','income_detail'),
 ('intangible_fragility','无形资产承载的估值脆弱性','-intan_assets / total_assets','balance_detail'),
 ('self_funded_capex','扩产是否由经营现金自我支持','(n_cashflow_act - c_pay_acq_const_fiolta) / total_assets','cashflow'),
 ('cash_distribution','可分配现金与市值的回报补偿','n_cashflow_act / (circ_mv * 10000)','cashflow'),
 ('inventory_commitment','库存占用与营运资本压力','-inventories / total_assets','balance_detail'),
]


def experiments(lane):
    specs = ETF if lane=='adaptive_etf_rotation' else TREND if lane=='trend_following' else STOCKS
    result=[]
    for i,(key,name,formula,source) in enumerate(specs,1):
        fire=lane=='bank_fire_cashflow'
        hypothesis = name+('能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。' if fire else '能解释同一可交易集合、相同执行条件下的后续收益差异。')
        operation = ('top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal' if fire else
                     'top-10 residual score; every 20 sessions; long-only and industry-capped' if lane=='equity_market_neutral' else
                     '63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions' if lane=='trend_following' else
                     '63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions')
        result.append(Experiment(
            item_id=f'{PREFIX[lane]}-{i:02}',lane=lane,round_number=ROUNDS[lane],mechanism=name,
            hypothesis=hypothesis,falsifier='同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。',
            formula=formula+'; '+operation,formula_key=lane+':'+key+':native-v1',
            sources=(source,'etf_quotes' if lane in ('adaptive_etf_rotation','trend_following') else 'formation_features','native_actions'),
            timing='Asia/Shanghai 形成日23:59前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用available_at；下一交易日09:30原始开盘执行。机器时刻字段为权威合同。',
            universe='PIT 42 ETF / 27 asset families; same-index carriers family-capped' if lane in ('adaptive_etf_rotation','trend_following') else 'PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。',
            comparison='同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。',
            historical_delta='迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。',
            holding_sessions=60 if fire else 5 if lane=='trend_following' else 20,minimum_effect=.01,
            max_volatility_increment=0.,max_drawdown_increment=0.))
    validate_campaign(result)
    return result


def keys(lane):
    return [row[0] for row in (ETF if lane=='adaptive_etf_rotation' else TREND if lane=='trend_following' else STOCKS)]
