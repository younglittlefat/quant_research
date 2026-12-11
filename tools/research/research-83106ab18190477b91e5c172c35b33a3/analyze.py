"""Write six evidence-tied economic explanations after native comparison."""
from pathlib import Path
import sys
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-83106ab18190477b91e5c172c35b33a3'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
definition = read_json(ART / 'active-designs.json')['definitions'][int(sys.argv[1]) - 1]
item = definition['item_id']
folder = ART / 'candidates' / item
out = folder / 'evaluation'
report_path = REPORT / 'candidates' / item
review = read_json(out / 'development-review.json')
result = read_json(out / 'result.json')
audit = read_json(report_path / 'mechanism-audit.json')
roles = review['roles']
summary = review['account_summary']['roles']
assert len(roles) == 9 and len(read_json(out / 'accounts.json')) == 9
ASSETS = {
    'regional_gold_bridge': { '159919.SZ', '518880.SH' },
    'style_trend_participation': { '159915.SZ', '510880.SH' },
    'same_index_weakness': { '159919.SZ' },
    'intraday_range_shock': { '159919.SZ' },
    'financial_sector_divergence': { '159919.SZ' },
}

def pct(x):
    return f'{x * 100:.3f}%'

def pp(x):
    return f'{x * 100:+.3f}pp'

def ret(role, scenario):
    return roles[role + ':' + scenario]['metrics']['annual_return']

def gap(reference, scenario):
    return review['comparisons'][reference + ':' + scenario]['annual_return_gap']

def pnl(role):
    x = summary[role + ':normal']['periods']['new_rule']['asset_pnl_cny']
    x = {k: v for k, v in x.items() if k in ASSETS[definition['kind']]}
    return '、'.join(f'{k} {v:+.2f}元' for k, v in sorted(x.items(), key=lambda entry: -abs(entry[1])))

def asset_delta():
    a = summary['information:normal']['periods']['new_rule']['asset_pnl_cny']
    b = summary['matched:normal']['periods']['new_rule']['asset_pnl_cny']
    values = {k: a.get(k, 0) - b.get(k, 0) for k in ASSETS[definition['kind']]}
    return '、'.join(f'{k} {v:+.2f}元' for k, v in sorted(values.items(), key=lambda entry: -abs(entry[1]))
                    if abs(v) > 1e-8) or '实际策略资产净贡献差为零'

def weights(role):
    x = summary[role + ':normal']['periods']['new_rule']['mean_asset_weights']
    return '、'.join(f'{k} {pct(v)}' for k, v in sorted(x.items(), key=lambda entry: -entry[1])[:5])

def gate(reference, scenario):
    evidence = result['gates'][reference + ':' + scenario]['evidence']
    power = evidence['power_planning']['power_for_1pp']
    return (f"目标{evidence['interventions']}、对应实际有效成交{evidence['effective_interventions']}、"
            f"活动收益日{evidence['active_days']}、1pp设计功效{pct(power) if power is not None else '不可估'}")

def participation(role):
    data = result['required_sleeve_participation'][role + ':normal']['required_instruments']
    return '、'.join(f"{code} {value['mode']}：新信号买入{value['new_signal_buys']}次、"
                    f"持有{value['holding_days']}日" for code, value in data.items())

normal = roles['information:normal']['metrics']
control = roles['matched:normal']['metrics']
base = roles['deployed:normal']['metrics']
p1 = summary['information:normal']['periods']['new_rule']
p2 = summary['matched:normal']['periods']['new_rule']
normal_gap, cost_gap, delay_gap = (gap('matched', scenario) for scenario in ('normal', 'cost', 'delay'))
base_gap = gap('deployed', 'normal')
all_parent = all(gap('matched', scenario) > 0 for scenario in ('normal', 'cost', 'delay'))
all_base = all(gap('deployed', scenario) > 0 for scenario in ('normal', 'cost', 'delay'))
if all_parent and all_base:
    verdict = '本窗口三情景同时优于冻结必要控制与真实Base，留下描述性组合线索'
