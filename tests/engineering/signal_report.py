"""Summarise the fixed experiment; never rerun or select faster measurements."""
import ast
import hashlib
import json
from pathlib import Path
from statistics import median

from quant_research.adapters.storage import write_json

OUT = Path(r"\\FNOS\backtesting_archive\quant_research\tests\signal-layer-20261101")
LANES = ['adaptive_etf_rotation', 'trend_following', 'bank_fire_cashflow',
         'equity_market_neutral', 'financial_sector_tactical_allocation']


def read(name):
    return json.loads((OUT/name).read_bytes())


def ref(path):
    return {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'bytes': path.stat().st_size}


def main():
    inventory, freeze = read('inventory.json'), read('interface-freeze.json')
    assert ref(OUT/'inventory.json')['sha256'] == freeze['inventory_sha256']
    code_metrics = []
    for path in sorted(Path('src/quant_research_signals').glob('*.py')):
        module = 'quant_research_signals'+('.'+path.stem if path.stem != '__init__' else '')
        assert ref(path)['sha256'] == freeze['code_files'][module], 'release changed after holdouts'
        source = path.read_text('utf-8')
        statements = [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.stmt)
                      and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)
                               and isinstance(n.value.value, str))]
        code_metrics.append({'module': module, 'physical_lines': len(source.splitlines()),
                             'ast_statements_excluding_docstrings': len(statements)})
    evidence = ['p1-aer.json', 'p2-etfs.json', 'p2-stocks.json', 'p2-sectors.json',
                'p2-holdouts-etfs.json', 'p2-holdouts-sectors.json']
    records = {}
    for name in evidence:
        for row in read(name):
            item = row['item_id']
            assert item not in records
            assert row['code_files'] == freeze['code_files'], 'report binds different source'
            sample = next(s for s in inventory['samples'] if s['item_id'] == item)
            # P1 only writes signal_exact after all old/saved target, receipt and
            # actual decision comparisons have succeeded; no partial pass record.
            p1 = name == 'p1-aer.json'
            records[item] = {'item_id': item, 'lane': sample['lane'], 'holdout': sample['holdout'],
                             'calculator_exact': row['signal_exact'] if p1 else row['calculator_exact'],
                             'saved_targets_exact': row['signal_exact'] if p1 else row['saved_targets_exact'],
                             'saved_receipts_exact': row['signal_exact'] if p1 else row['saved_receipts_exact'],
                             'signal_exact': row['signal_exact'], 'roles': row['roles'],
                             'evidence': name, 'golden_errors': row.get('golden_errors', [])}
    assert set(records) == {s['item_id'] for s in inventory['samples']} and len(records) == 50
    lanes = {}
    benchmark_refs = []
    for lane in LANES:
        rows = [r for r in records.values() if r['lane'] == lane]
        assert len(rows) == 10
        stats = {k: sum(bool(r[k]) for r in rows) for k in
                 ['calculator_exact', 'saved_targets_exact', 'saved_receipts_exact', 'signal_exact']}
        stats.update(definitions=10, role_outputs=sum(len(r['roles']) for r in rows))
        pairs = []
        for pair in range(3):
            paths = [OUT/'benchmark-final'/f'{lane}-{pair}-{side}.json' for side in ['A', 'B']]
            a, b = [json.loads(p.read_bytes()) for p in paths]
            assert a['output_signatures'] == b['output_signatures'], 'paired outputs differ'
            assert a['environment'] == b['environment'], 'paired environment differs'
            for run in (a, b):
                assert run['code_files'] == freeze['code_files']
                assert run['inventory_sha256'] == freeze['inventory_sha256']
                assert set(run['definitions']) == {r['item_id'] for r in rows}
                assert run['account_replays'] == 0
            benchmark_refs += [ref(p) for p in paths]
            def total(run, sections, metric):
                return sum(segment[k][metric] for segment in run['segments'] for k in sections)
            metrics = {}
            for label, sections, metric in [('prepare_signal_seconds', ['prepare', 'signal'], 'wall'),
                                             ('signal_seconds', ['signal'], 'wall'),
                                             ('prepare_signal_cpu', ['prepare', 'signal'], 'cpu')]:
                av, bv = total(a, sections, metric), total(b, sections, metric)
                metrics[label] = {'A': av, 'B': bv, 'B/A': bv/av}
            av, bv = [run['memory']['peak_working_set_bytes'] for run in (a, b)]
            metrics['peak_working_set_bytes'] = {'A': av, 'B': bv, 'B/A': bv/av}
            pairs.append(metrics)
        stats['paired_runs'] = pairs
        stats['median'] = {metric: {side: median(p[metric][side] for p in pairs)
                                   for side in ['A', 'B', 'B/A']} for metric in pairs[0]}
        stats['all_pair_memory_B_A_le_1_10'] = all(p['peak_working_set_bytes']['B/A'] <= 1.10 for p in pairs)
        stats['measured_positive_speed'] = stats['median']['prepare_signal_seconds']['B/A'] < 1.
        lanes[lane] = stats
    audits = {stage: read(stage+'-account-audits.json') for stage in ('p1', 'p2')}
    result = {'schema': 1, 'inventory': ref(OUT/'inventory.json'), 'source_release': freeze,
              'correctness': list(records.values()), 'lanes': lanes,
              'evidence': [ref(OUT/n) for n in evidence]+benchmark_refs,
              'account_audits': audits, 'new_package_code': code_metrics,
              'active_old_implementations_removed': 0,
              'mechanical_steps_reduction': None, 'independent_handoff_minutes': None,
              'full_research_or_backtest_speedup': None,
              'production_installation': False, 'production_adoption': False,
              'conclusion': 'Keep isolated: historical evidence and adoption benefit gates not all passed.'}
    write_json(OUT/'summary.json', result)
    # Small Git handoff view; full differences, audit details and raw logs remain
    # in the evidence root, with their hashes rather than duplicated arrays.
    compact = {k: v for k, v in result.items() if k not in ('correctness', 'account_audits')}
    compact['full_summary'] = ref(OUT/'summary.json')
    compact['correctness'] = [{**{k: v for k, v in row.items() if k != 'golden_errors'},
                               'golden_errors': [{k: v for k, v in error.items() if k != 'error'}
                                                 for error in row['golden_errors']]}
                              for row in records.values()]
    compact['account_audits'] = {
        stage: [{k: v for k, v in row.items() if k not in ('audit', 'error', 'source_error')}
                | {'audit_status': row.get('audit', {}).get('status'),
                   'source_status': row.get('audit', {}).get('sources', {}).get('status'),
                   'error': [s[:300] for s in row.get('error', '').splitlines()[-1:]],
                   'source_error': [s[:300] for s in row.get('source_error', '').splitlines()[-1:]]}
                for row in rows] for stage, rows in audits.items()}
    write_json(OUT/'handoff-summary.json', compact)
    for lane, row in lanes.items():
        print(lane, row['signal_exact'], row['median'])


if __name__ == '__main__':
    main()
