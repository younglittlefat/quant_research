"""Exact original next thirteen PURE scopes. Import makes no storage/quant calls."""
from pathlib import Path
from copy import deepcopy
import importlib.util
import os
import sys

P = Path('D:/git/quant-research-period-coverage-20261006')
WG = Path('D:/git/quant-research-period-history-scopes-20261006')
B = 'all-lane-period-coverage-20261006'
H = P / 'tools/research' / B
SELECTION = WG / 'reports' / B / 'native-AER-after24203-finite13-PURE-static-20261014/selection.json'
SELECTION_SHA = 'ac0b15273b6f195f1404be80682ab5e6d2c2061d29bc130ef94c556af2364626'
PROVENANCE = SELECTION.with_name('input-substitution-closure.json')
PROVENANCE_SHA = 'fdbdbb5e54c7dff50ae85ab93f68235830854cc556cd486425993bcc18c27a44'
CHECKS = SELECTION.with_name('static-checks.json')
CHECKS_SHA = 'fb5c730601a2a5df2342a7c31fada682a6ec8f399f3188644e95b35356fe9f36'
BASELINE_Q = {'path': r'\\fnos\backtesting_archive\quant_research\working\all-lane-period-coverage-20261006\native-AER-next13-associated-v5-inputs-20261013\result.json',
              'sha256': '29b0b51f86932b09afe814a4136bc8c91556b0a115bc8e891a258727a358e811'}
FREEZE_NAME = 'native-AER-after24203-exact13-fresh-pure-inputs-20261014'
PURE_NAME = 'native-AER-after24203-exact13-actual-pure-20261014'
RUN_ID = 'research-period-aer-20261006'
STARTED_AT = '2026-10-07T01:12:05.456614+00:00'
SECTORS = ('512480.SH', '512880.SH', '512800.SH', '512660.SH', '159928.SZ', '512170.SH')
ITEMS = ('AER242-04','AER242-05','AER243-01','AER243-02','AER243-03','AER243-04','AER243-05')
EXPECTED_CASES = [(i,c) for i in ITEMS for c in ('cash_start_2025','cash_start_2026')
                  if (i,c) != ('AER243-01','cash_start_2026')]
EXPECTED = {
    'AER242-04': ({'159919.SZ':'holding','159920.SZ':'new_trade'},{'159919.SZ':'holding'}),
    'AER242-05': ({'159928.SZ':'new_trade','512170.SH':'new_trade'},{'159928.SZ':'new_trade','512170.SH':'new_trade'}),
    'AER243-01': ({'511260.SH':'holding','159919.SZ':'new_trade','510500.SH':'new_trade'},{'159919.SZ':'new_trade','510500.SH':'new_trade'}),
    'AER243-02': ({'512800.SH':'new_trade','512880.SH':'new_trade'},{'512800.SH':'new_trade','512880.SH':'new_trade'}),
    'AER243-03': ({'159919.SZ':'new_trade','510500.SH':'new_trade'},{'159919.SZ':'holding'}),
    'AER243-04': ({'511010.SH':'new_trade','511260.SH':'new_trade'},{'511010.SH':'new_trade','511260.SH':'holding'}),
    'AER243-05': ({'159928.SZ':'new_trade','512170.SH':'new_trade'},{'159928.SZ':'new_trade','512170.SH':'new_trade'}),
}
CODE242 = '1275e6d753b63d3a11493d0a333a60de22193e4dee15e8e1b47749a6c053dadf'
CODE243 = '5722e5c84544bf62aa4a7cdaf0ddf38d6bce952b1b708191f1736b56a42aa78e'
CODE243_OLD = '2fb20ed033ce91c400a1cfaedd1e84859f1bf7d2386d7239e1ec7a9d14f7e54c'
KINDS = {'AER242-04':('regional_correlation','regional_correlation'),
         'AER242-05':('sector_close_pressure','sector_close_pressure'),
         'AER243-01':('style_with_bond_core','size_hysteresis'),
         'AER243-02':('financial_unpriced_attention','financial_attention'),
         'AER243-03':('equity_session_repricing','equity_session_repricing'),
         'AER243-04':('equity_shock_duration','equity_shock_duration'),
         'AER243-05':('sector_downside_budget','sector_downside_budget')}
