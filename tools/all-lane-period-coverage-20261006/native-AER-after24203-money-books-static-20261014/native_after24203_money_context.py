"""Frozen Parent evidence validation shared by money and saved-book readers.

Importing this file makes no quant, storage, workflow or financial calls.
"""
from pathlib import Path
from copy import deepcopy
import importlib.util
import os
import sys

P = Path('D:/git/quant-research-period-coverage-20261006')
WG = Path('D:/git/quant-research-period-history-scopes-20261006')
B = 'all-lane-period-coverage-20261006'
O = P / 'artifacts' / B
H = P / 'tools/research' / B
LANE = 'adaptive_etf_rotation'
SELECTION = WG / 'reports' / B / 'native-AER-after24203-finite13-PURE-static-20261014/selection.json'
SELECTION_SHA = 'ac0b15273b6f195f1404be80682ab5e6d2c2061d29bc130ef94c556af2364626'
MONEY_NAME = 'native-AER-after24203-original-period-Source180-v3-20261014'
READ_NAME = 'native-AER-after24203-original-book-read-Source180-v3-20261014'
FIRST = ('AER242-04', 'cash_start_2025')
SECTORS = ('512480.SH', '512880.SH', '512800.SH', '512660.SH', '159928.SZ', '512170.SH')


def environment():
    assert Path.cwd().resolve() == P.resolve()
    assert Path(sys.executable).resolve() == Path('D:/miniconda3/envs/backtesting/python.exe').resolve()
    if sys.flags.optimize:
        raise RuntimeError('Root actual finance/read requires Python optimization disabled')
    assert os.environ.get('PYTHONPATH')
    assert Path(os.environ['PYTHONPATH']).resolve() == (P / 'src').resolve()
    sys.path.insert(0, str(H))
    import quant_research
    assert Path(quant_research.__file__).resolve().is_relative_to(P / 'src')


def ref(path):
    from quant_research.adapters.storage import file_hash
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def verified_path(r):
    from quant_research.adapters.storage import file_hash
    assert file_hash(r['path']) == r['sha256'], r['path']
    if 'bytes' in r:
        assert Path(r['path']).stat().st_size == r['bytes'], r['path']
    return Path(r['path'])


def read(r):
    from quant_research.adapters.storage import read_json
    return read_json(verified_path(r))


def same_ref(left, right):
    # Transport may add byte metadata; both full hashes and any bytes stay checked.
    assert verified_path(left).resolve() == verified_path(right).resolve()
    assert left['sha256'] == right['sha256']


