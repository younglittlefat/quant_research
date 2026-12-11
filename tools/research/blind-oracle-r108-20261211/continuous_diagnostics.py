"""Compute R108 continuous-account C1–C10 using verified books and explicit evidence gaps."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time

import pandas as pd

from review_accounts import clean, read_source
from ops.backtest_service.admit_research_orders import store_for
from ops.backtest_service.service_client import ServiceClient
from quant_research.adapters.readback import FrozenReadback
from quant_research.core.evaluation import metrics
from quant_research.core.lookahead_diagnostics import (
    c1_trigger_census, run_round_lookahead_diagnostics, select_critical_loeo_events,
    summarize_c1_to_c10,
)
from quant_research.core.live_selection import nomination_decision_v2
from quant_research_backtest_service.admission import archive_approved_bytes
from quant_research_backtest_service.daily import daily_release


WINDOW = {'start': '2020-01-02', 'end': '2026-12-07', 'sessions': 1679}
ROOT = Path(__file__).resolve().parents[3]


def source_record(client, store, readback, cache, ref):
    source = {key: ref[key] for key in ('run_id', 'artifact_sha256', 'role', 'scenario', 'cohort', 'computation_id')}
    return read_source(client, store, readback, source, WINDOW, cache)


def returns(record):
    return record['_daily']['daily_return'].astype(float)


def main(args):
    started, clock = datetime.now(timezone.utc).isoformat(), time.perf_counter()
    code_paths = (
        Path(__file__).resolve(), ROOT / 'tools/research/blind-oracle-r108-20261211/review_accounts.py',
        ROOT / 'tools/research/blind-oracle-r107-20261211/review_a_accounts.py',
        ROOT / 'tools/research/blind-oracle-r107-20261211/review_b_accounts.py',
        ROOT / 'src/quant_research/core/lookahead_diagnostics.py',
        ROOT / 'src/quant_research/core/live_selection.py',
        ROOT / 'src/quant_research/core/evaluation.py',
    )
    code_refs = {}
    for path in code_paths:
        raw = path.read_bytes()
        code_refs[path.relative_to(ROOT).as_posix()] = {'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}
    settings = json.loads((daily_release() / 'installation.json').read_bytes())
    store, readback, cache = store_for(settings), FrozenReadback(lambda ref: ref['path']), {}
    records = []
    with ServiceClient() as client:
        for route in ('a', 'b', 'd'):
            path = args.validation / f'{route}-continuous-review.json'
            raw = path.read_bytes()
            archived_ref = archive_approved_bytes(store, raw)
            review = json.loads(raw)
            for row in review['finalists']:
                accounts = {key: source_record(client, store, readback, cache, value['ref'])
                            for key, value in row['accounts'].items()}
                records.append({'batch_id': review['campaign_id'], 'trial_id': row['trial_id'],
                    'definition': row['definition'], 'kind': row['kind'], 'review_ref': archived_ref,
                    'candidate': {s: accounts[f'candidate:{s}'] for s in ('normal', 'cost', 'delay')},
                    'base': {s: accounts[f'base:{s}'] for s in ('normal', 'cost', 'delay')},
                    'parent': {s: source_record(client, store, readback, cache,
                        next(x for x in review['finalists'] if x['kind'] == 'inherited_control')
                        ['accounts'][f'candidate:{s}']['ref']) for s in ('normal', 'cost', 'delay')}})
        path = args.validation / 'c-continuous-review.json'
        raw = path.read_bytes()
        review_ref = archive_approved_bytes(store, raw)
        review = json.loads(raw)
        lock_path = store.resolve('61cf7359e81aa7bac667017e7c530498cc23276e85288023ef1af27bbe602da7')
        lock = json.loads(lock_path.read_bytes())
        for row in review['candidates']:
            entry, = [item for item in lock['ranking'] if item['id'] == row['candidate_id']]
            accounts = {role: {s: source_record(client, store, readback, cache, value['ref'])
                               for s, value in scenarios.items()} for role, scenarios in row['accounts'].items()}
            records.append({'batch_id': 'r108c-factorial', 'trial_id': row['candidate_id'],
                'definition': entry['definition'], 'kind': 'candidate', 'review_ref': review_ref,
                'candidate': accounts['candidate'], 'base': accounts['base'], 'parent': accounts['P00'],
                'controls': {name: accounts[name] for name in ('A_only', 'B_only')}})
    common = returns(records[0]['base']['normal'])
    candidates, evidence = {}, {}
    for row in records:
        key = row['batch_id'] + '/' + row['trial_id']
        for scenario in ('normal', 'cost', 'delay'):
            if not returns(row['base'][scenario]).equals(returns(records[0]['base'][scenario])):
                raise ValueError('Research Base account differs across batches')
        candidate = row['candidate']['normal']
        parent = row['parent']['normal']
        left, right = candidate['_targets'], parent['_targets']
        columns = sorted(set(left.columns) | set(right.columns))
        left = left.reindex(columns=columns, fill_value=0)
        right = right.reindex(columns=columns, fill_value=0)
        active_difference = left.ne(right).any(axis=1).shift(1, fill_value=False)
        controls = {'parent': parent['summary']}
        controls.update({key: value['normal']['summary'] for key, value in row.get('controls', {}).items()})
        summary = candidate['summary']
        inputs = {'C2': {'instrument_pnl': summary['asset_pnl_cny'], 'year_pnl': summary['year_pnl_cny']},
                  'C4': {'controls': controls}, 'C7': {'records': []}}
        if parent['summary']['mean_gross'] > 0:
            inputs['C8'] = {'parent_returns': returns(parent), 'avg_exp_cand': summary['mean_gross'],
                            'avg_exp_parent': parent['summary']['mean_gross']}
        stresses = {'cost_2x': {'candidate': row['candidate']['cost']['summary'], 'control': row['base']['cost']['summary']},
                    'delay_1d': {'candidate': row['candidate']['delay']['summary'], 'control': row['base']['delay']['summary']}}
        candidates[key] = returns(candidate)
        evidence[key] = {'inputs': inputs, 'stress_checks': stresses, 'formation_authenticated': True,
                         'hard_lookahead_contaminated': None}
        row['_parent_trigger'] = active_difference
    diagnostics = run_round_lookahead_diagnostics(candidates, common, evidence_by_candidate=evidence, **WINDOW)
    for row in records:
        key = row['batch_id'] + '/' + row['trial_id']
        flags = diagnostics[key]['diagnostics_2020']['flags']
        flags['C1'] = c1_trigger_census(returns(row['candidate']['normal']), returns(row['parent']['normal']),
                                        triggers=row['_parent_trigger'])
        flags['C1']['reference'] = 'exact_parent'
        flags['C5'] = {'status': 'unobserved', 'historical_search_lower_bound': 746,
                       'components': {'baseline': 655, 'A_B_D_V1_V2': 68, 'A_B_D_V3': 18,
                                      'C_v1_definitions': 5}, 'dsr_pbo_spa': 'unobserved',
                       'qualification': 'lower bound; unaggregated historical exposure remains'}
        flags['C9'] = {'status': 'unverified', 'scope': 'cash, receivables and NAV reconciled; full wealth decomposition not verified',
                       'max_cash_error_cny': row['candidate']['normal']['summary']['max_cash_error_cny'],
                       'max_receivable_error_cny': row['candidate']['normal']['summary']['max_receivable_error_cny'],
                       'max_nav_error_cny': row['candidate']['normal']['summary']['max_nav_error_cny']}
        flags['C10'] = {'status': 'unverified', 'reason': 'source adjudication symmetry and historical universe coverage not fully proven',
                        'common_market_ref': row['base']['normal']['market_ref']}
        report = diagnostics[key]
        report['diagnostics_2020'] = summarize_c1_to_c10(flags, **WINDOW)
        report['critical_loeo_events'] = select_critical_loeo_events(flags['C1'])
        report['decision'] = nomination_decision_v2(
            metrics(returns(row['candidate']['normal'])), metrics(common),
            diagnostics_2020=report['diagnostics_2020'], formation_authenticated=True,
            stress_checks=evidence[key]['stress_checks'])
        report['decision']['qualified'] = False
        report['decision']['reasons'].append('hard_lookahead_unverified')
        report['decision']['reference'] = 'research_base_not_live'
        row['diagnostics'] = report
        del row['_parent_trigger']
        row['qualification'] = {'status': 'unavailable', 'qualified': None,
            'reason': 'Full-window current-live account and matched stress evidence have not been verified'}
    manifest_path = ROOT / 'reports/blind-oracle-live-bases-20261210/manifest.json'
    manifest = json.loads(manifest_path.read_bytes())
    live = manifest['accounts']['aer255_live_base'][0]
    live_result = {'status': 'unavailable', 'source': live}
    archive_root = __import__('os').environ.get('BT_ARCHIVE_ROOT')
    if archive_root:
        path = Path(archive_root) / live['path']
        if path.is_file():
            raw = path.read_bytes()
            if len(raw) != live['bytes'] or sha256(raw).hexdigest() != live['daily_equity_sha256']:
                raise ValueError('Historical live equity archive differs')
            frame = pd.read_parquet(path).sort_values('trade_date')
            live_returns = pd.Series(frame.daily_return.to_numpy(dtype=float), index=pd.to_datetime(frame.trade_date))
            common_index = common.index.intersection(live_returns.index)
            if len(common_index) < 2 or not common_index.equals(common.index[:len(common_index)]):
                raise ValueError('Live comparison is not a contiguous common-calendar prefix')
            live_result = {'status': 'observed_partial', 'source': live,
                           'start': str(common_index[0].date()), 'end': str(common_index[-1].date()),
                           'sessions': len(common_index), 'metrics': metrics(live_returns.loc[common_index]),
                           'limitations': 'Historical archive; full target window and matched stresses unavailable'}
            for row in records:
                row['partial_live_comparison'] = {'candidate': metrics(returns(row['candidate']['normal']).loc[common_index]),
                                                   'incumbent': live_result['metrics']}
    output = clean({'schema': 'qr-r108-continuous-diagnostics-v1', 'started_at': started,
        'completed_at': datetime.now(timezone.utc).isoformat(), 'wall_seconds': time.perf_counter() - clock,
        'code_refs': code_refs, 'window': WINDOW, 'exposure': 'contaminated_retest',
        'live': live_result, 'finalists': records})
    raw = json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False).encode() + b'\n'
    with args.output.open('xb') as stream:
        stream.write(raw)
    print(json.dumps({'output': str(args.output), 'ref': archive_approved_bytes(store, raw),
                      'finalists': len(records), 'live_status': live_result['status']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--validation', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    main(parser.parse_args())
