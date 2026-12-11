"""Freeze AER233 mechanisms and controls before candidate target or return inspection."""
from copy import deepcopy
from pathlib import Path
import json
import sys

ROOT = Path.cwd().resolve()
RUN = 'research-159ec417706143a3af219664fa9a9c41'
LANE = 'adaptive_etf_rotation'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
CODE = ROOT / 'tools/research' / RUN
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(CODE))
from quant_research.adapters.storage import read_json, write_json
from quant_research.adapters.admission import assess_feasibility
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.core.experiment import Experiment
from provider import CODES, REQUIRED

ref = session.reference
WINDOW = {'start': '2021-07-01', 'end': '2023-12-29'}
COMMON = (
    '609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. '
    'Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. '
    'Candidate/control use the same Base gross target each formation and independently apply '
    'the down-only trailing 63-session covariance cap over all 44 original assets. '
    'No up-scaling or ex-post matching of cash, realised volatility or fees. '
    'T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; '
    'T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. '
    'All 44 return-library columns must be finite in the actual 63-session risk window, '
    'with all five selected source carriers and active Base instruments observed; otherwise Base fallback. '
    'For item04, retained raw_amount is ETF secondary-market trading value (thousand CNY), '
    'not constituent volume, fund inflow or size-segment capital transfer; available at T close. Item05 raw open/pre-close and close/open are original quote-shape proxies, not independently adjusted overnight total returns; corporate-action adjustment, news and flow are not inferred. '
    'Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at '
    '80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. '
    'event_blocks_v2 target counts are distinct from fills and independent power. '
    'Descriptive nine-account comparison continues after scientific gate failure if legal and '
    'implementable. No outcome-driven parameter or carrier scan; five different full '
    'comparisons with all backtested attempts economically reviewed are the minimum stop. '
    'The 609-day historical window was previously exposed and is development, not independent OOS.'
)
SEARCH_INDEX = {'style_risk_budget': 1, 'downside_gold_reserve': 2,
                'regional_spillover': 3, 'liquidity_drought': 4,
                'failed_open_gap': 5}

