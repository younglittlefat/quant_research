"""Find old signed books still referenced by the frozen central deliveries."""

from collections import defaultdict
from pathlib import Path

from quant_research.adapters.storage import file_hash, read_json
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.protocol import PlanRegistry, ServiceError, require


def current_plans(release, central_inventory, lane, *, items=None):
    builds = defaultdict(list)
    for path in sorted(release.parent.glob('*/installation.json')):
        settings = read_json(path)
        if settings['environment'] == 'engineering':
            builds[settings['build_sha256'], settings['key_id']].append(path.parent)
    delivered = {}
    for task in read_json(central_inventory)['tasks']:
        if task['lane'] != lane:
            continue
        for row in task['registered_results']:
            comparison = row['comparison_id']
            if items is not None and comparison.rsplit(':', 1)[-1] not in items:
                continue
            for publication in row['public_references']:
                ref = publication['result_ref']
                path = Path(ref['path']) if ref else None
                if path and 'service-results' in path.parts:
                    delivered.setdefault((task['task_id'], comparison), {})[ref['sha256']] = (path, ref)
    for (task, comparison), refs in sorted(delivered.items()):
        candidates = {}
        for digest, (path, ref) in refs.items():
            require(file_hash(path) == digest and path.stat().st_size == ref['bytes'],
                    'cost_central_result_bytes_differ')
            result = read_json(path)
            if not result.get('service_supersession'):
                continue
            require(result['delivery_comparison_id'] == comparison and result['lane'] == lane,
                    'cost_central_comparison_differs')
            candidates[result['service_run_id']] = result, ref
        if not candidates:
            continue
        require(len(candidates) == 1, 'cost_central_result_ambiguous')
        run, (result, ref) = next(iter(candidates.items()))
        approval = result['service_supersession']['approval']
        for installation in builds[result['build_sha256'], approval['key_id']]:
            try:
                plan = PlanRegistry([], plan_dir=installation / 'plans').get(
                    comparison, approval['definition_sha256'], 'research')
            except ServiceError as exc:
                if exc.status != 404:
                    raise
                continue
            if canonical_hash(plan) == approval['plan_sha256']:
                break
        else:
            raise ValueError('cost_old_approved_plan_unavailable: ' + comparison)
        require(plan['task_id'] == task and result['cohort'] == plan['execution']['cohort'],
                'cost_old_approved_cohort_differs')
        yield task, comparison, installation, plan, run, ref
