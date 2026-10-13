"""UNEXECUTED, default STOP. Freeze a bounded entry proposal, never activate it.
Root must supply actual completed dependencies. No quant/API/SQL/funds imports.
Live Source revision/representative/campaign remain separate existing stages.
"""
from pathlib import Path
from copy import deepcopy
import argparse
import hashlib
import json
import os

P = Path('D:/git/quant-research-period-coverage-20261006')
B = 'all-lane-period-coverage-20261006'
ROOT = Path('//FNOS/backtesting_archive/quant_research/working') / B
SELECTION = 'e78bf224f1ee8924ad2740f07b61cdfca0f975fa86dd6a6b4d9da8f0341dc896'
PROVIDER = 'a7ee5213336a92291c90244226e35e10c79f0983bafe51eb403ce56d349ec103'
SOURCE50 = 'a537ab1ea34b8d541e8a73e4732306b9b81d00d58afd422b0cade7eefc686927'
SCOPE50 = '7c306a621b513ae0ab3bbbc2f66bce8528b3f11cde5076a8f9754349381d592e'
PURE_HELPER = 'cf8632124d9f87f32df5b0998b9cb53125626d431fb8e7c975ca5eae73724bf8'


def ref(path):
    path = Path(path).resolve()
    raw = path.read_bytes()
    return {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}


def checked(value, sha=None):
    assert type(value) is dict and set(value) in ({'path', 'sha256'}, {'path', 'sha256', 'bytes'})
    actual = ref(value['path'])
    assert actual['sha256'] == value['sha256'] and (sha is None or actual['sha256'] == sha)
    assert 'bytes' not in value or type(value['bytes']) is int and actual['bytes'] == value['bytes']
    return Path(actual['path'])


def read(value, sha=None):
    return json.loads(checked(value, sha).read_text('utf-8-sig'))


def same_ref(left, right):
    assert checked(left).resolve() == checked(right).resolve() and left['sha256'] == right['sha256']


def archived(result_ref, archive_ref):
    result, archive = read(result_ref), read(archive_ref)
    assert archive['status'] == 'passed'
    same_ref(archive['proof_ref'], result_ref)
    return result


