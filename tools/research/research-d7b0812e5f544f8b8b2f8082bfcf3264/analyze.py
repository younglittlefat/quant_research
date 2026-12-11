"""AER239 six-field economic interpretation from native accounts, with kind-specific decisions."""
from pathlib import Path
import json
import sys
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-d7b0812e5f544f8b8b2f8082bfcf3264'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
D = read_json(ART / 'active-designs.json')['definitions'][int(sys.argv[1]) - 1]
ITEM, KIND = D['item_id'], D['kind']
FOLDER = ART / 'candidates' / ITEM
OUT = FOLDER / 'evaluation'
REPORT_PATH = REPORT / 'candidates' / ITEM
review = read_json(OUT / 'development-review.json')
result = read_json(OUT / 'result.json')
audit = read_json(REPORT_PATH / 'mechanism-audit.json')
roles = review['roles']
summary = review['account_summary']['roles']
raw = audit['raw_formation']
assert len(roles) == 9 and len(read_json(OUT / 'accounts.json')) == 9
ASSETS = {
    'gold_breadth_defense': {'159919.SZ', '511260.SH', '518880.SH',
                             '512480.SH', '512880.SH', '512800.SH',
                             '512660.SH', '159928.SZ', '512170.SH'},
    'turnover_venue': {'159919.SZ', '510300.SH'},
    'sector_turnover_breadth': {'159919.SZ', '511260.SH'},
    'gold_covariance_hedge': {'159919.SZ', '518880.SH'},
    'mid_style_leadership': {'159919.SZ', '510500.SH'},
}
assert KIND in ASSETS

def pct(x):
    return f'{x * 100:.3f}%'

def pp(x):
    return f'{x * 100:+.3f}pp'

def metrics(role, scenario='normal'):
    return roles[role + ':' + scenario]['metrics']

def gap(reference, scenario):
    return review['comparisons'][reference + ':' + scenario]['annual_return_gap']

def pnl(role):
    values = summary[role + ':normal']['periods']['new_rule']['asset_pnl_cny']
    values = {k: v for k, v in values.items() if k in ASSETS[KIND]}
    return '、'.join(f'{k} {v:+.2f}元' for k, v in sorted(values.items(), key=lambda z: -abs(z[1]))) or '策略载体净贡献缺失'

def asset_delta():
    a = summary['information:normal']['periods']['new_rule']['asset_pnl_cny']
    b = summary['matched:normal']['periods']['new_rule']['asset_pnl_cny']
    values = {k: a.get(k, 0.0) - b.get(k, 0.0) for k in ASSETS[KIND]}
    return '、'.join(f'{k} {v:+.2f}元' for k, v in sorted(values.items(), key=lambda z: -abs(z[1]))
                    if abs(v) > 1e-8) or '差额接近零'

def weights(role):
    data = summary[role + ':normal']['periods']['new_rule']['mean_asset_weights']
    return '、'.join(f'{code} {pct(v)}' for code, v in sorted(data.items(), key=lambda z: -z[1])[:5])

def gate(reference, scenario):
    evidence = result['gates'][reference + ':' + scenario]['evidence']
    power = evidence['power_planning']['power_for_1pp']
    return (f"目标{evidence['interventions']}、实际有效成交{evidence['effective_interventions']}、"
            f"活动收益日{evidence['active_days']}、1pp设计功效{pct(power) if power is not None else '不可估'}")

def participation(role, scenario='normal'):
    data = result['required_sleeve_participation'][role + ':' + scenario]['required_instruments']
    return '、'.join(f"{code} {value['mode']}：新信号买入{value['new_signal_buys']}次、"
                    f"持有{value['holding_days']}日" for code, value in data.items())

normal, matched, base = (metrics(x) for x in ('information', 'matched', 'deployed'))
p1 = summary['information:normal']['periods']['new_rule']
p2 = summary['matched:normal']['periods']['new_rule']
scenarios = ('normal', 'cost', 'delay')
control_gaps = [gap('matched', s) for s in scenarios]
base_gaps = [gap('deployed', s) for s in scenarios]
all_control = all(x > 0 for x in control_gaps)
all_base = all(x > 0 for x in base_gaps)
changes = audit['native_normal']['information']['dominant_holding_changes']
state = raw['selected']
fees_i, fees_m = (roles[x + ':normal']['fees_cny'] for x in ('information', 'matched'))
trades_i, trades_m = (roles[x + ':normal']['filled_orders'] for x in ('information', 'matched'))
cash_i, cash_m = p1['mean_cash_weight'], p2['mean_cash_weight']
new_fees_i = p1['native_flow_totals']['commission_cny']
new_fees_m = p2['native_flow_totals']['commission_cny']
gap_text = '/'.join(pp(x) for x in control_gaps)
base_text = '/'.join(pp(x) for x in base_gaps)
if all_control and all_base:
    common_verdict = '三情景同时胜必要控制与真实Base，只有已暴露组合线索，原科学资格仍另判'