def load(args, operation_mode):
    """Read only Parent-authored actual references; never manufacture missing gates."""
    from quant_research.continuity.contracts import canonical_hash, runtime_identity
    from quant_research.continuity.delivery import candidate_identity
    from quant_research import runner
    selection = read({'path': str(SELECTION), 'sha256': SELECTION_SHA})
    selected = deepcopy(next(c for c in selection['cases'] if (c['item_id'], c['cohort']) == (args.item, args.cohort)))
    definition = next(d for d in selection['definitions'] if d['item_id'] == args.item)
    selected['complete_experiment_sha256'] = definition['complete_experiment_sha256_from_admitted_Source180']
    link_ref = {'path': args.parent_input_link, 'sha256': args.parent_input_link_sha256}
    link = read(link_ref)
    inputs, ia = read(link['result_ref']), read(link['archive_ref'])
    assert ia['status'] == 'passed' and ia['proof_ref'] == link['result_ref']
    assert inputs['schema'] == 'Root_frozen_AER_after24203_one_money_Source180_v1'
    assert inputs['source_values_adoption_ref'] == read(inputs['Parent_adoption_ref'])['source_values_adoption_ref']
    source_values_gate(read(inputs['Parent_adoption_ref']))
    assert inputs['status'] == 'authorized_one_exact_scope_STOP_after_material'
    assert inputs['author'] == '/root' and inputs['Source_version'] == 180
    assert inputs['selection_ref']['sha256'] == SELECTION_SHA and read(inputs['selection_ref']) == selection
    assert (inputs['item_id'], inputs['cohort'], inputs['candidate_id'], inputs['window']) == (
        args.item, args.cohort, selected['candidate_id'], selected['window'])
    source, sa = read(inputs['source_result_ref']), read(inputs['source_archive_ref'])
    assert source['Source_version'] == 180 and source['Source180_actual_full_preflight']['status'] == 'passed'
    assert source['new_funds'] == source['old_accounts_recomputed'] == 0
    assert source['original_scope_plan_accounts_deliveries_preserved'] is True
    assert sa['status'] == 'passed' and sa['proof_ref'] == inputs['source_result_ref']
    pure, pa = read(inputs['pure_result_ref']), read(inputs['pure_archive_ref'])
    assert pure['status'] == 'passed_actual_after24203_original13_PURE_Source180_STOP_before_money'
    validate_actual_pure(inputs['pure_result_ref'], inputs['pure_archive_ref'], selection, inputs['Parent_adoption_ref'])
    assert pure['Source_version'] == 180 and len(pure['cells']) == len(pure['requests']) == 13
    assert pure['financial_calls'] == pure['Source_changes'] == pure['research_ledger_writes'] == 0
    assert pa['status'] == 'passed' and pa['proof_ref'] == inputs['pure_result_ref']
    assert pure['selection_ref']['sha256'] == SELECTION_SHA
    pure_fresh = read(pure['source_fresh_input_ref'])
    assert pure_fresh['schema'] == 'Root_frozen_AER_after24203_exact13_PURE_v1'
    assert pure_fresh['Source_version'] == 180 and pure_fresh['parent_author'] == '/root'
    current_rep_result = read(pure_fresh['current_representative_result_ref'])
    current_rep_archive = read(pure_fresh['current_representative_archive_ref'])
    assert current_rep_result['status'] == 'passed_actual_Source180_current_representative_and_batch_gate'
    assert current_rep_result['Source_version'] == 180
    assert current_rep_archive['status'] == 'passed' and current_rep_archive['proof_ref'] == pure_fresh['current_representative_result_ref']
    assert current_rep_result['representative_ref'] == inputs['current_representative_ref'] == pure_fresh['current_validation_ref']
    mandate, provider = read(pure['current_mandate_ref']), read(pure['current_provider_ref'])
    assert read(source['new_mandate_ref']) == mandate
    assert mandate['benchmarks'][mandate['target']] == provider
    assert source['runtime'] == pure['current_runtime'] == runtime_identity()
    assert runner.code_identity() == pure['current_code']
    baseline = read(selection['Source180_snapshot_only']['current_provider_ref'])
    for k in ('entrypoint', 'function', 'config', 'strategy_id'):
        assert provider[k] == baseline[k], ('Source180 target descriptor changed', k)
    actual_catalog_ref = provider['config']['previous_provider']['config']['previous_config']['original']['catalog_ref']
    actual_catalog_path = verified_path(actual_catalog_ref)
    verified_path(selection['catalog_ref'])
    assert selection['catalog_ref'] == {**actual_catalog_ref, 'bytes': actual_catalog_path.stat().st_size}
    catalog = read(selection['catalog_ref'])
    assert selection['catalog_ref']['sha256'] == 'bdc51dc6476fe1367500235f9524bb06bc27d456e676f18e6ddd828329246ac2'
    assert len(catalog['codes']) == 51  # Exact saved physical target carrier, not the 44-asset mathematical Base.
    assert source['run_id'] == inputs['run_id'] and source['started_at'] == inputs['started_at']
    adoption = read(inputs['Parent_adoption_ref'])
    assert adoption['author'] == '/root' and adoption['status'] == 'accepted_actual_pure_and_current_representative_before_native_money'
    validate_money_authorization(inputs['Parent_adoption_ref'], args.item, args.cohort, selection)
    assert adoption['Source_version'] == 180 and adoption['selection_ref']['sha256'] == SELECTION_SHA
    assert adoption['pure_result_ref'] == inputs['pure_result_ref']
    assert adoption['representative_ref'] == inputs['current_representative_ref']
    case_key = lambda c: (c['item_id'], c['cohort'], c['candidate_id'], c['window']['start'], c['window']['end'])
    assert {case_key(c) for c in adoption['accepted_cases']} == {case_key(c) for c in selection['cases']}
    assert len(adoption['accepted_cases']) == 13
    representative = read(inputs['current_representative_ref'])
    from quant_research.continuity.session import REPRESENTATIVE_STEPS
    assert set(representative['steps']) == set(REPRESENTATIVE_STEPS) and representative['account_refs']
    for step in representative['steps'].values():
        assert step['status'] == 'passed' and step['evidence_refs']
        for r in step['evidence_refs']:
            verified_path(r)
    # Receipt has step statuses, no invented top-level "status".
    # Native validate_representative still loads/audits its real accounts below.
    cell = next(c for c in pure['requests'] if (c['item_id'], c['cohort']) == (args.item, args.cohort))
    frozen_ref = next(c['result_ref'] for c in pure['cells'] if (c['item_id'], c['cohort']) == (args.item, args.cohort))
    frozen = read(frozen_ref)
    assert frozen['status'] == 'passed_actual_pure_no_funds' and frozen['Source_version'] == 180
    request, route = read(cell['request_ref']), read(frozen['route_ref'])
    assert request['experiment'] == definition['full_experiment']
    assert candidate_identity(request['experiment']) == selected['candidate_id']
    assert canonical_hash(request['experiment']) == selected['complete_experiment_sha256'] == route['experiment_sha256']
    assert request['window'] == selected['window'] == route['window']
    assert request['mandate'] == mandate and request['runtime'] == pure['current_runtime']
    assert request['execution'] == mandate['execution'] and request['execution']['initial_cash'] == 50000
    route_catalog_ref = route['config']['catalog_ref']
    verified_path(route_catalog_ref)
    assert route_catalog_ref in (actual_catalog_ref, selection['catalog_ref'])
    assert len(frozen['all_12_original_roles']) == 12 and frozen['native_account_job_count'] == 9
    verified_path(inputs['process_guard_ref'])
    verified_path(inputs['inspected_process_receipt_ref'])
    operation = operation_gate(args, operation_mode)
    op = operation['request']
    same_ref(op['original_financial_authorization_ref'], inputs['Parent_adoption_ref'])
    assert inputs['operation_association_ref'] == operation['request_ref']
    assert inputs['process_guard_ref'] == op['operation_process_guard_ref']
    assert inputs['inspected_process_receipt_ref'] == op['operation_process_receipt_ref']
    operation['guard']()  # v12 operation check; not a claim that old v11 passes.
    return {'selection': selection, 'selected': selected, 'definition': definition, 'input_link_ref': ref(args.parent_input_link),
        'link': link, 'inputs': inputs, 'source': source, 'pure': pure, 'mandate': mandate, 'provider': provider,
        'frozen': frozen, 'frozen_ref': frozen_ref, 'cell': cell, 'request': request, 'route': route, 'catalog': catalog,
        'pure_fresh': pure_fresh, 'authorization': adoption,
        'guard': operation['guard'], 'operation': operation}


