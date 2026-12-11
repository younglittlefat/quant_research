"""Append a return-blind minimum-lot correction; preserve original frozen bytes."""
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
from provider import generate as original_generate

assert (ART / 'frozen-designs.json').is_file()
assert not (ART / 'frozen-designs-v2.json').exists()
assert not (ART / 'active-designs.json').exists()
assert not list((ART / 'candidates' / 'AER230-01').glob('evaluation/*'))
old = read_json(ART / 'frozen-designs.json')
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
    targets, receipt = original_generate(prepared['targets'], returns, observed,
                                         'healthcare_sovereign_mix')
    start = pd.Timestamp(receipt.loc[receipt.risk_ready, 'formation_date'].iloc[0])
    failed = required_sleeve_feasibility(targets['information'].loc[start:],
        prepared['adapter'].quotes['close'], mandate['execution']['initial_cash'],
        ['512170.SH', '511260.SH'])
assert failed['passed'] is False
assert [x['instrument'] for x in failed['required_instruments'] if not x['passed']] == ['511260.SH']
write_json(ART / 'pre-return-lot-failure.json', {
    'item_id': 'AER230-01', 'stage': 'return_blind_target_probe',
    'original_design_ref': session.reference(ART / 'frozen-designs.json'),
    'original_provider_ref': session.reference(CODE / 'provider.py'),
    'source_ref': session.reference(ART / 'source-check.json'),
    'capital_feasibility': failed, 'candidate_accounts': 0,
    'candidate_returns_inspected': False,
    'decision': 'Original 50/50 static medical/long-bond mix not executable at 50000 CNY after frozen covariance cap. Preserve original and revise only raw mix to medical 10% / long bond 90% before any candidate account or return.'})
corrected_formula = (
    '候选从首次可用63日风险窗口起，每个T收盘对512170医疗ETF原始配真实Base当日总目标仓的10%，'
    '511260十年国债ETF原始配90%。必要控制精确复现AER229-05的512170医疗与159928消费各半。'
    '两者分别按44资产63日协方差向下封顶；三腿均为事前holding型，实际账户核新规则正目标与持仓。'
)
old_formula = old['definitions'][0]['formula']
revised = deepcopy(old)
revised['definitions'][0]['formula'] = corrected_formula
revised['definitions'][0]['history'] += (
    ' 收益盲整手勘误：原始50/50经风控后首正长债目标仅约2985元，低于一手约11504元；'
    '10/90仅为使国债整手可执行的预设替代，不是历史收益优化或最优配比。')
revised['original_frozen_ref'] = session.reference(ART / 'frozen-designs.json')
revised['lot_failure_ref'] = session.reference(ART / 'pre-return-lot-failure.json')
revised['pre_return_target_screened'] = True
revised['candidate_accounts_or_returns_inspected_before_revision'] = False
write_json(ART / 'frozen-designs-v2.json', revised)
original_plan = read_json(ART / 'candidates/AER230-01/probe-plan.json')
original_direction = read_json(ART / 'candidates/AER230-01/direction-input.json')
original_providers = read_json(ART / 'candidates/AER230-01/providers.json')
report_folder = REPORT / 'candidates/AER230-01'
original_text = (report_folder / 'plan.md').read_text(encoding='utf-8')
assert old_formula in original_text
(report_folder / 'plan-v2.md').write_text(
    original_text.replace(old_formula, corrected_formula) +
    '\n## 收益盲实施勘误\n\n原始50/50冻结计划保持原路径和字节。'
    '首次目标检查证明511260一手不可执行；按上述10/90份额在任何候选账户与收益生成前重冻。'
    '这不是收益优化，也不额外计数；复盘须披露债券占比、现金、持仓及费用。'
    '\n\n失败回执：`artifacts/research-sessions/' + RUN + '/pre-return-lot-failure.json`。\n',
    encoding='utf-8')
provider_ref = session.reference(CODE / 'provider_v2.py')
providers = deepcopy(original_providers)
for role in ('information', 'matched'):
    providers[role]['entrypoint'] = provider_ref
plan = deepcopy(original_plan)
plan['candidate'] = providers['information']
plan['controls']['matched'] = providers['matched']
plan['experiment']['formula'] = corrected_formula + ' ' + old['common']
plan['experiment']['formula_key'] = 'aer230_healthcare_sovereign_mix_same_risk_v2_lot'
plan['selection_card']['mechanism_difference'] = corrected_formula
plan['selection_card']['matched_controls'] = corrected_formula + ' Actual daily deployed Base and frozen matched role in all scenarios.'
plan['selection_card']['history_application'] = revised['definitions'][0]['history']
plan['memory_application'] = revised['definitions'][0]['history']
plan['data_refs'] += [session.reference(report_folder / 'plan-v2.md'),
                      session.reference(ART / 'frozen-designs.json'),
                      session.reference(ART / 'pre-return-lot-failure.json'), provider_ref]
plan['diagnostic_code_ref'] = session.reference(Path(__file__))
direction = deepcopy(original_direction)
direction['difference'] = corrected_formula
direction['memory_application'] = revised['definitions'][0]['history']
direction['priority_reason'] += ' Original static mix failed return-blind lot feasibility; v2 ratio is a pre-return correction.'
folder = ART / 'candidates/AER230-01'
write_json(folder / 'probe-plan-v2.json', plan)
write_json(folder / 'providers-v2.json', providers)
write_json(folder / 'direction-input-v2.json', direction)
print({'failed_original': True, 'revised_ref': session.reference(ART / 'frozen-designs-v2.json')})