elif all_control:
    common_verdict = '三情景胜必要控制，但未同时胜真实Base，原科学资格仍另判'
else:
    common_verdict = '三情景未持续胜必要控制，原科学资格仍另判'

if KIND == 'gold_breadth_defense':
    group = audit['native_scenarios']
    group_text = '、'.join(
        f"{s}行业正买{group['information:'+s]['sector_group']['new_buy_orders']}笔/"
        f"正持有{group['information:'+s]['sector_group']['positive_holding_days']}日/"
        f"组内篮子变动{group['information:'+s]['sector_group']['sector_basket_changes']}次"
        for s in scenarios)
    replay = read_json(REPORT / 'receipts/parent-target-replay-summary.json')['rows'][0]
    assert replay['item_id'] == ITEM and replay['maximum_absolute_gap'] == 0
    old_change = ('AER238-01改善了集中行业父却仍普通输Base的旧事实保持；本项只在广度不足支路加入黄金与长债相对趋势。'
                  '对精确AER238-01的新增结果不能反转更早AER237-01输其六行业控制的旧判断；'
                  '行业、黄金/久期、现金和费用共同影响差额。')
    special = (f"分化且广度足够持六行业{state.get('sector_equal',0)}日，"
               f"弱广度转黄金{state.get('518880.SH',0)}日、转长债{state.get('511260.SH',0)}日，"
               f"其余持宽基{state.get('159919.SZ',0)}日；普通主导切换{changes}次。"
               f"三情景行业原生组参与：{group_text}。匹配控制精确重放AER238-01，"
               f"{replay['target_cells']}目标单元最大差{replay['maximum_absolute_gap']}；"
               '这只是同源目标核验，不是旧目标文件字节同一。')
elif KIND == 'turnover_venue':
    fixed = read_json(REPORT / 'receipts/fixed-cn-reference.json')
    assert fixed['bundle']['sha256'] == '5711607df21424f99a7d53043311228822b487d49daf56dd3ee61e8eca3a60be'
    fixed_gap = '/'.join(pp(metrics('information', s)['annual_return'] - fixed['rows'][s]['annual_return'])
                         for s in scenarios)
    replay = read_json(REPORT / 'receipts/parent-target-replay-summary.json')['rows'][1]
    assert replay['item_id'] == ITEM and replay['maximum_absolute_gap'] == 0
    old_change = ('AER238-04历史振幅选载体三情景输固定159919的旧事实仍成立；'
                  '原绝对成交额主张在收益前目标探针被规模支配而拒绝、零账户。'
                  '本项经保留原件的收益前更正，检验各基金相对自身历史成交扩张，不能推断价差或开盘容量。')
    special = (f"形成日目标按相对成交扩张选510300共{state.get('510300.SH',0)}日、"
               f"159919共{state.get('159919.SZ',0)}日；必要控制为旧振幅规则，"
               f"分别选510300 {raw['parent'].get('510300.SH',0)}日、159919 "
               f"{raw['parent'].get('159919.SZ',0)}日。普通主导切换{changes}次。"
               f"控制精确重放AER238-04的{replay['target_cells']}单元，最大差0。"
               f"另与事前登记的历史固定159919原生账户比，三情景年化差{fixed_gap}；"
               f"原bundle SHA {fixed['bundle']['sha256']}，只是已曝光机会成本，"
               '不增加本轮候选、功效或未来确认。')
elif KIND == 'sector_turnover_breadth':
    old_change = ('AER233-04只观测单一ETF成交收缩，AER238-01是行业价格广度；'
                  '本项用六只ETF各自成交额收缩的数量作退出信号，经济问题不同。'
                  '成交额包含价格因素，不是净流入、融资状态或实际开盘深度。')
    special = (f"形成日目标在六行业成交额广泛收缩时持十年债{state.get('511260.SH',0)}日，"
               f"其余持宽基{state.get('159919.SZ',0)}日；普通主导切换{changes}次。"
               '六只行业ETF只用作状态来源，不应把其零持仓当成策略改善资产。')
elif KIND == 'gold_covariance_hedge':
    old_change = ('AER233-02与AER236-02分别检验左尾/振幅后的黄金机会；'
                  '本项检验历史股金协方差符号相对固定70/30的条件分散价值，'
                  '旧黄金结果只约束先前实施。协方差估计、现金与换手混杂归因。')
    special = (f"形成日目标在股金63日样本协方差为负时持70/30共{state.get('cn_gold_70_30',0)}日，"
               f"否则只持宽基{state.get('159919.SZ',0)}日；固定70/30控制在新规则段持续目标持有。"
               f"普通主导切换{changes}次。负协方差是历史价格统计，不能称独立预测。")
else:
    old_change = ('AER238-03只把中盘相对弱价用作长债退出信号，没有直接持有中盘；'
                  'AER231-04基于中盘ETF成交扩张参与的负结论仍只约束旧实施。'
                  '本项按中盘正向价格领导实际持有中盘，是灵活风格变体。')
    special = (f"形成日目标在中盘正向领先时持510500共{state.get('510500.SH',0)}日，"
               f"其余持宽基{state.get('159919.SZ',0)}日；普通主导切换{changes}次。"
               '510500的价格状态不能直接观测盈利或融资条件。')
