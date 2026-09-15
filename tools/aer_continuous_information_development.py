"""Register one A199 continuity-of-information development study."""
from copy import deepcopy
from pathlib import Path
import json

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate, ref

ROOT = Path(__file__).resolve().parents[1]
READY = ROOT/'artifacts/aer-ready-base-v3'
COMPONENTS = ROOT/'artifacts/aer-day-night-data-v1'
OUT = ROOT/'artifacts/aer-continuous-information-v1'
TRIAL = 'AER-CONTINUOUS-INFORMATION-41'
DIRECTION = 'continuous-information-return-signs'


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']; mandate = deepcopy(ledger.mandate(state))
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    assert read_json(COMPONENTS/'result.json')['candidate_design_allowed']
    assert read_json(READY/'result.json')['candidate_design_allowed']
    mandate['requirements_ref'] = ref(ROOT/'docs/adaptive-etf-continuous-information-development.md')
    ledger.revise({'mandate': mandate,
        'reason': 'Bind one exact return-sign continuity design to previously source-qualified economic returns; retain every criterion, budget, failure and exposure.',
        'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')})
    history = CentralStore().freeze_tree(ROOT/'artifacts/aer-history-v9')
    providers = {'deployed': deepcopy(mandate['benchmarks']['deployed'])}
    for role in ['information', 'magnitude']:
        p = deepcopy(providers['deployed'])
        p.update(entrypoint=ref(ROOT/'tools/aer_continuous_information_provider.py'),
            strategy_id='A199/continuous-information/'+role,
            dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        p['config'].update(role=role, risk_returns_ref=ref(READY/'legacy-return-library.parquet'),
            observed_ref=ref(COMPONENTS/'observed_components.parquet'))
        providers[role] = p
    delta = ('Tests positive/negative return-day frequency conditional on accumulated momentum, '
        'versus the same magnitude-only selection. It does not reopen the closed regression-quality '
        'formula or the A198 overnight/intraday agreement formula; both failures remain. '
        'Bounded lexical history misses do not prove novelty across all legacy attempts.')
    ledger.direction({'direction_id': DIRECTION,
        'mechanism': '有限注意力下连续小额信息的收益延续', 'difference': delta,
        'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 20, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available',
        'first_falsifier': 'Return signs add no same-risk allocation value beyond magnitude, or original activity and power gates fail.',
        'priority_reason': 'All actual numerical inputs and no-trade masks were admitted before choosing this formula.',
        'memory_query': 'information discreteness; momentum_quality', 'memory_application': delta})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'One frozen behavioral information proposition on source-qualified returns.',
        'next_action': 'Check actual target activity, then only permitted native development accounts and unchanged power gates.'})
    experiment = Experiment(item_id='A199-01', lane=mandate['lane'], round_number=ledger.handoff()['next_round'],
        mechanism='continuous-information-return-signs',
        hypothesis='A cumulative ETF trend built from more positive than negative days may persist better than an equally risk-scaled magnitude-only trend.',
        falsifier='No incremental information value after common risk and actual fees, or original activity, power, return/risk requirements fail.',
        formula='At first complete Cov63 sample and then ordinal%20==0: M=sum63(log1p(r))/std63(r); Q=max((count63(r>0)-count63(r<0))/63,0); information selects argmax strictly positive M*Q; magnitude control selects argmax strictly positive M; same63-day observation eligibility; daily common Cov63 risk cap=min(Base,raw_information,raw_control), no leverage and gross<=Base; otherwise cash.',
        formula_key='a199_return_sign_information_continuity_v1',
        sources=('fund_daily', 'fund_div', 'sourced_share_actions', 'official_trade_cal'),
        timing='Observed formation close by23:59 Asia/Shanghai, fixed20-session selection, daily causal risk cap, next-session first tradable print.',
        universe='43 carriers fixed by source admission before design; initial or valuation-only observation windows are excluded.',
        comparison='Actual deployed daily Base and magnitude-only same-universe/cost/frequency/common-risk control at5/20bps.',
        historical_delta=delta, holding_sessions=20, minimum_effect=.01,
        max_volatility_increment=0., max_drawdown_increment=0.)
    selection = {'history_refs': [history], 'history_application': delta,
        'mechanism_difference': experiment.formula,
        'data_availability': {'ready_ref': ref(READY/'artifact_bundle.json'),
            'observation_ref': ref(COMPONENTS/'artifact_bundle.json'),
            'permission_ref': ref(READY/'permission-receipts.json')},
        'matched_controls': 'Remove only return-sign frequency; all source eligibility, selection dates, actual execution and common downward risk cap are identical.',
        'observations': '609 exposed development sessions; target upper bound first, then actual changed fills and active days.',
        'active_risk_assumptions': 'Forecast covariance equality is not realized-risk equality. If either raw selection is cash both are cash; no retuning to create events.',
        'effect_threshold': .01, 'power_method': 'Original nonoverlapping20-day blocks,alpha.05/4,80%power for1pp annual MDE.',
        'falsifier': experiment.falsifier,
        'stop_condition': 'Below12 target interventions stops native accounts; any original native gate failure stops all full candidate returns.'}
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'development',
        'window': {'start': '2021-07-01', 'end': '2023-12-29'},
        'expected': 'Sign frequency can select a different carrier, but common risk, fees, information dilution across ETF holdings or estimation noise may eliminate the advantage.',
        'falsifier': experiment.falsifier,
        'resources': {'seconds': 600., 'data_calls': 0, 'storage_bytes': 33554432},
        'memory_application': delta, 'experiment': experiment.to_dict(),
        'candidate': providers['information'], 'controls': {'magnitude': providers['magnitude']},
        'data_refs': [ref(COMPONENTS/'artifact_bundle.json'), ref(READY/'legacy-return-library.parquet'),
            ref(ROOT/'docs/adaptive-etf-continuous-information-development.md'),
            ref(ROOT/'tools/aer_development_evaluation.py'), ref(ROOT/'tools/aer_a12_decomposition.py'), ref(ROOT/'tools/closeout.py')],
        'selection_card': selection, 'diagnostic_code_ref': ref(__file__)}
    OUT.mkdir(); write_json(OUT/'design.json', {'plan': plan, 'providers': providers, 'mandate': mandate})
    ledger.plan(plan)
    result, bundle, development, review = evaluate(ledger, ROOT, OUT, mandate, providers, plan, 'magnitude')
    write_json(ROOT/'reports/aer-continuous-information-v1.json', {'result': result, 'evidence_ref': bundle,
        'development_metrics': development, 'handoff': ledger.handoff(compact=True)})
    print(json.dumps({'result': result, 'development_metrics': development, 'review': review}, ensure_ascii=True))


if __name__ == '__main__':
    main()