elif all_parent:
    verdict = '本窗口三情景优于冻结必要控制，但未同时超越真实Base'
else:
    verdict = '本窗口未能在三情景持续超越冻结必要控制'
bad = review['bad_windows']['matched:normal']
history = definition['history']
if definition['kind'] == 'style_trend_participation':
    history = history.replace('相对固定红利-3.953pp', '相对固定红利-4.311pp')
    assert '相对固定红利-4.311pp' in history
analysis = {
    'hypothesis': (definition['hypothesis'] + ' 直接检验：' + definition['formula'] +
                   ' 历史判断：' + history + f' 收益盲目标差见目标审计。原生参与：{participation("information")}。'
                   '原始状态日数与目标、成交、功效各为不同分母。'),
    'pnl_drivers': (f"普通年化候选{pct(ret('information', 'normal'))}、必要控制{pct(ret('matched', 'normal'))}、"
                    f"真实Base{pct(ret('deployed', 'normal'))}；候选对控制{pp(normal_gap)}、对Base{pp(base_gap)}。"
                    f"新规则同账段实际策略资产净贡献：{pnl('information')}；对控制差：{asset_delta()}。"
                    '它们反映现金、风险封顶、持有与费用共同作用，不能单独归为信号因果收益。'),
    'risk_and_regimes': (f"普通候选年化波动{pct(normal['annual_volatility'])}、最大回撤"
                         f"{pct(normal['max_drawdown'])}；控制{pct(control['annual_volatility'])}/"
                         f"{pct(control['max_drawdown'])}，Base{pct(base['annual_volatility'])}/"
                         f"{pct(base['max_drawdown'])}。高成本候选{pct(ret('information', 'cost'))}、"
                         f"T+2候选{pct(ret('information', 'delay'))}。对控制普通最差20日"
                         f"{bad['start']}至{bad['end']}，主动日收益和{pct(bad['sum_daily_active_returns'])}；"
                         '这是已暴露路径诊断。'),
    'cost_and_exposure': (f"普通候选{roles['information:normal']['filled_orders']}笔、费用"
                          f"{roles['information:normal']['fees_cny']:.2f}元；控制"
                          f"{roles['matched:normal']['filled_orders']}笔、费用"
                          f"{roles['matched:normal']['fees_cny']:.2f}元。20bps候选费用"
                          f"{roles['information:cost']['fees_cny']:.2f}元，控制"
                          f"{roles['matched:cost']['fees_cny']:.2f}元；均已计入净收益，不重复扣费。"
                          f"全期现金均重候选{pct(roles['information:normal']['mean_cash_weight'])}、"
                          f"控制{pct(roles['matched:normal']['mean_cash_weight'])}；新规则段{p1['sessions']}日"
                          f"候选/控制现金{pct(p1['mean_cash_weight'])}/{pct(p2['mean_cash_weight'])}，"
                          f"主要持仓候选{weights('information')}，控制{weights('matched')}。共同事前"
                          '协方差上限不保证实际现金、整数手、费用或风险相同。'),
    'controls_and_qualification': (f"候选、必要控制、真实Base三角色同609日/5万元分别完成普通、"
                                   f"20bps、T+2九原生账户。候选参与：{participation('information')}；"
                                   f"控制参与：{participation('matched')}。对控制普通{gate('matched', 'normal')}，"
                                   f"成本{gate('matched', 'cost')}；对Base普通{gate('deployed', 'normal')}，"
                                   f"成本{gate('deployed', 'cost')}。对控制三情景年化差"
                                   f"{pp(normal_gap)}/{pp(cost_gap)}/{pp(delay_gap)}。原12事件、42活动日、"
                                   '1pp/80%功效及收益风险、压力、PIT、容量、未来确认仍按原评价，不能把目标事件、'
                                   '成交、活动与功效混用。'),
    'decision': (f'{verdict}；对必要控制普通/成本/延迟年化差{pp(normal_gap)}/{pp(cost_gap)}/'
                 f'{pp(delay_gap)}，普通对真实Base{pp(base_gap)}。原门未通过且历史已暴露，'
                 '不认证研究Base或替代生产。现金、持仓、资产池与费用混淆仍需结合原账；本结论只'
                 '约束本次冻结实现。改变判断需合法独立预注册观察下同公式核实际成交、风险与功效，'
                 '且补齐PIT、开盘容量与未来确认。')
}
raw = audit['raw_formation']
analysis['controls_and_qualification'] += (
    f" 原始分支目标配置差{raw['branch_difference_days']}日，风险封顶后对控制目标事件"
    f"{audit['final_target']['target_activity']['matched']['interventions']}；原始日数不代替成交或功效。")