def expected_participation(context, role):
    assert role in ('candidate', 'matched')
    return context['selected']['roles'][role]['implementation']['participation']


def pure_role(context, role):
    if role.startswith('base:candidate'):
        role = 'Base' + role[len('base:candidate'):]
    return next(r for r in context['frozen']['all_12_original_roles'] if r['role'] == role)


def execution_identity(context, role):
    # The existing runner binds its candidate prepare_check into account identity
    # before calculation (runner.py), while pure role identities precede this.
    # Do not call the prepared ID an executed ID or omit that scientific binding.
    identity = deepcopy(pure_role(context, role)['prepared_native_identity'])
    if role in ('candidate', 'candidate_cost', 'candidate_delay'):
        identity['implementation_check'] = context['frozen']['directions'][0]['actual_implementation_check']
    return identity


def add_cli(parser, opt_in):
    parser.add_argument(opt_in, action='store_true')
    parser.add_argument('--item')
    parser.add_argument('--cohort')
    parser.add_argument('--parent-input-link')
    parser.add_argument('--parent-input-link-sha256')
    parser.add_argument('--operation-request'); parser.add_argument('--operation-request-sha256')


def require_cli(parser, args):
    if not all((args.item, args.cohort, args.parent_input_link, args.parent_input_link_sha256, args.operation_request, args.operation_request_sha256)):
        parser.error('Parent frozen case input link, SHA, item and cohort required; no calls.')

# This is a new batch. Old actual review bindings never open its remaining cases.
# New actual PURE has not run. Root immutable new authorization must pin it.
PURE_LINK = WG / 'reports' / B / 'native-AER-after24203-pure-20261014/actual-pure-link.json'
INPUT_NAME = 'native-AER-after24203-parent-one-money-inputs-Source180-v3-20261014'
ITEMS = ('AER242-04','AER242-05','AER243-01','AER243-02','AER243-03','AER243-04','AER243-05')
CASES = [(i,c) for i in ITEMS for c in ('cash_start_2025','cash_start_2026')
         if (i,c) != ('AER243-01','cash_start_2026')]


