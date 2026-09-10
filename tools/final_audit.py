"""Release evidence from saved accounts; never changes an experiment or signal."""
from collections import Counter
from pathlib import Path
import json
import platform
import sys
import time
import argparse
import hashlib
import zipfile

import numpy as np
import pandas as pd

from quant_research.adapters.storage import Snapshot, RunStore, read_json, write_json
from quant_research.core.experiment import canonical_hash

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'artifacts/runs/initial-v2'
OUT = ROOT / 'reports/initial-v1'


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=ROOT/'reports/second-pass-v1/historical_audit')
    args=parser.parse_args()
    out=args.output
    wheel=ROOT/'dist/quant_research-0.1.0-py3-none-any.whl'
    assert hashlib.sha256(wheel.read_bytes()).hexdigest()=='8c5d61502769f69fad90b454d6ec3e1222a23bd2952a701612e7f1894d38485e'
    with zipfile.ZipFile(wheel) as z:
        frozen_code={n.removeprefix('quant_research/'):hashlib.sha256(z.read(n)).hexdigest()
                     for n in z.namelist() if n.startswith('quant_research/') and n.endswith('.py')}
    start = time.perf_counter()
    sources = {name: Snapshot(ROOT / 'artifacts/snapshots-v2' / name).identity
               for name in ['etf', 'stocks', 'fire']}
    cache = RunStore(RUN / '_accounts')
    results = [read_json(p) for p in sorted(RUN.glob('*/items/*/result.json'))]
    assert len(results) == 60
    refs = {ref['account_id']: ref for r in results for ref in r['accounts'].values()}
    table_count = row_count = 0
    audit_kinds = Counter()
    for aid, ref in refs.items():
        assert canonical_hash(ref['identity']) == aid
        assert ref['identity']['code_files'] == frozen_code
        assert all(sources[name] == value for name, value in ref['identity']['sources'].items())
        tables, manifest = cache.load_account(aid, ref['identity'],required=True)
        assert manifest['audit'] == ref['audit']
        for key, value in manifest['audit'].items():
            if isinstance(value, dict) and 'status' in value:
                audit_kinds[(key, value['status'])] += 1
        table_count += len(tables)
        row_count += sum(len(f) for f in tables.values())
    for r in results:
        plan = read_json(RUN / r['design']['lane'] / 'plan.json')
        assert canonical_hash(plan) == r['plan_id']
        assert r['status'] == 'completed' and not r['deployment_allowed']
        assert r['design'] in plan['experiments']
        assert set(r['accounts'])==set(plan['roles'])

    correlation = {}
    for lane in sorted({r['design']['lane'] for r in results}):
        active = {}
        for r in results:
            if r['design']['lane'] != lane:
                continue
            series = {}
            for role in ['candidate', 'control']:
                tables, _ = cache.load_account(r['accounts'][role]['account_id'])
                series[role] = tables['daily_equity'].set_index('trade_date').daily_return
            active[r['item_id']] = series['candidate'] - series['control']
        c = pd.DataFrame(active).corr()
        pairs = [(a, b, float(c.loc[a, b])) for i, a in enumerate(c.columns)
                 for b in c.columns[i+1:]]
        spectrum = np.maximum(np.linalg.eigvalsh(c), 0)
        correlation[lane] = {
            'pair_count': len(pairs),
            'pairs_absolute_correlation_ge_0_8': sum(abs(v) >= .8 for _, _, v in pairs),
            'largest_absolute_correlations': sorted(pairs, key=lambda v: abs(v[2]), reverse=True)[:5],
            'spectral_participation_ratio': float(spectrum.sum()**2 / (spectrum**2).sum()),
            'interpretation': 'Descriptive dependence only; Holm still corrects 15 per lane and 60 globally.'}

    fire_execution = []
    for r in results:
        if r['design']['lane'] != 'bank_fire_cashflow':
            continue
        tables, _ = cache.load_account(r['accounts']['candidate']['account_id'])
        orders = tables['orders']
        bonds = orders[orders.ts_code.isin(['511010.SH', '511260.SH'])]
        positions = tables['positions']
        bp = positions[positions.ts_code.isin(['511010.SH', '511260.SH'])]
        targets = tables['frozen_targets']
        bt = targets[targets.ts_code.isin(['511010.SH', '511260.SH'])]
        fire_execution.append({
            'item_id': r['item_id'],
            'bond_filled_orders': int(bonds.fill_quantity.ne(0).sum()),
            'bond_maximum_market_value': float(bp.market_value.max()) if len(bp) else 0,
            'target_bond_weights': sorted(bt.target_weight.unique().tolist()),
            'bond_order_columns': list(bonds.columns),
            'bond_order_samples': bonds.head(3).to_dict('records')})

    revision = read_json(ROOT / 'artifacts/verification/action_revision.json')
    corrections = []
    for change in revision['affected']:
        tables, _ = cache.load_account(change['new_account'])
        actions = tables['corporate_actions']
        affected = actions[actions.ts_code.eq('600094.SH') &
                           pd.to_datetime(actions.trade_date).eq(pd.Timestamp('2024-09-11'))]
        assert len(affected[affected.phase.eq('ex_entitlement')]) == 1
        old, _ = RunStore(ROOT / 'artifacts/runs/initial-v1/_accounts').load_account(change['old_account'])
        old_actions = old['corporate_actions']
        old_affected = old_actions[old_actions.ts_code.eq('600094.SH') &
                                  pd.to_datetime(old_actions.trade_date).eq(pd.Timestamp('2024-09-11'))]
        corrections.append({**change, 'corrected_rows': affected.to_dict('records'),
                            'superseded_rows': old_affected.to_dict('records')})
    assert len(corrections) == 3 and len(revision['proved_unaffected_reused']) == 267

    original_results = [read_json(p) for p in sorted((ROOT / 'artifacts/runs/initial-v1').glob('*/items/*/result.json'))]
    timing = {}
    for folder in sorted((ROOT / 'artifacts/runs/initial-v1').iterdir()):
        path = folder / 'events.jsonl'
        if not path.exists():
            continue
        events = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
        completed = [e for e in events if e['phase'] == 'completed']
        timing[folder.name] = {
            stage: {'calls': sum(e['stage'] == stage for e in completed),
                    'seconds': sum(e['elapsed_seconds'] for e in completed if e['stage'] == stage)}
            for stage in sorted({e['stage'] for e in completed})}
    summary = {
        'status': 'passed', 'effective_run': 'initial-v2', 'release': 'initial-v1',
        'completed_items': len(results), 'account_roles': sum(len(r['accounts']) for r in results),
        'unique_final_accounts': len(refs), 'verified_tables': table_count, 'verified_table_rows': row_count,
        'source_identities': sources, 'code_identity_exact': True,
        'code_comparison_basis':'archived 0.1.0 wheel, not evolving HEAD',
        'account_audit_status_counts': {str(k): v for k, v in audit_kinds.items()},
        'source_correction': {'affected_replayed': len(corrections), 'proved_unaffected_reused': 267,
                              'single_entitlement_verified': True},
        'original_item_elapsed_seconds': sum(r['elapsed_seconds'] for r in original_results),
        'original_account_role_cache_hits': sum(ref['reused'] for r in original_results for ref in r['accounts'].values()),
        'original_stages': timing,
        'independent_replay': read_json(ROOT / 'artifacts/verification/independent_replay.json'),
        'runtime': {'python': sys.version, 'platform': platform.platform(),
                    'numpy': np.__version__, 'pandas': pd.__version__},
        'elapsed_seconds': time.perf_counter() - start}
    write_json(out / 'verification_summary.json', summary)
    write_json(out / 'mechanism_dependence.json', correlation)
    write_json(out / 'fire_execution_feasibility.json', fire_execution)
    write_json(out / 'corrected_entitlement_audit.json', corrections)
    print(json.dumps({k: v for k, v in summary.items() if k not in ['original_stages', 'independent_replay']}, ensure_ascii=False, indent=2))
    print('Fire bond filled orders:', sum(v['bond_filled_orders'] for v in fire_execution))


if __name__ == '__main__':
    main()
