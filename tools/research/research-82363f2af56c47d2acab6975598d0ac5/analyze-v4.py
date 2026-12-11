"""Six-field interpretation of one frozen AER245 native nine-account comparison."""
from pathlib import Path
import json
import sys

from quant_research.adapters.storage import read_json, write_json

ROOT = Path.cwd().resolve()
RUN = 'research-82363f2af56c47d2acab6975598d0ac5'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
d = read_json(ART / 'active-designs-v4.json')['definitions'][int(sys.argv[1]) - 1]
folder = ART / 'candidates' / d['item_id']
out = folder / 'evaluation'
report = REPORT / 'candidates' / d['item_id']
review = read_json(out / 'development-review.json')
result = read_json(out / 'result.json')
audit = read_json(report / 'mechanism-audit.json')
roles = review['roles']
summaries = review['account_summary']['roles']
scenarios = ('normal', 'cost', 'delay')
assert len(roles)==len(read_json(folder/'providers-final-v2.json'))*3 and len(read_json(out/'accounts.json'))==len(roles)
assert all(k in roles for k in (r + ':' + s for r in ('information', 'matched', 'deployed') for s in scenarios))
invalid_implementation=not result['descriptive_comparison_complete']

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
kind_detail = d['name']+'，事前经济问题见冻结plan.md。'
required_text = '；'.join(
    f"{s} 候选{participation('information', s)}，对照{participation('matched', s)}"
    for s in scenarios)
native_text = '；'.join(
    f"{s} 候选" + '、'.join(f"{code}买{row['new_signal_buy_orders']}次/持{row['positive_holding_days']}日"
                           for code, row in native['information:' + s]['required'].items())
    for s in scenarios)
sector_text = ''
strong_text = ''
sr=read_json(REPORT/'receipts/strong-reference-summary.json')
for old in [x for x in sr['rows'] if x['candidate']==d['item_id']]:
 old_returns=old['annual_return_by_scenario']; gaps=[metrics('information',sc)['annual_return']-old_returns[sc] for sc in scenarios]
 strong_text+=(f"精确旧原账{old['historical_item']} {old['historical_role']}角色，bundle SHA{old['bundle_sha256']}，普通账户{old['native_accounts']['normal']['account_id']}；普通/成本/T+2年化{'/'.join(pct(old_returns[sc]) for sc in scenarios)}，本候选相对该原账{'/'.join(pp(x) for x in gaps)}。"+old['comparability']+"原账按NAS SHA回读，无旧收益重算。")