def validate_actual_pure(pure_ref, archive_ref, selection, authorization_ref):
    from quant_research.continuity.contracts import canonical_hash
    approval = read(authorization_ref)
    assert approval['schema'] == 'Root_AER_after24203_exact13_money_authorization_v1'
    assert approval['author'] == '/root' and approval['actual_Root_full_helper_and_PURE_review'] is True
    assert approval['status'] == 'accepted_actual_pure_and_current_representative_before_native_money'
    assert pure_ref == approval['pure_result_ref'] and archive_ref == approval['pure_archive_ref']
    assert all(isinstance(r['sha256'], str) and len(r['sha256']) == 64 for r in (pure_ref, archive_ref))
    pure, arc = read(pure_ref), read(archive_ref)
    assert isinstance(approval['actual_Pure_archive_file_count'], int) and approval['actual_Pure_archive_file_count'] > 0
    assert arc['status'] == 'passed' and arc['proof_ref'] == pure_ref and arc['files'] == approval['actual_Pure_archive_file_count']
    assert pure['before'] == pure['after'] and pure['prepared_role_identities'] == 156
    assert pure['selection_ref']['sha256'] == SELECTION_SHA and read(pure['selection_ref']) == selection
    assert [(c['item_id'], c['cohort']) for c in selection['cases']] == CASES
    assert [(c['item_id'], c['cohort']) for c in pure['cells']] == CASES
    assert [(c['item_id'], c['cohort']) for c in pure['requests']] == CASES
    assert len(selection['definitions']) == 7 and pure['Source_version'] == 180
    ids = 0
    for result in pure['cells']:
        frozen = read(result['result_ref'])
        assert frozen['status'] == 'passed_actual_pure_no_funds' and frozen['Source_version'] == 180
        assert frozen['financial_calls'] == frozen['Source_changes'] == frozen['research_ledger_writes'] == 0
        assert frozen['native_account_job_count'] == 9 and frozen['Base_alias_count'] == 3
        assert len(frozen['directions']) == 3 and len(frozen['all_12_original_roles']) == 12
        assert all(d['preflight']['status'] == 'passed' for d in frozen['directions'])
        assert all(d['actual_implementation_check']['status'] == 'passed' for d in frozen['directions'][:2])
        assert frozen['Source_frozen_Base_receipt_exact'] is True
        assert frozen['C889_mathematical_Base_targets_exact_after_original_zero_columns'] is True
        assert frozen['C889_full_receipt_equality_claimed'] is False
        roles = {r['role']: r for r in frozen['all_12_original_roles']}
        assert len(roles) == 12 and len({r['prepared_native_id'] for r in roles.values()}) == 9
        for row in roles.values():
            assert canonical_hash(row['prepared_native_identity']) == row['prepared_native_id']
            assert row['executed'] is False
            ids += 1
        for suffix in ('', '_cost', '_delay'):
            assert roles['Base' + suffix]['prepared_native_identity'] == roles['reverse' + suffix]['prepared_native_identity']
    assert ids == 156
    return pure


