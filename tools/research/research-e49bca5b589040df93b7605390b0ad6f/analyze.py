"""Six-field interpretation of one frozen AER240 native nine-account comparison."""
from pathlib import Path
import json
import sys

from quant_research.adapters.storage import read_json, write_json

ROOT = Path.cwd().resolve()
RUN = 'research-e49bca5b589040df93b7605390b0ad6f'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
d = read_json(ART / 'active-designs.json')['definitions'][int(sys.argv[1]) - 1]
folder = ART / 'candidates' / d['item_id']
out = folder / 'evaluation'
report = REPORT / 'candidates' / d['item_id']
review = read_json(out / 'development-review.json')
result = read_json(out / 'result.json')
audit = read_json(report / 'mechanism-audit.json')
roles = review['roles']
summaries = review['account_summary']['roles']
scenarios = ('normal', 'cost', 'delay')
assert len(roles) == 9 and len(read_json(out / 'accounts.json')) == 9
assert all(k in roles for k in (r + ':' + s for r in ('information', 'matched', 'deployed') for s in scenarios))
if not result['descriptive_comparison_complete']:
    raise AssertionError('Cannot interpret an incomplete native comparison')

def pct(x):
    return f'{x * 100:.3f}%'

def pp(x):
    return f'{x * 100:+.3f}pp'

def metrics(role, scenario='normal'):
    return roles[role + ':' + scenario]['metrics']

def gap(other, scenario):
    return review['comparisons'][other + ':' + scenario]['annual_return_gap']

def period(role, scenario='normal'):
    return summaries[role + ':' + scenario]['periods']['new_rule']

def tops(values, n=8):
    return '、'.join(f'{code} {value:+.2f}元'
                    for code, value in sorted(values.items(), key=lambda kv: -abs(kv[1]))[:n])

def weights(role):
    return '、'.join(f'{code} {pct(value)}' for code, value in
                    sorted(period(role)['mean_asset_weights'].items(), key=lambda kv: -kv[1])[:8])

def participation(role, scenario):
    row = result['required_sleeve_participation'][role + ':' + scenario]['required_instruments']
    return '、'.join(f"{code} 新信号买入{entry['new_signal_buys']}次、持有{entry['holding_days']}日"
                    for code, entry in row.items())

def gate(other, scenario):
    g = result['gates'].get(other + ':' + scenario)
    if g is None:
        return '未形成有效原资格比较'
    e = g['evidence']
    p = e['power_planning']['power_for_1pp']
    return (f"目标{e['interventions']}、有效成交事件{e['effective_interventions']}、"
            f"活动收益日{e['active_days']}、1pp设计功效{pct(p) if p is not None else '不可估'}、"
            f"原门通过{g['passed']}")

i, m, b = (metrics(role) for role in ('information', 'matched', 'deployed'))
control_gaps = [gap('matched', s) for s in scenarios]
base_gaps = [gap('deployed', s) for s in scenarios]
control_text = '/'.join(pp(x) for x in control_gaps)
base_text = '/'.join(pp(x) for x in base_gaps)
both = all(x > 0 for x in control_gaps) and all(x > 0 for x in base_gaps)
if both:
    verdict = '三情景净年化同时胜必要控制和真实Base，仍只是已曝光开发线索'
elif all(x > 0 for x in control_gaps):
    verdict = '三情景胜必要控制但未同时胜真实Base，不能视为替代Base'
else:
    verdict = '三情景未持续胜必要控制，冻结的实现不支持晋级'
raw = audit['raw_formation']
native = audit['native_scenarios']
new_i = period('information')
new_m = period('matched')
pnl_i = new_i['asset_pnl_cny']
pnl_m = new_m['asset_pnl_cny']
delta = {code: pnl_i.get(code, 0.0) - pnl_m.get(code, 0.0)
         for code in set(pnl_i) | set(pnl_m)}
kind_detail = {
    'gold_core_overlay': '相对精确AER239-04，新增处理只把实际Base非长债风险袖的30%在负协方差日叠加黄金，同时保留十年债核心；债券、黄金、现金和佣金均会改变净差。旧AER239-04对固定70/30仅普通微胜的结论保持。',
    'venue_blend': '相对精确AER239-02，新增处理把各基金自身20/43日成交额扩张比由二选一改为连续配权；它不识别开盘买卖价差或可成交深度。AER239-02胜振幅父但输历史固定宽基的事实保持。',
    'duration_risk_budget': '相对原实际Base，本项仅将十年债目标按五年/十年债逆方差拆分，其余Base目标保持；实际现金与整手会改变有效风险。AER236-05趋势择久期输固定十年债只约束其旧机制。',
    'sector_minvariance': '相对同核心六行业等权，新增处理仅将六行业风险袖做5%至35%有界最小方差配权；行业风险、现金和最低佣金会混杂净差。AER236-03进入/退出行业的旧负结论不自动判定本分配。',
    'regional_core_split': '相对同核心固定沪深300，本项固定将风险袖30%分给恒生ETF，不含择时。港股价格和人民币报价不能单独说明汇率来源；旧AER238-05双向背离择时仍只有11个事件的历史限制。',
}[d['kind']]
required_text = '；'.join(
    f"{s} 候选{participation('information', s)}，对照{participation('matched', s)}"
    for s in scenarios)