ZERO_COLUMNS = {'159561.SZ', '159612.SZ', '159948.SZ', '510190.SH', '512600.SH', '513030.SH', '513080.SH'}


def environment():
    assert Path.cwd().resolve() == P.resolve()
    assert Path(sys.executable).resolve() == Path('D:/miniconda3/envs/backtesting/python.exe').resolve()
    assert Path(os.environ.get('PYTHONPATH', '')).resolve() == (P / 'src').resolve()
    sys.path.insert(0, str(H))
    import quant_research
    assert Path(quant_research.__file__).resolve().is_relative_to(P / 'src')


def ref(path):
    from quant_research.adapters.storage import file_hash
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def verified_path(reference):
    from quant_research.adapters.storage import file_hash
    assert file_hash(reference['path']) == reference['sha256'], reference['path']
    if 'bytes' in reference:
        assert Path(reference['path']).stat().st_size == reference['bytes']
    return Path(reference['path'])


def read(reference):
    from quant_research.adapters.storage import read_json
    return read_json(verified_path(reference))


def load_selection():
    from quant_research.core.experiment import canonical_hash
    from quant_research.continuity.delivery import candidate_identity
    selection = read({'path': str(SELECTION), 'sha256': SELECTION_SHA})
    assert selection['case_count'] == 13 and selection['definition_count'] == 7
    assert [(c['item_id'], c['cohort']) for c in selection['cases']] == EXPECTED_CASES
    definitions = {d['item_id']: d for d in selection['definitions']}
    assert set(definitions) == set(ITEMS)
    native_manifest = read(selection['native_definition_manifest_ref'])
    provider_manifest = read(selection['provider_manifest_ref'])
    cases = deepcopy(selection['cases'])
    for definition in definitions.values():
        item = definition['item_id']
        exp = definition['full_experiment']
        assert candidate_identity(exp) == definition['candidate_id']
        assert canonical_hash(exp) == definition['complete_experiment_sha256_from_admitted_Source180']
        members = [m for m in native_manifest['members'] if m['lane'] == 'adaptive_etf_rotation'
                   and m['candidate_id'] == definition['candidate_id']]
        assert len(members) == 1 and members[0] == definition['native_member']
        assert members[0]['kind'] == 'frozen_central_identity'
        assert definition['original_controls'] == ['matched']
        assert set(definition['provider_roles']) == {'candidate', 'matched'}
        for direction, role in enumerate(('candidate', 'matched')):
            record = definition['provider_roles'][role]['local_provider_record']
            frozen_record = provider_manifest['providers'][definition['provider_roles'][role]['provider_id']]
            assert record == frozen_record  # Full original role record, never a candidate-number inference.
            original = record['original_provider']
            expected_code = frozen_record['original_provider']['entrypoint']['sha256']
            assert expected_code in (CODE242, CODE243, CODE243_OLD)
            assert record['local_entrypoint']['sha256'] == original['entrypoint']['sha256'] == expected_code
            verified_path(record['local_entrypoint'])
            for reference in record['local_dependencies']:
                verified_path(reference)
            assert original['function'] == 'prepare'
            assert original['config']['kind'] == KINDS[item][direction]
            expected_inner_role = frozen_record['original_provider']['config']['role']
            assert original['config']['role'] == expected_inner_role
            assert len(original['config']['execution_codes']) == 44
        assert len(definition['original_execution_codes']) == 44
        assert set(selection['physical_execution_codes']) - set(definition['original_execution_codes']) == ZERO_COLUMNS
    for case in cases:
        definition = definitions[case['item_id']]
        assert case['candidate_id'] == definition['candidate_id']
        assert case['original_roles'] == ['candidate', 'matched', 'deployed_base']
        # Derived in memory only; no frozen definition or selection byte changes.
        case['complete_experiment_sha256'] = definition['complete_experiment_sha256_from_admitted_Source180']
        for direction, role in enumerate(('candidate', 'matched')):
            saved = case['roles'][role]
            assert saved['annual_record']['status'] == 'prepared'
            assert saved['provider_id'] == definition['provider_roles'][role]['provider_id']
            assert saved['implementation']['participation'] == EXPECTED[case['item_id']][direction]
            assert set(saved['implementation']['required_instruments']) == set(EXPECTED[case['item_id']][direction])
            assert saved['implementation']['signal_start'] == case['window']['start']
    assert [(e['item_id'], e['cohort'], e['candidate_id']) for e in selection['excluded_already_complete']] == [
        ('AER243-01', 'cash_start_2026', 'f8b10a11f8ee933373c958bbd1209908079aaa5ce139add2a5a8a85098060a6c')]
    checks = read({'path': str(CHECKS), 'sha256': CHECKS_SHA})
    assert checks['unique_verified_paths'] == len(checks['checked_refs']) == 129 and not checks['failed_refs']
    for reference in checks['checked_refs']:
        verified_path(reference)
    return selection, definitions, cases


