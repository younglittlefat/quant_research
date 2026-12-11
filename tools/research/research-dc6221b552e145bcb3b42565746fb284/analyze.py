"""Write six evidence-tied economic explanations after native comparison."""
from pathlib import Path
import sys
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-dc6221b552e145bcb3b42565746fb284'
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
    'sector_leader': {'159919.SZ', '512480.SH', '512880.SH', '512800.SH', '512660.SH', '159928.SZ', '512170.SH'},
    'downside_guard': {'159919.SZ', '510880.SH'},
    'style_reversal': {'159919.SZ', '510880.SH'},
    'vol_acceleration': {'159919.SZ', '511260.SH'},
    'duration_defense': {'511010.SH', '511260.SH'},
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
                 f'{pp(delay_gap)}，普通对真实Base{pp(base_gap)}。历史已暴露；原始资格以中心结果为准，'
                 '不认证研究Base或替代生产。现金、持仓、资产池与费用混淆仍需结合原账；本结论只'
                 '约束本次冻结实现。改变判断需合法独立预注册观察下同公式核实际成交、风险与功效，'
                 '且补齐PIT、开盘容量与未来确认。')
}
raw = audit['raw_formation']
analysis['controls_and_qualification'] += (
    f" 原始分支目标配置差{raw['branch_difference_days']}日，风险封顶后对控制目标事件"
    f"{audit['final_target']['target_activity']['matched']['interventions']}；原始日数不代替成交或功效。")
kind = definition['kind']
if kind == 'sector_leader':
    group = audit['native_normal']['information']['sector_group']
    analysis['hypothesis'] += (f" 行业ETF成分可能重叠；组内原生新买{group['new_buy_orders']}笔、"
                               f"涉及{len(group['new_buy_codes'])}只，行业持有{group['positive_holding_days']}日、"
                               f"篮子切换{group['sector_basket_changes']}次。赢家排序与行业暴露、集中和换手共同变化。")
elif kind == 'downside_guard':
    analysis['hypothesis'] += ' 离散阈值动作与连续逆下行风险权重直接比较；协方差封顶后须另核真实买卖、现金和风险。'
    raw = audit['raw_formation']
    analysis['decision'] = (
        f"风险分离仅{raw['separated_days']}日，另{raw['selected']['equal']}日守各半；两腿皆有原生买入和持有。"
        f"相对精确连续父普通/20bps/T+2净年化{pp(normal_gap)}/{pp(cost_gap)}/{pp(delay_gap)}，"
        f"普通净收益{pct(normal['annual_return'])}仍低于真实Base{pct(base['annual_return'])}。"
        f"普通波动/回撤候选{pct(normal['annual_volatility'])}/{pct(normal['max_drawdown'])}，"
        f"父{pct(control['annual_volatility'])}/{pct(control['max_drawdown'])}；成交"
        f"{roles['information:normal']['filled_orders']}对{roles['matched:normal']['filled_orders']}笔，"
        f"费用{roles['information:normal']['fees_cny']:.2f}对{roles['matched:normal']['fees_cny']:.2f}元。"
        '历史固定各半原生账户年化普通/20bps/T+2为-0.531%/-2.753%/-2.579%，'
        '本候选相对约-0.029/+0.065/+0.164pp，未三情景持续胜简单各半，'
        '也未降低普通交易费；故仅有轻微描述性父差，不支持离散保护已改善可投资组合。'
        '同窗口已暴露且原功效、PIT、容量、未来确认未过，不提升；改变判断需独立预注册同口径原生验证。')
elif kind == 'style_reversal':
    analysis['hypothesis'] += ' 20日价格总回报反转只是可观察代理；固定红利强控制可检验是否胜过静持。'
    raw = audit['raw_formation']
    shifts = audit['native_normal']['information']['dominant_holding_changes']
    analysis['decision'] = (
        f"20日相对落后价选择宽基{raw['selected']['159919.SZ']}日、红利"
        f"{raw['selected']['510880.SH']}日；两腿均有真实新买，普通主导持仓切换{shifts}次。"
        f"对固定红利强控制普通/20bps/T+2净年化{pp(normal_gap)}/{pp(cost_gap)}/{pp(delay_gap)}，"
        f"普通候选{pct(normal['annual_return'])}对红利{pct(control['annual_return'])}；"
        f"候选宽基新规则段净贡献{p1['asset_pnl_cny']['159919.SZ']:+.2f}元。"
        f"普通原生交易{roles['information:normal']['filled_orders']}对"
        f"{roles['matched:normal']['filled_orders']}笔，费用"
        f"{roles['information:normal']['fees_cny']:.2f}对{roles['matched:normal']['fees_cny']:.2f}元；"
        f"普通波动/回撤{pct(normal['annual_volatility'])}/{pct(normal['max_drawdown'])}"
        f"也弱于静持红利{pct(control['annual_volatility'])}/{pct(control['max_drawdown'])}。"
        '已实施的逆20日价格选择更像错过红利优势并付额外换手成本，本窗口不支持风格回归的可投资增益。'
        '历史暴露、功效不足及PIT/开盘容量/未来确认缺口不变，不提升；改变判断需独立预注册同口径验证。')