native_text = '；'.join(
    f"{s} 候选" + '、'.join(f"{code}买{row['new_signal_buy_orders']}次/持{row['positive_holding_days']}日"
                           for code, row in native['information:' + s]['required'].items())
    for s in scenarios)
sector_text = ''
if d['kind'] == 'sector_minvariance':
    sector_text = ' 六行业原生组：' + '；'.join(
        f"{s}买{native['information:' + s]['sector_group']['new_buy_orders']}笔、"
        f"正持有{native['information:' + s]['sector_group']['positive_holding_days']}日、"
        f"篮子变动{native['information:' + s]['sector_group']['basket_changes']}次"
        for s in scenarios)
bad = review['bad_windows']['matched:normal']
analysis = {
    'hypothesis': (d['hypothesis'] + ' 事前公式：' + d['formula'] + ' 来源与历史约束：' +
                   d['history'] + f" 已观察形成日{raw['sessions']}，目标事件与账户有效成交事件另计。"),
    'pnl_drivers': (f"普通候选/必要控制/真实Base年化{pct(i['annual_return'])}/"
                    f"{pct(m['annual_return'])}/{pct(b['annual_return'])}；"
                    f"候选相对控制{pp(control_gaps[0])}，相对Base{pp(base_gaps[0])}。"
                    f"新规则段同账户的候选载体净损益：{tops(pnl_i)}；"
                    f"相对控制的载体净损益差：{tops(delta)}。"
                    "这包含现金、目标风险封顶、整手及费用影响，不能作为单一信号的因果归因。"),
    'risk_and_regimes': (f"普通候选波动{pct(i['annual_volatility'])}/回撤{pct(i['max_drawdown'])}，"
                         f"控制{pct(m['annual_volatility'])}/{pct(m['max_drawdown'])}，"
                         f"真实Base{pct(b['annual_volatility'])}/{pct(b['max_drawdown'])}。"
                         f"高成本候选年化{pct(metrics('information', 'cost')['annual_return'])}，"
                         f"T+2候选{pct(metrics('information', 'delay')['annual_return'])}。"
                         f"相对控制最差20日为{bad['start']}至{bad['end']}，"
                         f"主动日收益和{pct(bad['sum_daily_active_returns'])}；该窗口同样已曝光。"),
    'cost_and_exposure': (f"普通全期候选/控制成交{roles['information:normal']['filled_orders']}/"
                          f"{roles['matched:normal']['filled_orders']}笔、"
                          f"费用{roles['information:normal']['fees_cny']:.2f}/"
                          f"{roles['matched:normal']['fees_cny']:.2f}元；"
                          f"高成本费用{roles['information:cost']['fees_cny']:.2f}/"
                          f"{roles['matched:cost']['fees_cny']:.2f}元，净收益已计费。"
                          f"新规则段{new_i['sessions']}日候选/控制现金均重"
                          f"{pct(new_i['mean_cash_weight'])}/{pct(new_m['mean_cash_weight'])}；"
                          f"候选平均资产权重{weights('information')}，对照{weights('matched')}。"
                          "相同事前协方差风险上限不保证实际现金或已实现风险相等。"),
    'controls_and_qualification': (
        f"三角色同609日、5万元空仓起账与100股整手。普通5bps/T+1、成本20bps/T+1、"
        f"延迟5bps/T+2均有原生账户。目标探针候选对必要控制"
        f"{raw['target_events']['matched']['interventions']}事件、对Base"
        f"{raw['target_events']['deployed']['interventions']}事件；"
        f"原生必要参与：{required_text}。对控制原资格普通{gate('matched', 'normal')}，"
        f"高成本{gate('matched', 'cost')}；对Base普通{gate('deployed', 'normal')}，"
        f"高成本{gate('deployed', 'cost')}。候选相对控制三情景{control_text}，"
        f"相对Base{base_text}。原12目标/有效成交事件、42活动收益日、1pp/80%功效与收益风险门"
        "按原评价器判断，PIT首发、开盘容量及未来独立确认仍缺。"),
    'decision': (
        f"{kind_detail} 形成日规则状态{raw['selected']}；原生实持证据：{native_text}"
        f"{sector_text}。相对控制三情景年化差{control_text}，相对真实Base{base_text}；"
        f"新规则段现金候选/控制{pct(new_i['mean_cash_weight'])}/{pct(new_m['mean_cash_weight'])}，"
        f"全期费{roles['information:normal']['fees_cny']:.2f}/"
        f"{roles['matched:normal']['fees_cny']:.2f}元、成交"
        f"{roles['information:normal']['filled_orders']}/"
        f"{roles['matched:normal']['filled_orders']}笔。"
        f"{verdict}。原609日已曝光，未通过原科学资格时不得声称可部署替代，"
        "更不能以形成状态日代替有效事件或设计功效；本轮不改生产。")
}
assert len(analysis) == 6 and all(isinstance(value, str) and value.strip() for value in analysis.values())
write_json(report / 'analysis.json', analysis)
print(json.dumps({'item': d['item_id'], 'control_gap_pp': [round(x * 100, 3) for x in control_gaps],
                  'base_gap_pp': [round(x * 100, 3) for x in base_gaps],
                  'gate_status': result['status'], 'decision': verdict}, ensure_ascii=False))