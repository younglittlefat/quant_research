"""Frozen FSTA second research round; legacy v2/v3/v4 are repairs, not rounds."""
from quant_research.core.experiment import Experiment

LANE = 'financial_sector_tactical_allocation'
ROUND = 2
BASE_ID = 'fsta_nonbank_equal_weight_control_v1'
START = '2017-01-03'
END = '2026-06-09'
COSTS = (5, 10, 20, 50)

# A mechanism owns one conservative expression, not a threshold search.
DESIGNS = [
 ('broker_activity_elasticity','券商经营杠杆与市场成交周期',
  'Market activity expansions benefit brokers with demonstrable stock-return sensitivity to transaction activity.',
  'broker: beta126(stock_return, change(log(market_amount20))) * change21(log(market_amount20)); other groups unchanged',
  'Estimate name-level sensitivity; the old FSTA01 applied a common broker activity score and a value/revision composite.'),
 ('insurer_rate_elasticity','保险股短端利率传导',
  'Insurer equities differ in their response to short-term funding conditions; align measured response with the observed money-rate direction.',
  'insurer: beta126(stock_return, diff(shibor_3m)) * diff21(shibor_3m); other groups unchanged',
  'New short-rate transmission hypothesis; the pre-freeze CGB-duration proposal was rejected because yc_cb requires separate permission.'),
 ('overnight_premium','隔夜溢价回吐',
  'Persistent opening premia reflect attention that subsequently reverses; underweight names with expensive overnight price discovery.',
  '-mean20(log(adjusted_open / previous_adjusted_close))',
  'Decomposes the trading session rather than reusing the old 60-day trend or report-title signal.'),
 ('gap_absorption','低开后的盘中承接',
  'Names whose continuous session absorbs negative overnight gaps have more resilient demand than unabsorbed gap peers.',
  'mean60((adjusted_close/adjusted_open-1) * I(overnight_return<0))',
  'Conditional demand after a negative gap, not unconditional overnight-premium reversal.'),
 ('lottery_jump','彩票型极端上涨溢价',
  'Concentrated extreme gains attract speculative demand and lead to a poor subsequent risk-adjusted entry price.',
  '-max20(daily_total_return)',
  'Tests extreme upward jumps, not total momentum or financial-stress exposure scaling.'),
 ('residual_variance','公司特有风险分散',
  'Non-bank idiosyncratic variance may be uncompensated; retain sector allocation while lowering company-specific noise.',
  '-std63(stock_return - historical_PIT_subindustry_equal_weight_return)',
  'Sector-residual company risk; old FSTA03 scaled whole-portfolio exposure from common stress.'),
 ('residual_reversal','短期相对价格压力修复',
  'Short-lived deviations from the same financial business peers can reverse as temporary inventory pressure clears.',
  '-sum5(stock_return - historical_PIT_subindustry_equal_weight_return)',
  'Five-day peer-relative liquidity reversal, not the old positive 60-day momentum control.'),
 ('volume_confirmation','量价共同积累',
  'Returns supported by increasing turnover indicate persistent participation rather than an isolated price move.',
  'corr60(stock_return, diff(log(raw_daily_amount)))',
  'Name-level price-volume covariance, separate from the common broker market-activity state.'),
 ('price_impact','交易冲击承受能力',
  'Low realized price impact reduces liquidity vulnerability while preserving the historical sector mix.',
  '-mean60(abs(stock_return) / raw_daily_amount_cny)',
  'Realized impact, not a pure ADV cutoff or a claimed alpha from execution feasibility.'),
 ('sector_risk_budget','非银子行业风险配置',
  'Redistribute within the same non-bank universe away from the most volatile financial business segment.',
  'sector weight proportional to Base_sector_weight / std63(PIT_sector_return); weights normalized to one; equal within sector',
  'Changes allocation across business segments at fixed gross exposure; old FSTA03 only reduced gross exposure.'),
 ('correlation_crowding','子行业共振拥挤',
  'Less synchronized names diversify common crowded exits without adding a hedge or changing gross capital.',
  '-corr126(stock_return, historical_PIT_subindustry_equal_weight_return)',
  'Co-movement coefficient, distinct from residual variance and from scalar financial beta.'),
 ('volatility_acceleration','风险扩张速度',
  'Rapidly rising volatility reveals deteriorating uncertainty sooner than its long-run level.',
  '-std20(stock_return) / std126(stock_return)',
  'Name-level variance acceleration; no legacy financial-stress threshold grid.'),
 ('dividend_carry','已实现分红收益率',
  'Distributed cash can supply a return component distinct from earnings/book-value expectations.',
  'previous exchange-session dv_ttm, capped to [0,20] percent before within-subindustry ranking',
  'Uses paid trailing dividends, not the old PB/PE/revision composite; adjusted-price total return retains the old dividend basis.'),
 ('roe_stability','盈利稳定性',
  'Stable profitability is preferable to cyclically exceptional profits within the same financial business.',
  '-std(last 4 observed annual ROE values); announcement+one exchange session; latest report age<=550 days',
  'Uses stability rather than a profitability-level selector; current provider financial vintage remains a limitation.'),
 ('capital_cushion','资产负债表资本缓冲',
  'Within each financial business, more equity per unit of assets can limit distress sensitivity.',
  '-latest consolidated annual total_assets/(total_assets-total_liab), requiring assets>liabilities>=0; max(ann_date,f_ann_date)+one exchange session; report age<=550 days',
  'Subindustry-relative capital buffer; equivalent balance-sheet ratio replaces unavailable non-bank assets_to_eqt before returns; insurer/broker ranks kept separate.'),
]


