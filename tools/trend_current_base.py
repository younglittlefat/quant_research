"""Read-only current deployment configuration and consumed-source comparison.

The legacy imports are confined to a separate process at the migration edge.
No signal scheduler, notification sender or trading function is invoked.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-continuous-v1'
TRIAL = 'TREND-CURRENT-BASE-10'


def identity_child(output):
    sys.path.insert(0, str(Path.cwd()))
    from unittest.mock import patch
    import pandas as pd
    from web_api.settings import get_settings
    from web_api.services.daily_signal_strategy_registry import get_strategy_signal_config
    from web_api.services import daily_signal_bootstrap as bootstrap
    from web_api.services.daily_signal_runner import _attach_strategy_execution_policy, _attach_strategy_params
    from web_api.services.pool_builder_artifact_common import write_pool_rows
    from web_api.services.legacy_trend_engine_loader import _archive_candidates
    from scripts.research.trend_following.runtime.deployment_base_v1 import differences
    os.environ['IBV_POOL_ROOT_DIR'] = str(Path.cwd()/'results')
    os.environ['BT_DAILY_SIGNAL_STATE_MYSQL_SYNC'] = '0'
    output.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT/'base-recovery/frozen_inputs.zip') as archive:
        original = json.loads(archive.read('inputs/effective_config.original.json').decode('utf-8-sig'))
    current_pool = output/'current_pool.csv'
    def materialize(*, repo_root, run_id, pool_payload):
        rows = pool_payload['instrument_rows']
        assert rows
        write_pool_rows(rows, current_pool)
        return current_pool
    settings = get_settings()
    strategy = get_strategy_signal_config(settings, 'trend_current_default_family_mix')
    with patch.object(bootstrap, 'materialize_pool_rows_cache', side_effect=materialize):
        prepared = bootstrap.prepare_daily_signal_request(settings=settings, config_path=None,
            resolved_config_path=None, source_round_id=None, strategy_preset_id=strategy.preset_id,
            compatible_pool_path=None, resolved_compatible_pool_path=None,
            data_dir_override=original['env']['data_dir'])
    current = _attach_strategy_params(_attach_strategy_execution_policy(prepared.effective_config_payload, strategy), strategy)
    def semantic(value, pool):
        obj = json.loads(json.dumps(value))
        obj.pop('env', None)
        obj.pop('data_cache', None)
        obj.get('production', {}).get('manifest', {}).get('metadata', {}).pop('data_cache', None)
        obj['universe']['pool_file'] = 'content-compared-separately'
        return obj
    diff = differences(semantic(original, None), semantic(current, None))
    old_pool = pd.read_csv(OUT/'base-recovery/compatible_pool.csv', dtype=str).fillna('')
    new_pool = pd.read_csv(current_pool, dtype=str).fillna('')
    pool_equal = old_pool.equals(new_pool)
    archive = next(p for p in _archive_candidates(Path.cwd()) if p.is_file())
    digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    engine_equal = digest(archive) == digest(OUT/'base-recovery/legacy_engine.zip')
    result = {'status': 'passed' if not diff and pool_equal and engine_equal else 'changed',
        'strategy_id': strategy.strategy_id, 'engine_id': strategy.engine_id,
        'preset_id': strategy.preset_id, 'source_round_id': bootstrap.CURRENT_DEFAULT_ROUND_ID,
        'configuration_differences': diff, 'pool_exact_equal': pool_equal,
        'pool_symbols_order_equal': old_pool.ts_code.tolist() == new_pool.ts_code.tolist(),
        'legacy_engine_equal': engine_equal, 'legacy_engine_sha256': digest(archive),
        'semantic_current_configuration': semantic(current, None),
        'current_pool_sha256': digest(current_pool),
        'boundary': 'Only read-only configuration resolution and pool materialization into this research output; no signal, scheduler, notification or trading action.'}
    # Current semantic strategy configuration must never contain credential values.
    encoded = json.dumps(result, ensure_ascii=False, indent=2)
    for name in ['MYSQL_PASSWORD', 'TUSHARE_TOKEN']:
        secret = os.environ.get(name)
        assert not secret or len(secret) < 6 or secret not in encoded
    (output/'current-identity.json').write_text(encoded, encoding='utf-8')
    print(json.dumps({k: result[k] for k in ['status', 'pool_exact_equal', 'legacy_engine_equal']}, ensure_ascii=False))


def main():
    import numpy as np
    import pandas as pd
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import read_json, write_json, file_hash
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import verify_ref
    def ref(path):
        return {'path': str(Path(path).resolve()), 'sha256': file_hash(path)}
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    admission_ref = read_json(OUT/'source-admission-latest.json')['admission_ref']
    if TRIAL not in state['trials']:
        ledger.plan({'trial_id': TRIAL, 'direction_id': 'trend-source-base-admission', 'kind': 'diagnostic',
            'stage': 'base_reconciliation', 'window': {'start': '2020-08-13', 'end': '2026-09-08'},
            'expected': 'Current deployment function archive, full strategy configuration and ordered pool agree with the pinned Base; new raw-price fields agree, while any factor precision difference is separately retained.',
            'falsifier': 'Any current recipe/engine/pool mismatch blocks old-reference reuse; input differences cannot be silently ignored or fixed by reusing old outcomes.',
            'resources': {'seconds': 600., 'data_calls': 0, 'storage_bytes': 33554432},
            'memory_application': 'The actual production Base has account-dependent orders, CNY10000 and minimum commissions. Old proxy targets and a larger capital account do not establish replacement.',
            'diagnostic_question': 'Is the restored Base still the current deployed recipe, and which actual consumed inputs changed?',
            'diagnostic_code_ref': ref(Path(__file__)), 'data_refs': [admission_ref,
                ref(OUT/'base-recovery/frozen_inputs.zip'), ref(OUT/'deployment-current.json')]})
    state = ledger.status()['state']
    if state['trials'][TRIAL]['status'] == 'completed':
        print('Current Base identity already registered.')
        return
    verify_ref(state['trials'][TRIAL]['diagnostic_code_ref'], ROOT)
    lease = ledger.claim(TRIAL, owner='trend-continuous', lease_seconds=600)
    root = OUT/TRIAL/lease['token']; root.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    try:
        subprocess.run(['D:/miniconda3/envs/backtesting/python.exe', '-B', str(Path(__file__)),
            '--identity-child', str(root)], cwd='D:/git/backtesting', check=True, timeout=180)
        identity = read_json(root/'current-identity.json')
        admission = read_json(verify_ref(admission_ref, ROOT))
        new = pd.read_parquet(verify_ref(admission['data_refs']['quotes'], ROOT))
        with zipfile.ZipFile(OUT/'base-recovery/frozen_inputs.zip') as archive:
            manifest = json.loads(archive.read('inputs/quotes.manifest.json').decode('utf-8-sig'))
            members = [n for n in archive.namelist() if n.startswith('inputs/quotes/') and n.endswith('.parquet')]
            assert len(members) == 1
            import io
            old = pd.read_parquet(io.BytesIO(archive.read(members[0])))
        old.trade_date = pd.to_datetime(old.trade_date)
        old = old[old.trade_date >= '2019-01-01']
        both = old.merge(new, on=['ts_code', 'trade_date'], suffixes=('_old', '_new'), validate='one_to_one')
        assert len(both) == len(old), 'new source omits archived warmup/account rows'
        projection = {}
        differences_rows = []
        for column in ['open', 'high', 'low', 'close', 'pre_close', 'adj_factor']:
            delta = (both[column+'_old']-both[column+'_new']).abs()
            different = delta > 1e-10
            projection[column] = {'rows': len(both), 'different': int(different.sum()), 'max_abs': float(delta.max())}
            if different.any():
                f = both.loc[different, ['ts_code', 'trade_date', column+'_old', column+'_new']].copy()
                f.columns = ['ts_code', 'trade_date', 'old_value', 'new_value']; f['field'] = column
                differences_rows.append(f)
        pd.concat(differences_rows, ignore_index=True).to_parquet(root/'source-differences.parquet', index=False)
        finding = {'configuration': identity['status'], 'source_projection': projection,
            'all_base_symbols_data_ready': set(old.ts_code) <= set(admission['ready_symbols']),
            'candidate_returns': 0,
            'interpretation': 'Raw prices agree; precision changes in actual adjusted signal inputs remain material until the unchanged production calculation proves their effect. Do not treat old scan cache as a new-input cache.'}
        write_json(root/'result.json', finding)
        bundle = CentralStore().freeze_tree(root)
        ledger.finish(lease['token'], outcome={'finding': finding, 'evidence_refs': [bundle, ref(root/'result.json')]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
                'storage_bytes': sum(p.stat().st_size for p in root.rglob('*') if p.is_file())},
            reflection={'observed': 'Current configuration/pool/engine comparison: '+identity['status']+'; exact raw and adjusted input differences saved.',
                'explanation': 'Current recipe identity and numerical input identity are separate checks. Even a small adjustment-factor difference must be bound to its actual computation effect.',
                'next_action': 'Complete same-engine stateful execution on frozen admissible inputs, including T+2 and source-difference handling, before candidate design.',
                'memory_application': 'Preserve the original Base metrics and their data identity; never copy old values merely to agree numerically.',
                'failure_boundary': 'Recipe equality does not establish historical live performance or unseen OOS; current adjusted input differences are not an alpha result.'})
        write_json(OUT/'current-base-latest.json', {'result_ref': ref(root/'result.json'), 'identity_ref': ref(root/'current-identity.json'), 'bundle': bundle})
        print('Current Base identity and source projection archived.', {k: finding[k] for k in ['configuration', 'all_base_symbols_data_ready']})
    except Exception as exc:
        ledger.fail(lease['token'], kind='implementation', reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--identity-child', type=Path)
    args = parser.parse_args()
    identity_child(args.identity_child) if args.identity_child else main()
