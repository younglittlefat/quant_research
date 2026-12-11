"""Map actual old account windows and diagnostic slices without conflating them."""
from pathlib import Path
import json
import math
import pandas as pd
from quant_research.adapters.storage import Snapshot, write_json, file_hash
from quant_research.adapters.market_inputs import load_fire_market

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'artifacts/round6-fire'
HISTORY = OUT/'history/originals/20260909_fire_iter39_seven_formal'


def main():
    snapshot = Snapshot('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3/fire')
    market = load_fire_market(snapshot)
    registry = json.loads((HISTORY/'artifact_paths__robustness_case_registry').read_text(encoding='utf-8'))
    prior = {}
    for entry in registry:
        identity = entry['identity']
        if identity['capital'] != 50000:
            continue
        start, end = (pd.Timestamp(identity[k]) for k in ('start', 'end'))
        days = market.calendar[(market.calendar >= start) & (market.calendar <= end)]
        key = str(days[0].date())+'__'+str(days[-1].date())
        row = prior.setdefault(key, {'start': str(days[0].date()), 'end': str(days[-1].date()),
                                    'origin': 'actual_old_independent_50000_account', 'old_cases': []})
        row['old_cases'].append(identity['case_id'])
    # F40 native study starts in 2022, independently audited in the original
    # native parity bundle and retained as the unfinished Round5 task window.
    prior.setdefault('2022-01-04__2025-12-31', {'start': '2022-01-04', 'end': '2025-12-31',
                     'origin': 'F40_and_native_parity_independent_50000_account', 'old_cases': ['fire_base_study_investment', 'fire_base_study_withdrawal']})
    # Old year/development/validation rows were slices, but the new user request
    # intentionally upgrades each listed period to an independent cash cohort.
    extra = [('2019-01-01', '2022-12-31', 'old_development_slice_new_independent_account'),
             ('2023-01-01', '2025-12-31', 'old_validation_slice_new_independent_account')]
    extra += [(f'{y}-01-01', f'{y}-12-31', 'old_calendar_slice_new_independent_account') for y in range(2019, 2026)]
    for start, end, kind in extra:
        days = market.calendar[(market.calendar >= start) & (market.calendar <= end)]
        key = str(days[0].date())+'__'+str(days[-1].date())
        prior.setdefault(key, {'start': str(days[0].date()), 'end': str(days[-1].date()), 'origin': kind, 'old_cases': []})
    rows = []
    for key, entry in sorted(prior.items()):
        rows.append({'cohort_id': key, **entry, 'initial_cash': 1000000,
                     'initial_positions': {}, 'input_status': 'native_market_covers_dates'})
    added = [{'cohort_id': 'extended_full_to_T', 'start': '2019-01-02', 'end': '2026-09-18'},
             {'cohort_id': '2026_ytd', 'start': '2026-01-01', 'end': '2026-09-18'}]
    added += [{'cohort_id': f'trailing_{years}y_to_T', 'start': f'{2026-years}-09-18', 'end': '2026-09-18'} for years in (1, 3, 5)]
    for row in added:
        row.update(initial_cash=1000000, initial_positions={}, input_status='2026_market_and_targets_pending',
                   origin='requested_new_period', boundary_rule='first verified trading session on/after start; final verified session on/before end')
    manifest = {'scope': 'all recovered 50k independent F39 accounts plus F40; old slices separately identified',
                'raw_registry_ref': {'path': str(HISTORY/'artifact_paths__robustness_case_registry'), 'sha256': file_hash(HISTORY/'artifact_paths__robustness_case_registry')},
                'source_identity': snapshot.identity, 'old_50000_registry_cases': sum(e['identity']['capital'] == 50000 for e in registry),
                'cohorts': rows+added, 'new_independent_cohorts': len(rows)+len(added),
                'scenarios': ['normal', 'cost2', 'delay2', 'withdrawal', 'withdrawal_cost2', 'withdrawal_delay2'],
                'cashflow': {'reserve_fraction': .08, 'annual_spending_fraction': .04, 'annual_inflation': .02},
                'ranking_frozen': False, 'formal_replay_started': False}
    write_json(OUT/'cohorts.json', manifest)
    capacities = []
    for row in rows:
        day = pd.Timestamp(row['start'])
        for code in ['511010.SH', '511260.SH']:
            quote = market.quote(day, code)
            affordable = math.floor(1000000/(quote['open']*1.001)/100)*100
            capacity = math.floor(quote['adv20']*.01/quote['open']/100)*100
            capacities.append({'cohort_id': row['cohort_id'], 'date': row['start'], 'code': code,
                               'open': quote['open'], 'adv20_cny': quote['adv20'],
                               'cash_affordable_shares': affordable, 'capacity_shares': capacity,
                               'all_cash_one_day_legal': capacity >= affordable,
                               'execution_block': market.execution_block(day, code, quote)})
    write_json(OUT/'treasury-capacity.json', {'scope': 'entry-session full funding; no return evaluation', 'rows': capacities,
                'decision': 'No capacity relaxation or silently delayed/partial treasury benchmark',
                'single_etf_full_matrix_feasible': any(all(r['all_cash_one_day_legal'] and not r['execution_block'] for r in capacities if r['code']==code) for code in ['511010.SH','511260.SH'])})
    print(json.dumps({'cohorts': len(rows)+len(added), 'existing_data': len(rows), 'new_data_pending': len(added),
                      'treasury_failures': {code: sum(not r['all_cash_one_day_legal'] or bool(r['execution_block']) for r in capacities if r['code']==code) for code in ['511010.SH','511260.SH']}}))


if __name__ == '__main__':
    main()