kind = definition['kind']
if kind == 'regional_gold_bridge':
    analysis['hypothesis'] += ' 港股ETF是预警价格源，黄金是风险桥接载体；未直接观测跨市场资金流。'
    analysis['pnl_drivers'] += (f" 新规则段黄金候选净贡献{p1['asset_pnl_cny'].get('518880.SH', 0):+.2f}元/"
                                f"现金父{p2['asset_pnl_cny'].get('518880.SH', 0):+.2f}元；"
                                '这与沪深300与现金差及手续费一起解释组合变化。')
    analysis['controls_and_qualification'] += ' 现金父与AER233-03原代码26,796目标格精确核同。'
elif kind == 'style_trend_participation':
    fixed = {'normal': 0.00982, 'cost': -0.00901, 'delay': -0.01379}
    strengths = ', '.join(f'{scenario}{pp(ret("information", scenario) - value)}'
                          for scenario, value in fixed.items())
    analysis['hypothesis'] += ' 冻结历史对照标签错误已在收益盲勘误01更正：−3.953pp对Base，−4.311pp对固定红利。'
    analysis['controls_and_qualification'] += ' 最小方差直接父与AER233-01原代码26,796目标格核同。'
    analysis['pnl_drivers'] += (f" 新规则段成长候选{p1['asset_pnl_cny'].get('159915.SZ', 0):+.2f}元/"
                                f"最小方差父{p2['asset_pnl_cny'].get('159915.SZ', 0):+.2f}元；"
                                f"红利候选{p1['asset_pnl_cny'].get('510880.SH', 0):+.2f}元/"
                                f"父{p2['asset_pnl_cny'].get('510880.SH', 0):+.2f}元。")
    analysis['decision'] += (f" AER233-01同cohort固定全红利历史强参照普通+0.982%、成本−0.901%、"
                             f"延迟−1.379%，本候选相对它约{strengths}；该只读历史差是描述性，"
                             '不冒充本轮新原生资格比较或独立确认。')
elif kind == 'same_index_weakness':
    analysis['hypothesis'] += ' 510300仅为同指数ETF价格信息源，不能把两只ETF相对收益当基金实时NAV折溢价。'
elif kind == 'intraday_range_shock':
    analysis['hypothesis'] += ' raw_high/raw_low为当日ETF原始报价范围，仅在收盘后使用；不直接观测盘口深度。'
    analysis['decision'] += ' 普通及高成本相对收盘幅度控制为正，但T+2转负；原生普通成交75笔对控制100笔、费用1066.32元对1256.26元，高成本费用3962.88元对4690.24元。差异包含较少换仓及费用收益，不能识别为盘中振幅独立信息alpha。'
elif kind == 'financial_sector_divergence':
    analysis['hypothesis'] += ' 银行与券商ETF价格不直接观测信用供给、融资余额或实际资金流。'
    analysis['decision'] += ' 普通/高成本相对自身价格控制为正但T+2变负；普通候选74笔对控制78笔，费用940.61元对986.39元，收益差还含减仓时点与现金差。ETF行业相对价格不能验证真实信贷或资金流传导，当前仅留本实现的描述性线索。'
write_json(report_path / 'analysis.json', analysis)
print({'item': item, 'verdict': verdict, 'control_pp': [round(v * 100, 3) for v in
       (normal_gap, cost_gap, delay_gap)], 'base_normal_pp': round(base_gap * 100, 3),
       'analysis_ref': session.reference(report_path / 'analysis.json')})