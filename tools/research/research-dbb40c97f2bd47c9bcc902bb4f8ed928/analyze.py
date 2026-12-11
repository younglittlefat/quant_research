"""Six-field interpretation of one frozen AER244 native nine-account comparison."""
from pathlib import Path
import json
import sys

from quant_research.adapters.storage import read_json, write_json

ROOT = Path.cwd().resolve()
RUN = 'research-dbb40c97f2bd47c9bcc902bb4f8ed928'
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
    'financial_attention_bond_core': '旧AER243-02 information价量金融分配在三情景胜其直接父，但对Base普通/T+2负；本项保持该信号只改变融资袖，将真实Base十年债核留下。债券行情、现金、风险封顶和金融双腿净贡献须分开判断。',
    'sector_market_tail_budget': '旧AER243-05 information全63日两行业半方差三情景小幅胜固定各半，却未持续胜Base；本项改成仅在宽基下跌日测两行业尾损，明确比较同源精确父而非旧固定各半。',
    'overnight_gap_equity_budget': 'I105-A01..A05/D12及AER218-03、AER233-05已有隔夜/日内家族，本项是已知家族variant，问题限定为相对日内负风险驱动的固定低权益/长债预算。TREND61低隔夜平方占比跨lane截面选资产失败不与本账户直接可比。',
    'style_dispersion_equity_budget': 'AER242-02按宽中盘累计相对收益逆向选赢家，AER233-05/234-03按单日形态或同指数相对弱势减仓；本项把两指数日收益差绝对值扩张看成整体权益脆弱性，而非选风格载体。',
    'equity_tail_bond_hedge': '旧AER243-07 information以普通股债协方差选择期限，主要十年债且成本情景对固定五年债反转；本项固定同10/90原始份额，仅改用最坏四分位权益日的债券实际保护，matched精确重放旧公式。',
}[d['kind']]
required_text = '；'.join(
    f"{s} 候选{participation('information', s)}，对照{participation('matched', s)}"
    for s in scenarios)
native_text = '；'.join(
    f"{s} 候选" + '、'.join(f"{code}买{row['new_signal_buy_orders']}次/持{row['positive_holding_days']}日"
                           for code, row in native['information:' + s]['required'].items())
    for s in scenarios)
sector_text = ''
strong_text = ''
if d['item_id'] in ('AER244-01', 'AER244-02', 'AER244-05'):
    sr = read_json(REPORT / 'receipts/strong-reference-summary.json')
    matched_old = next(x for x in sr['rows'] if x['candidate'] == d['item_id'])
    old_returns = matched_old['annual_return_by_scenario']
    normal_account = matched_old['native_accounts']['normal']
    strong_text = (f"旧强参照{matched_old['historical_item']} {matched_old['historical_role']}角色"
                   f"（原bundle SHA {matched_old['bundle_sha256']}；普通原账户"
                   f"{normal_account['account_id']} manifest SHA {normal_account['manifest_sha256']}）"
                   f"普通/成本/T+2年化{pct(old_returns['normal'])}/{pct(old_returns['cost'])}/{pct(old_returns['delay'])}；"
                   '原账按NAS SHA恢复，只用于历史身份与旧判断；本次matched按旧冻结公式在同保留来源重放，非旧目标文件字节同一。')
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
        f"相对Base{base_text}。{strong_text}原12目标/有效成交事件、42活动收益日、1pp/80%功效与收益风险门"
        "按原评价器判断，PIT首发、开盘容量及未来独立确认仍缺。"),
    'decision': (
        f"{kind_detail} 形成日规则状态{raw['selected']}；原生实持证据：{native_text}"
        f"{sector_text}。相对控制三情景年化差{control_text}，相对真实Base{base_text}；"
        f"新规则段现金候选/控制{pct(new_i['mean_cash_weight'])}/{pct(new_m['mean_cash_weight'])}，"
        f"全期费{roles['information:normal']['fees_cny']:.2f}/"
        f"{roles['matched:normal']['fees_cny']:.2f}元、成交"
        f"{roles['information:normal']['filled_orders']}/"
        f"{roles['matched:normal']['filled_orders']}笔。"
        f"{verdict}。{strong_text}原609日已曝光，未通过原科学资格时不得声称可部署替代，"
        "更不能以形成状态日代替有效事件或设计功效；本轮不改生产。")
}
# Translate the old exact judgment into a concrete new decision without reclassifying old accounts.
if d['kind'] == 'financial_attention_bond_core':
    analysis['decision'] += (
        f" 相对旧AER243-02精确父的组合结果在普通/成本/T+2为{control_text}，但成本增量仅"
        f"{pp(control_gaps[1])}且T+2仍相对Base{pp(base_gaps[2])}。"
        f"新规则段现金从{pct(new_m['mean_cash_weight'])}降到{pct(new_i['mean_cash_weight'])}；"
        f"净贡献差十年债{delta.get('511260.SH', 0.0):+.2f}元，银行与券商合计"
        f"{delta.get('512800.SH', 0.0)+delta.get('512880.SH', 0.0):+.2f}元。"
        "这增强保留真实债核的组合价值线索，仍不能确认金融价量信号独立预测；"
        "最小重开需独立首发金融成交额与价格、同融资袖目标与原生开盘成交，"
        "再以原三情景及事件功效门核债券与金融分腿贡献。")
elif d['kind'] == 'sector_market_tail_budget':
    analysis['decision'] += (
        f" 相对AER243-05全日半方差精确父三情景{control_text}，相对真实Base{base_text}；"
        "旧父微胜各半而输Base的判断只由本次同源账户增量调整。"
        "市场下跌子样本和两行业实际买持不代表独立市场事件；最小重开是首发同日收益、"
        "独立预注册共跌样本及同原门下控制现金和行业贡献。")
elif d['kind'] == 'overnight_gap_equity_budget':
    analysis['decision'] += (
        f" 相对固定5/95控制三情景{control_text}，相对Base{base_text}；"
        "这一结果只检验隔夜下行风险驱动的股债预算，不推翻I105新增仓节流、D12诊断或"
        "TREND61跨lane截面选择的原结论。最小重开需独立可核的复权/首发开收盘口径、"
        "权益重新买入及T+1/T+2开盘容量，再看坏期保护和原功效门。")
elif d['kind'] == 'style_dispersion_equity_budget':
    analysis['decision'] += (
        f" 相对固定5/95控制三情景{control_text}，相对Base{base_text}；"
        "本项只检验宽中盘日收益分歧对整个权益预算的增量，不将它等同于旧逆向风格、"
        "单日高开回落或同指数ETF弱势。最小重开需独立首发双指数收益、"
        "真实减仓后再买入及固定预算对照在原三情景/事件功效门下的复验。")
elif d['kind'] == 'equity_tail_bond_hedge':
    analysis['decision'] += (
        f" 相对AER243-07普通协方差期限选择父三情景{control_text}，相对Base{base_text}；"
        "旧父对固定五年债成本情景反转及有效成交不足仍是原事实，本项不能重写旧判断。"
        "最小重开需独立权益尾日与两债首发收益、真实期限切换/开盘整手，"
        "在固定10/90及同固定五年债机会成本下复验原三情景/功效门。")
assert len(analysis) == 6 and all(isinstance(value, str) and value.strip() for value in analysis.values())
write_json(report / 'analysis.json', analysis)
print(json.dumps({'item': d['item_id'], 'control_gap_pp': [round(x * 100, 3) for x in control_gaps],
                  'base_gap_pp': [round(x * 100, 3) for x in base_gaps],
                  'gate_status': result['status'], 'decision': verdict}, ensure_ascii=False))