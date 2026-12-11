"""Append a second return-blind lot correction for AER230-04; preserve v2."""
from copy import deepcopy
from pathlib import Path
import sys
import pandas as pd
from quant_research.adapters.storage import Snapshot, read_json, write_json
from quant_research.continuity import session
from quant_research.lanes import aer_actual

ROOT = Path.cwd().resolve()
RUN = 'research-0df4abb9548a4e4192b90a07c4f0f467'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
CODE = ROOT / 'tools/research' / RUN
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(CODE))
from aer_development_evaluation import required_sleeve_feasibility
from provider_v2 import generate as second_generate

assert (ART / 'frozen-designs-v2.json').is_file()
assert not (ART / 'frozen-designs-v3.json').exists()
assert not (ART / 'active-designs.json').exists()
assert not list((ART / 'candidates/AER230-04').glob('evaluation/*'))
old = read_json(ART / 'frozen-designs-v2.json')
source = read_json(ART / 'source-check.json')
mandate = read_json(ART / 'contract.json')
assert source['candidate_returns_computed'] is False
returns = pd.read_parquet(source['returns']['path']).set_index('trade_date')
returns.index = pd.to_datetime(returns.index)
observed = pd.read_parquet(source['observed']['path']).set_index('trade_date')
observed.index = pd.to_datetime(observed.index)
with Snapshot.reuse_scope():
    prepared = aer_actual.prepare({'workspace': ROOT,
        'config': mandate['benchmarks']['deployed']['config'],
        'window': old['window'], 'constraints': mandate['constraints'],
        'execution': mandate['execution']})
    targets, receipt = second_generate(prepared['targets'], returns, observed, 'equity_cushion')
    start = pd.Timestamp(receipt.loc[receipt.risk_ready, 'formation_date'].iloc[0])
    failed = required_sleeve_feasibility(targets['information'].loc[start:],
        prepared['adapter'].quotes['close'], mandate['execution']['initial_cash'],
        ['159919.SZ', '511260.SH'])
assert failed['passed'] is False
assert [x['instrument'] for x in failed['required_instruments'] if not x['passed']] == ['511260.SH']
write_json(ART / 'pre-return-lot-failure-04.json', {
    'item_id': 'AER230-04', 'stage': 'return_blind_target_probe_v2',
    'original_design_ref': session.reference(ART / 'frozen-designs-v2.json'),
    'original_provider_ref': session.reference(CODE / 'provider_v2.py'),
    'source_ref': session.reference(ART / 'source-check.json'),
    'capital_feasibility': failed, 'candidate_accounts': 0,
    'candidate_returns_inspected': False,
    'decision': 'Original drawdown stock/bond mix not executable at 50000 CNY on the first positive long-bond target after covariance cap. Preserve stock/bond rule and substitute cash as the uninvested cushion before any candidate account or return.'})
corrected_hypothesis = (
    '宽基权益从近63日高点回撤后，固定半仓权益仍承担相同的股票价格风险；'
    '按事前15%价格回撤预算连续减少股票份额、把余额保留现金，可能保护资本复原能力。'
    '现金没有债券收益，风险封顶还可能进一步提高现金比率；反弹错失与逐日换仓可使固定半仓权益更优。'
)
corrected_formula = (
    'T收盘用159919近63日小数总收益自1累乘，当前财富相对窗口内含1的最高财富回撤dd<=0；'
    '原始权益份额clip(1+dd/0.15,0,1)，其余保持现金。必要控制原始固定159919权益50%、现金50%。'
    '两角色均以真实Base当日总目标仓为权重基数、各自受44资产63日协方差向下封顶；'
    '候选159919声明动态new_trade，控制159919声明holding。15%预算在收益前固定，不扫描邻值。'
)
corrected_falsifier = (
    '若权益风险垫没有使目标和实际成交相对固定半仓权益/半仓现金控制产生差异，'
    '或普通/20bps/T+2净收益回撤、现金机会成本和费用不足以支持，不能称价格回撤预算有组合价值。'
)
revised = deepcopy(old)
definition = revised['definitions'][3]
assert definition['item_id'] == 'AER230-04'
definition['hypothesis'] = corrected_hypothesis
definition['formula'] = corrected_formula
definition['falsifier'] = corrected_falsifier
definition['history'] += (
    ' 收益盲整手勘误：原股债垫的首正长债目标约3974元，低于一手约11504元；'
    '将余额改为现金是可执行资本保全问题，不是择优收益结果。'
)
revised['original_v2_ref'] = session.reference(ART / 'frozen-designs-v2.json')
revised['lot_failure_04_ref'] = session.reference(ART / 'pre-return-lot-failure-04.json')
revised['pre_return_target_screened'] = True
revised['candidate_accounts_or_returns_inspected_before_revision'] = False
write_json(ART / 'frozen-designs-v3.json', revised)
folder = ART / 'candidates/AER230-04'
report_folder = REPORT / 'candidates/AER230-04'
(report_folder / 'plan-v3.md').write_text(
    '# ' + definition['name'] + '：收益盲整手修订计划\n\n' +
    corrected_hypothesis + '\n\n' + corrected_formula +
    '\n\n历史应用：' + definition['history'] +
    '\n\n可推翻结果：' + corrected_falsifier +
    '\n\n原股债冻结计划、v2目标失败和原字节均保留；此版仍无账户与候选收益。'
    '现金是明确的机会成本，不把旧国债收益解释移用到此版。\n\n' + old['common'] + '\n',
    encoding='utf-8')
plan = deepcopy(read_json(folder / 'probe-plan.json'))
direction = deepcopy(read_json(folder / 'direction-input.json'))
providers = deepcopy(read_json(folder / 'providers.json'))
provider_ref = session.reference(CODE / 'provider_v3.py')
for role in ('information', 'matched'):
    providers[role]['entrypoint'] = provider_ref
plan['candidate'] = providers['information']
plan['controls']['matched'] = providers['matched']
plan['required_instruments'] = {'information': ['159919.SZ'], 'matched': ['159919.SZ']}
plan['expected'] = corrected_hypothesis
plan['falsifier'] = corrected_falsifier
plan['diagnostic_question'] = corrected_hypothesis
plan['memory_application'] = definition['history']
plan['experiment'].update(hypothesis=corrected_hypothesis,
                          formula=corrected_formula + ' ' + old['common'],
                          formula_key='aer230_equity_cushion_stock_cash_v3_lot',
                          falsifier=corrected_falsifier,
                          historical_delta=definition['history'])
plan['selection_card'].update(mechanism_difference=corrected_formula,
                              matched_controls=corrected_formula +
                                  ' Actual daily deployed Base and fixed half-stock/half-cash matched role.',
                              falsifier=corrected_falsifier,
                              history_application=definition['history'])
plan['data_refs'] += [session.reference(report_folder / 'plan-v3.md'),
                      session.reference(ART / 'frozen-designs-v2.json'),
                      session.reference(ART / 'pre-return-lot-failure-04.json'), provider_ref]
plan['diagnostic_code_ref'] = session.reference(Path(__file__))
direction.update(mechanism=corrected_hypothesis, difference=corrected_formula,
                 first_falsifier=corrected_falsifier,
                 memory_application=definition['history'])
direction['priority_reason'] += ' Original long-bond first-positive sleeve failed return-blind lot feasibility; cash remainder is a pre-return correction.'
write_json(folder / 'probe-plan-v3.json', plan)
write_json(folder / 'providers-v3.json', providers)
write_json(folder / 'direction-input-v3.json', direction)
print({'failed_original_04': True, 'revised_ref': session.reference(ART / 'frozen-designs-v3.json')})
