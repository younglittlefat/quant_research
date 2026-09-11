"""Register one credit-composition development hypothesis after source48 passed."""
from copy import deepcopy
import json
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate, ref

ROOT = Path(__file__).resolve().parents[1]
READY = ROOT / 'artifacts/aer-ready-base-v3'
OBSERVED = ROOT / 'artifacts/aer-day-night-data-v1'
CREDIT = ROOT / 'artifacts/aer-credit-common-source-v1'
OUT = ROOT / 'artifacts/aer-credit-investment-development-v1'
TRIAL = 'AER-CREDIT-INVESTMENT-DEVELOPMENT-49'
DIRECTION = 'corporate-investment-versus-bill-financing'


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']; original = deepcopy(ledger.mandate(state)); m = deepcopy(original)
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    source = read_json(CREDIT / 'result.json')
    assert source['source_ready_for_development'] and not source['common_field_missing_months']
    assert {'corporate_long', 'corporate_short', 'corporate_bills'} <= set(source['source_qualified_fields'])
    assert read_json(READY / 'result.json')['candidate_design_allowed']
    assert read_json(OBSERVED / 'result.json')['candidate_design_allowed']
    assert state['used']['trials'] == 48 and m['budget']['trials'] == 48
    assert m['plan_allocation'] == {'engineering': 38, 'research': 10}
    m['budget']['trials'] = 52
    m['plan_allocation'] = {'engineering': 39, 'research': 13}
    m['requirements_ref'] = ref(ROOT / 'docs/adaptive-etf-credit-investment-development.md')
    for key in ['criteria', 'execution', 'constraints', 'benchmarks']:
        assert m[key] == original[key], key
    for key, value in original['budget'].items():
        if key != 'trials': assert m['budget'][key] == value, key
    ledger.revise({'mandate': m,
        'reason': 'Standing continuous-research authorization: after source48 provided concrete new common loan-field evidence, append a bounded4-plan tranche (1engineering,3research). Do not add other resources, reset old use, change scientific gates or count source variants as economic mechanisms.',
        'authorization_ref': ref(ROOT / 'docs/adaptive-etf-data-ready-continuation.md')})
    revised = ledger.status()['state']
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']:
        assert state[key] == revised[key], key
    history = CentralStore().freeze_tree(ROOT / 'artifacts/aer-history-v15')
    providers = {'deployed': deepcopy(m['benchmarks']['deployed'])}
    for role in ['information', 'fixed_mix']:
        p = deepcopy(providers['deployed'])
        p.update(entrypoint=ref(ROOT / 'tools/aer_credit_investment_provider.py'),
                 strategy_id='A201/loan-investment-composition/' + role,
                 dependencies=[ref(ROOT / 'src/quant_research/lanes/aer_actual.py')])
        p['config'].update(role=role, risk_returns_ref=ref(READY / 'legacy-return-library.parquet'),
            observed_ref=ref(OBSERVED / 'observed_components.parquet'),
            credit_source_ref=ref(CREDIT / 'release_based_monthly_changes.parquet'))
        providers[role] = p
    delta = ('New admitted corporate loan maturity/instrument composition measures investment-oriented credit relative to short/bill financing. '
        'I95/I124 broad-money/social-financing formulas and H01 missing aggregate-credit first-vintage scope remain; '
        'A196-06 actually used exchange margin flow. No threshold retuning, exact-history novelty or causal credit-shock identification is claimed. '
        'Cumulative source changes may include revisions, and loan seasonality, policy lending and refinancing remain competing explanations.')
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '企业中长期融资相对票据周转融资的投资支出传导',
        'difference': delta, 'scope': {'assets': m['constraints']['assets'], 'holding_sessions': 20, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available',
        'first_falsifier': 'Insufficient target/native intervention or power, no after-cost information gain over fixed mix, or failure of original return/risk qualification.',
        'priority_reason': 'All62 monthly common-field changes and43 ETF carriers are ready before this frozen hypothesis; no new data request or payoff fit.',
        'memory_query': 'loan maturity; bill financing; credit composition', 'memory_application': delta})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'One investment-versus-bridge-credit hypothesis with deleted-information mix and unchanged risk/fee gates.',
        'next_action': 'Run target activity first, then only admitted native development accounts and original power checks.'})
    e = Experiment(item_id='A201-01', lane=m['lane'], round_number=ledger.handoff()['next_round'],
        mechanism='corporate-investment-versus-bill-financing',
        hypothesis='Corporate long-term financing relative to bill/short lending may contain investment information useful for an equity/bond mix beyond a fixed allocation at common forecast risk.',
        falsifier='Insufficient interventions or power, no incremental after-cost payoff, or greater realized risk; source composition may be seasonal or reflect refinancing.',
        formula='Latest three adjacent published monthly changes: L=sum corporate_long,S=sum corporate_short,B=sum corporate_bills; q=(L-B)/(abs(L)+abs(S)+abs(B)),zero denominator=>q0. Information p=(1+q)/2,control p=.5. Each raw target=.8*Base+.2*BaseGross*(p*510300.SH+(1-p)*511260.SH). Both scaled only down to min Cov63 risk of Base and both raw roles. Source/risk incomplete=>Base. Read source at first eligible date then ordinal%20==0; maintain score between checkpoints, recompute Base/risk daily. Available20:00 or later original release,formation23:59,T+1first-print.',
        formula_key='a201_corporate_investment_versus_bill_financing_v1',
        sources=('official_PBOC_loan_composition_release', 'fund_daily', 'fund_div', 'sourced_share_actions', 'official_trade_cal'),
        timing='Published original-source values and chronological cumulative differences only; formation23:59 Asia/Shanghai, fixed20-session source updates and next-session first tradable print.',
        universe='43 source-qualified ETF carriers; fixed20% equity/bond mix uses510300.SH and511260.SH.',
        comparison='Actual deployed daily Base and fixed half-equity half-bond deleted-information mix; common capital/cost/timing/forecast-risk cap.',
        historical_delta=delta, holding_sessions=20, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
    selection = {'history_refs': [history, ref(ROOT / 'artifacts/aer-history-v14/artifact_bundle.json')],
        'history_application': delta, 'mechanism_difference': e.formula,
        'data_availability': {'etf_ready_ref': ref(READY / 'artifact_bundle.json'), 'credit_ready_ref': ref(CREDIT / 'artifact_bundle.json'),
                             'observed_ref': ref(OBSERVED / 'artifact_bundle.json'), 'permission_ref': ref(READY / 'permission-receipts.json')},
        'matched_controls': 'Same20% sleeve with fixed p=.5; only the loan-composition allocation is removed. Common risk cap uses both vectors and does not guarantee equal realized risk.',
        'observations': '609 exposed development sessions; monthly source observations not multiplied by carrier count.',
        'active_risk_assumptions': 'Loan composition may reflect seasonality or policy/refinancing, not investment demand; common exante risk may not match realized risk.',
        'effect_threshold': .01, 'power_method': 'Original20-day blocks,alpha.05/4,1ppannual MDE,80%power.',
        'falsifier': e.falsifier, 'stop_condition': 'Any original target/native gate failure stops full returns; no resizing or retuning of observed candidate.'}
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'development',
        'window': {'start': '2021-07-01', 'end': '2023-12-29'},
        'expected': 'Investment-oriented financing might improve a stock/bond sleeve, but monthly sample size, seasonal lending and minimum fees can defeat the proposition.',
        'falsifier': e.falsifier, 'resources': {'seconds': 600., 'data_calls': 0, 'storage_bytes': 33554432},
        'memory_application': delta, 'experiment': e.to_dict(), 'candidate': providers['information'],
        'controls': {'fixed_mix': providers['fixed_mix']},
        'data_refs': [ref(CREDIT / 'artifact_bundle.json'), ref(READY / 'legacy-return-library.parquet'),
            ref(ROOT / 'docs/adaptive-etf-credit-investment-development.md'), ref(ROOT / 'tools/aer_development_evaluation.py'),
            ref(ROOT / 'tools/aer_a12_decomposition.py'), ref(ROOT / 'tools/closeout.py')],
        'selection_card': selection, 'diagnostic_code_ref': ref(__file__)}
    OUT.mkdir()
    write_json(OUT / 'budget-preservation.json', {'used_before': state['used'], 'used_after_revision': revised['used'],
        'budget_before': original['budget'], 'budget_after': m['budget'], 'allocation_before': original['plan_allocation'],
        'allocation_after': m['plan_allocation'], 'scientific_execution_and_old_state_unchanged': True})
    write_json(OUT / 'design.json', {'plan': plan, 'providers': providers, 'mandate': m})
    ledger.plan(plan)
    result, bundle, development, review = evaluate(ledger, ROOT, OUT, m, providers, plan, 'fixed_mix')
    write_json(ROOT / 'reports/aer-credit-investment-development.json', {'result': result, 'evidence_ref': bundle,
        'development_metrics': development, 'handoff': ledger.handoff(compact=True)})
    print(json.dumps({'result': result, 'development_metrics': development}, ensure_ascii=False))


if __name__ == '__main__':
    main()