def main(args):
    assert Path.cwd().resolve() == P.resolve() and Path(os.environ['PYTHONPATH']).resolve() == (P / 'src').resolve()
    ar = {'path': str(Path(args.parent_request).resolve()), 'sha256': args.request_sha}
    q = read(ar)
    assert q['schema'] == 'FIRE70_Source51_finite_ten_Root_entry_proposal_request_v1' and q['author'] == '/root'
    for flag in ('Parentactualread', 'Root_actual_source_canonical_and_route_read', 'Root_actual_finite_ten_Pure_and_all_inputs_read',
                 'Root_actual_Source50_remaining9_all_formally_bound_read', 'Root_unique_Python_window_verified'):
        assert q[flag] is True, flag
    assert q['admittedSource51'] is False and q['funds'] is False
    assert q['API_Central_Source_calls_authorized'] is False and q['Source_activation_authorized'] is False
    assert checked(q['helper_ref']).resolve() == Path(__file__).resolve()
    checked(q['process_window_proof_ref'])
    assert q['freshCP'] is not None
    for name in ('full_status_ref', 'full_materialized_body_ref', 'full_mandate_ref'):
        checked(q['freshCP'][name])
    status = read(q['freshCP']['full_status_ref'])
    state = status['state']
    assert state['active_version'] == 50 and not state.get('lease') and not state.get('pending')
    old = read(q['freshCP']['full_mandate_ref'])
    assert old == state['versions']['50']['mandate'] and old['execution']['initial_cash'] == 1000000.0
    assert old['lane'] == 'bank_fire_cashflow'
    recovery = archived(q['actual64_CAS_result_ref'], q['actual64_CAS_archive_ref'])
    assert recovery['status'] == 'passed_all64_original_SHA_bytes_restored_PENDING_Root_source_check_and_archive'
    assert recovery['original_ref_count'] == recovery['restored_count'] == 64 and recovery['unrestored_count'] == 0
    canonical = archived(q['actual_source_canonical_result_ref'], q['actual_source_canonical_archive_ref'])
    assert canonical['status'] == 'passed_canonical_structures_and_explicit_bytes_PENDING_Root_route_adoption'
    assert canonical['source_SHA_errors'] == [] and canonical['native_count'] == 197 and canonical['catalog_count'] == 212
    assert canonical['direction_count'] == 859
    route = archived(q['actual_Root_route_adoption_ref'], q['actual_Root_route_adoption_archive_ref'])
    assert route['author'] == '/root' and route['schema'] == 'native_FIRE197_Root_route_adoption_v1'
    assert route['status'] == 'approved_original_native197_route_source_only'
    pure = archived(q['actual_finite_ten_Pure_result_ref'], q['actual_finite_ten_Pure_archive_ref'])
    assert pure['schema'] == 'native197_finite_ten_actual_Public_Pure_result_v1'
    assert pure['status'] == 'passed_actual_Pure_only_not_Source_or_funds'
    assert pure['cell_count'] == 10 and pure['distinct_full_CIDs'] == 5 and pure['direction_count'] == 50
    assert pure['new_Source'] == pure['new_accounts'] == pure['financial_calls'] == pure['target_generations'] == 0
    assert pure['central_research_writes'] == 0 and pure['actual_Source50_unchanged'] and pure['before_equals_after']
    pure_request = read(pure['request_ref'])
    checked(q['original_Public_Pure_helper_ref'], PURE_HELPER)
    same_ref(pure_request['helper_ref'], q['original_Public_Pure_helper_ref'])
    same_ref(pure_request['actual_Root_carrier_route_adoption_ref'], q['actual_Root_route_adoption_ref'])
    selection = read(q['original_selection_ref'], SELECTION)
    assert pure_request['cases'] == selection['cases'] and len(selection['cases']) == 10
    expected = {(c['candidate_id'], c['window']['start'], c['window']['end']) for c in selection['cases']}
    assert len(expected) == 10 and expected == {(c['candidate_id'], c['window']['start'], c['window']['end']) for c in pure['cells']}
    scope50 = read(q['original_Source50_ten_scope_ref'], SCOPE50)
    remaining = [c for c in scope50['cells'] if not (c['candidate_id'] == '7a59ffcd112c899f5653e9e6da02afeed2d8bd823f18e485ee31a772bc91937f' and c['cohort'] == 'cash_start_2025')]
    assert len(remaining) == len(q['actual_Source50_remaining9_binding_refs']) == 9
    for index, item in enumerate(q['actual_Source50_remaining9_binding_refs']):
        bound = archived(item['result_ref'], item['archive_ref'])
        case = remaining[index]
        assert bound['status'] == 'passed' and bound['case_index'] == index
        assert bound['candidate_id'] == case['candidate_id'] and bound['cohort'] == case['cohort'] and bound['window'] == case['window']
        assert bound['completed_added'] == bound['actual_reviewed_comparisons'] == 1
        assert bound['financial_calls'] == bound['Source_changes'] == 0
        detail = archived(bound['binding_result_ref'], bound['binding_archive_ref'])
        assert detail['status'] == 'passed' and detail['actual_reviewed_comparisons'] == 1
        assert detail['bindings'][0]['roles'] == 26 and detail['bindings'][0]['pairs'] == 21
        assert detail['bindings'][0]['comparison_id'] == bound['comparison_id']
        assert detail['bindings'][0]['cohort'] == case['cohort']
    provider = read(q['entry_provider_FALSE_template_ref'], PROVIDER)
    original = read(q['original_Source50_descriptor_ref'], SOURCE50)
    assert old['benchmarks'][old['target']] == original
    assert provider['config']['native197_parent_route_adoption_ref'] is None
    assert {k: v for k, v in provider['config'].items() if not k.startswith('native197_')} == original['config']
    same_ref(provider['config']['native197_Source50_descriptor_ref'], q['original_Source50_descriptor_ref'])
    same_ref(provider['entrypoint'], route['carrier_ref'])
    same_ref(provider['config']['native197_manifest_ref'], route['manifest_ref'])
    same_ref(provider['config']['target_catalog_ref'], route['catalog_ref'])
    # Retain the exact descriptor transport proved by current Pure, not q's
    # optional bytes metadata. Both references still resolve to the same bytes.
    pure_provider = read(pure_request['actual_proposed_provider_ref'])
    proved_route_ref = pure_provider['config']['native197_parent_route_adoption_ref']
    same_ref(proved_route_ref, q['actual_Root_route_adoption_ref'])
    provider['config']['native197_parent_route_adoption_ref'] = deepcopy(proved_route_ref)
    assert provider == pure_provider
    proposed = deepcopy(old)
    proposed['benchmarks'][old['target']] = provider
    assert proposed == read(pure_request['actual_proposed_mandate_ref'])
    out = Path(q['output_directory']).resolve()
    assert out.parent == ROOT.resolve() and out.name.startswith('Root-FIRE70-Source51-entry-proposal-') and not out.exists()
    out.mkdir()
    for name, value in (('proposed-entry-provider.json', provider), ('proposed-same-contract-mandate.json', proposed),
                        ('exact-ten-original-cases.json', selection['cases']), ('dependency-authorization.json', q)):
        with (out / name).open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
    result = {'status': 'frozen_entry_proposal_only_NOT_Source_admission_representative_or_funds', 'Root_actual_request_ref': ar,
        'provider_ref': ref(out / 'proposed-entry-provider.json'), 'proposed_mandate_ref': ref(out / 'proposed-same-contract-mandate.json'),
        'scope_ref': ref(out / 'exact-ten-original-cases.json'), 'old_Source': 50, 'proposed_Source': 51,
        'admittedSource51': False, 'funds': False, 'Source_changes': 0, 'API_Central_calls': 0,
        'source50_saved_checkpoint_is_NOT_live_CAS_permission': True, 'target_generations': 0}
    with (out / 'result.json').open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'status': result['status'], 'result_ref': ref(out / 'result.json')}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--Root-freeze-entry-proposal', action='store_true')
    parser.add_argument('--parent-request')
    parser.add_argument('--request-sha')
    args = parser.parse_args()
    if not args.Root_freeze_entry_proposal:
        print('DEFAULT STOP: no reads or proposal writes; no Source/API/Central/financial stages')
    else:
        assert args.parent_request and args.request_sha
        main(args)