bad = review['bad_windows']['matched:normal']
analysis = {
    'hypothesis': (d['hypothesis'] + ' 精确公式与历史原件引用见冻结plan.md；保持该原定义与时点，不由收益修订。' + f" 已观察形成日{raw['sessions']}，目标事件与账户有效成交事件另计。"),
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
        f"四角色同609日、5万元空仓起账与100股整手。普通5bps/T+1、成本20bps/T+1、"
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
new_judgment = {
 'gold_unconditional_overlay':'旧AER240-01条件黄金叠加仍三情景输Base；本次只改变同30%非TEN袖的择时，不重判其旧父。能否支持持续分散由当前相对父/Base的各情景差和黄金净贡献判断，股金固定各半旧参照资产结构不同。最小重开需独立首发股金及债收益、同风险袖原生开盘/整手以及原事件功效门验证。',
 'sector_diagonal_shrinkage':'旧AER240-04普通Cov估计虽胜等权但输Base；本次50%收缩只检验估计器增量，内部六权变动与最终44风险cap/现金不同。胜旧父不足，须对旧matched同核等权机会成本解释。最小重开为独立行业收益/协方差样本及完整行业实际新买，在原三情景与功效门不放宽下验证。',
 'metals_relative_pricing':'旧AER227-05商品信息买金属股失败、AER228-01直接商品同信号也失败，本次双方实持与样本外误差配置不是因果传导证明；固定各半只识别择时/配置总体增量，仍未隔离beta/alpha估计。最小重开是独立首发有色期货/权益收益、稳定关系与完整原生双腿开盘，在原三情景/事件功效门复验。',
 'realized_distribution_risk':'I89/I128底层估值和A211公告前需求失败未被撤销；本次只检验已实现基金分配政策的风险配比，不双计现金，不获事件全集/首发资格。最小重开为真实完整现金/拆分首发记录和足够独立变化，再按原门核现金机会成本。',
 'style_estimated_continuation':'旧AER239-05 MID/CN原始领先不是本MID/RED精确父；本次过去63日估计后20日误差可非零，但不是剥尽全部市场风险。与同20日raw动量控制的各情景差单独解释，固定各半追加必要比较已收益前冻结，不增加候选N。最小重开为独立风格/市场首发样本、样本外beta稳定与双腿切换，在同固定各半及原三情景/事件功效门核验。',
 'sector_liquidity_proxy':'原AER240-02以两同指数成交额扩张分仓仍输Base；本项六行业完整G、价格活动/成交金额平方代理与等权/纯金额控制不同于02协方差估计器。额外对照差还含价格变动、日间量价及倒数平均关系，不严格归为纯低波动项。固定bps引擎不按该代理收费，不能宣称真实冲击节约或容量。最小重开需独立首发价量和真正开盘深度/成本，以及六行业实际新买，在原三情景/功效门复验。',
 'style_fixed_reference':'这是同一style_estimated_continuation候选对固定MID/RED各半的必要机会成本比较；信息provider/公式key完全同一，不新增N。原始20日动量比较结论保持，固定对照差回答择时增量而不能独立证明beta因果。最小重开需独立样本在同静态篮子机会成本及原科学门下复验。'}[d['kind']]
analysis['decision']=(f"{d['name']}相对必要控制普通/成本/T+2年化差{control_text}，相对真实Base{base_text}。{verdict}。"+new_judgment+f" 新规则段候选主要载体净贡献{tops(pnl_i,3)}；对照贡献差{tops(delta,3)}，不能把组合差一概归为单一信号。")
if d['kind']=='sector_diagonal_shrinkage':
 analysis['decision']+=' 当前三情景对父结果'+control_text+'，对Base'+base_text+'；如仅父更差则保留父原失败，原等权机会成本逐情景另列，不把收缩胜父当部署价值。'
if d['kind']=='metals_relative_pricing':
 analysis['decision']+=' 当前结果不反转旧商品权益趋势失败，只限定这个双实持/样本外误差配置；没有因果或领先证据。'
if d['kind']=='style_estimated_continuation':
 analysis['decision']+=' 当前控制含同20日raw动量与额外固定各半，三情景须同时看；估计beta变化和市场暴露/cap/现金仍是残余解释。'
if d['kind']=='sector_diagonal_shrinkage':
 import pandas as pd,ast,numpy as np
 ri=pd.read_parquet(folder/'target-receipt-information.parquet');rm=pd.read_parquet(folder/'target-receipt-matched.parquet');ok=ri.risk_ready&rm.risk_ready
 wi=np.array([list(ast.literal_eval(x).values()) for x in ri.loc[ok,'sector_weights']]);wm=np.array([list(ast.literal_eval(x).values()) for x in rm.loc[ok,'sector_weights']])
 internal={'common_ready_days':int(ok.sum()),'internal_weight_L1_mean':float(np.abs(wi-wm).sum(axis=1).mean()),'internal_weight_L1_max':float(np.abs(wi-wm).sum(axis=1).max()),'candidate_internal_daily_L1_mean':float(np.abs(np.diff(wi,axis=0)).sum(axis=1).mean()),'parent_internal_daily_L1_mean':float(np.abs(np.diff(wm,axis=0)).sum(axis=1).mean()),'candidate_final44_risk_scale_mean':float(ri.loc[ok,'risk_scale'].mean()),'parent_final44_risk_scale_mean':float(rm.loc[ok,'risk_scale'].mean())};write_json(report/'sector-estimation-summary.json',internal)
 analysis['cost_and_exposure']+=' 六行业估计内部与最终公共cap分别核：'+str(internal)+'；内部日L1是估计权重变动，不是成交换手。'
extra_roles=[r for r in read_json(folder/'providers-final-v2.json') if r not in ('information','deployed','matched')]
for extra in extra_roles:
 detail=[]
 for sc in scenarios:
  em=metrics(extra,sc);im=metrics('information',sc);er=roles[extra+':'+sc];gr=im['annual_return']-em['annual_return']
  detail.append(f"{sc} 候选对{extra}年化差{pp(gr)}；该对照年化{pct(em['annual_return'])}、波动{pct(em['annual_volatility'])}、回撤{pct(em['max_drawdown'])}、费用{er['fees_cny']:.2f}元、现金{pct(er['mean_cash_weight'])}；候选波动/回撤增量{pp(im['annual_volatility']-em['annual_volatility'])}/{pp(abs(im['max_drawdown'])-abs(em['max_drawdown']))}；参与{participation(extra,sc)}")
 text='额外事前必要控制逐情景：'+'；'.join(detail)+'。该必要机会成本不进入原4科学门机器聚合，但其失败不能被忽略，已逐角色记入公共库存与经济复盘。'
 analysis['controls_and_qualification']+=' '+text;analysis['decision']+=' '+text
assert len(analysis) == 6 and all(isinstance(value, str) and value.strip() for value in analysis.values())
write_json(report / 'analysis.json', analysis)
print(json.dumps({'item': d['item_id'], 'control_gap_pp': [round(x * 100, 3) for x in control_gaps],
                  'base_gap_pp': [round(x * 100, 3) for x in base_gaps],
                  'gate_status': result['status'], 'decision': verdict}, ensure_ascii=False))