bad = review['bad_windows']['matched:normal']
analysis = {
    'hypothesis': (D['hypothesis'] + ' 事前公式：' + D['formula'] + ' 历史应用：' + D['history'] +
                   f" 原生必要参与：{participation('information')}；对照：{participation('matched')}。"
                   '状态日、目标事件、实际成交、活动收益日及统计功效各为不同单位。'),
    'pnl_drivers': (f"普通年化候选{pct(normal['annual_return'])}、必要控制{pct(matched['annual_return'])}、"
                    f"真实Base{pct(base['annual_return'])}；候选对控制{pp(control_gaps[0])}、"
                    f"对Base{pp(base_gaps[0])}。新规则同账户段策略资产净贡献：{pnl('information')}；"
                    f"相对控制贡献差：{asset_delta()}。这还包含现金、风险封顶、持有和已扣费用，"
                    '不等于纯信号因果收益。'),
    'risk_and_regimes': (f"普通候选年化波动{pct(normal['annual_volatility'])}、回撤"
                         f"{pct(normal['max_drawdown'])}；必要控制{pct(matched['annual_volatility'])}/"
                         f"{pct(matched['max_drawdown'])}，Base{pct(base['annual_volatility'])}/"
                         f"{pct(base['max_drawdown'])}。高成本候选{pct(metrics('information','cost')['annual_return'])}、"
                         f"T+2候选{pct(metrics('information','delay')['annual_return'])}。"
                         f"相对控制最差20日{bad['start']}至{bad['end']}，主动日收益和"
                         f"{pct(bad['sum_daily_active_returns'])}；只是已暴露路径诊断。"),
    'cost_and_exposure': (f"普通全期候选{trades_i}笔/原生费用{fees_i:.2f}元，控制全期{trades_m}笔/"
                          f"{fees_m:.2f}元；高成本费用候选{roles['information:cost']['fees_cny']:.2f}元，"
                          f"控制{roles['matched:cost']['fees_cny']:.2f}元。费用已计净收益，不重复扣减。"
                          f"全期平均现金候选{pct(roles['information:normal']['mean_cash_weight'])}、"
                          f"控制{pct(roles['matched:normal']['mean_cash_weight'])}；新规则段{p1['sessions']}日"
                          f"候选/控制现金{pct(cash_i)}/{pct(cash_m)}，候选平均持仓{weights('information')}，"
                          f"控制{weights('matched')}。共用事前协方差封顶不保证实际仓位、整手或风险相同。"),
    'controls_and_qualification': (f"候选、必要控制、真实Base同609日/5万元空仓起账，各有普通5bps/T+1、"
                                   f"20bps/T+1、5bps/T+2原生账户。必要参与普通：{participation('information')}；"
                                   f"对照{participation('matched')}。对控制普通{gate('matched','normal')}，"
                                   f"成本{gate('matched','cost')}；对Base普通{gate('deployed','normal')}，"
                                   f"成本{gate('deployed','cost')}。对控制三情景年化差{gap_text}，"
                                   f"对Base三情景{base_text}。原12目标/有效事件、42活动收益日、1pp/80%功效及"
                                   '收益风险、PIT、容量和未来确认以原评价器为准；不能以状态日替代事件或功效。'
                                   f"原始配置分支差{raw['branch_difference_days']}日，风险封顶后对控制目标"
                                   f"{audit['final_target']['target_activity']['matched']['interventions']}事件。"),
    'decision': (f"{special} 相对必要控制三情景年化差{gap_text}，对真实Base{base_text}；"
                 f"普通候选/控制年化{pct(normal['annual_return'])}/{pct(matched['annual_return'])}，"
                 f"新规则段现金{pct(cash_i)}/{pct(cash_m)}、费用{new_fees_i:.2f}/{new_fees_m:.2f}元；"
                 f"全期费用{fees_i:.2f}/{fees_m:.2f}元、"
                 f"成交{trades_i}/{trades_m}笔，策略资产净贡献差{asset_delta()}。"
                 f"{old_change} {common_verdict}。原609日已经曝光，目标、成交、活动日和功效按真实回执"
                 '分开；即使组合收益为正也不自动得到PIT首发、开盘容量或未来独立确认。'
                 '改变此实现判断须独立事前来源与同口径原生账检验；本轮不改生产。'),
}
assert all(isinstance(value, str) and value.strip() for value in analysis.values())
write_json(REPORT_PATH / 'analysis.json', analysis)
print(json.dumps({'item': ITEM, 'control_gaps_pp': [round(x*100, 3) for x in control_gaps],
                  'base_gaps_pp': [round(x*100, 3) for x in base_gaps],
                  'analysis_ref': session.reference(REPORT_PATH / 'analysis.json')}, ensure_ascii=False))