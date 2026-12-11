"""Freeze and reconstruct the released A/B/D continuous targets; submit no accounts."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import inspect
import json
from pathlib import Path

import numpy as np
import pandas as pd

from review_accounts import HELPER
from ops.backtest_service.admit_research_orders import store_for
from ops.blind_oracle.etf_orders import MARKET
from quant_research.adapters.central import installed_publications
from quant_research_backtest_service.admission import archive_approved_bytes
from quant_research_backtest_service.daily import daily_release
from quant_research_blind_oracle.adapters.aer_etf import AERETF
from quant_research_blind_oracle.adapters.market import FIELDS
from quant_research_blind_oracle.adapters.trend_etf import ETF
from quant_research_blind_oracle.anonymizer import blind, keyed, real_scores
from quant_research_blind_oracle.ledger import identity
from quant_research_blind_oracle.sandbox import run_signal
from quant_research_blind_oracle.schema import VaultSpec


START, SIGNAL_START, V1_END, END = '2020-01-02', '2018-01-02', '2024-12-31', '2026-12-07'
VAULT = VaultSpec('V1', 'contaminated_retest')


class ContinuousAER(AERETF):
    def __init__(self, end):
        super().__init__()
        self.end = end

    def window(self, vault):
        if vault != VAULT:
            raise ValueError('Continuous target formation requires the frozen V1 signal origin')
        return SIGNAL_START, self.end


def bytes_ref(raw):
    return {'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}


def checked(store, ref):
    raw = store.resolve(ref['sha256']).read_bytes()
    if bytes_ref(raw) != ref:
        raise ValueError('Archived input differs from its frozen reference')
    return raw


def write_once(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False).encode('utf-8') + b'\n'


def freeze(args, store):
    raw = args.acceptance.read_bytes()
    if sha256(raw).hexdigest() != args.acceptance_sha256:
        raise ValueError('Acceptance digest differs')
    acceptance = json.loads(raw)
    campaign = acceptance['campaign_id']
    if campaign[4].upper() not in ('A', 'B', 'D'):
        raise ValueError('Campaign is outside the released scope')
    audit_ref = acceptance['refs']['sealed_audit']
    audit = json.loads(checked(store, audit_ref))
    config = audit['campaign']['config']
    finalists = acceptance['finalists']
    if (audit['campaign']['phase'] != 'sealed' or audit['campaign']['finalists'] != [x['trial_id'] for x in finalists]
            or config['adapter'] != 'aer_etf' or config['base_policy'] != 'broad_liquid_20' or config['asset_split']):
        raise ValueError('Sealed campaign contract differs')
    rows = {row['id']: row for row in audit['trials'] if row['vault'] == 'V1'}
    selected = []
    for finalist in finalists:
        row = rows[finalist['trial_id']]
        if row['definition'] != finalist['definition'] or identity(row['spec']) != row['definition']:
            raise ValueError('Finalist identity differs')
        selected.append({'trial_id': row['id'], 'definition': row['definition'], 'kind': finalist['kind'],
                         'receipt': row['receipt'], 'spec': row['spec']})
    now = datetime.now(timezone.utc).isoformat(timespec='microseconds')
    files = {str(Path(inspect.getfile(item)).resolve()): bytes_ref(Path(inspect.getfile(item)).read_bytes())
             for item in (AERETF, AERETF.bars, AERETF.features, blind, run_signal, HELPER.validate_strategy_formation)}
    files[str(Path(__file__).resolve())] = bytes_ref(Path(__file__).read_bytes())
    snapshot = {'schema': 'qr-r108-abd-continuous-target-freeze-v1', 'campaign_id': campaign,
                'acceptance_sha256': args.acceptance_sha256, 'sealed_audit_ref': audit_ref,
                'frozen_at': now, 'prior_results_visible': installed_publications('adaptive_etf_rotation', now),
                'key_id': config['key_id'], 'features': config['features'], 'finalists': selected,
                'code': files, 'market_manifest': MARKET, 'market_packet_sha256': ETF,
                'signal_window': [SIGNAL_START, END], 'account_window': [START, END],
                'cash_cny': 50000, 'base_policy': 'broad_liquid_20',
                'exposure': 'contaminated_retest', 'execution': {'normal': [3, 2, 5, 1],
                'cost': [6, 4, 5, 1], 'delay': [3, 2, 5, 2]}}
    data = encoded(snapshot)
    ref = archive_approved_bytes(store, data)
    write_once(args.freeze, data)
    print(json.dumps({'freeze': str(args.freeze), 'ref': ref}), flush=True)


def panel(adapter, campaign, seed, features):
    codes = tuple(sorted(adapter.universe(campaign, VAULT)))
    raw = adapter.features(campaign, VAULT, codes, seed)
    if not set(features).issubset(FIELDS) or not set(features).issubset(raw):
        raise ValueError('Campaign features differ from the frozen source')
    tensor, order = blind({key: raw[key] for key in features}, codes, seed)
    return codes, tensor, order


def dense(grid, index, columns):
    events = {pd.Timestamp(day): weights for day, weights in grid.items()}
    values = np.zeros((len(index), len(columns)))
    current = {}
    for i, date in enumerate(index):
        if date in events:
            current = events[date]
        values[i] = [current.get(code, 0.) for code in columns]
    return pd.DataFrame(values, index=index, columns=columns)


def form(args, store):
    frozen_raw = args.freeze.read_bytes()
    frozen = json.loads(frozen_raw)
    if args.freeze_sha256 != sha256(frozen_raw).hexdigest():
        raise ValueError('Freeze digest differs')
    checked(store, bytes_ref(frozen_raw))
    for path, expected in frozen['code'].items():
        if bytes_ref(Path(path).read_bytes()) != expected:
            raise ValueError(f'Frozen source changed: {path}')
    key = args.key.read_bytes()
    campaign = frozen['campaign_id']
    if keyed(key, 'identity', campaign).hex() != frozen['key_id']:
        raise ValueError('Campaign key identity differs')
    seed = keyed(key, 'campaign', campaign)
    old_adapter, full_adapter = ContinuousAER(V1_END), ContinuousAER(END)
    old_codes, old_tensor, old_order = panel(old_adapter, campaign, seed, frozen['features'])
    codes, tensor, order = panel(full_adapter, campaign, seed, frozen['features'])
    if codes != old_codes:
        raise ValueError('Frozen carrier universe differs')
    results = []
    for item in frozen['finalists']:
        spec = item['spec']
        canary = int.from_bytes(keyed(seed, 'canary', item['definition'])[:8], 'big')
        old_scores = real_scores(run_signal(spec['signal_code'], old_tensor, canary), old_order)
        scores = real_scores(run_signal(spec['signal_code'], tensor, canary), order)
        old = old_adapter.target_weights(campaign, VAULT, codes, old_scores, spec['construction'],
                                         base_policy='broad_liquid_20')
        full = full_adapter.target_weights(campaign, VAULT, codes, scores, spec['construction'],
                                           base_policy='broad_liquid_20')
        run, artifact = item['receipt'].split('/')
        from ops.backtest_service.service_client import ServiceClient
        with ServiceClient() as client:
            job = client.status(run)
            receipt = client.verify(run, job['trial_id'], job['definition_sha256'], tables=True, include_plan=True)
        if receipt['artifact']['sha256'] != artifact:
            raise ValueError('Original V1 receipt differs')
        admission = json.loads(HELPER.resolved_bytes(store, receipt['verified_plan']['execution']['admission_ref']))
        formation, original = HELPER.read_frozen_targets(store, admission)
        grids = {'candidate': old.grid, 'base': old.base, 'neighbor': old.neighbor}
        full_grids = {'candidate': full.grid, 'base': full.base}
        for role, grid in grids.items():
            frame = original[role]
            pd.testing.assert_frame_equal(dense(grid, frame.index, frame.columns), frame,
                                          check_exact=True, check_dtype=False, check_names=False)
            events = HELPER.read_parquet_ref(store, formation['roles'][role]['formation_receipt']['ref'])
            dates = set(pd.to_datetime(events.loc[events.risk_ready, 'formation_date']))
            if dates != {pd.Timestamp(day) for day in grid}:
                raise ValueError(f'Original formation events differ for {role}')
        for role, grid in full_grids.items():
            for day, weights in grids[role].items():
                if grid.get(day) != weights:
                    raise ValueError(f'Continuous prefix changed {role} on {day}')
        results.append({'trial_id': item['trial_id'], 'definition': item['definition'], 'kind': item['kind'],
                        'original_receipt': item['receipt'], 'original_formation_ref': admission['formation_ref'],
                        'roles': {role: {day: weights for day, weights in grid.items() if day >= START}
                                  for role, grid in full_grids.items()}, 'original_prefix_exact': True})
        print(f'verified target prefix {item["trial_id"]}', flush=True)
    days = list(full_adapter._session.last[0].index)
    if days[0] != SIGNAL_START or days[-1] != END or START not in days:
        raise ValueError('Continuous source calendar differs')
    data = encoded({'schema': 'qr-r108-abd-continuous-targets-v1', 'freeze_ref': bytes_ref(frozen_raw),
                    'campaign_id': campaign, 'codes': list(codes), 'account_sessions': [d for d in days if d >= START],
                    'finalists': results})
    ref = archive_approved_bytes(store, data)
    write_once(args.output, data)
    print(json.dumps({'output': str(args.output), 'ref': ref}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'form'))
    parser.add_argument('--acceptance', type=Path)
    parser.add_argument('--acceptance-sha256')
    parser.add_argument('--freeze', type=Path, required=True)
    parser.add_argument('--freeze-sha256')
    parser.add_argument('--key', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    store = store_for(json.loads((daily_release() / 'installation.json').read_bytes()))
    (freeze if args.action == 'freeze' else form)(args, store)