elif kind == 'vol_acceleration':
    analysis['hypothesis'] += ' 短长波动对照是历史价格代理；固定十年债对照计入退出权益的机会成本。'
    raw = audit['raw_formation']
    shifts = audit['native_normal']['information']['dominant_holding_changes']
    analysis['decision'] = (
        f"宽基波动加速{raw['accelerating_days']}日转十年债，余"
        f"{raw['selected']['159919.SZ']}日持宽基；普通原生主导切换{shifts}次，"
        '两腿均有新规则成交和正持有。'
        f"相对预置固定十年债普通/20bps/T+2净年化{pp(normal_gap)}/{pp(cost_gap)}/{pp(delay_gap)}，"
        f"普通候选{pct(normal['annual_return'])}对静持{pct(control['annual_return'])}。"
        f"波动/回撤候选{pct(normal['annual_volatility'])}/{pct(normal['max_drawdown'])}，"
        f"静持{pct(control['annual_volatility'])}/{pct(control['max_drawdown'])}；"
        f"成交{roles['information:normal']['filled_orders']}对{roles['matched:normal']['filled_orders']}笔，"
        f"费用{roles['information:normal']['fees_cny']:.2f}对{roles['matched:normal']['fees_cny']:.2f}元。"
        f"新规则段十年债净贡献差{p1['asset_pnl_cny'].get('511260.SH',0)-p2['asset_pnl_cny'].get('511260.SH',0):+.2f}元，"
        '表明持宽基时放弃长债收益与现金、风险封顶和交易费一起造成明显机会成本。'
        '本窗口退出规则未保护到比固定长债更好的资本，不提升；历史暴露、功效、PIT、容量及未来确认缺口均保留。')
elif kind == 'duration_defense':
    analysis['hypothesis'] += ' 两国债ETF价格总回报不是到期收益率；双负状态还须付五年债切换费用及错失十年债反弹的代价。'
    raw = audit['raw_formation']
    shifts = audit['native_normal']['information']['dominant_holding_changes']
    analysis['decision'] = (
        f"双负状态仅{raw['defensive_days']}日缩短久期，另"
        f"{raw['selected']['511260.SH']}日仍持十年债；两债新规则各真实买入8次，"
        f"普通持仓主导切换{shifts}次。对固定十年债普通/20bps/T+2净年化"
        f"{pp(normal_gap)}/{pp(cost_gap)}/{pp(delay_gap)}；普通候选"
        f"{pct(normal['annual_return'])}虽高于真实Base{pct(base['annual_return'])}，"
        f"却低于静持长债{pct(control['annual_return'])}。"
        f"普通成交{roles['information:normal']['filled_orders']}对"
        f"{roles['matched:normal']['filled_orders']}笔、费用"
        f"{roles['information:normal']['fees_cny']:.2f}对{roles['matched:normal']['fees_cny']:.2f}元；"
        f"五年债新规则段净贡献{p1['asset_pnl_cny'].get('511010.SH',0):+.2f}元，"
        f"十年债相对贡献差{p1['asset_pnl_cny'].get('511260.SH',0)-p2['asset_pnl_cny'].get('511260.SH',0):+.2f}元。"
        '五个原目标事件低于冻结的12事件门槛，即便五个对应成交均发生且普通1pp估计功效较高，'
        '也不得用持有日或功效改写目标资格；成本情景功效不足。'
        '双负退出的频繁费用与错失长债收益削弱期限保护命题，不提升；历史暴露及PIT、容量、未来确认缺口仍在。')
write_json(report_path / 'analysis.json', analysis)
print({'item': item, 'verdict': verdict, 'control_pp': [round(v * 100, 3) for v in
       (normal_gap, cost_gap, delay_gap)], 'base_normal_pp': round(base_gap * 100, 3),
       'analysis_ref': session.reference(report_path / 'analysis.json')})