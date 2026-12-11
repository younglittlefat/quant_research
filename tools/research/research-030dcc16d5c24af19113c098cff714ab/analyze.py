"""AER238 six-field economic interpretation from native accounts, with kind-specific decisions."""
from pathlib import Path
import json
import sys
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-030dcc16d5c24af19113c098cff714ab'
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
    'breadth_exit': {'159919.SZ', '511260.SH', '512480.SH', '512880.SH',
                     '512800.SH', '512660.SH', '159928.SZ', '512170.SH'},
    'joint_tail': {'159919.SZ', '510880.SH', '511260.SH'},
    'size_stress': {'159919.SZ', '510500.SH', '511260.SH'},
    'venue_range': {'159919.SZ', '510300.SH'},
    'hk_divergence': {'159919.SZ', '159920.SZ'},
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
gap_text = '/'.join(pp(x) for x in control_gaps)
base_text = '/'.join(pp(x) for x in base_gaps)
if all_control and all_base:
    common_verdict = '三情景同时胜必要控制与真实Base，只有已暴露组合线索，原科学资格仍另判'
elif all_control:
    common_verdict = '三情景胜必要控制，但未同时胜真实Base，原科学资格仍另判'
else:
    common_verdict = '三情景未持续胜必要控制，原科学资格仍另判'

kind_status = {}
if KIND == 'breadth_exit':
    group = audit['native_scenarios']
    group_text = '、'.join(f"{s}行业正买{group['information:'+s]['sector_group']['new_buy_orders']}笔/"
                          f"正持有{group['information:'+s]['sector_group']['positive_holding_days']}日/"
                          f"组内篮子变动{group['information:'+s]['sector_group']['sector_basket_changes']}次/总体持仓篮子变动{group['information:'+s]['holding_basket_changes']}次"
                          for s in scenarios)
    old_change = ('AER237-01集中赢家输六行业直接父的旧事实保持；本项广度/债券组合相对集中父改善，'
                  '提供行业风险退出的新增描述性线索，但广度、债券、集中度、现金与换手同时改变，'
                  '不能归因单一因子，也不使旧父结论翻案。'
                  if all_control else
                  'AER237-01集中赢家输六行业直接父的旧事实保持；本项广度/债券组合未持续改善集中父，'
                  '加强这类已暴露分化窗口中行业轮动需谨慎的判断，只约束本次实施。')
    special = (f"分化时行业等权{state.get('sector_equal',0)}日、退十年债{state.get('511260.SH',0)}日，"
               f"不分化持宽基{state.get('159919.SZ',0)}日；普通主导切换{changes}次。{group_text}。"
               '历史固定六行业等权的普通/20bps/T+2为-5.947%/-7.990%/-4.996%，'
               '其bundle SHA a233e3b5ae05b39a140732eba7530c5f11bd000b3a32d7d8fcec811ef6df7f8e；'
               '只作事前强机会成本，不替代本次配对。')
    fixed_six = [-0.05947, -0.07990, -0.04996]
    six_gap = '/'.join(pp(metrics('information', scenario)['annual_return'] - fixed)
                       for scenario, fixed in zip(scenarios, fixed_six))
    special += f'本候选相对旧固定六行业约{six_gap}，只是跨试验已暴露参考。'
    fixed_bond = [0.02912, 0.02437, 0.03248]
    bond_gap = '/'.join(pp(metrics('information', scenario)['annual_return'] - fixed)
                        for scenario, fixed in zip(scenarios, fixed_bond))
    special += (f'另对既有固定十年债历史账户约{bond_gap}；它未预置为本项必要控制，'
                '这里只作收益后描述性机会成本，旧bundle SHA '
                '9bb0b12bca81c995bca60e36b1161caf4b2b1b98a2d8df37b008c4d6f7184871，'
                '不改本项配对或资格。')
    special += ('行业49个T信号日中仅37个对齐持有日；另12日的六行业买单各6笔在普通、成本、'
                'T+2三原生账均被policy_adjacent_reversal_cooldown拒绝，逐情景各72笔，'
                '见sector-fill-summary.json；不是整手或现金不足的猜测。')
