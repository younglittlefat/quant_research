"""Register exactly one A198 day/night concordance development study."""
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
OUT = ROOT/'artifacts/aer-day-night-development-v1'
TRIAL = 'AER-DAY-NIGHT-32'
DIRECTION = 'day-night-trend-concordance'


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']; mandate = deepcopy(ledger.mandate(state))
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    assert read_json(COMPONENTS/'result.json')['candidate_design_allowed']
    mandate['requirements_ref'] = ref(ROOT/'docs/adaptive-etf-day-night-development.md')
    ledger.revise({'mandate': mandate,
        'reason': 'Bind the next exact design after component source audit; retain all criteria, history, budgets, exposures and confirmations.',
        'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')})
    history = CentralStore().freeze_tree(ROOT/'artifacts/aer-history-v3')
    OUT.mkdir(); write_json(OUT/'history-ref.json', history)
    providers = {'deployed': deepcopy(mandate['benchmarks']['deployed'])}
    for role in ['information', 'total_trend']:
        p = deepcopy(providers['deployed'])
        p.update(entrypoint=ref(ROOT/'tools/aer_day_night_provider.py'), strategy_id='A198/day-night-concordance/'+role,
            dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        p['config'].update(role=role, risk_returns_ref=ref(READY/'legacy-return-library.parquet'),
            day_returns_ref=ref(COMPONENTS/'day_log_return.parquet'),
            night_returns_ref=ref(COMPONENTS/'night_log_return.parquet'))
        providers[role] = p
    ledger.direction({'direction_id': DIRECTION,
        'mechanism': '全天持有收益中日内与隔夜趋势的一致性',
        'difference': 'Tests the weaker of two return components versus their total trend at a common actual-Base risk cap. Unlike iter88 gap/range/NAV thresholds and iter105-107 fill-speed rules, this changes the selected carrier using persistent component agreement. It is a conditional return-pattern hypothesis, not a claim that momentum is historically new.',
        'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 20, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available',
        'first_falsifier': 'No original target/fill/power sufficiency; no advantage over total-return control; fees or missed returns outweigh temporal agreement.',
        'priority_reason': 'Actual source-qualified day/night components are ready before formula selection, with explicit no-trade exclusions and no new source promises.',
        'memory_query': 'intraday',
        'memory_application': 'Retain iter88 failed same-risk upgrade, iter105-107 final no-dry-run verdict, old trend/volatility failures and A197 zero opportunity. Academic component momentum can reverse in the other period; do not simulate an unavailable intraday holding strategy.'})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'One fully specified data-ready economic proposition with a total-trend control.',
        'next_action': 'Check frozen target interventions before native development accounts and the original four power contrasts.'})
    experiment = Experiment(item_id='A198-01', lane=mandate['lane'], round_number=ledger.handoff()['next_round'],
        mechanism='day-night-trend-concordance',
        hypothesis='ETF trends shared by overnight and intraday economic components may persist in daily holdings better than an equally scaled total-return trend.',
        falsifier='Component concordance has no incremental allocation value at common risk, or original activity, fill, 1pp/80% power or return/risk criteria fail.',
        formula='Every20sessions select argmax positive min(mean63(log(close/open)),mean63(log1p(economic_return)-log(close/open)))/std63(economic_return); control uses average of the two means; eligibility requires both complete components; daily common downward Cov63 cap<=Base and both raw portfolios; same Base gross ceiling; cash when nonpositive.',
        formula_key='a198_day_night_concordance_maximin_v1',
        sources=('fund_daily', 'fund_div', 'sourced_share_actions', 'official_trade_cal'),
        timing='Formation close observed by23:59 Asia/Shanghai; fixed20-session selection, daily prior-only risk cap; T+1 first print and real integer fills.',
        universe='43 source-ready carriers fixed before formula; initial or valuation-only component windows are excluded deterministically.',
        comparison='Actual daily deployed Base and total-trend matched-risk control; information contrast at5/20bps in development.',
        historical_delta='Persistent weaker-component allocation differs from legacy one-day execution OHLC gates; all history remains exposed and all old failures retained.',
        holding_sessions=20, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
    selection = {'history_refs': [history], 'history_application': experiment.historical_delta,
        'mechanism_difference': experiment.formula,
        'data_availability': {'ready_ref': ref(COMPONENTS/'artifact_bundle.json'),
                              'permission_ref': ref(READY/'permission-receipts.json'),
                              'eligibility_rule': read_json(COMPONENTS/'result.json')['eligibility_rule_before_design']},
        'matched_controls': 'Identical universe, formation dates, eligibility and cost; total trend removes component imbalance; both are downward capped to the minimum actual-covariance risk and Base.',
        'observations': '609 exposed development sessions; target intervention ceiling inspected before accounts; native changed fills still required.',
        'active_risk_assumptions': 'Common forecast volatility does not ensure equal realized risk. The total-trend control shares cash when information raw risk is zero; superiority must come from carrier choice, not extra risk or a standalone intraday leg.',
        'effect_threshold': .01, 'power_method': 'Unchanged effectiveness() nonoverlapping20-day blocks,alpha.05/4,80%power at1pp annual MDE.',
        'falsifier': experiment.falsifier,
        'stop_condition': 'Target interventions<12 stops before native accounts; any original native development gate failure stops all full candidate return computation.'}
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'development',
        'window': {'start': '2021-07-01', 'end': '2023-12-29'},
        'expected': 'Carrier choice may differ from total trend, but shared cash and the daily Base risk cap can eliminate sufficient interventions; component agreement may not survive fees or whole-day holding.',
        'falsifier': experiment.falsifier,
        'resources': {'seconds': 600., 'data_calls': 0, 'storage_bytes': 33554432},
        'memory_application': selection['history_application'], 'experiment': experiment.to_dict(),
        'candidate': providers['information'], 'controls': {'total_trend': providers['total_trend']},
        'data_refs': [ref(COMPONENTS/'artifact_bundle.json'), ref(READY/'legacy-return-library.parquet'),
            ref(ROOT/'docs/adaptive-etf-day-night-development.md'), ref(ROOT/'tools/aer_development_evaluation.py'),
            ref(ROOT/'tools/aer_a12_decomposition.py'), ref(ROOT/'tools/closeout.py')],
        'selection_card': selection, 'diagnostic_code_ref': ref(Path(__file__))}
    write_json(OUT/'design.json', {'plan': plan, 'providers': providers, 'mandate': mandate})
    ledger.plan(plan)
    result, bundle, development, review = evaluate(ledger, ROOT, OUT, mandate, providers, plan, 'total_trend')
    write_json(ROOT/'reports/aer-day-night-development-v1.json', {'result': result, 'evidence_ref': bundle,
        'development_metrics': development, 'handoff': ledger.handoff(compact=True)})
    print(json.dumps({'result': result, 'development_metrics': development, 'review': review}, ensure_ascii=True))


if __name__ == '__main__':
    main()