def origin_signal_inputs():
    # Exact bounded linkage to existing original v8 annual inputs; no source computation.
    provenance = read({'path': str(PROVENANCE), 'sha256': PROVENANCE_SHA})
    selection = read({'path': str(SELECTION), 'sha256': SELECTION_SHA})
    definitions = {d['item_id']: d for d in selection['definitions']}
    cases = {(c['item_id'], c['cohort']): c for c in selection['cases']}
    assert len(provenance['records']) == 156
    expected = {
        'batch_result_ref': ('5f6f28ea013955479e799cdc3464c680889dcb9bf73f14c78c636fa97a016f2a', '0bc5b9e3d559a2b4d015a54d8e74db8153aa9bd2cb79e4d8ea44e02df402187b'),
        'calendar_ref': ('1f8836ca7f1e9e1b1b46711c5ae0a4f9a346f98f3ffe78b68fb76fc63c83e165', '1f8836ca7f1e9e1b1b46711c5ae0a4f9a346f98f3ffe78b68fb76fc63c83e165'),
        'decisions_ref': ('411e0780b8c446ef76ebf89df54ddfbcf15cc7bfc26e83cfec251a0fd95dc9d7', 'bccd55626a4ee5c991b14ddc3a5f8be48acfcd512e324dde4d929468af8937ce'),
        'observed_ref': ('1ada2502dd0071ae730f3b787c806c43369646c3720de207fd7dc16e583edb9b', 'c66dac1fddf3b6c8802ea8b9ba0958b0ff4d9b346e14bc7832bee798a98a38b2'),
        'quote_ref': ('6d006e646eaf6f6740b8bf6e059a33c1d8c43332e4bcf0dc4e8389438c36d5fc', '5f2777f5e33ac05a14c2bacb202fd29678bd6acaece3ba3b48ed4c04a159a28f'),
        'risk_returns_ref': ('cb019d30cf9a8582987b08d3a7ee0308627c4af072757441b9a8cd492b91bfac', 'd3f5d75c2eaa770290e8d6ff362045fe74015eb3bb74da347d43334ab06f648a'),
    }
    def same_ref(left, right):
        # Added byte metadata must not change the exact path/fullSHA binding.
        assert left['sha256'] == right['sha256']
        assert Path(left['path']).resolve() == Path(right['path']).resolve()
    keys, unique = set(), {}
    protocols = {}
    for cell in selection['cases']:
        for role in ('candidate', 'matched'):
            r = cell['roles'][role]['source_preparation_protocol_ref']
            if cell['cohort'] in protocols:
                same_ref(r, protocols[cell['cohort']][0])
            else:
                protocols[cell['cohort']] = (r, read(r))
    for row in provenance['records']:
        key = (row['item_id'], row['cohort'], row['role'], row['field'])
        assert key not in keys and key[:2] in cases and row['role'] in ('candidate', 'matched')
        assert row['field'] in expected
        keys.add(key)
        original = row['original_local_ref']
        effective = row['effective_ref']
        assert (original['sha256'], effective['sha256']) == expected[row['field']]
        record = definitions[row['item_id']]['provider_roles'][row['role']]['local_provider_record']
        same_ref(original, record['local_inputs'][row['field']])
        group = (row['cohort'], row['field'])
        if group in unique:
            same_ref(effective, unique[group]['effective_ref'])
            assert row['substitution'] == unique[group]['substitution']
            assert row['support_manifest_ref'] == unique[group]['support_manifest_ref']
        else:
            unique[group] = row
    assert keys == {(i, c, r, f) for i, c in EXPECTED_CASES for r in ('candidate', 'matched') for f in expected}
    assert len(unique) == 12
    for (cohort, field), row in unique.items():
        protocol = protocols[cohort][1]
        assert protocol['cohort'] == cohort and protocol['accounts'] == 0 and protocol['mode'] == 'full'
        original, target = row['original_local_ref'], row['effective_ref']
        digest = original['sha256']
        override_owner = None
        for key in ('supplementary_inputs_ref', 'raw_feature_extension_ref', 'economic_feature_extension_ref',
                    'publication_extension_refs', 'monthly_extension_ref', 'balance_extension_ref',
                    'cash_extension_ref', 'boundary_extension_ref', 'prefix_extension_refs', 'final_prefix_extension_refs'):
            references = protocol.get(key, [])
            references = [references] if isinstance(references, dict) else references
            for reference in references:
                manifest = read(reference)
                if digest in manifest.get('overrides', {}):
                    override_owner = (reference, manifest['overrides'][digest]['extended_ref'])
        if override_owner is not None:
            same_ref(row['support_manifest_ref'], override_owner[0])
            same_ref(target, override_owner[1])
            assert row['substitution'] == 'override_precedes_returns_and_quotes'
        elif field in ('observed_ref', 'risk_returns_ref'):
            manifest = read(protocol['extended_returns_ref'])
            same_ref(target, manifest['input_extensions'][digest]['extended_ref'])
            same_ref(row['support_manifest_ref'], protocol['extended_returns_ref'])
            assert row['substitution'] == 'returns_extension'
        else:
            assert field == 'calendar_ref' and row['support_manifest_ref'] is None
            same_ref(original, target)
            assert row['substitution'] == 'original_local_materialization'
        verified_path(original); verified_path(target)
    return provenance


