"""UNEXECUTED Root-only exact six restored literals archive/readback. Default STOP.
No restoration, Pure, targets, account replay or research state/Source calls.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys

P = Path('D:/git/quant-research-period-coverage-20261006')
B = 'all-lane-period-coverage-20261006'
CID = 'b9dba62b3f0036504d6d3b96b3612bd3c712a5ca275df8d3d3fc6e28445063aa'
SCOPE = {'initial_cash': 1000000, 'fullCID': CID, 'item': 'EMN54-01',
         'cohort': 'cash_start_2022', 'window': {'start': '2022-01-04', 'end': '2022-12-30'}}
RESTORE_SHA = 'bc867ed9bda604379f4498f60eca4a9bf17c78a6e0124c4ac9eb1444cc6cfcb5'
CATALOG_SHA = 'cfe8148613935e237083622d71c64668aa6b0aeaa85c2ffbbf88c0d8dced1e81'
ARCHIVE_HELPER_SHA = '1a848350555b6711ec86187524771a0cec7e3fb4486fc17690f81355bdad8926'
CAS_ROOT = Path('//FNOS/backtesting_archive/quant_research/objects/sha256')
WORK = Path('//FNOS/backtesting_archive/quant_research/working') / B
READBACK = Path('//FNOS/backtesting_archive/quant_research/period_readbacks') / B


def fullref(path):
    path = Path(path).resolve()
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            digest.update(block)
    return {'path': str(path), 'sha256': digest.hexdigest(), 'bytes': path.stat().st_size}


def checked(reference, expected_sha=None):
    assert type(reference) is dict and set(reference) in ({'path', 'sha256'}, {'path', 'sha256', 'bytes'})
    actual = fullref(reference['path'])
    assert actual['sha256'] == reference['sha256']
    assert expected_sha is None or actual['sha256'] == expected_sha
    assert 'bytes' not in reference or type(reference['bytes']) is int and reference['bytes'] == actual['bytes']
    return Path(actual['path'])


def read(reference, expected_sha=None):
    return json.loads(checked(reference, expected_sha).read_text('utf-8-sig'))


def same_ref(left, right):
    assert checked(left) == checked(right) and left['sha256'] == right['sha256']


def main(args):
    assert not sys.flags.optimize
    assert Path.cwd().resolve() == P.resolve()
    assert Path(sys.executable).resolve() == Path('D:/miniconda3/envs/backtesting/python.exe').resolve()
    assert Path(os.environ['PYTHONPATH']).resolve() == (P / 'src').resolve()
    request_ref = json.loads(args.parent_request_ref)
    q = read(request_ref)
    assert q['schema'] == 'Root_native_stock54_2022_restored_six_archive_request_v1' and q['author'] == '/root'
    for flag in ('Root_actual_helper_and_all_restore_receipt_refs_read', 'Root_archive_only_authorized',
                 'Root_unique_Python_window_verified'):
        assert q[flag] is True, flag
    for flag in ('restore_copy_authorized', 'Pure_authorized', 'financial_authorized',
                 'Source_change_authorized', 'Central_research_status_write_authorized'):
        assert q[flag] is False, flag
    assert q['NAS_archive_write_authorized'] is True
    assert checked(q['helper_ref']) == Path(__file__).resolve() and q['scope'] == SCOPE
    checked(q['actual_process_window_proof_ref'])
    receipt = read(q['Root_actual_restore_receipt_ref'], RESTORE_SHA)
    assert receipt['schema'] == 'Root_native_stock54_2022_exact_six_literal_restore_receipt_v1'
    assert receipt['author'] == '/root' and receipt['status'] == 'passed_same_original_bytes_restored_exact6_paths_PENDING_PUBLIC_Pure'
    assert receipt['scope'] == SCOPE and receipt['original_paths_created'] == 6 and receipt['distinct_CAS_objects'] == 4
    assert receipt['all6_destinations_SHA_bytes_checked'] is True and receipt['PUBLIC_Pure_passed'] is False
    for key in ('financial_calls', 'Python_calls', 'API_calls', 'Central_calls', 'Source_changes',
                'NAS_writes', 'periods_completed_added'):
        assert receipt[key] == 0, key
    assert receipt['scientific_promotion'] is False and receipt['production_change'] is False
    for qkey, rkey in (('Root_actual_restore_authorization_ref', 'Root_authorization_ref'),
                      ('Root_PS_restore_driver_ref', 'Root_driver_ref'),
                      ('original_FALSE_restore_request_ref', 'original_FALSE_request_ref'),
                      ('original_transport_observation_ref', 'original_transport_observation_ref'),
                      ('original_catalog_ref', 'original_catalog_ref')):
        same_ref(q[qkey], receipt[rkey])
    auth = read(q['Root_actual_restore_authorization_ref'])
    assert auth['schema'] == 'Root_native_stock54_2022_exact_six_original_byte_restore_request_v1'
    assert auth['author'] == '/root' and auth['scope'] == SCOPE
    assert auth['status'] == 'actual_Root_read_and_exact_same_byte_copy_authorized_NO_Pure_or_Source'
    assert auth['Root_actual_transport_proof_and_all_six_original_refs_read'] is True and auth['Root_exact_byte_restore_authorized'] is True
    assert auth['PUBLIC_Pure_passed'] is False and auth['financial_authorized'] is False and auth['Source_change_authorized'] is False
    # Pre-copy authorization remains frozen, not rewritten to claim completion.
    assert auth['Root_actual_same_byte_restoration_completed'] is False and auth['Root_actual_restore_receipt_ref'] is None
    same_ref(auth['original_transport_requests_ref'], q['original_six_literal_requests_ref'])
    same_ref(auth['source_catalog_ref'], q['original_catalog_ref'])
    same_ref(auth['transport_observation_ref'], q['original_transport_observation_ref'])
    original_false = read(q['original_FALSE_restore_request_ref'])
    assert original_false['author'] is None and original_false['Root_exact_byte_restore_authorized'] is False
    assert original_false['scope'] == SCOPE and original_false['PUBLIC_Pure_passed'] is False
    obs = read(q['original_transport_observation_ref'])
    assert obs['author'] == '/root/native_scope' and obs['scope'] == SCOPE
    assert obs['literal_count'] == 6 and obs['distinct_CAS_SHA_count'] == obs['CAS_complete_SHA_matches'] == 4
    assert obs['exact_target_missing_count'] == 6  # Historical before-copy observation, not current missing.
    listing = read(q['original_six_literal_requests_ref'])
    assert listing['schema'] == 'finite_native54_2022_six_original_CAS_transport_requests_v1'
    assert listing['request_count'] == len(listing['refs']) == 6 and listing['distinct_content_SHAs'] == 4
    same_ref(listing['original_catalog_ref'], q['original_catalog_ref'])
    catalog = read(q['original_catalog_ref'], CATALOG_SHA)
    assert catalog['items']['EMN54-01']['candidate_id'] == CID
    expected_keys = {(d, t) for d in ('-1', '0', '1') for t in ('formation_receipt', 'frozen_targets')}
    indexed = {(r['direction'], r['table']): r for r in listing['refs']}
    copied = {(r['direction'], r['table']): r for r in receipt['records']}
    authorized = {(r['direction'], r['table']): r for r in auth['entries']}
    observed = {(r['direction'], r['table']): r for r in obs['rows']}
    assert len(receipt['records']) == len(auth['entries']) == len(obs['rows']) == 6
    assert set(indexed) == set(copied) == set(authorized) == set(observed) == expected_keys
    restored_refs, CAS_refs, verified = [], {}, []
    for direction, table in sorted(expected_keys):
        key = (direction, table)
        original = catalog['items']['EMN54-01']['directions'][direction]['original_refs'][table]
        row = copied[key]
        assert row['original_ref'] == indexed[key]['original_ref'] == authorized[key]['original_ref'] == observed[key]['original_ref'] == original
        assert row['overwrite'] is False and row['exact_original_SHA_and_bytes_passed'] is True
        assert authorized[key]['Root_explicit_restore_authorized'] is True and authorized[key]['overwrite_existing_target_authorized'] is False
        destination, CAS = row['actual_restored_destination_ref'], row['actual_CAS_ref']
        same_ref(destination, original)
        same_ref(CAS, authorized[key]['CAS_source_ref'])
        digest = original['sha256']
        assert len(digest) == 64 and checked(CAS) == (CAS_ROOT / digest[:2] / digest[2:4] / digest).resolve()
        assert CAS['sha256'] == destination['sha256'] == digest
        assert CAS['bytes'] == destination['bytes'] == authorized[key]['expected_original_bytes_from_same_SHA_CAS']
        assert CAS['bytes'] == observed[key]['CAS_observation']['observed_bytes']
        restored_refs.append(destination)
        if digest in CAS_refs:
            assert CAS == CAS_refs[digest]
        else:
            CAS_refs[digest] = CAS
        verified.append({'direction': direction, 'table': table, 'original_ref': original,
                         'actual_restored_ref': destination, 'actual_CAS_ref': CAS})
    assert len(restored_refs) == 6 and len(CAS_refs) == 4
    assert sum(r['bytes'] for r in restored_refs) == receipt['copied_bytes'] == 164577
    for item in receipt['original_failures']:
        assert item['failures'] == catalog['items']['EMN54-01']['directions'][item['direction']]['failures']
    assert len(receipt['original_failures']) == 3 and receipt['preserved_boundary']
    archive_path = checked(q['existing_archive_helper_ref'], ARCHIVE_HELPER_SHA)
    assert archive_path == (P / 'tools/research' / B / 'archive_c112_and_adopt_c113.py').resolve()
    leaf = q['destination_leaf']
    assert type(leaf) is str and leaf.startswith('Root-native-stock54-2022-exact-six-restoration-archive-')
    assert '/' not in leaf and '\\' not in leaf
    out, back = WORK / leaf, READBACK / leaf
    assert not out.exists() and not back.exists(), 'Preserve prior archive/readback; no retry overwrite'
    # Only approved finite archival imports; no ledger/session/Pure/account code.
    sys.path.insert(0, str(P / 'tools/research' / B))
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import write_json
    from archive_c112_and_adopt_c113 import archive
    assert Path(archive.__code__.co_filename).resolve() == archive_path
    store = CentralStore()
    out.mkdir()
    verification = out / 'verified-six-original-byte-transports.json'
    write_json(verification, {'status': 'verified_exact6_restored_original_bytes_only_NOT_PUBLIC_Pure',
        'Root_archive_authorization_ref': request_ref, 'Root_actual_restore_receipt_ref': q['Root_actual_restore_receipt_ref'],
        'scope': SCOPE, 'records': verified, 'copied_or_restored_by_this_tool': 0,
        'Pure_calls': 0, 'financial_calls': 0, 'Source_changes': 0,
        'Central_research_status_writes': 0, 'new_periods': 0, 'scientific_promotion': False})
    refs = [request_ref, fullref(__file__), fullref(verification),
            *[q[k] for k in ('Root_actual_restore_receipt_ref', 'Root_actual_restore_authorization_ref',
                'Root_PS_restore_driver_ref', 'original_FALSE_restore_request_ref', 'original_transport_observation_ref',
                'original_catalog_ref', 'original_six_literal_requests_ref', 'existing_archive_helper_ref',
                'actual_process_window_proof_ref')], *restored_refs, *CAS_refs.values()]
    proof = q['Root_actual_restore_receipt_ref']
    archive(store, refs, back, out / 'archive.json',
            {'proof_ref': {'path': proof['path'], 'sha256': proof['sha256']}, 'new_funds': 0,
             'Pure_calls': 0, 'Source_changes': 0, 'Central_research_status_writes': 0,
             'exact_restored_literals': 6, 'distinct_original_CAS_contents': 4,
             'transport_archive_does_not_certify_PIT_rights_or_science': True})
    # archive() verifies every independent readback file/receipt SHA; here also
    # recheck original destinations/CAS still match, without copying/restoring.
    for r in [*restored_refs, *CAS_refs.values()]:
        checked(r)
    result = read(fullref(out / 'archive.json'))
    assert result['status'] == 'passed'
    same_ref(result['proof_ref'], proof)
    print(json.dumps({'archive_ref': fullref(out / 'archive.json'), 'verification_ref': fullref(verification),
                      'Root_original_restore_ref': proof, 'STOP_before_PUBLIC_Pure': True,
                      'Source_changes': 0, 'financial_calls': 0}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--Root-archive-restored-six', action='store_true')
    parser.add_argument('--parent-request-ref')
    args = parser.parse_args()
    if not args.Root_archive_restored_six:
        print('DEFAULT STOP: no archive imports/writes, Pure/Source/research/account calls')
    else:
        assert args.parent_request_ref
        main(args)
