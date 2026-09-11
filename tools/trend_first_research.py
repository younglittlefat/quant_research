"""Preregister one economic mechanism only after the completed source gate."""
from copy import deepcopy
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import run_trial
from quant_research.continuity.contracts import verify_ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-continuous-v1'
TRIAL = 'TREND-CROSSASSET-17'
DIRECTION = 'trend-crossasset-absolute-risk'
SYMBOLS = ['510300.SH', '159920.SZ', '513520.SH', '518880.SH', '159980.SZ', '159981.SZ', '159985.SZ']


def ref(path):
    return {'path': str(Path(path).resolve()), 'sha256': file_hash(path)}


def main():
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']; mandate = ledger.mandate(state)
    if TRIAL in state['trials']:
        raise RuntimeError('Trial is already registered; inspect handoff and do not duplicate it.')
    gate = read_json(verify_ref(mandate['data_admission_ref'], ROOT))
    assert gate['status'] == 'passed' and set(SYMBOLS) <= set(mandate['constraints']['assets'])
    history_names = ['published-trend-exact.json', 'search-defensive.json', 'search-momentum.json',
        '20260509_trend_risk_budget_defensive_sleeve_feasibility_after_refresh.json',
        '20260511_trend_technical_method_family_smoke.json',
        '20260802_trend_iter31_broad_cohort_absolute_utility_cash_aware_replacement-research_item_contracts.json']
    history_refs = [ref(OUT/'history'/name) for name in history_names]
    memory_application = ('Old fixed-pool momentum/volatility families, static defensive overlays and iter31 utility variants remain closed under their original controls. '
        'This is a scoped reopening of price-trend research with a different whole-account capital role: seven predefined equity/commodity exposures, 10000-CNY integer holdings and actual deployed Base. '
        'It is not a claim that momentum was newly discovered; no adjacent parameter search or automatic promotion from a weak Base.')
    mechanism = 'Slow absolute trend across economically different equity and commodity exposures with a fixed ex ante risk budget'
    difference = ('Replace the sector-family whole account with predefined China/Hong Kong/Japan equity, gold, nonferrous, energy-chemical and soybean-meal exposures. '
        'No fitted scores, no industry top-k contest, no static defensive sleeve added to the old Base; the same risk-sized no-trend portfolio directly falsifies the timing claim.')
    formula = ('Every 20 evaluation sessions at T close, on [510300,159920,513520,518880,159980,159981,159985], '
        'require 253 observed session prices and select P_T/P_T-252>1; a_i=(1/sigma63_i)/sum_selected(1/sigma63); '
        'b_i=.75*min(a_i,.25); w=b*min(1,.045/sqrt(252*b.T*Cov63(daily adjusted returns)*b)). '
        'No leverage; unallocated NAV stays cash. Actual integer lots, minimum500CNY rebalance except complete exit, min5CNY fee and next-open queue. '
        'No-trend control removes only positive252 gate, preserving history, risk sizing, universe and execution; cash control holds actual unremunerated cash.')
    observation = {'window': {'start': '2020-08-13', 'end': '2026-09-08'}, 'sessions': 1473,
        'sample_identity': 'fully exposed historical current-revision counterfactual; not OOS',
        'pre_design_gate_ref': mandate['data_admission_ref'],
        'capital_source_ref': mandate['capital_availability_ref'], 'outcomes_seen_at_registration': 0}
    card = {'history_refs': history_refs, 'history_application': memory_application, 'mechanism_difference': difference,
        'data_availability': 'Completed T15 50-instrument data transports, five native accounts and NAS restore; T16 fixed-provider admission. Selected seven are within the 48 capital-admitted ETFs. Tushare <=5000 required points, beneath8000; only actual daily prices/actions/limits/calendar.',
        'matched_controls': 'Actual deployed Base; same seven-asset no-trend risk-sized portfolio; executable cash. All normal/double-slip/T+2 full accounts, same sources/session/capital.',
        'observations': observation, 'active_risk_assumptions': '4.5% ex ante target, <=18.75% each target, <=75% gross; realized volatility and ES may exceed estimates and must pass the original Base gate.',
        'effect_threshold': .01, 'power_method': mandate['development_power_method'],
        'falsifier': 'Failure against no-trend or cash, greater realized risk, cost/delay failure or <80% precision at1pp prevents replacement qualification; return concentration and annual bad windows inspected.',
        'stop_condition': 'One frozen implementation and full controls; no parameter retuning after the outcome. Converge or document missing evidence, then require a different economic mechanism.'}
    provider = {'entrypoint': ref(ROOT/'tools/trend_crossasset_momentum.py'), 'function': 'prepare',
        'config': {**deepcopy(mandate['benchmarks']['deployed']['config']), 'mode': 'weights',
            'bridge_ref': ref(ROOT/'tools/trend_provider.py'), 'symbols': SYMBOLS, 'arm': 'trend'},
        'dependencies': [ref(ROOT/'tools/trend_provider.py'), mandate['benchmarks']['deployed']['config']['account_code_ref']]}
    controls = {}
    for name, arm in [('no_trend', 'no_trend'), ('cash', 'cash')]:
        controls[name] = deepcopy(provider); controls[name]['config']['arm'] = arm
    experiment = {'item_id': 'T43-CROSSASSET', 'lane': 'trend_following', 'round_number': 43,
        'mechanism': mechanism, 'hypothesis': 'Persistent distinct macro price trends can earn positive net returns within actual Base risk while a sparse small account controls churn.',
        'falsifier': card['falsifier'], 'formula': formula, 'formula_key': 'trend:crossasset_absolute252_whole_account_10k_v1',
        'sources': ['fund_daily', 'fund_adj', 'fund_div', 'etf_limit', 'fund_basic', 'trade_cal', 'archived issuer action proofs'],
        'timing': 'Observed T close at23:59 Asia/Shanghai; T+1 raw open09:30, stressT+2. Current-revision vintage remains unqualified.',
        'universe': 'Seven named macro equity and commodity ETFs; 253 observed prices; no prelisting fill; unaffordable bonds excluded.',
        'comparison': card['matched_controls'], 'historical_delta': difference, 'holding_sessions': 20,
        'minimum_effect': .01, 'max_volatility_increment': 0., 'max_drawdown_increment': 0., 'evidence_stage': 'exploratory'}
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'replay', 'stage': 'candidate_evaluation',
        'window': observation['window'], 'expected': experiment['hypothesis'], 'falsifier': card['falsifier'],
        'resources': {'seconds': 2400., 'data_calls': 0, 'storage_bytes': 268435456},
        'memory_application': memory_application, 'experiment': experiment, 'candidate': provider,
        'controls': controls, 'selection_card': card,
        'data_refs': [mandate['data_admission_ref'], mandate['capital_availability_ref'], ref(OUT/'provider-admission-latest.json')]}
    write_json(OUT/'first-economic-plan.json', plan)
    ledger.direction({'direction_id': DIRECTION, 'mechanism': mechanism, 'difference': difference,
        'scope': {'assets': SYMBOLS, 'holding_sessions': 20, 'max_gross': .75, 'tushare_points': 8000},
        'data_status': 'available', 'first_falsifier': card['falsifier'],
        'priority_reason': 'Source and integer-capital admission completed; directly test whether persistent macro trends add value beyond the same no-trend exposures.',
        'memory_query': 'momentum', 'memory_application': memory_application,
        'related_history_refs': history_refs, 'pre_design_admission_ref': mandate['data_admission_ref']})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'Completed pre-design readiness; one exact whole-account hypothesis and matched controls are frozen.',
        'next_action': 'Run the complete fixed historical candidate evaluation, then examine economic attribution and original power requirements.'})
    ledger.plan(plan)
    print('One economic mechanism preregistered on shared MySQL before outcome computation.', flush=True)
    result = run_trial(ledger, TRIAL, owner='trend-continuous')
    write_json(OUT/'first-economic-run-result.json', result)
    print('Candidate trial resolved; review central outcome and reflection.', flush=True)


if __name__ == '__main__':
    main()