def approval(reference, stage, selection):
    document = read(reference)
    assert document['schema'] == 'Root_exact_AER_after24203_13_PURE_authorization_v1'
    assert document['author'] == '/root' and document['actual_Root_review_and_authorization'] is True
    assert document['status'] == 'authorized_exact_original13_PURE_only'
    assert stage in document['authorized_stages'] and set(document['authorized_stages']) <= {'freeze_requests', 'pure_prepare'}
    assert document['selection_ref']['sha256'] == SELECTION_SHA and read(document['selection_ref']) == selection
    assert document['run_id'] == RUN_ID and document['started_at'] == STARTED_AT and document['Source_version'] == 180
    assert document['financial_calls_authorized'] is False and document['Source_changes_authorized'] is False
    assert [(c['item_id'], c['cohort'], c['candidate_id'], c['window']) for c in document['accepted_cases']] == [
        (c['item_id'], c['cohort'], c['candidate_id'], c['window']) for c in selection['cases']]
    tool_root = Path(__file__).resolve().parent
    expected_tools = {tool_root / name for name in ('native_after24203_context.py',
        'freeze_native_AER_after24203_pure.py', 'prepare_native_AER_after24203_pure.py')}
    assert len(document['tool_refs']) == 3
    assert {verified_path(r).resolve() for r in document['tool_refs']} == expected_tools
    verified_path(document['process_guard_ref']); verified_path(document['inspected_process_receipt_ref'])
    assert isinstance(document['current_checkpoint'], dict) and document['current_checkpoint']['Source_version'] == 180
    return document


def guard(q):
    path = verified_path(q['process_guard_ref'])
    receipt = verified_path(q['inspected_process_receipt_ref'])
    module_spec = importlib.util.spec_from_file_location('Root_exact_after24203_guard', path)
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[module_spec.name] = module
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    assert Path(module.RECEIPT).resolve() == receipt.resolve() and module.SHA == q['inspected_process_receipt_ref']['sha256']
    return module.no_financial_process


def checkpoint(status, body, revision):
    from quant_research.core.experiment import canonical_hash
    return {'ledger_sha256': status['sha256'], 'ledger_sequence': status['sequence'],
            'full_state_sha256': canonical_hash(status['state']), 'metadata_body_sha256': canonical_hash(body),
            'session_revision': revision, 'Source_version': status['state']['active_version'],
            'run_id': body['run_id'], 'started_at': body['started_at'],
            'comparisons': len(body['comparisons']), 'deliveries': len(body['deliveries'])}