"""Freeze five AER245 plans and provider identities before candidate targets/returns."""
from copy import deepcopy
from pathlib import Path
import json
import sys

ROOT = Path.cwd().resolve()
RUN = 'research-82363f2af56c47d2acab6975598d0ac5'
LANE = 'adaptive_etf_rotation'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
CODE = ROOT / 'tools/research' / RUN
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(CODE))

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.adapters.admission import assess_feasibility
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.core.experiment import Experiment
from provider import REQUIRED, SOURCE_CODES

ref = session.reference
WINDOW = {'start': '2021-07-01', 'end': '2023-12-29'}
COMMON = (
    '609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. '
    'Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. '
    'All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; '
    'candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. '
    'Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, '
    '100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. '
    '20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. '
    'Thirteen direct mechanism/source carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, '
    'full-609 source carriers were prechecked, and full44 covariance columns remain required. '
    'Retained current-vintage source is not first-publication PIT certification or exact opening depth. '
    'Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, '
    'net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. '
    'Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. '
    'Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. '
    'Five different complete candidates and economic review of every backtested attempt are the minimum delivery. '
    'The 609 days are fully exposed development evidence, never independent OOS.'
)
PARENT = {}

def freeze():
    assert not (ART / 'frozen-designs.json').exists()
    source = read_json(ART / 'source-audit.json')
    history = read_json(ART / 'history-readback-v2.json')
    definitions = read_json(CODE / 'design-definitions.json')
    assert len(definitions) == 6 and len({d['candidate_kind'] for d in definitions}) == 5
    assert source['candidate_targets_or_returns_computed'] is False
    assert (source['sessions'],source['return_library_columns'],source['assets_with_quote_rows']) == (609,44,36)
    assert set().union(*(set(x) for x in SOURCE_CODES.values())).issubset(source['prechecked_codes'])
    assert history['previous_completed']=='research-dbb40c97f2bd47c9bcc902bb4f8ed928'
    assert len(history['central_searches'])>=7
    ledger = MySQLResearchLedger(LANE, workspace=ROOT)
    REPORT.joinpath('receipts').mkdir(parents=True, exist_ok=True)
    with session.session_scope(ledger) as timer, timer.stage('candidate_design'):
        ledger.preflight()
        state = ledger.status()['state']
        mandate = ledger.mandate(state)
        assert mandate['criteria']['activity_definition'] == 'event_blocks_v2'
        assert mandate['execution']['initial_cash'] == 50000 and len(mandate['constraints']['assets']) == 44
        rows = []
        for i, d in enumerate(definitions, 1):
            item = 'AER245-%02d' % i if i<=5 else 'AER245-05-FIXED'
            folder = REPORT / 'candidates' / item
            folder.mkdir(parents=True, exist_ok=True)
            historical = [x['git_ref'] for x in [*history['originals'],*history['supplement']] if x['item'] in d['history_items']]
            assert len(historical) >= 1, d['kind']
            search = [x['raw_ref'] for x in history['central_searches'] if x['query'] == d['search_query']]
            assert len(search) == 1
            history_refs = [ref(ART / 'history-readback-v2.json'), *search, *historical]
            if d['kind'] == 'overnight_gap_equity_budget':
                history_refs.extend([ref(ART / 'i105-document.json'), ref(ART / 'd12-document.json')])
            plan_md = ('# ' + d['name'] + '：收益前冻结计划\n\n' + d['hypothesis'] +
                       '\n\n公式及必要控制：' + d['formula'] + '\n\n历史原文应用：' + d['history'] +
                       '\n\n可证伪与边界：' + d['falsifier'] + '\n\n' + COMMON + '\n')
            (folder / 'plan.md').write_text(plan_md, encoding='utf-8', newline='\n')
            feasibility = assess_feasibility({
                'parent_mechanism': d['kind'], 'history_refs': history_refs,
                'source_status': 'available',
                'coverage': '609 exposed source dates, 44 return columns, 36 with quotes, independently prechecked, with13 actually used by these five frozen rules. All selected carrier returns/quotes/etf_basic identities and 100-share lot extrema checked by SHA from NAS; full44 covariance risk is preserved.',
                'publication_frequency': 'Retained daily total return, raw ETF quotes and trading amount at formation close; source dates are not independent economic events.',
                'effective_events': None,
                'effective_events_unit': 'unknown until return-blind target event_blocks_v2 check; 609 source dates do not equal economic events',
                'vintage_status': 'conditional', 'question': d['hypothesis'],
                'decision': 'bounded_probe',
                'reason': 'Actual 63-session lookback, decimal returns, CNY/share quotes, identities and CNY50000/100-share envelope checked. First-vintage PIT and exact opening depth unproven.',
                'next_step': 'Check target difference, first-positive lot and necessary role participation without returns.'
            }, workspace=ROOT)
            card = {
                'classification': d['classification'],
                'research_allocation': d['allocation'], 'parent_mechanism': d['kind'],
                'mechanism_difference': d['formula'], 'history_application': d['history'],
                'history_refs': history_refs,
                'data_availability': {'source_ref': ref(ART / 'source-audit.json'),
                                      'returns_ref': source['returns_ref'], 'observed_ref': source['observed_ref'],
                                      'quote_ref': source['quote_ref'], 'identity_ref': source['identity_ref']},
                'observations': '609 exposed sessions; target, effective fills, active returns and power differ.',
                'matched_controls': d['formula'] + ' Actual deployed 44-carrier Base in every native scenario.',
                'active_risk_assumptions': 'Each target independently capped at actual Base trailing-63 44-asset predicted variance. Cash, realized exposures and fees are not subsequently equalized.',
                'effect_threshold': .01,
                'power_method': 'Original 1pp/80% planning power; event_blocks_v2 uses fixed20-session blocks and >=20 accepted-event separation.',
                'falsifier': d['falsifier'],
                'stop_condition': 'Complete all5 comparisons and each backtested attempt review; no parameter sweep after returns.'
            }
            providers = {'deployed': deepcopy(mandate['benchmarks']['deployed'])}
            required = {}
            for role in ('information', 'matched'):
                p = deepcopy(providers['deployed'])
                old = d['kind'] in PARENT and role == 'matched'
                p.update(entrypoint=ref(history[PARENT[d['kind']]['provider']]['path'] if old else CODE / 'provider.py'),
                         dependencies=[ref(ROOT / 'src/quant_research/lanes/aer_actual.py'),history['frozen_AER240_provider']],
                         strategy_id='AER245/' + (d['candidate_kind'] if role=='information' else d['control_kind']) + '/' + role)
                p['config'].update(kind=d['candidate_kind'] if role=='information' else d['control_kind'],
                                   role='information' if old else role,
                                   risk_returns_ref=source['returns_ref'], observed_ref=source['observed_ref'],
                                   quote_ref=source['quote_ref'])
                providers[role] = p
                required[role] = PARENT[d['kind']]['required'] if old else REQUIRED[d['kind']][role]
            experiment = Experiment(
                item_id=item, lane=LANE, round_number=245, mechanism=d['name'],
                hypothesis=d['hypothesis'], falsifier=d['falsifier'],
                formula=d['formula'] + ' ' + COMMON,
                formula_key='aer245_' + d['formula_kind'] + '_frozen_v1',
                sources=('retained fund_daily and corporate actions', 'official trade calendar',
                         'retained etf_basic identity', 'retained ETF raw quote/amount'),
                timing='Asia/Shanghai 23:59 formation; retained T-close prefix; T+1/T+2 raw open; current-vintage historical.',
                universe='Actual 44-return-column Base and 8 used source-qualified ETF carriers; 36 quoted and 14 prechecked have distinct counts.',
                comparison=COMMON, historical_delta=d['history'], holding_sessions=1,
                minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.).to_dict()
            trial_id = 'AER245-' + d['kind'].upper() + '-DEVELOPMENT'
            direction_id = 'aer245-' + d['kind'] + '-same-risk'
            plan = {
                'trial_id': trial_id, 'direction_id': direction_id,
                'round_key': 'task:' + RUN, 'kind': 'diagnostic', 'stage': 'development',
                'comparison_protocol': 'descriptive_comparison_v1', 'window': WINDOW,
                'expected': d['hypothesis'], 'falsifier': d['falsifier'],
                'resources': {'seconds': 1200., 'data_calls': 0, 'storage_bytes': 402653184},
                'memory_application': d['history']+' v1 SHA e065ee44d0c7e50f2349afe00785e1dea530605483ee6ba81387e3a6da700945; alpha-grid abandoned, same-fit residual sum corrected; father approved v2 before targets/returns; N/M/R follow central distinct-candidate receipts, additional control does not add N.', 'feasibility': feasibility,
                'selection_card': card, 'experiment': experiment,
                'candidate': providers['information'], 'controls': {'matched': providers['matched']},
                'required_instruments': {role: list(required[role]) for role in ('information', 'matched')},
                'data_refs': [ref(folder / 'plan.md'), ref(REPORT/'plan-draft-v1.md'), ref(REPORT/'plan-draft-v2.md'), *history_refs,
                              ref(ART / 'source-audit.json'), ref(ART / 'contract.json'),
                              ref(ART / 'history-readback-v2.json'),
                              ref(CODE / 'provider.py'), ref(ROOT / 'tools/aer_development_evaluation.py'),
                              ref(ROOT / 'tools/aer_a12_decomposition.py'), ref(ROOT / 'tools/closeout.py')],
                'diagnostic_code_ref': ref(Path(__file__)), 'diagnostic_question': d['hypothesis']
            }
            if d['kind'] in PARENT:
                plan['data_refs'].append(ref(history[PARENT[d['kind']]['provider']]['path']))
            direction = {
                'direction_id': direction_id, 'mechanism': d['hypothesis'],
                'difference': d['formula'], 'classification': card['classification'],
                'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 1,
                          'max_gross': 1., 'tushare_points': 8000},
                'data_status': 'available', 'first_falsifier': d['falsifier'],
                'priority_reason': 'Distinct economic mechanism, exact old originals and return-blind source feasibility fixed before target or return inspection.',
                'memory_query': d['search_query'], 'memory_application': d['history']+' v1 SHA e065ee44d0c7e50f2349afe00785e1dea530605483ee6ba81387e3a6da700945; alpha-grid abandoned, same-fit residual sum corrected; father approved v2 before targets/returns; N/M/R follow central distinct-candidate receipts, additional control does not add N.',
                'history_refs': history_refs, 'feasibility': feasibility
            }
            output = ART / 'candidates' / item
            output.mkdir(parents=True, exist_ok=True)
            write_json(output / 'probe-plan.json', plan)
            write_json(output / 'direction-input.json', direction)
            write_json(output / 'providers.json', providers)
            rows.append({'item_id': item, **d, 'trial_id': trial_id,
                         'probe_plan_ref': ref(output / 'probe-plan.json')})
        write_json(ART / 'frozen-designs.json', {
            'definitions': rows, 'common': COMMON, 'window': WINDOW,
            'target_or_return_inspected_before_freeze': False,
            'source_ref': ref(ART / 'source-audit.json'),
            'history_ref': ref(ART / 'history-readback-v2.json'),
            'criteria_activity_definition': mandate['criteria']['activity_definition'],
            'evaluator_refs': [ref(ROOT / 'tools/aer_development_evaluation.py'),
                               ref(ROOT / 'tools/aer_a12_decomposition.py')]})
        (REPORT / 'plan.md').write_text('# AER245：五项收益前冻结机制\n\n' + COMMON +
            '\n\n' + '\n\n'.join('## ' + d['name'] + '\n\n' + d['hypothesis'] +
                                   '\n\n' + d['formula'] + '\n\n历史应用：' + d['history']
                                   for d in definitions) + '\n', encoding='utf-8', newline='\n')
        print(json.dumps({'frozen': len(rows), 'ref': ref(ART / 'frozen-designs.json')}, ensure_ascii=False))


if __name__ == '__main__':
    freeze()

