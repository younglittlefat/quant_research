"""Freeze and reconstruct released C follow-up target streams without running accounts."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from ops.backtest_service.admit_research_orders import store_for
from quant_research.adapters.central import installed_publications
from quant_research_backtest_service.admission import archive_approved_bytes
from quant_research_backtest_service.daily import daily_release
from quant_research_blind_oracle.adapters.aer_etf import AERETF
from quant_research_blind_oracle.anonymizer import real_scores
from quant_research_blind_oracle.sandbox import run_signal
from quant_research_blind_oracle.schema import VaultSpec


LOCK = {'sha256': '61cf7359e81aa7bac667017e7c530498cc23276e85288023ef1af27bbe602da7', 'bytes': 6117}
SOURCE = {'sha256': 'b9c3f30a370331c5b2861ffddaad8fd0b44aeae163f45cf090a0246cdb437b6f', 'bytes': 40176}
GRID = {'sha256': 'ea46b46cf64407c9437747487af45261cdfa5d5f129b14bd8ee0cc1505503d10', 'bytes': 186542}
MODULE_SHA = '6537b15c04c91edd445ad2298e031f5f379a20348150445a2e59b2c1d804cf4e'
WINDOWS = {'early': ('2015-01-05', '2017-12-29'), 'recent': ('2025-01-02', '2026-12-07'),
           'continuous': ('2018-01-02', '2026-12-07')}
VAULT = VaultSpec('V1', 'contaminated_retest')


def ref(raw):
    return {'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}


def archived(store, expected):
    raw = store.resolve(expected['sha256']).read_bytes()
    if ref(raw) != expected:
        raise ValueError('Frozen archive bytes differ')
    return json.loads(raw)


def save(path, value, store):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False).encode() + b'\n'
    archived_ref = archive_approved_bytes(store, raw)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
    print(json.dumps({'path': str(path), 'ref': archived_ref}), flush=True)


def freeze(args, store):
    lock, source = archived(store, LOCK), archived(store, SOURCE)
    if lock['locked'] != ['C02', 'C03', 'C04'] or lock['stage1_freeze'] != SOURCE['sha256']:
        raise ValueError('C finalist lock differs')
    if sha256(args.c_module.read_bytes()).hexdigest() != MODULE_SHA:
        raise ValueError('C frozen adapter source differs')
    for candidate in lock['locked']:
        row, = [x for x in lock['ranking'] if x['id'] == candidate]
        if row['definition'] != source['candidates'][candidate]['definition_sha256']:
            raise ValueError('C frozen candidate identity differs')
    now = datetime.now(timezone.utc).isoformat(timespec='microseconds')
    save(args.freeze, {'schema': 'qr-r108-c-followup-freeze-v1', 'lock_ref': LOCK, 'source_ref': SOURCE,
         'original_targets_ref': GRID, 'module_path': str(args.c_module.resolve()), 'module_sha256': MODULE_SHA,
         'program_sha256': sha256(Path(__file__).read_bytes()).hexdigest(), 'frozen_at': now,
         'prior_results_visible': installed_publications('adaptive_etf_rotation', now),
         'windows': WINDOWS, 'continuous_account_start': '2020-01-02', 'cash_cny': 50000,
         'base_policy': 'broad_liquid_20', 'exposure': 'contaminated_retest',
         'roles': ['P00', 'A_only', 'B_only', 'candidate', 'base'],
         'scenarios': {'early': ['normal'], 'recent': ['normal'], 'continuous': ['normal', 'cost', 'delay']}}, store)


def form(args, store):
    raw = args.freeze.read_bytes()
    if sha256(raw).hexdigest() != args.freeze_sha256:
        raise ValueError('C follow-up freeze digest differs')
    frozen = archived(store, ref(raw))
    if sha256(Path(__file__).read_bytes()).hexdigest() != frozen['program_sha256']:
        raise ValueError('C follow-up program changed')
    module_path = Path(frozen['module_path'])
    if sha256(module_path.read_bytes()).hexdigest() != frozen['module_sha256']:
        raise ValueError('C frozen adapter module changed')
    spec = importlib.util.spec_from_file_location('quant_research_blind_oracle.adapters.r108_frozen_aer', module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    source, lock, original = archived(store, SOURCE), archived(store, LOCK), archived(store, GRID)

    class WindowAER(AERETF):
        def __init__(self, window):
            super().__init__()
            self.selected_window = window

        def window(self, vault):
            if vault != VAULT:
                raise ValueError('Unexpected C follow-up vault')
            return self.selected_window

    campaign, seed = 'r108-c-close-only', b'r108-c-close-only-replay'
    windows = {}
    for name, bounds in WINDOWS.items():
        adapter = WindowAER(bounds)
        codes = tuple(source['universe'])
        if tuple(adapter.universe(campaign, VAULT)) != codes:
            raise ValueError('C frozen carriers differ')
        features = adapter.features(campaign, VAULT, codes, seed)
        tensor, order = adapter.blind_panel(features, codes, seed)
        dates = adapter._session.last[0].index
        grids = {}
        for label in ('P00', 'N15', 'N16'):
            selection = source['selection'][label]['spec']
            scores = real_scores(run_signal(selection['signal_code'], tensor, 108), order)
            result = adapter.target_weights(campaign, VAULT, codes, scores, selection['construction'],
                                            base_policy='broad_liquid_20')
            grids[label] = result.grid
            if 'base' in grids and grids['base'] != result.base:
                raise ValueError('C Base differs between selections')
            grids['base'] = result.base
        for gate in ('D_low', 'V_low'):
            info = source['gates'][gate]
            channel = features[info['channel']]
            np.testing.assert_array_equal(channel, np.broadcast_to(channel[:, :1], channel.shape))
            series = pd.Series(channel[:, 0], index=dates)
            for label in ('P00', 'N15', 'N16'):
                grids[label + '+' + gate] = module.market_gated_grid(grids[label], series, info['rule'])
        mapping = {}
        for candidate in lock['locked']:
            definition = source['candidates'][candidate]
            a, gate = definition['A'], definition['B']
            mapping[candidate] = {'P00': 'P00', 'A_only': a, 'B_only': 'P00+' + gate,
                                  'candidate': a + '+' + gate, 'base': 'base'}
        if name == 'continuous':
            original_names = {'P00': 'P00', 'N15': 'N15', 'N16': 'N16', 'base': 'broad_liquid_20',
                              'P00+D_low': 'P00+D_low', 'P00+V_low': 'P00+V_low',
                              'N15+D_low': 'C02', 'N16+D_low': 'C03', 'N16+V_low': 'C04'}
            for stream, old in original_names.items():
                for day, weights in original[old].items():
                    if grids[stream].get(day) != weights:
                        raise ValueError(f'C continuous V1 prefix differs: {stream}/{day}')
            cutoff = '2020-01-02'
            grids = {key: {day: weights for day, weights in grid.items() if day >= cutoff}
                     for key, grid in grids.items()}
            dates = dates[dates >= cutoff]
        windows[name] = {'sessions': list(dates), 'codes': list(codes), 'grids': grids, 'candidate_roles': mapping,
                         'original_v1_prefix_exact': name == 'continuous'}
        print(f'verified C {name} target streams', flush=True)
    save(args.output, {'schema': 'qr-r108-c-followup-targets-v1', 'freeze_ref': ref(raw),
                       'lock_ref': LOCK, 'windows': windows}, store)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'form'))
    parser.add_argument('--c-module', type=Path)
    parser.add_argument('--freeze', type=Path, required=True)
    parser.add_argument('--freeze-sha256')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    store = store_for(json.loads((daily_release() / 'installation.json').read_bytes()))
    (freeze if args.action == 'freeze' else form)(args, store)
