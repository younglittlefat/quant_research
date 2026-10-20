"""Intentional-delay engineering dispatch-stop check; never a research benchmark.

Run only after the frozen 13-model A/B and controller changes are finished.
The first five full jobs calibrate an unchanged baseline. The next ten sleep
three real seconds after exact oracle validation, inside the observed wall.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import time
import traceback

from benchmark_native_providers import (WORKSPACE, exact_file, prepare_experiment,
                                        read_json, ref, save, validator)
from quant_research.continuity.provider_pool import ProviderPool
from quant_research.adapters.storage import write_json
from quant_research.core.experiment import canonical_hash

INPUT = {'path': r'\\fnos\backtesting_archive\quant_research\maintenance\native-provider-execution-20261020\stock-BOARD-share-exchange-fixture-attempt01\inputs\inputs.json',
         'sha256': '69b432982e0882ec433cd0dac5e8c2d676fe5b19c79cb50ec21e661eb30b0646',
         'bytes': 6158}
CASE = 'synthetic-stock-BOARD-canonical-single-lot-positive-share-exchange'
SLEEP_SECONDS = 3.0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='Fresh NAS UNC directory')
    args = parser.parse_args()
    root = args.out.absolute()
    resolved = str(root.resolve())
    parts = resolved[2:].split('\\') if resolved.startswith('\\\\') else []
    if (len(parts) < 2 or not parts[0] or not parts[1] or
            parts[0] in ('?', '.') or root.exists()):
        raise ValueError('A fresh NAS UNC output directory is required')
    exact_file(INPUT)
    root.mkdir(parents=True, exist_ok=False)
    started_at = datetime.now(timezone.utc).isoformat()
    started = time.perf_counter()
    status = 'failed'
    try:
        protocol, templates, oracles, prep_ref = prepare_experiment(
            root, [Path(INPUT['path'])], pairs=1, replicas=1, workers=1)
        if len(templates) != 1 or len(templates[0]['scenarios']) != 3:
            raise AssertionError('The exact single-lot case must have three original scenarios')
        template = templates[0]
        key = template['model_key']
        if read_json(exact_file(oracles[key]))['case_id'] != CASE:
            raise AssertionError('Wrong original oracle case')
        core = {'schema': 'provider_pool_execution_v2', 'purpose': 'engineering_fixture',
                'runtime': protocol['runtime'], 'environment': protocol['environment'],
                'max_workers': 1, 'approved_models': {key: {
                    'lane': template['lane'],
                    'execution_contract': read_json(root/'prepared-cases'/(key+'.json'))['execution_contract']}}}
        core_ref = save(root/'execution.json', core)
        group_key = 'intentional-delay-engineering-single-lot-no-performance-claim'
        accepted = {'schema': 'performance_gate_acceptance_v1',
                    'lane': template['lane'], 'comparable_key': group_key, 'stage': 'compute',
                    'entry_version': core_ref['sha256'], 'max_inflight': 1,
                    'status': 'passed', 'correctness_passed': True, 'parallel_pilot': False,
                    'scope': 'intentional-delay engineering dispatch-stop validation only',
                    'financial_oracle_ref': oracles[key], 'protocol_ref': ref(root/'protocol.json')}
        acceptance_ref = save(root/'acceptance.json', accepted)
        gate_root = root/'gate'
        profile = {'schema': 'provider_pool_profile_v2', 'execution_ref': core_ref,
                   'gate_root': str(gate_root), 'output_root': str(root/'computed'),
                   'parent_writer_authority_ref': None,
                   'groups': {key: {'lane': template['lane'], 'comparable_key': group_key,
                                    'stage': 'compute', 'acceptance_ref': acceptance_ref,
                                    'baseline_ref': None}},
                   'authorizations': {key: {'provider_sha256': [template['provider_sha256']],
                                           'financial_contract_sha256': [template['financial_contract_sha256']]}}}
        profile_ref = save(root/'profile.json', profile)
        jobs = []
        for number in range(1, 20):
            label = f'planned-{number:02d}' if number <= 18 else 'blocked-probe-19'
            job = {**template, 'job_id': label,
                   'cell_id': f'engineering:intentional-delay:{label}'}
            jobs.append(save(root/'jobs'/(label+'.json'), job))
        exact_validate = validator(root, oracles)
        sleep_rows = {}

        def validate(outcome):
            passed = exact_validate(outcome)  # Full NI/audit/manifest/all-table comparison.
            result = read_json(exact_file(outcome['result_ref']))
            label = result['job_id']
            number = int(label.removeprefix('planned-'))
            if not 1 <= number <= 15:
                raise AssertionError('Unexpected worker dispatch')
            before = time.perf_counter()
            if number > 5:
                time.sleep(SLEEP_SECONDS)
            actual = time.perf_counter() - before
            delay_ref = save(root/'validation'/(label+'.json'), {
                'schema': 'intentional_delay_validation_v1', 'job_id': label,
                'full_exact_oracle_validation_ref': passed['validation_ref'],
                'intentional_sleep_requested_seconds': SLEEP_SECONDS if number > 5 else 0,
                'measured_sleep_region_seconds': actual,
                'not_a_normal_performance_sample': True,
                'research_closure': False})
            sleep_rows[label] = {'requested': SLEEP_SECONDS if number > 5 else 0,
                                 'measured': actual, 'ref': delay_ref}
            return {'correctness_passed': True, 'observation_complete': True,
                    'validation_ref': delay_ref}

        pool = ProviderPool(profile_ref, WORKSPACE, fresh=False, require_nas=True)
        first = pool.run(jobs[:18], validate=validate, pilot=True)
        first_ref = save(root/'first-run.json', first)
        gate_state_path = gate_root / canonical_hash([template['lane'], group_key]) / 'state.json'
        state = read_json(gate_state_path)['state']
        if not (first['requested'] == 18 and first['submitted'] == 15 and
                first['dispatch_stopped_reason'] == 'two_slow_windows' and
                len(first['results']) == 15 and
                all(r['status'] == 'completed' for r in first['results']) and
                len(sleep_rows) == 15 and state['successful_cells'] == 15 and
                state['baseline'] is not None and len(state['baseline']['samples']) == 5 and
                len(state['recent_windows']) == 2 and
                all(w['slow'] for w in state['recent_windows']) and
                state['block']['reason'] == 'two_slow_windows'):
            raise AssertionError('Observed first run did not prove the 15/18 two-window stop')
        if any((root/'computed'/f'planned-{i:02d}').exists() for i in (16, 17, 18)):
            raise AssertionError('A blocked job started after the gate closed')
        later = pool.run([jobs[18]], validate=validate, pilot=False)
        later_ref = save(root/'later-probe.json', later)
        if not (later['requested'] == 1 and later['submitted'] == 0 and
                later['dispatch_stopped_reason'] == 'two_slow_windows' and
                not (root/'computed'/'blocked-probe-19').exists()):
            raise AssertionError('A later fresh dispatch was not blocked')
        summary_ref = save(root/'summary.json', {
            'schema': 'intentional_delay_dispatch_stop_result_v1',
            'purpose': 'engineering_fixture', 'not_normal_performance_benchmark': True,
            'planned': 18, 'actually_dispatched': 15, 'blocked_original_jobs': 3,
            'later_probe_planned': 1, 'later_probe_dispatched': 0,
            'first_five_sleep_seconds': 0, 'next_ten_requested_sleep_seconds_each': SLEEP_SECONDS,
            'actual_sleep_regions': sleep_rows,
            'full_NI_audit_manifest_and_all_tables_exact': True,
            'data_differences': 0, 'research_closure': False,
            'Central_writes': 0, 'Source_Pure_M_N_PUBLIC': 0,
            'input_manifest_ref': INPUT, 'preparation_ref': prep_ref,
            'first_run_ref': first_ref, 'later_probe_ref': later_ref,
            'gate_state_ref': ref(gate_state_path),
            'first_outer_clock_ref': first['outer_clock_ref'],
            'later_outer_clock_ref': later['outer_clock_ref']})
        status = 'passed'
        print(summary_ref, flush=True)
    except BaseException as exc:
        save(root/'failure.json', {'status': 'failed', 'type': type(exc).__name__,
                                  'message': str(exc), 'traceback': traceback.format_exc(),
                                  'automatic_retry': False, 'research_closure': False})
        raise
    finally:
        write_json(root/'outer-clock.json', {
            'started_at_utc': started_at,
            'finished_at_utc': datetime.now(timezone.utc).isoformat(),
            'wall_seconds_including_preparation_spawn_validation_and_shutdown':
                time.perf_counter() - started,
            'status': status, 'research_closure': False})


if __name__ == '__main__':
    main()