def validate_money_authorization(reference, item, cohort, selection):
    authorization = read(reference)
    assert authorization['schema'] == 'Root_AER_after24203_exact13_money_authorization_v1'
    assert authorization['author'] == '/root' and authorization['actual_Root_full_helper_and_PURE_review'] is True
    assert authorization['status'] == 'accepted_actual_pure_and_current_representative_before_native_money'
    assert authorization['financial_calls_authorized'] is True and authorization['Source_changes_authorized'] is False
    assert authorization['Source_version'] == 180 and authorization['selection_ref']['sha256'] == SELECTION_SHA
    assert read(authorization['selection_ref']) == selection
    assert authorization.get('pure_result_ref') and authorization.get('pure_archive_ref')
    source_values_gate(authorization)
    assert authorization['run_id'] == 'research-period-aer-20261006'
    assert authorization['started_at'] == '2026-10-07T01:12:05.456614+00:00'
    assert [(c['item_id'], c['cohort'], c['candidate_id'], c['window']) for c in authorization['accepted_cases']] == [
        (c['item_id'], c['cohort'], c['candidate_id'], c['window']) for c in selection['cases']]
    assert len(authorization['accepted_cases']) == 13 and (item, cohort) in CASES
    mode = 'first_money' if (item, cohort) == FIRST else 'rest12_after_first_actual_review_binding'
    assert mode in authorization['authorized_modes']
    assert set(authorization['authorized_modes']) <= {'first_money', 'rest12_after_first_actual_review_binding', 'saved_books_read'}
    if mode != 'first_money':
        assert authorization['first_original_books_actual_agent_read_and_Root_bound'] is True
        assert authorization.get('first_actual_economic_binding_ref')
    if mode == 'first_money':
        assert authorization['stage'] == 'first_only'
        assert set(authorization['authorized_modes']) == {'first_money', 'saved_books_read'}
        assert authorization['first_original_books_actual_agent_read_and_Root_bound'] is False
        assert authorization['first_actual_economic_binding_ref'] is None
    else:
        assert authorization['stage'] == 'rest12_after_first_bound'
        assert set(authorization['authorized_modes']) == {'rest12_after_first_actual_review_binding', 'saved_books_read'}
        assert authorization['actual_Root_first_agent_report_and_PUBLIC_binding_read'] is True
        verified_path(authorization['first_actual_agent_report_ref'])
        verified_path(authorization['first_actual_agent_review_proof_ref'])
        first_arc = read(authorization['first_actual_economic_binding_archive_ref'])
        assert first_arc['status'] == 'passed'
        same_ref(first_arc['proof_ref'], authorization['first_actual_economic_binding_ref'])
        first = read(authorization['first_actual_economic_binding_ref'])
        assert first['status'] == 'passed' and first['actual_reviewed_comparisons'] == 1 and len(first['bindings']) == 1
        binding = first['bindings'][0]
        assert (binding['item'], binding['cohort']) == FIRST
        review = read(binding['review_ref'])
        assert review['report_ref'] == authorization['first_actual_agent_report_ref']
        assert authorization['first_actual_agent_review_proof_ref'] in review['evidence_refs']
        assert review['candidate_id'] == selection['cases'][0]['candidate_id'] and review['comparison_id'] == binding['comparison_id']
        report = verified_path(authorization['first_actual_agent_report_ref'])
        assert report.suffix.lower() == '.md' and report.read_text(encoding='utf-8').strip()
    tool_root = Path(__file__).resolve().parent  # Only this new finite original13 package.
    expected = {tool_root / n for n in ('native_after24203_money_context.py',
        'execute_native_AER_after24203_Source180.py', 'read_native_AER_after24203_Source180_original_books.py',
        'freeze_native_AER_after24203_one_money.py')}
    assert len(authorization['tool_refs']) == 4
    assert {verified_path(r).resolve() for r in authorization['tool_refs']} == expected
    expected_helpers = {H / n for n in ('verify_native_AER_json_checkpoint_20261013.py',
        'run_aer_period_supplement_v4.py', 'read_c1095_AER_finite_original_books_v4.py',
        'c1170_inspected_process_guard_v12.py', 'archive_c112_and_adopt_c113.py')}
    assert len(authorization['existing_helper_dependency_refs']) == 5
    assert {verified_path(r).resolve() for r in authorization['existing_helper_dependency_refs']} == expected_helpers
    return authorization
def source_values_gate(authorization):
    assert authorization['actual_Root_after24203_source_value_chain_read'] is True
    adoption_ref = authorization['source_values_adoption_ref']
    adoption = read(adoption_ref)
    assert adoption['schema'] == 'Root_AER_after24203_actual_source_adoption_v1'
    assert adoption['author'] == '/root' and adoption['status'] == 'adopted_actual_source_values_only_not_PURE_or_funds'
    assert adoption['Source_version'] == 180 and adoption['case_count'] == 13 and adoption['definition_count'] == 7
    assert adoption['financial_calls'] == adoption['Source_changes'] == 0
    assert adoption['selection_ref']['sha256'] == SELECTION_SHA
    assert adoption['actual_Root_all26_source_roles_and_ready_ranges_read'] is True
    assert adoption['actual_Root_original44_Base_and_source_formula_read'] is True
    assert adoption['actual_Root_complete_wrapper_diff_read'] is True
    values, arc = read(adoption['source_result_ref']), read(adoption['source_archive_ref'])
    assert values['schema'] == 'AER_after24203_exact13_source_value_read_v1'
    assert values['status'] == 'passed_source_values_and_original_readiness_only_pending_Root_adoption'
    assert values['case_count'] == 13 and values['role_count'] == len(values['rows']) == 26
    assert values['financial_calls'] == values['API_calls'] == values['Source_changes'] == values['central_research_writes'] == 0
    assert arc['status'] == 'passed'
    assert verified_path(arc['proof_ref']).resolve() == verified_path(adoption['source_result_ref']).resolve()
    assert arc['proof_ref']['sha256'] == adoption['source_result_ref']['sha256']
    aa = read(authorization['source_values_adoption_archive_ref'])
    assert aa['status'] == 'passed' and aa['proof_ref']['sha256'] == adoption_ref['sha256']
    assert verified_path(aa['proof_ref']).resolve() == verified_path(adoption_ref).resolve()
    read(adoption['source_link_ref'])
    return adoption


