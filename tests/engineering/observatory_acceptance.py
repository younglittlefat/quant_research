"""Validate a running read-only dashboard against its actual account curves.

This does not refresh sources or create research records. Output is engineering
evidence; use an independent NAS test directory and a warmed service.
"""
import argparse
import json
from pathlib import Path
import time
from urllib.request import urlopen

import numpy as np
import pandas as pd

from quant_research.core.evaluation import metrics
from quant_research.lanes.adapters import REGISTRY


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:8788')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    def get(path):
        before = time.perf_counter()
        with urlopen(args.url + path, timeout=60) as response:
            value = json.load(response)
        return value, time.perf_counter() - before
    overview, _ = get('/api/overview')
    assert not overview['refreshing'] and not overview['error']
    assert {lane['id'] for lane in overview['lanes']} == set(REGISTRY)
    out = {'source_revision': overview['source_revision'], 'generated_at': overview['generated_at'],
           'stats': overview['stats'], 'lanes': [], 'metric_tolerance': 1e-10}
    latencies = []
    for lane in overview['lanes']:
        route = '/api/lanes/' + lane['id']
        body, _ = get(route)
        assert len(body['strategies']) == lane['stats']['strategies']
        rows = [r for r in body['strategies'] if r['metrics']['annual_return'] is not None]
        if not rows:
            assert lane['stats']['continuous_count'] == 0, lane['id']
            out['lanes'].append({'lane': lane['id'], 'status': 'no_completed_continuous_comparison'})
            continue
        candidate = next((r for r in rows if r['excess_base'] is not None and r['excess_market'] is not None), rows[0])
        detail_route = '/api/strategies/' + lane['id'] + '/' + candidate['id']
        detail, cold = get(detail_route)
        assert detail['strategy']['id'] == candidate['id']
        assert detail['cohort'] == 'continuous'
        assert detail['nav'] and detail['nav'][0]['date'] == candidate['start']
        assert detail['nav'][-1]['date'] == candidate['end']
        checked = []
        source_metrics = {'strategy': detail['metrics'], 'base': detail['base_metrics']}
        source_metrics.update({b['id']: b['metrics'] for b in detail['benchmarks'] if b['status'] == 'available'})
        for name, expected in source_metrics.items():
            if not any(name in point for point in detail['nav']):
                continue
            values = np.asarray([point[name] for point in detail['nav']])
            actual = metrics(pd.Series(values / np.r_[1., values[:-1]] - 1.))
            for key in ('annual_return','annual_volatility','max_drawdown','total_return','sharpe','sessions'):
                assert abs(actual[key] - expected[key]) < 1e-10, (lane['id'], name, key, actual[key], expected[key])
            checked.append(name)
        assert 'strategy' in checked and 'base' in checked and len(checked) == 5, (lane['id'], checked, detail['benchmarks'])
        lane_times = [get(route)[1] for _ in range(10)]
        detail_times = [get(detail_route)[1] for _ in range(5)]
        latencies.extend(lane_times)
        out['lanes'].append({'lane': lane['id'], 'candidate': candidate['item_id'], 'cid': candidate['id'],
                             'curves_verified': checked, 'sessions': len(detail['nav']),
                             'first_detail_seconds': cold, 'warm_detail_seconds': detail_times,
                             'warm_lane_seconds': lane_times})
    overview_times = [get('/api/overview')[1] for _ in range(10)]
    out.update(overview_seconds=overview_times, lane_p95_seconds=float(np.percentile(latencies, 95)),
               overview_p95_seconds=float(np.percentile(overview_times, 95)),
               detail_p95_seconds=float(np.percentile([v for row in out['lanes'] for v in row['warm_detail_seconds']], 95)))
    assert out['lane_p95_seconds'] < .5 and out['overview_p95_seconds'] < .5
    assert out['detail_p95_seconds'] < 2
    out['status'] = 'passed'
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in out.items() if k not in ('lanes', 'overview_seconds')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