def experiments():
    result = []
    for number, (key, name, hypothesis, formula, delta) in enumerate(DESIGNS, 1):
        sources = ['stock_daily','daily_basic','pit_subindustry','execution']
        if number in (1,2): sources.append('market_amount' if number==1 else 'macro_rates')
        if number in (14,15): sources.append('financials')
        result.append(Experiment(
            item_id=f'FSTA02-{number:02}',lane=LANE,round_number=ROUND,mechanism=name,
            hypothesis=hypothesis,formula=formula,formula_key=f'{LANE}:{key}:v1',
            falsifier='Net CAGR gap <1pp, Sharpe gap <0.1, any worse volatility/drawdown, nonpositive high-cost or delayed gap, weak fixed-window/recent evidence, capacity failure or negative-control nonseparation.',
            sources=tuple(sources),timing='Formation 23:59 Asia/Shanghai; market/macro data lagged one exchange session; annual filing announcement plus one exchange session; execute following 09:30.',
            universe='Historical non-bank PIT membership; Base membership and month-end dates preserved; rank within broker/insurer/other-financial; no current-survivor filter.',
            comparison=BASE_ID+' in identical adjusted-price, continuous-unit, one-shot-order, 100m CNY account; additional bank/financial/broad-market controls.',
            historical_delta=delta,holding_sessions=21,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.))
    return result


POLICY = {
    'base_id':BASE_ID,'parent_run':'20260711_fsta_2017_insight_cheap_smoke_v4','start':START,'end':END,
    'initial_cash':100_000_000.,'primary_cost_bps':20,'cost_ladder_bps':list(COSTS),
    'rank_tilt':'0.5 + rank(pct=True), normalized inside the Base subindustry budget; missing scores retain neutral rank .5',
    'rebalance':'historical Base month-end dates with both T+1 and T+2 sessions available; final non-executable partial-month row excluded; no parameter search',
    'minimum_qualified_formations':12,'minimum_qualified_fraction':.7,
    'primary_gate':{'annual_return_gap_min':.01,'sharpe_gap_min':.1,'volatility_increment_max':0.,'drawdown_increment_max':0.},
    'additional_gates':{'cost50_gap_positive':True,'delayed_gap_positive':True,'fixed_split':'2017-2019 / 2020-2022 / 2023-end; last split must improve and >=2 of 3 improve',
                        'recent_2y_gap_positive':True,'negative_control':'reverse and seeded within-subindustry random ranks must be beaten',
                        'adv_budget':'report 2/5/10%; promotion requires maximum filled daily notional/previous ADV20 <=2%',
                        'multiplicity':'15 primary hypotheses; Holm on moving-block bootstrap, 20 sessions, 2000 draws, seed 731; historical exploratory only'},
    'publication':'Legacy round had no iter identifier; assign round 1 to its one economic campaign (v2-v4 are repairs), this is round 2. FSTA01/02/03 legacy method IDs are not iteration numbers.',
    'evidence_scope':'Adjusted-price continuous-unit research; no raw-share round-lot/dividend-tax deployability or unseen OOS claim.',
}