REMAINING12 = CASES[1:]
V3_TOOL_NAMES = ('native_after24203_money_context.py','freeze_native_AER_after24203_one_money.py',
    'execute_native_AER_after24203_Source180.py','read_native_AER_after24203_Source180_original_books.py',
    'run_native_AER_after24203_remaining12_money_numeric.py')
V12_GUARD = H / 'c1170_inspected_process_guard_v12.py'
V12_SHA = '3a146565861ca729def582c2c6b3d198d2323715367e56098d1253033b54b440'
V12_RECEIPT = O / 'c1170-inspected-external-processes-v12.json'
V12_RECEIPT_SHA = '326cd0f60960f671f298741ece90e9efdcc2dfb1dcb70ce757b92eec517226ec'


def operation_evidence(operation):
    r = operation['request']
    return [operation['request_ref'],r['operation_process_guard_ref'],r['operation_process_receipt_ref'],
            r['original_financial_authorization_ref'],*r['v3_tool_refs']]


def operation_gate(args, mode):
    assert args.operation_request and args.operation_request_sha256
    rr = ref(args.operation_request)
    assert rr['sha256'] == args.operation_request_sha256
    r = read(rr)
    assert r['schema'] == 'Root_AER_after24203_explicit_original13_operation_v1'
    assert r['author'] == '/root' and r['status'] == 'accepted_actual_guard_v12_explicit_original13_operation'
    assert r['actual_Root_full_source_and_guard_receipt_read'] is True and r['operation_authorized'] is True
    assert r['Source_changes_authorized'] is False and r['Source_version'] == 180
    assert r['selection_ref'] == ref(SELECTION)
    assert r['run_id'] == 'research-period-aer-20261006'
    assert r['started_at'] == '2026-10-07T01:12:05.456614+00:00'
    assert r['original_case_order'] == [list(c) for c in CASES] and len(CASES) == 13
    key = (args.item,args.cohort)
    assert mode in r['authorized_operation_modes']
    assert r['financial_calls_authorized'] is True
    if r['phase'] == 'first_only':
        assert key == FIRST and set(r['authorized_operation_modes']) == {'freeze_one','money_one','saved_books_read'}
    else:
        assert r['phase'] == 'rest12_after_first_actual_economic_binding'
        assert key in REMAINING12 and len(REMAINING12) == 12
        assert set(r['authorized_operation_modes']) == {'freeze_one','money_one','saved_books_read','remaining12_batch'}
    selection = read(ref(SELECTION))
    validate_money_authorization(r['original_financial_authorization_ref'],args.item,args.cohort,selection)
    if hasattr(args,'root_authorization'):
        assert args.root_authorization == r['original_financial_authorization_ref']['path']
        assert args.root_authorization_sha256 == r['original_financial_authorization_ref']['sha256']
    tool_root = Path(__file__).resolve().parent
    assert len(r['v3_tool_refs']) == 5
    assert {verified_path(x).resolve() for x in r['v3_tool_refs']} == {tool_root/n for n in V3_TOOL_NAMES}
    assert ref(__file__) in r['v3_tool_refs']
    for x in operation_evidence({'request':r,'request_ref':rr}): verified_path(x)
    assert r['operation_process_guard_ref'] == ref(V12_GUARD) and r['operation_process_guard_ref']['sha256'] == V12_SHA
    assert r['operation_process_receipt_ref'] == ref(V12_RECEIPT) and r['operation_process_receipt_ref']['sha256'] == V12_RECEIPT_SHA
    spec = importlib.util.spec_from_file_location('Root_after24203_explicit_v12_operation_guard',V12_GUARD)
    module = importlib.util.module_from_spec(spec);sys.modules[spec.name] = module
    exec(compile(V12_GUARD.read_bytes(),str(V12_GUARD),'exec'),module.__dict__)
    assert Path(module.RECEIPT).resolve() == V12_RECEIPT.resolve() and module.SHA == V12_RECEIPT_SHA
    module.no_financial_process()
    return {'request':r,'request_ref':rr,'guard':module.no_financial_process}