def freeze():
    assert not (ART / 'frozen-designs.json').exists()
    source = read_json(ART / 'source-check.json')
    selected = read_json(ART / 'selected-sources.json')
    identity = read_json(ART / 'carrier-identity.json')
    amount = read_json(ART / 'turnover-amount-source.json')
    gap = read_json(ART / 'gap-source.json')
    inventory = read_json(ART / 'source-inventory.json')
    history = read_json(ART / 'history-readback.json')
    definitions = read_json(CODE / 'design-definitions.json')
    assert len(definitions) == 5 and len({d['kind'] for d in definitions}) == 5
    assert source['candidate_returns_computed'] is False and source['window_sessions'] == 609
    assert set(CODES) == set(selected['rows']) == set(identity['rows'])
    assert all(source['selected_return_missing'][c] == 0 for c in CODES)
    assert all(inventory['rows'][c]['eligible'] == 609 and
               selected['rows'][c]['quote_rows'] == 609 for c in CODES)
    assert set(amount['rows']) == {'159919.SZ'} and gap['rows'] == 609
    assert all(v['missing'] == v['nonpositive'] == 0 for v in amount['rows'].values())
    ledger = MySQLResearchLedger(LANE, workspace=ROOT)
    REPORT.joinpath('receipts').mkdir(parents=True, exist_ok=True)
    with session.session_scope(ledger) as timer, timer.stage('candidate_design'):
        ledger.preflight()
        state = ledger.status()['state']
        mandate = ledger.mandate(state)
        assert mandate['criteria']['activity_definition'] == 'event_blocks_v2'
        assert mandate['execution']['initial_cash'] == 50000
        rows = []
        for i, definition in enumerate(definitions, 1):
            item = f'AER233-{i:02d}'
            folder = REPORT / 'candidates' / item
            folder.mkdir(parents=True, exist_ok=True)
            matching = [row['restored'] for row in history['rows']
                        if any('__candidates__' + old + '__' in row['name']
                               for old in definition['history_items'])]
            assert matching, definition['kind']
            history_refs = [ref(ART / 'history-readback.json'),
                            ref(ART / f"search-{SEARCH_INDEX[definition['kind']]:02d}.json"),
                            *matching]
            text = ('# ' + definition['name'] + '：收益前冻结计划\n\n' +
                    definition['hypothesis'] + '\n\n' + definition['formula'] +
                    '\n\n历史应用：' + definition['history'] +
                    '\n\n可推翻结果：' + definition['falsifier'] +
                    '\n\n' + COMMON + '\n')
            (folder / 'plan.md').write_text(text, encoding='utf-8')
            feasibility = assess_feasibility({
                'parent_mechanism': definition['kind'], 'history_refs': history_refs,
                'source_status': 'available',
                'coverage': '565 retained market source members checked by SHA; five selected ETF return/quote/identity rows full across 609 exposed sessions. Item04 CN raw_amount series full and positive; item05 original open/close/pre-close quotes all positive.',
                'publication_frequency': 'Retained daily formation-close ETF prices/amounts; 609 source dates are not independent economic events.',
                'effective_events': None,
                'effective_events_unit': 'unknown until return-blind event_blocks_v2 target probe; source dates only establish coverage',
                'vintage_status': 'conditional', 'question': definition['hypothesis'],
                'decision': 'bounded_probe',
                'reason': 'Actual lookback, decimal returns, raw CNY/share quotes, etf_basic identity and eligibility checked. Item04 raw_amount thousand CNY/positive 40-session window and item05 original quote shape checked. First-vintage PIT and exact opening depth unproven.',
                'next_step': 'Count substantive target events and first-positive lots before legal descriptive comparison.'
            }, workspace=ROOT)
            card = {
                'classification': 'variant' if definition['allocation'] == 'historical_improvement' else 'new', 'research_allocation': definition['allocation'],
                'parent_mechanism': definition['kind'],
                'mechanism_difference': definition['formula'],
                'history_application': definition['history'], 'history_refs': history_refs,
                'data_availability': {'source_ref': ref(ART / 'source-check.json'),
                                      'selected_ref': ref(ART / 'selected-sources.json'),
                                      'identity_ref': ref(ART / 'carrier-identity.json'),
                                      'amount_ref': ref(ART / 'turnover-amount-source.json'),
                                      'gap_ref': ref(ART / 'gap-source.json')},
                'observations': '609 exposed sessions; target changes, fills, active days and power remain distinct.',
                'matched_controls': definition['formula'] +
                    ' Actual daily deployed Base and the frozen matched role in all three native scenarios.',
                'active_risk_assumptions': 'Each role independently capped by actual Base trailing-63 predicted 44-asset covariance variance; realised cash, exposure and risk remain unmatched and limit causal attribution.',
                'effect_threshold': .01,
                'power_method': 'Original 1pp/80% planning power; event_blocks_v2 fixed 20-session blocks and >=20 accepted-event separation; target count is not statistical power.',
                'falsifier': definition['falsifier'],
                'stop_condition': 'No neighbouring parameter scan after returns; complete five comparisons and all attempt reviews or retain actual blocker.'
            }
            providers = {'deployed': deepcopy(mandate['benchmarks']['deployed'])}
            for role in ('information', 'matched'):
                provider = deepcopy(providers['deployed'])
                provider.update(entrypoint=ref(CODE / 'provider.py'),
                                dependencies=[ref(ROOT / 'src/quant_research/lanes/aer_actual.py')],
                                strategy_id='AER233/' + definition['kind'] + '/' + role)
                provider['config'].update(kind=definition['kind'], role=role,
                    risk_returns_ref=source['returns'], observed_ref=source['observed'],
                    turnover_amount_ref=amount['panel_ref'], gap_quotes_ref=gap['quote_ref'])
                providers[role] = provider
            experiment = Experiment(
                item_id=item, lane=LANE, round_number=233, mechanism=definition['name'],
                hypothesis=definition['hypothesis'], falsifier=definition['falsifier'],
                formula=definition['formula'] + ' ' + COMMON,
                formula_key='aer233_' + definition['kind'] + '_same_risk_v1',
                sources=('retained fund_daily and corporate actions', 'official trade calendar',
                         'retained etf_basic identity', 'item04 raw secondary ETF amount', 'item05 original ETF quote shape'),
                timing='Asia/Shanghai 23:59 formation; observed closing prefix only; T+1 first print; retrospective current-vintage data.',
                universe='Actual 44-carrier Base plus five selected already admitted family carriers; no permission expansion.',
                comparison=COMMON, historical_delta=definition['history'], holding_sessions=1,
                minimum_effect=.01, max_volatility_increment=0.,
                max_drawdown_increment=0.).to_dict()
            trial_id = 'AER233-' + definition['kind'].upper() + '-DEVELOPMENT'
            direction_id = 'aer233-' + definition['kind'] + '-same-risk'
            plan = {
                'trial_id': trial_id, 'direction_id': direction_id,
                'round_key': 'task:' + RUN, 'kind': 'diagnostic', 'stage': 'development',
                'comparison_protocol': 'descriptive_comparison_v1', 'window': WINDOW,
                'expected': definition['hypothesis'], 'falsifier': definition['falsifier'],
                'resources': {'seconds': 1200., 'data_calls': 0, 'storage_bytes': 402653184},
                'memory_application': definition['history'], 'feasibility': feasibility,
                'selection_card': card, 'experiment': experiment,
                'candidate': providers['information'], 'controls': {'matched': providers['matched']},
                'required_instruments': {role: list(REQUIRED[definition['kind']][role])
                                         for role in ('information', 'matched')},
                'data_refs': [ref(folder / 'plan.md'), *history_refs,
                    ref(ART / 'source-check.json'), ref(ART / 'selected-sources.json'),
                    ref(ART / 'carrier-identity.json'), ref(ART / 'turnover-amount-source.json'),
                    ref(ART / 'gap-source.json'),
                    ref(CODE / 'provider.py'), ref(ROOT / 'tools/aer_development_evaluation.py'),
                    ref(ROOT / 'tools/aer_a12_decomposition.py'), ref(ROOT / 'tools/closeout.py')],
                'diagnostic_code_ref': ref(Path(__file__)),
                'diagnostic_question': definition['hypothesis']
            }
            direction = {
                'direction_id': direction_id, 'mechanism': definition['hypothesis'],
                'difference': definition['formula'],
                'classification': 'variant' if definition['allocation'] == 'historical_improvement' else 'new',
                'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 1,
                          'max_gross': 1., 'tushare_points': 8000},
                'data_status': 'available', 'first_falsifier': definition['falsifier'],
                'priority_reason': 'History and economic control fixed before target/returns; selected source panel checked.',
                'memory_query': definition['kind'], 'memory_application': definition['history'],
                'history_refs': history_refs, 'feasibility': feasibility
            }
            output = ART / 'candidates' / item
            output.mkdir(parents=True, exist_ok=True)
            write_json(output / 'probe-plan.json', plan)
            write_json(output / 'direction-input.json', direction)
            write_json(output / 'providers.json', providers)
            rows.append({'item_id': item, **definition, 'trial_id': trial_id,
                         'probe_plan_ref': ref(output / 'probe-plan.json')})
        write_json(ART / 'frozen-designs.json', {
            'definitions': rows, 'common': COMMON, 'window': WINDOW,
            'target_or_return_inspected_before_freeze': False,
            'criteria_activity_definition': mandate['criteria']['activity_definition'],
            'evaluator_refs': [ref(ROOT / 'tools/aer_development_evaluation.py'),
                               ref(ROOT / 'tools/aer_a12_decomposition.py')]})
        (REPORT / 'plan.md').write_text('# AER233：五项收益前冻结机制\n\n' + COMMON +
            '\n\n' + '\n\n'.join('## ' + d['name'] + '\n\n' + d['hypothesis'] +
                                '\n\n' + d['formula'] + '\n\n' + d['history']
                                for d in definitions) + '\n', encoding='utf-8')
        print(json.dumps({'frozen': len(rows), 'ref': ref(ART / 'frozen-designs.json')},
                         ensure_ascii=False))


if __name__ == '__main__':
    freeze()