elif KIND == 'joint_tail':
    old_change = ('AER237-02略胜连续父但未持续胜固定各半或Base的旧事实保持；本项若相对它改善，'
                  '仅提示共同下行时转债可能优于相对腿调权，仍须与事前固定各半/静持长债比较，'
                  '久期、现金和费用尚未隔离。'
                  if all_control else
                  'AER237-02略胜连续父但未持续胜固定各半或Base的旧事实保持；本项共同下行转债'
                  '未持续改善该旧实施，增加对切换费用和久期机会成本的怀疑。')
    fixed_half = [-0.00531, -0.02753, -0.02579]
    fixed_bond = [0.02912, 0.02437, 0.03248]
    half_gap = '/'.join(pp(metrics('information', s)['annual_return'] - x)
                        for s, x in zip(scenarios, fixed_half))
    bond_gap = '/'.join(pp(metrics('information', s)['annual_return'] - x)
                        for s, x in zip(scenarios, fixed_bond))
    special = (f"两腿同时下行RMS加剧转十年债{state.get('511260.SH',0)}日，否则各半"
               f"{state.get('equal_equity',0)}日；普通主导切换{changes}次。"
               f"对旧固定各半原生三情景约{half_gap}，对旧静持十年债约{bond_gap}；"
               '前者bundle 082c3b644f7c2b995a30d85e6fef3ae3bebf63197e339deb5969817be95，'
               '后者bundle 9bb0b12bca81c995bca60e36b1161caf4b2b1b98a2d8df37b008c4d6f7184871。'
               '均是事前声明的同历史口径机会成本，不能算本轮额外功效。')
elif KIND == 'size_stress':
    old_change = ('这项中盘相对价格压力没有重判AER231-04成交额扩张参与的结论；'
                  '它新增的是规模风格压力导致整体权益退出的描述性证据。')
    special = (f"中盘已跌且弱于宽基时退十年债{state.get('511260.SH',0)}日，"
               f"其余持宽基{state.get('159919.SZ',0)}日；普通主导切换{changes}次。"
               '510500只是事前价格状态，不是买入资产、融资利差或真实资金流。'
               '旧静持十年债普通/20bps/T+2为2.912%/2.437%/3.248%，'
               '原bundle 9bb0b12bca81c995bca60e36b1161caf4b2b1b98a2d8df37b008c4d6f7184871。')
elif KIND == 'venue_range':
    old_change = ('AER234-03同指数相对弱价用于整体减风险的负结论仍只约束旧定义；'
                  '本次历史日内振幅用于在两只沪深300ETF中选载体，并未观测真实价差或开盘深度。')
    special = (f"按20日原始日振幅选择510300共{state.get('510300.SH',0)}日、"
               f"159919共{state.get('159919.SZ',0)}日；普通主导切换{changes}次。"
               '两只跟踪同指数但不同基金净值、分红和跟踪误差；固定bps模型不会因振幅自动降低滑点，'
               '净值差须连同持仓/现金/费用解释。')
else:
    old_change = ('AER227-04任意港股价格领先切换的负结论只约束旧实现；'
                  '本项双向分歧条件是较窄的港股持有变体。')
    special = (f"港股正涨而内地负跌时持恒生ETF{state.get('159920.SZ',0)}日，"
               f"其余持宽基{state.get('159919.SZ',0)}日；普通主导切换{changes}次。"
               'ETF总回报可观察，但跨市场汇率风险、基金跟踪和未来信息不由价格分歧自动排除。')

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
    'cost_and_exposure': (f"普通候选{trades_i}笔/原生费用{fees_i:.2f}元，控制{trades_m}笔/"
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
                 f"新规则段现金{pct(cash_i)}/{pct(cash_m)}、费用{fees_i:.2f}/{fees_m:.2f}元、"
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