"""Measure the signed delivery evidence pass on prior frozen trend comparisons."""

import argparse
from collections import Counter
from hashlib import sha256
import inspect
import json
from pathlib import Path
import platform
from statistics import median
from threading import Lock
from time import perf_counter, process_time
from unittest.mock import patch

from quant_research.adapters import central, placement
from quant_research.adapters.storage import file_hash
from quant_research.continuity import session
from quant_research.core.experiment import canonical_hash
from quant_research_signal_runtime.observation import observe_process


def frozen_exposures(root, cohorts):
    reviews, groups = [], []
    for cohort in cohorts:
        inventory = {}
        for path in sorted((root / 'native-comparisons' / cohort).glob('TS*/items/*/economic-review*.json')):
            raw = path.read_bytes()
            review = json.loads(raw)
            if not review['complete']:
                continue
            comparison = review['comparison_id']
            if comparison in inventory:
                raise ValueError(f'Multiple complete reviews for one comparison: {comparison}')
            inventory[comparison] = (path, raw, review)
        if not inventory:
            raise ValueError(f'No complete frozen reviews for {cohort}')
        for path, raw, review in inventory.values():
            result = next(ref for ref in review['evidence_refs']
                          if Path(ref['path']).parent == path.parent and Path(ref['path']).name == 'result.json')
            groups.append([result, *review['account_refs']])
            reviews.append({'path': str(path), 'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)})
    return reviews, groups


def measure(groups, arm, workspace):
    counters, locked = Counter(), Lock()
    hash_file = central.file_hash

    def counted(path):
        digest = hash_file(path)
        size = path.stat().st_size
        with locked:
            counters['file_reads'] += 1
            counters['bytes_hashed'] += size
        return digest

    with patch.object(central, 'file_hash', counted), observe_process() as observed:
        start, cpu = perf_counter(), process_time()
        if arm == 'A':
            for group in groups:
                session._verify_delivery_refs(group, workspace, signed=True)
        else:
            session._verify_batched_delivery_refs((ref for group in groups for ref in group), workspace)
        wall, cpu = perf_counter() - start, process_time() - cpu
    if observed['observation_errors']:
        raise RuntimeError(f"Process observation failed: {observed['observation_errors']}")
    return {'arm': arm, 'wall_seconds': wall, 'cpu_seconds': cpu,
            'peak_process_tree_rss_bytes': observed['peak_process_tree_rss_bytes'], **counters}


def run(args):
    workspace = Path.cwd()
    test_root = Path('//fnos/backtesting_archive/quant_research/tests').resolve(strict=True)
    output = args.output.resolve()
    if output.exists() or not output.is_relative_to(test_root):
        raise ValueError('Choose a fresh path in the NAS engineering tests root')

    placed = placement.apply()
    review_refs, groups = frozen_exposures(args.round_root, args.cohort)
    distinct = {canonical_hash(ref) for group in groups for ref in group}
    count = sum(map(len, groups))
    input_sha256 = canonical_hash(groups)
    code = Path(session.__file__)
    source_sha = file_hash(code)
    measurements = []
    for arm in ('A', 'B', 'B', 'A', 'A', 'B'):
        row = measure(groups, arm, workspace)
        if row['file_reads'] != (count if arm == 'A' else len(distinct)):
            raise ValueError('Receipt did not verify the expected original file inventory')
        measurements.append(row)
        print(json.dumps(row), flush=True)
    assert file_hash(code) == source_sha and canonical_hash(groups) == input_sha256
    assert all(file_hash(Path(row['path'])) == row['sha256'] for row in review_refs)
    summary = {arm: median(row['wall_seconds'] for row in measurements if row['arm'] == arm)
               for arm in ('A', 'B')}
    result = {'verified_reviews': review_refs, 'ordered_exposures_sha256': input_sha256,
              'cohorts': args.cohort, 'logical_references': count, 'distinct_references': len(distinct),
              'source_sha256': source_sha, 'harness_sha256': file_hash(Path(__file__)),
              'function_sha256': {name: sha256(inspect.getsource(getattr(session, name)).encode()).hexdigest()
                                  for name in ('_verify_delivery_refs', '_verify_batched_delivery_refs')},
              'python': platform.python_version(), 'placement': placed, 'samples': measurements,
              'median_wall_seconds': summary, 'speedup': summary['A'] / summary['B'],
              'scope': 'Original paths and SHA-256 checks only. Publisher, account analysis and central CAS are excluded.'}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--round-root', required=True, type=Path)
    parser.add_argument('--cohort', required=True, action='append')
    parser.add_argument('--output', required=True, type=Path)
    run(parser.parse_args())
