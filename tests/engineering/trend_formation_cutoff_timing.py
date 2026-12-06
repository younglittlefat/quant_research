"""Time cutoff extraction from one frozen trend cohort without executing accounts."""
import argparse
import json
from pathlib import Path
from time import perf_counter

from ops.backtest_service.formed_research_orders import _trend_input_cutoff
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, file_hash
from quant_research_backtest_service.protocol import parse_json


def measure(study, cohort):
    transport = read_json(study / 'service-transport-v1.json')
    source = CentralStore(prefix=transport['store_prefix'], archive_root=transport['archive_root'])
    path = study / 'order-formation' / cohort / 'formed-study.json'
    rows = read_json(path)['accounts']
    refs = [row['input_ref'] for row in rows]
    sizes = {ref['sha256']: ref['bytes'] for ref in refs}
    paths = source.resolve_many(sizes, expected_sizes=sizes)
    inputs = [(paths[ref['sha256']], ref) for ref in refs]
    timings = {'per_role': [], 'per_input': []}
    expected = None
    for arm in ('per_role', 'per_input', 'per_input', 'per_role'):
        cache = {}
        start = perf_counter()
        if arm == 'per_role':
            values = [parse_json(path.read_bytes())['account']['sessions'][-1] for path, _ in inputs]
        else:
            values = [_trend_input_cutoff(path, ref, cache) for path, ref in inputs]
        timings[arm].append(perf_counter() - start)
        if expected is not None and values != expected:
            raise ValueError('Account cutoffs differ from the original frozen inputs')
        expected = values
    return dict(formed_study_sha256=file_hash(path), roles=len(refs), distinct_inputs=len(paths),
                bytes_per_role=sum(r['bytes'] for r in refs), bytes_per_input=sum(sizes.values()),
                cohort=cohort, wall_seconds=timings)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study', type=Path)
    parser.add_argument('cohort')
    args = parser.parse_args()
    print(json.dumps(measure(args.study, args.cohort)))
