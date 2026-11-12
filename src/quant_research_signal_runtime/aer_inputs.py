"""Build explicit AER input views and declarations without executing historical providers."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil
import sys
import time
import traceback

import pandas as pd

from quant_research.adapters.storage import Snapshot, file_hash, write_json
from quant_research.adapters.admission import assess_feasibility
from quant_research.continuity.contracts import require, verify_ref
from quant_research.core.aer_evaluation import pre_account_evidence
from quant_research.lanes import aer_actual
from quant_research_signals.model import SignalSpec
from . import adapter, aer_provider
from .declarations import signal_function


SCHEMA = 'aer_signal_input_build_v1'


def _reference(ref, workspace):
    return aer_provider.reference(verify_ref(ref, workspace))


def _references(value, workspace):
    if isinstance(value, dict):
        if {'path', 'sha256'} <= set(value):
            return _reference(value, workspace)
        return {key: _references(child, workspace) for key, child in value.items()}
    if isinstance(value, list):
        return [_references(child, workspace) for child in value]
    return value


def _snapshot(root, destination):
    source = Snapshot(root)
    target = destination/source.identity
    if target.exists():
        require(Snapshot(target).identity == source.identity, 'AER materialized snapshot differs')
        return target
    target.mkdir(parents=True)
    for entry in source.manifest['entries'].values():
        copied = target/entry['file']
        copied.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source.root/entry['file'], copied)
        require(file_hash(copied) == entry['sha256'], 'AER snapshot transport changed an input')
    shutil.copyfile(source.root/'manifest.json', target/'manifest.json')
    require(Snapshot(target).identity == source.identity, 'AER snapshot identity changed during transport')
    return target


def _golden(targets, details, golden, workspace, *, select_sessions=False):
    """Compare saved source-level outputs, with declared carrier projection only."""
    expected = pd.read_parquet(verify_ref(golden['targets_ref'], workspace))
    if 'formation_date' in expected:
        expected = expected.set_index('formation_date')
    expected.index = pd.to_datetime(expected.index)
    if select_sessions:
        expected = expected.loc[targets.index]
    extra = expected.columns.difference(targets.columns)
    require(expected.loc[:, extra].eq(0).all().all(), 'golden has nonzero carriers outside the original signal universe')
    expected = expected.reindex(columns=targets.columns).rename_axis(targets.index.name)
    pd.testing.assert_frame_equal(targets, expected, check_exact=True)
    checked = ['targets']
    if golden.get('receipt_ref'):
        expected_receipt = pd.read_parquet(verify_ref(golden['receipt_ref'], workspace))
        if select_sessions:
            expected_receipt = expected_receipt[expected_receipt.formation_date.isin(targets.index)].reset_index(drop=True)
        pd.testing.assert_frame_equal(details['receipt'], expected_receipt, check_exact=True)
        checked.append('receipt')
    if golden.get('details_ref'):
        original = json.loads(verify_ref(golden['details_ref'], workspace).read_bytes())
        for field in ('decisions', 'implementation'):
            if field in original:
                from quant_research.adapters.storage import json_value
                require(json_value(details[field]) == original[field], 'AER saved signal detail differs', field=field)
                checked.append(field)
    return {'checked': checked, 'exact': True, 'zero_only_extra_carriers': list(extra),
            'selected_official_sessions': {'count': len(targets), 'first': str(targets.index[0].date()),
                                           'last': str(targets.index[-1].date())} if select_sessions else None,
            'references': _references(golden, workspace)}


def build(config, *, workspace, destination):
    """Materialize declared snapshots/Base views and check each explicit role/cohort.

    ``items`` contain a frozen definition, explicit single-arm specifications,
    evaluation_spec, and cohorts with window/base_config/inputs. Each input names
    its reference, format and source limitations. Successful rows become ordinary
    signal_role_batch_v1 declarations. Source or feasibility failures stay in the
    receipt and are excluded from executable providers, retaining the full requested
    matrix. No task, source admission, account, or research result is registered.
    """
    require(config.get('schema') == SCHEMA, 'unknown AER input construction schema')
    workspace, destination = Path(workspace).resolve(), Path(destination).resolve()
    require(not destination.exists(), 'AER preparation destination already exists')
    destination.mkdir(parents=True)
    started, cpu = time.perf_counter(), time.process_time()
    receipt = {'schema': SCHEMA, 'status': 'running', 'accounts_executed': 0, 'central_writes': 0,
               'tools_executed': 0, 'requested': {}, 'cohorts': {}}
    declaration = {'schema': 'signal_role_batch_v1', 'output_root': config['output_root'],
                   'account_cache': config['account_cache'], 'items': {}}
    source_refs = [_reference(ref, workspace) for ref in config['source_refs']]
    for item, row in config['items'].items():
        item_started, item_cpu = time.perf_counter(), time.process_time()
        receipt['requested'][item] = list(row['cohorts'])
        item_result, cohorts = {}, {}
        for cohort, declared in row['cohorts'].items():
            root = destination/item/cohort
            root.mkdir(parents=True)
            clock, process_cpu = time.perf_counter(), time.process_time()
            purpose = declared.get('purpose', 'missing')
            require(purpose in ('missing', 'golden'), 'unknown AER cohort preparation purpose')
            evidence = {'status': 'preparing', 'purpose': purpose, 'window': declared['window'], 'roles': {}, 'timing': {}}
            try:
                base_config = _references(declared['base_config'], workspace)
                base_config['snapshot_root'] = str(_snapshot(Path(workspace)/base_config['snapshot_root'],
                                                              destination/'snapshots'))
                base_config['snapshot_identity'] = Snapshot(base_config['snapshot_root']).identity
                request = {'workspace': str(workspace), 'lane': aer_provider.LANE,
                           'window': declared['window'], 'execution': config['mandate']['execution'],
                           'constraints': config['mandate']['constraints'], 'config': base_config}
                base = aer_actual.prepare(request)
                if declared.get('base_golden'):
                    evidence['base_golden'] = _golden(base['targets'].rename_axis('formation_date'),
                        base['details'], declared['base_golden'], workspace, select_sessions=True)
                base_path = root/'base.parquet'
                base['targets'].rename_axis('formation_date').reset_index().to_parquet(base_path, index=False)
                references = {key: _reference(ref, workspace) for key, ref in declared['inputs']['references'].items()}
                references['base'] = aer_provider.reference(base_path)
                snapshot = Snapshot(base_config['snapshot_root'])
                references['base_quotes'] = aer_provider.reference(snapshot.root/snapshot.manifest['entries']['base_quotes']['file'])
                formats = {**declared['inputs']['formats'], 'base': {'format': 'parquet'},
                           'base_quotes': {'format': 'parquet'}}
                limitations = tuple(declared['inputs']['limitations'])
                view = adapter.read_inputs(references, formats, limitations)
                identity = adapter.specification_identity(view, shared_preparation=True)
                evidence['timing']['input_preparation'] = {'wall_seconds': time.perf_counter()-clock,
                                                           'cpu_seconds': time.process_time()-process_cpu}
                specifications, prepared = {}, {'deployed': base}
                for role, specification in row['specifications'].items():
                    body = deepcopy(specification)
                    require(body['definition'] == row['definition'], 'AER input role changes the frozen definition')
                    body['preparation_parameters'] = {**body.get('preparation_parameters', {}),
                                                      'execution_codes': base_config['execution_codes'],
                                                      'window': declared['window']}
                    specifications[role] = deepcopy(body)
                    body['mechanism'] = signal_function(body['mechanism'])
                    body['preparation'] = signal_function(body['preparation'])
                    body['roles'], body['limitations'] = tuple(body['roles']), tuple(body['limitations'])
                    spec = SignalSpec(**body, **identity)
                    signal_clock, signal_cpu = time.perf_counter(), time.process_time()
                    bundle = adapter.build_signal(spec, view)
                    target, details = adapter.legacy_output(bundle, spec.roles[0])
                    evidence['roles'][role] = {'signal_wall_seconds': time.perf_counter()-signal_clock,
                                              'signal_cpu_seconds': time.process_time()-signal_cpu,
                                              'identity': bundle.identity,
                                              'sessions': len(target), 'carriers': len(target.columns),
                                              'source_ready_formations': int(details['receipt'].risk_ready.sum())}
                    if role in declared.get('golden', {}):
                        evidence['roles'][role]['golden'] = _golden(target, details, declared['golden'][role], workspace)
                    target_path = root/(role.replace(':', '-')+'-targets.parquet')
                    receipt_path = root/(role.replace(':', '-')+'-receipt.parquet')
                    target.rename_axis('formation_date').reset_index().to_parquet(target_path, index=False)
                    details['receipt'].to_parquet(receipt_path, index=False)
                    evidence['roles'][role].update(targets_ref=aer_provider.reference(target_path),
                                                  receipt_ref=aer_provider.reference(receipt_path),
                                                  implementation=details['implementation'])
                    prepared[role] = {**base, 'targets': target, 'details': details}
                evidence['pre_account_evidence'] = pre_account_evidence(prepared,
                    criteria=config['mandate']['criteria'], initial_cash=config['mandate']['execution']['initial_cash'],
                    control=row['evaluation_spec']['gate']['control'])
                require(evidence['pre_account_evidence']['feasibility_passed'],
                        'AER required-sleeve capital feasibility failed')
                evidence['status'] = 'prepared'
                if purpose == 'missing':
                    cohorts[cohort] = {'window': declared['window'], 'base_config': base_config,
                        'view': {'references': references, 'formats': formats, 'limitations': list(limitations)},
                        'specifications': specifications}
            except Exception as error:
                evidence.update(status='blocked', error_type=type(error).__name__, error=str(error),
                                traceback=traceback.format_exc())
            evidence['timing']['total'] = {'wall_seconds': time.perf_counter()-clock,
                                           'cpu_seconds': time.process_time()-process_cpu}
            write_json(root/'preparation.json', evidence)
            item_result[cohort] = {**evidence, 'evidence_ref': aer_provider.reference(root/'preparation.json')}
        preparation_path = destination/item/'source-preparation.json'
        write_json(preparation_path, {'schema': 'aer_signal_source_feasibility_v1', 'item_id': item,
            'definition': row['definition'], 'requested_cohorts': list(row['cohorts']),
            'prepared_cohorts': list(cohorts), 'cohorts': item_result, 'source_refs': source_refs,
            'scope': 'Input/signal/capital preparation only; source admission and account results remain separate.'})
        feasibility_path = destination/item/'feasibility.json'
        card = deepcopy(row['feasibility'])
        card['history_refs'] = [_reference(ref, workspace) for ref in card['history_refs']]
        card['history_refs'].append(aer_provider.reference(preparation_path))
        card['prepared_target_activity'] = {cohort: item_result[cohort]['pre_account_evidence']['target_activity']
                                           for cohort in cohorts}
        if card['decision'] == 'proceed_historical':
            observed = [activity[row['evaluation_spec']['gate']['control']]['interventions']
                        for activity in card['prepared_target_activity'].values()]
            require(observed and card['effective_events'] == min(observed),
                    'AER feasibility event count differs from prepared primary-control target interventions')
        write_json(feasibility_path, assess_feasibility(card, workspace=workspace))
        receipt['cohorts'][item] = {'results': item_result,
            'wall_seconds': time.perf_counter()-item_started, 'cpu_seconds': time.process_time()-item_cpu}
        if cohorts:
            provider_input = {'scope': config['scope'], 'source_refs': source_refs, 'cohorts': cohorts}
            if config.get('execution_admission_ref'):
                provider_input['execution_admission_ref'] = config['execution_admission_ref']
            declaration['items'][item] = {'definition': row['definition'],
                'provider_module': 'quant_research_signal_runtime.aer_provider', 'provider_input': provider_input,
                'evaluation_spec': row['evaluation_spec'], 'feasibility_ref': aer_provider.reference(feasibility_path)}
    write_json(destination/'declaration.json', declaration)
    receipt.update(status='prepared' if all(e['status'] == 'prepared' for item in receipt['cohorts'].values()
        for e in item['results'].values()) else 'partial', wall_seconds=time.perf_counter()-started,
        cpu_seconds=time.process_time()-cpu, declaration_ref=aer_provider.reference(destination/'declaration.json'))
    write_json(destination/'receipt.json', receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--destination', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, default=Path.cwd())
    args = parser.parse_args()
    def prevent_tools(event, arguments):
        if event == 'exec' and '/tools/' in str(arguments[0].co_filename).replace('\\', '/').lower():
            raise RuntimeError('historical tools cannot execute in AER input preparation')
    sys.addaudithook(prevent_tools)
    receipt = build(json.loads(args.input.read_bytes()), workspace=args.workspace, destination=args.destination)
    print(json.dumps({'status': receipt['status'], 'declaration_ref': receipt['declaration_ref'],
                      'wall_seconds': receipt['wall_seconds'], 'cpu_seconds': receipt['cpu_seconds']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
