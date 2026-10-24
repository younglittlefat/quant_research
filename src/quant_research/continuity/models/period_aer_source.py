"""Original AER source/Pure preparation with spec-pinned dependencies; no accounts."""
from pathlib import Path
from copy import deepcopy
from datetime import datetime, timezone
from unittest.mock import patch
import json
import os
import sys
import time

STAGE_VERSION = 4


def _original_read(ctx, reference):
    from ..contracts import verify_ref
    from ...adapters.storage import read_json
    return read_json(verify_ref(reference, ctx.workspace))


def _expected_appended_session(body, binding_ref):
    """The original session API adds exactly one retained binding reference."""
    expected = deepcopy(body)
    previous_ref = expected.get('provider_execution_ref')
    if previous_ref is not None and previous_ref != binding_ref:
        expected.setdefault('provider_execution_history', []).append(previous_ref)
    expected['provider_execution_ref'] = binding_ref
    return expected


def qualify_sources(ctx, q):
    """Read the original producer's inputs; never generate or execute targets.

    Substitution order and readiness arithmetic are the frozen producer/245
    source-reader rules. The original receipt remains the readiness oracle;
    neither a fallback nor a zero-variance branch becomes a new source pass.
    """
    from copy import deepcopy
    import numpy as np
    import pandas as pd
    from ...adapters.central import read_evidence_operation
    from ...adapters.storage import read_json, write_json
    from ...core.experiment import canonical_hash
    from ..contracts import verify_ref
    from ..cell_spec import nas_output
    from ..cell_pipeline import reference
    assert q == _original_read(ctx, ctx.stage['request_ref'])
    assert q['author'] == '/root' and q['actual_owner_PID'] == os.getpid()
    assert q['source_only_authorized'] is True
    assert q['financial_calls_authorized'] is q['automatic_retry'] is False
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    guard.no_financial_process()
    output = nas_output(q['output_root'])
    assert not output.exists()
    sectors = ('512480.SH', '512880.SH', '512800.SH', '512660.SH', '159928.SZ', '512170.SH')
    cn, mid, red, ten, gold, fut, prod = ('159919.SZ', '510500.SH', '510880.SH',
        '511260.SH', '518880.SH', '159980.SZ', '512400.SH')
    codes_by_kind = {'gold_unconditional_overlay': (cn, ten, gold),
        'sector_diagonal_shrinkage': (ten, *sectors), 'metals_relative_pricing': (fut, prod),
        'sector_liquidity_proxy': sectors, 'style_estimated_continuation': (cn, mid, red),
        'style_fixed_reference': (cn, mid, red)}
    tick = time.perf_counter()
    with read_evidence_operation():
        probe = _original_read(ctx, q['readonly_contract_ref'])
        catalog = _original_read(ctx, q['catalog_ref'])
        cohort = q['cohort']
        period = catalog['cohorts'][cohort]
        manifest = _original_read(ctx, period['manifest_ref'])
        protocol = _original_read(ctx, manifest['protocol_ref'])
        inputs = _original_read(ctx, protocol['provider_inputs_ref'])
        old_source = _original_read(ctx, q['original_Source_values_ref'])
        assert all(row['sources'] == old_source['source_inputs']['real_Base_adapter_sources']
                   for row in probe['rows'])
        assert protocol['cohort'] == cohort and protocol['accounts'] == 0 and protocol['mode'] == 'full'
        assert probe['Source_version'] == q['Source_version']
        assert probe['financial_calls'] == probe['new_accounts'] == 0
        precedence = ('supplementary_inputs_ref', 'raw_feature_extension_ref',
            'economic_feature_extension_ref', 'publication_extension_refs', 'monthly_extension_ref',
            'balance_extension_ref', 'cash_extension_ref', 'boundary_extension_ref',
            'prefix_extension_refs', 'final_prefix_extension_refs')
        overrides = {}
        owners = {}
        for key in precedence:
            refs = protocol.get(key, [])
            refs = [refs] if isinstance(refs, dict) else refs
            for owner_ref in refs:
                owner = _original_read(ctx, owner_ref)
                for digest, value in owner.get('overrides', {}).items():
                    overrides[digest] = value['extended_ref']
                    owners[digest] = owner_ref
        returns = _original_read(ctx, protocol['extended_returns_ref'])['input_extensions']
        quotes = _original_read(ctx, protocol['extended_quote_variants_ref'])['quote_extensions']
        def effective(original):
            digest = original['sha256']
            if digest in overrides:
                result, owner, kind = overrides[digest], owners[digest], 'override_precedes_returns_and_quotes'
            elif digest in returns:
                result, owner, kind = returns[digest]['extended_ref'], protocol['extended_returns_ref'], 'returns_extension'
            elif digest in quotes:
                result, owner, kind = quotes[digest]['extended_ref'], protocol['extended_quote_variants_ref'], 'quote_extension'
            else:
                result, owner, kind = original, None, 'unchanged_original'
            verify_ref(result, ctx.workspace)
            return result, dict(original_ref=original, effective_ref=result,
                               support_manifest_ref=owner, substitution=kind)
        panels = {}
        def indexed(ref):
            key = ref['sha256']
            if key not in panels:
                frame = pd.read_parquet(verify_ref(ref, ctx.workspace))
                if 'trade_date' in frame:
                    frame = frame.set_index('trade_date')
                frame.index = pd.to_datetime(frame.index)
                assert frame.index.is_unique and frame.index.is_monotonic_increasing
                panels[key] = frame
            return panels[key]
        def finite(frame):
            return bool(np.isfinite(frame.to_numpy(dtype=float)).all())
        def observed_all(frame):
            return bool(frame.notna().all().all() and frame.eq(True).all().all())
        base = pd.read_parquet(verify_ref(catalog['base_targets_ref'], ctx.workspace))
        if 'formation_date' in base:
            base = base.set_index('formation_date')
        base.index = pd.to_datetime(base.index)
        rows, qualified = [], set()
        for case in probe['rows']:
            item = catalog['items'][case['item']]
            for role, pid in item['providers'].items():
                provider = inputs['providers'][pid]['original_provider']
                config = provider['config']
                kind = config['kind']
                assert kind in codes_by_kind
                math_codes = config['execution_codes']
                assert len(math_codes) == len(set(math_codes)) == 44
                mappings = {}
                refs = {}
                for field in ('risk_returns_ref', 'observed_ref', 'quote_ref'):
                    refs[field], mappings[field] = effective(config[field])
                ret, seen = indexed(refs['risk_returns_ref']), indexed(refs['observed_ref'])
                assert set(math_codes) <= set(ret) and set(math_codes) <= set(seen)
                raw_quotes = pd.read_parquet(verify_ref(refs['quote_ref'], ctx.workspace))
                assert {'trade_date', 'ts_code', 'raw_amount', 'raw_close'} <= set(raw_quotes)
                raw_quotes.trade_date = pd.to_datetime(raw_quotes.trade_date)
                assert not raw_quotes.duplicated(['trade_date', 'ts_code']).any()
                amount = raw_quotes.pivot(index='trade_date', columns='ts_code', values='raw_amount').sort_index()
                stored = period['providers'][pid]
                receipt = pd.read_parquet(verify_ref(stored['receipt_ref'], ctx.workspace))
                receipt.formation_date = pd.to_datetime(receipt.formation_date)
                assert len(receipt) == case['sessions'] and receipt.formation_date.is_unique
                required_source = list(codes_by_kind[kind])
                first = None
                all_dates = []
                for saved in receipt.itertuples(index=False):
                    day = saved.formation_date
                    risk = ret.loc[:day, math_codes].tail(63)
                    weights = base.loc[day, math_codes]
                    positive = list(weights.index[weights.to_numpy(float) > 0])
                    required = sorted(set(required_source) | set(positive))
                    observed63 = seen.reindex(index=risk.index, columns=required)
                    ready = len(risk) == 63 and finite(risk) and observed_all(observed63)
                    atoms = {}
                    if kind in ('metals_relative_pricing', 'style_estimated_continuation', 'style_fixed_reference'):
                        history = ret.loc[:day, required_source].tail(83)
                        mask = seen.reindex(index=history.index, columns=required_source)
                        ready = ready and len(history) == 83 and finite(history) and observed_all(mask)
                        if ready:
                            train, signal = history.iloc[:63], history.iloc[63:]
                            assert len(signal) == 20 and train.index.intersection(signal.index).empty
                            predictor = fut if kind == 'metals_relative_pricing' else cn
                            ys = (prod,) if kind == 'metals_relative_pricing' else (mid, red)
                            fits = {}
                            for y in ys:
                                x, values = train[predictor].to_numpy(float), train[y].to_numpy(float)
                                denominator = float(np.sum((x-x.mean())**2))
                                if denominator <= 1e-28:
                                    fits[y] = None
                                else:
                                    beta = float(np.sum((x-x.mean())*(values-values.mean()))/denominator)
                                    fits[y] = dict(alpha=float(values.mean()-beta*x.mean()), beta=beta,
                                                   x_centered_square_sum=denominator)
                            ready = all(fit is not None for fit in fits.values())
                            atoms = dict(OLS_fits=fits, history_rows=len(history), training_rows=63, signal_rows=20)
                    if kind == 'sector_liquidity_proxy':
                        amounts = amount.loc[:day, list(sectors)].tail(63)
                        amount_cny = amounts * 1000.
                        ready = ready and len(amount_cny) == 63 and finite(amount_cny) and bool((amount_cny.to_numpy()>0).all())
                        assert risk.index.equals(amounts.index)
                        atoms = dict(amount_CNY63_ready=ready, raw_amount_to_CNY=1000.)
                    assert isinstance(saved.risk_ready, (bool, np.bool_))
                    assert bool(saved.risk_ready) == bool(ready), (case['item'], role, str(day), 'original readiness mismatch')
                    if hasattr(saved, 'source_date_max') and not pd.isna(saved.source_date_max):
                        assert pd.Timestamp(saved.source_date_max) <= day
                    if first is None:
                        assert ready, (case['item'], role, 'first original source not ready')
                        first = dict(formation_date=str(day.date()), required=required,
                            ready_original_formula=bool(ready), original_fallback=bool(saved.base_fallback),
                            original_atoms=atoms)
                    all_dates.append(dict(formation_date=str(day.date()), ready_original_formula=bool(ready),
                                          original_fallback=bool(saved.base_fallback)))
                qualified.update(required_source)
                rows.append(dict(item=case['item'], role=role, provider_id=pid, kind=kind,
                    original_provider_ref=period['providers'][pid]['original_provider_ref'],
                    input_mappings=mappings, receipt_ref=stored['receipt_ref'], first=first,
                    all_original_readiness_and_fallbacks_verified=all_dates))
        output.mkdir(parents=True)
        observations = output/'observations.json'
        write_json(observations, dict(rows=rows, qualified_instruments=sorted(qualified),
            source_policy='Original245 readiness and exact producer input priority; retained T-close, no new PIT/capacity/science claim'))
        result = dict(schema='Root_original_AER_additional_source_qualification_v1', status='passed',
            author='/root', module_ref=ctx.stage_ref, readonly_contract_ref=q['readonly_contract_ref'],
            original_Source_values_ref=q['original_Source_values_ref'], Source_version=q['Source_version'],
            observations_ref=reference(observations), qualified_instruments=sorted(qualified),
            all_original_source_readiness_flags_exact=True, original_fallbacks_preserved=True,
            financial_calls=0, new_accounts=0, target_generations=0, PUBLIC_calls=0,
            first_vintage_PIT_or_capacity_certified=False, source_inputs_modified=False,
            wall_seconds=time.perf_counter()-tick)
        write_json(output/'result.json', result)
    guard.no_financial_process()
    return result


def current_saved_stage_profiles(ctx, q):
    """Refresh Source/runtime metadata for an unchanged admitted N/PUBLIC entry.

    The actual entry bytes, acceptance, fixed comparable key and gate roots are
    unchanged. This function cannot register/recover a gate or alter its clock.
    """
    from copy import deepcopy
    from ..cell_spec import nas_output
    from ..cell_pipeline import reference
    from ..contracts import runtime_identity, environment_identity
    from ...runner import code_identity
    assert q == _original_read(ctx, ctx.stage['request_ref'])
    assert q['author'] == '/root' and q['actual_owner_PID'] == os.getpid()
    assert q['financial_calls_authorized'] is q['automatic_retry'] is False
    technical = _original_read(ctx, q['technical_result_ref'])
    assert technical['status'] == 'passed_original_AER_same_mandate_cached_runtime_only'
    assert technical['financial_replays'] == technical['new_M_N_PUBLIC'] == 0
    assert technical['changed_mandate_fields'] == []
    assert technical['all_seven_original_tables_exact'] is True
    assert technical['current_runtime'] == runtime_identity()
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    guard.no_financial_process()
    root = nas_output(q['output_root'])
    assert not root.exists()
    entry = ctx.ref('saved_stage_model')
    assert set(q['old_profile_refs']) == {'saved_numeric', 'saved_economic_PUBLIC'}
    prepared = {}
    for stage, old_ref in q['old_profile_refs'].items():
        old = _original_read(ctx, old_ref)
        assert old['stage'] == stage and old['reader_ref'] == entry
        assert old['entry_version'] == entry['sha256']
        assert old['environment_identity'] == environment_identity()
        acceptance = _original_read(ctx, old['acceptance_ref'])
        assert acceptance['entry_version'] == entry['sha256']
        assert acceptance['status'] == 'passed' and acceptance['correctness_passed'] is True
        value = deepcopy(old)
        value.update(Source_version=technical['after_checkpoint']['Source_version'],
                     runtime_identity=runtime_identity())
        fields = {'Source_version', 'runtime_identity'}
        if 'code_identity' in old:
            value['code_identity'] = code_identity()
            fields.add('code_identity')
        assert {key: item for key, item in value.items() if key not in fields} == {
            key: item for key, item in old.items() if key not in fields}
        prepared[stage] = value
    root.mkdir(parents=True)
    refs = {}
    for stage, value in prepared.items():
        path = root/(stage+'-profile.json')
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
        refs[stage] = reference(path)
    result = dict(status='passed_unchanged_entry_Source_runtime_metadata_only',
        old_profile_refs=q['old_profile_refs'], profile_refs=refs,
        technical_result_ref=q['technical_result_ref'], entry_ref=entry,
        original_acceptances_and_gate_fields_exact=True, gate_mutations=0,
        financial_calls=0, Source_changes=0, normal_samples_added=0)
    (root/'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    guard.no_financial_process()
    return result


def source_and_pure(ctx, q):
    P = ctx.workspace
    u = ctx.module('utility')
    read, ref = u.read, u.ref
    request_ref = ctx.stage['request_ref']
    assert q == read(request_ref)
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import Snapshot, write_json, json_value
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.core.experiment import canonical_hash
    from quant_research.core.nas_paths import resolved_nas_unc
    from quant_research import runner
    import pandas as pd
    assert q['schema'] == 'Root_original_AER_same_inputs_source_and_Pure_request_v1' and q['author'] == '/root'
    assert q['actual_owner_PID'] == os.getpid() and q['Root_source_inheritance_and_Pure_only_authorized'] is True
    assert all(q[k] is False for k in ('funds_authorized', 'PUBLIC_authorized', 'automatic_retry'))
    assert not sys.flags.optimize and Path.cwd().resolve() == P
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    guard.no_financial_process()
    tick = time.perf_counter()
    identity = read(q['identity_ref'])
    assert runner.code_identity() == identity['code_identity'] and runtime_identity() == identity['runtime_identity']
    assert environment_identity() == identity['environment_identity']
    probe = read(q['readonly_contract_ref'])
    assert probe['status'] == 'prepared_readonly_contract_pending_Source_adoption_and_real_Pure'
    assert probe['Source_version'] == q['Source_version'] and len(probe['rows']) == 5
    assert probe['financial_calls'] == probe['new_accounts'] == probe['research_ledger_writes'] == 0
    old_source, old_adoption = read(q['original_Source_values_ref']), read(q['original_Source_adoption_ref'])
    assert old_source['schema'] == 'AER243_fixed_five2024_original_function_source_values_only_v1'
    assert old_adoption['author'] == '/root' and old_adoption['actual_Root_source_values_read_and_adopted'] is True
    assert old_adoption['status'] == 'passed_source_only_descriptive_original_five2024'
    assert old_adoption['source_values_result_ref']['sha256'] == q['original_Source_values_ref']['sha256']
    original_sources = old_source['source_inputs']['real_Base_adapter_sources']
    qualified = {code for row in old_source['rows'] for code in row['required']}
    qualification_refs = q.get('source_qualification_refs', [])
    for qualification_ref in qualification_refs:
        proof = _original_read(ctx, qualification_ref)
        assert proof['schema'] == 'Root_original_AER_additional_source_qualification_v1'
        assert proof['status'] == 'passed' and proof['author'] == '/root'
        assert proof['module_ref'] == ctx.stage_ref
        assert proof['readonly_contract_ref'] == q['readonly_contract_ref']
        assert proof['original_Source_values_ref'] == q['original_Source_values_ref']
        assert proof['Source_version'] == q['Source_version']
        assert proof['all_original_source_readiness_flags_exact'] is True
        assert proof['original_fallbacks_preserved'] is True
        assert proof['source_inputs_modified'] is proof['first_vintage_PIT_or_capacity_certified'] is False
        assert proof['financial_calls'] == proof['new_accounts'] == proof['target_generations'] == proof['PUBLIC_calls'] == 0
        _original_read(ctx, proof['observations_ref'])
        qualified.update(proof['qualified_instruments'])
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=P, store=CentralStore())
    status = ledger.status()
    assert ledger._preflight(status['state'])['status'] == 'passed' and status['state']['active_version'] == q['Source_version']
    body, _, revision = session.load_session(ledger, state=status['state'], materialize_accounts=False)
    assert revision == q['expected_body_revision']
    session.require_session(ledger, status['state'])  # Actual Source/Pure acceptance retains the live hour gate.
    out = Path(q['output_root'])
    assert resolved_nas_unc(out) is not None and not out.exists()
    out.mkdir()
    verified_frames, new_required = [], set()
    rows = []
    for row in probe['rows']:
        assert row['sources'] == original_sources and row['sessions'] == 242
        assert len(row['native_full_NI']) == 9 and len(row['actual_Base_full_NI']) == 3
        model = q.get('execution_models', {}).get(row['item'], 'original_9_native_with_3_Base_aliases')
        ids = [value['account_id'] for value in
               [*row['native_full_NI'].values(), *row['actual_Base_full_NI'].values()]]
        if model == 'original_9_native_with_3_Base_aliases':
            assert not row['Base_compute_work_required'] and len(set(ids)) == 9
        else:
            assert model == 'original_9_native_plus_3_distinct_Base'
            assert set(row['Base_compute_work_required']) == set(row['actual_Base_full_NI'])
            assert len(set(ids)) == 12 and not row['actual_Base_alias_metadata']
        directions = []
        for direction in row['directions']:
            target = pd.read_parquet(Path(direction['targets_ref']['path']))
            receipt = pd.read_parquet(Path(direction['receipt_ref']['path']))
            for rr in (direction['targets_ref'], direction['receipt_ref']):
                assert ref(rr['path']) == rr
            assert runner.frame_identity(target) == direction['targets_identity']
            assert runner.frame_identity(receipt) == direction['receipt_identity']
            assert direction['preflight']['status'] == 'passed'
            declaration = direction['complete_details']['metadata'].get('implementation')
            if declaration is not None:
                new_required.update(declaration['required_instruments'])
            directions.append({'key': direction['key'], 'direction': direction['direction'],
                               'targets': direction['targets_identity'], 'receipt': direction['receipt_identity'],
                               'implementation_check': direction['implementation_check']})
            verified_frames.extend([direction['targets_ref'], direction['receipt_ref']])
        assert new_required <= qualified
        for value in row['native_full_NI'].values():
            assert canonical_hash(value['identity']) == value['account_id']
            assert all(identity['runtime_identity'][name] == sha for name, sha in value['identity']['computation_files'].items())
        rows.append({'item': row['item'], 'candidate_id': row['candidate_id'], 'cohort': row['cohort'],
                     'window': q['window'], 'account_jobs': row['account_jobs'], 'role_names': row['role_names'],
                     'target_directions': row['target_directions'], 'directions': directions,
                     'execution_native_full_NI': row['native_full_NI'],
                     'dependency_receipt': row['original_dependency_receipt'],
                     'true_Base': [{'role': role, 'actual_execution_Base': value,
                                    'original_native_alias': row['actual_Base_alias_metadata'].get(role)}
                                   for role, value in row['actual_Base_full_NI'].items()]})
    write_json(out/'Source-personal-inheritance-adoption.json', {
        'schema': 'Root_original_AER_same_retained_inputs_source_adoption_v1', 'author': '/root', 'status': 'passed',
        'original_Source_values_ref': q['original_Source_values_ref'], 'original_Source_adoption_ref': q['original_Source_adoption_ref'],
        'current_readonly_contract_ref': q['readonly_contract_ref'], 'actual_original_new_receipt_frame_refs': verified_frames,
        'original_sources': original_sources, 'new_required_instruments': sorted(new_required),
        'existing_qualified_instruments': sorted(qualified), 'new_source_acquisition_or_vintage_claim': False,
        'Root_literal_judgment': q['Root_literal_source_judgment'],
        'scope': 'Same retained 2024 input identities and already checked instruments; new original formula receipts read in full. No first-vintage/PIT or opening-depth certification.',
        'Source_version': q['Source_version'], 'origin_Source_version': 180, 'financial_calls': 0,
        'research_Source_ledger_writes': 0, 'PUBLIC_calls': 0, 'scientific_promotion': False,
        'all_original_rows_manually_recomputed': False, 'new_subagents': 0, 'human_seconds': None})
    if qualification_refs:
        # Keep the legacy output byte fields unchanged for already qualified
        # inputs; new qualification is an explicit appended provenance record.
        write_json(out/'additional-source-qualification.json', dict(
            qualification_refs=qualification_refs, qualified_instruments=sorted(qualified),
            original_gates_unchanged=True, new_first_vintage_or_capacity_claim=False))
    source_adoption = ref(out/'Source-personal-inheritance-adoption.json')
    authority = {'schema': 'Root_original_AER_current_Pure_authority_v1', 'author': '/root',
                 'requests': probe['request_refs'], 'Source_adoption_ref': source_adoption,
                 'Source_version': q['Source_version'], 'funds_authorized': False, 'PUBLIC_authorized': False}
    write_json(out/'Pure-authority.json', authority)
    plan = {'schema': 'Root_original_AER_current_frozen_Pure_plan_v1', 'ordinary_catalog_ref': q['ordinary_catalog_ref'],
            'Source_adoption_ref': source_adoption, 'selected_items': [r['item'] for r in rows]}
    write_json(out/'plan.json', plan)
    pure = {'schema': 'Root_original_AER_current_complete_Pure_v1',
            'status': 'actual_current_original_AER_PUBLIC_Pure_original_frames_and_final_Base_NI_NOT_admitted',
            'author': '/root', 'Source_version': q['Source_version'], 'origin_Source_version': 180,
            'scope_ref': probe['scope_ref'], 'authority_ref': ref(out/'Pure-authority.json'),
            'plan_ref': ref(out/'plan.json'), 'rows': rows, 'Source_adoption_ref': source_adoption,
            'financial_calls': 0, 'PUBLIC_registration_calls': 0, 'scientific_promotion': False}
    if q.get('execution_models'):
        pure['execution_models'] = q['execution_models']
    selector = ctx.ref('selector')
    with patch.object(runner, 'execute_account', side_effect=AssertionError('Pure cannot execute accounts')), \
         patch.object(runner, 'run_campaign', side_effect=AssertionError('Pure cannot run campaigns')), Snapshot.reuse_scope():
        for row in rows:
            actual = prepare_cell(ctx, ledger, status, body, pure, row['item'], selector)
            assert json_value(actual['native']) == row['execution_native_full_NI']
            assert json_value(actual['base']) == {r['role']: r['actual_execution_Base'] for r in row['true_Base']}
    after = ledger.status()
    current, _, current_revision = session.load_session(ledger, state=after['state'], materialize_accounts=False)
    assert after == status and current == body and current_revision == revision
    guard.no_financial_process()
    write_json(out/'result.json', {**pure, 'same_current_runtime_full_NI_repreparation_exact': True,
        'normal_samples_added': 0, 'new_subagents': 0, 'wall_seconds': time.perf_counter()-tick,
        'human_seconds': None, 'UTC': datetime.now(timezone.utc).isoformat()})
    print(json.dumps({'result_ref': ref(out/'result.json'), 'Source_adoption_ref': source_adoption,
                      'rows': len(rows), 'financial_calls': 0}), flush=True)


def prepare_cell(ctx, ledger, status, body, pure, item, selector_ref, *, runtime_bridge_ref=None,
                 reprepare_unbound_Base=False):
    """Prepare only; match every complete execution NI against actual Pure."""
    u = ctx.module('utility')
    P, CACHE, LANE = ctx.workspace, u.CACHE, u.LANE
    read, ref = u.read, u.ref
    native_provider = u.native_provider
    check_base_alias_metadata = u.check_base_alias_metadata
    from quant_research.adapters.storage import json_value
    from quant_research.continuity.contracts import environment_identity, runtime_identity
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.implementation import prepare_check
    from quant_research.continuity.period_coverage import implementation_constraints, supplement_admission
    from quant_research.continuity.campaign_delivery import contract_binding, prepare_base
    from quant_research.core.experiment import canonical_hash
    from quant_research.lanes.aer_actual import ActualDailyETF
    from quant_research.runner import account_identity, frame_identity
    oracle = next(row for row in pure['rows'] if row['item'] == item)
    original_q = read(pure['authority_ref'])
    original_ref = next(row['request_ref'] for row in original_q['requests'] if row['item'] == item)
    original_request = read(original_ref)
    mandate = ledger.mandate(status['state'])
    assert mandate == original_request['mandate'] and mandate['account_cache'] == str(CACHE)
    current_runtime = runtime_identity()
    if runtime_bridge_ref is None:
        assert original_request['runtime'] == current_runtime
    else:
        bridge = read(runtime_bridge_ref)
        assert bridge['author'] == '/root'
        assert bridge['status'] == 'passed_original_AER_runtime_chain'
        assert bridge['old_runtime'] == original_request['runtime']
        assert bridge['current_runtime'] == current_runtime
        assert bridge['after_checkpoint']['Source_version'] == status['state']['active_version'] == bridge['Source_version']
        assert bridge['changed_mandate_fields'] == [] and bridge['all_seven_original_tables_exact'] is True
        assert bridge['financial_replays'] == bridge['new_research_Source_values'] == bridge['new_Pure'] == bridge['new_M_N_PUBLIC'] == 0
        assert bridge['future_financial_authorized'] is bridge['automatic_retry'] is False
    hist = supplement_admission([original_request['experiment']], body, P)
    constraints = implementation_constraints(mandate, body, oracle['candidate_id'], P,
                                            experiment=original_request['experiment'])
    assert hist == original_request['historical_admission'] and constraints == original_request['constraints']
    request = {**deepcopy(original_request), 'runtime': current_runtime, 'environment': environment_identity(),
               'account_cache': str(CACHE), 'implementation_checks': True}
    benchmark = mandate['benchmarks'][mandate['target']]
    provider = native_provider(benchmark, pure['scope_ref'], selector_ref)
    prepared = prepare(provider, request, P, role='deployed')
    adapter = prepared['adapter']
    assert type(adapter).__name__ == 'PeriodAER' and adapter.item_id == item
    assert adapter.audit.__func__ is ActualDailyETF.audit
    assert adapter.specs[0].to_dict() == request['experiment']
    assert json_value(adapter.account_jobs) == oracle['account_jobs'] and len(adapter.sessions) == 242
    assert adapter.role_names == oracle['role_names'] and adapter.target_directions == oracle['target_directions']
    inner = prepared['_original_benchmark_dependency_receipt']
    expected_receipt = oracle['dependency_receipt']
    if runtime_bridge_ref is None:
        assert json_value(inner) == json_value(expected_receipt)
    else:
        assert json_value({k: v for k, v in inner.items() if k != 'shared_runtime'}) == \
               json_value({k: v for k, v in expected_receipt.items() if k != 'shared_runtime'})
        assert expected_receipt['shared_runtime'] == original_request['runtime']
    assert inner['shared_runtime'] == runtime_identity()
    targets, native = {}, {}
    for key, direction in adapter.target_directions.items():
        target, details = adapter.targets(adapter.keys[0], direction)
        expected = next(row for row in oracle['directions'] if row['direction'] == direction)
        assert frame_identity(target) == expected['targets']
        assert frame_identity(details['receipt']) == expected['receipt']
        assert adapter.preflight(target, details)['status'] == 'passed'
        if expected['implementation_check'] is not None:
            check = prepare_check(adapter, target, details, adapter.sessions, constraints,
                                  historical_admission=hist)
            assert json_value(check) == expected['implementation_check'] and check['status'] == 'passed'
            if key == 'candidate':
                details['_implementation_check'] = check
        targets[key] = target, details
    for role, key, cost, delay, withdrawal in adapter.account_jobs:
        identity = json_value(account_identity(adapter, *targets[key], cost=cost, delay=delay,
                                                withdrawal=withdrawal))
        value = dict(identity=identity, account_id=canonical_hash(identity))
        assert value == oracle['execution_native_full_NI'][role], role
        native[role] = value
    base_plan = dict(lane=LANE, initial_cash=adapter.initial_cash, account_jobs=adapter.account_jobs,
                     delivery_contract=contract_binding(ledger, adapter))
    bases, work, aliases = prepare_base(ledger, adapter, base_plan, adapter.specs[0], native)
    bases = json_value(bases)
    old_bases = {row['role']: row['actual_execution_Base'] for row in oracle['true_Base']}
    if reprepare_unbound_Base:
        from quant_research.adapters.storage import RunStore
        from quant_research.continuity.provider_binding import load_binding
        _, _, inventory = load_binding(body['provider_execution_ref'], P, lane=LANE)
        assert not any(s['candidate_id'] == oracle['candidate_id'] and s['window'] == oracle['window']
                       for s in body['comparisons'])
        assert not any(job['cell_id'].startswith(oracle['candidate_id']+':2024:')
                       for entry in inventory['comparisons'].values()
                       for job in (read(rr) for rr in entry['jobs'].values()))
        assert len(work) == 3 and not aliases and set(old_bases) == set(bases)
        for role, previous in old_bases.items():
            assert canonical_hash(previous['identity']) == previous['account_id']
            assert canonical_hash(bases[role]['identity']) == bases[role]['account_id']
            assert canonical_hash({k:v for k,v in previous['identity'].items() if k != 'computation_files'}) == \
                   canonical_hash({k:v for k,v in bases[role]['identity'].items() if k != 'computation_files'})
            assert bases[role]['identity']['computation_files'] == \
                   {**current_runtime, 'provider': canonical_hash(benchmark)}
            assert RunStore(CACHE).load_account(previous['account_id'], previous['identity']) is None, \
                'A saved original Base needs original exact-account recovery, never relabelling'
    else:
        assert bases == old_bases
    expected_aliases = {row['role']: row['original_native_alias'] for row in oracle['true_Base']
                        if row['original_native_alias'] is not None}
    check_base_alias_metadata(aliases, expected_aliases,
        **({} if runtime_bridge_ref is None else dict(old_runtime=bridge['old_runtime'],
             new_runtime=current_runtime, provider_sha=canonical_hash(benchmark))))
    # This exact batch's Base aliases must remain original native identities.
    # A later genuine non-alias Base needs its own reviewed compute job/model.
    model = pure.get('execution_models', {}).get(item, 'original_9_native_with_3_Base_aliases')
    assert len(native) == 9 and len(bases) == 3
    expected_work = {row['role'] for row in oracle['true_Base']
                     if row['original_native_alias'] is None}
    if model == 'original_9_native_with_3_Base_aliases':
        assert not work and len(aliases) == 3 and not expected_work
    else:
        assert model == 'original_9_native_plus_3_distinct_Base'
        assert set(work) == expected_work == set(bases) and not aliases
        assert len({row['account_id'] for row in [*native.values(), *bases.values()]}) == 12
    result = dict(adapter=adapter, targets=targets, native=native, base=bases, aliases=aliases,
                  native_request=request, provider=provider, historical_admission=hist,
                  prepared=prepared, oracle=oracle)
    if work:
        result['distinct_base_work'] = work
        result['base_delivery_contract'] = base_plan['delivery_contract']
    return result


def distinct_base_job(prepared, item):
    """Transport the original prepare_base work; never substitute a native role."""
    from quant_research.adapters.storage import json_value
    from quant_research.continuity import provider_pool
    from quant_research.core.experiment import canonical_hash
    work = prepared['distinct_base_work']
    assert set(work) == set(prepared['base']) and len(work) == 3 and not prepared['aliases']
    actual = next(iter(work.values()))['prepared']
    assert all(row['prepared'] is actual for row in work.values())
    binding = prepared['base_delivery_contract']
    native_request = prepared['native_request']
    mandate = native_request['mandate']
    provider = binding['base_provider']
    request = dict(lane=native_request['lane'],
        window=dict(start=binding['sessions'][0], end=binding['sessions'][-1]),
        execution=mandate['execution'], constraints=mandate['constraints'], mandate=mandate,
        experiment=prepared['adapter'].specs[0].to_dict(),
        data_refs=provider.get('reference_refs', []), runtime=native_request['runtime'],
        environment=native_request['environment'], account_cache=mandate['account_cache'])
    job = dict(schema='provider_pool_job_v1', job_id=item+'_true_Base',
        cell_id=prepared['oracle']['candidate_id']+':2024:true_Base', model_key='pending',
        lane=native_request['lane'], provider=provider, provider_sha256=canonical_hash(provider),
        request=request, selection=None, computation_mode='continuity',
        scenarios=[dict(name=role, cost=value['cost'], delay=value['delay'],
            withdrawal=value['withdrawal'], expected_identity=prepared['base'][role]['identity'])
            for role, value in work.items()])
    contract = json_value(provider_pool.derive_execution_contract(actual, job, ['execution_rules']))
    job['model_key'] = 'AER2024_true_Base3_' + canonical_hash(contract)[:10]
    assert job['model_key'] == 'AER2024_true_Base3_054ad8556b'
    job['financial_contract_sha256'] = canonical_hash(provider_pool._contract(job))
    return job, contract


def append_cells(ctx, q):
    """Append frozen prepared cells through the original binding API.

    The archived legacy entry is retained as source provenance; the executable
    entry is the actual src function pinned in the enclosing StageContext.
    Existing models, all older jobs and every performance baseline stay exact.
    """
    from copy import deepcopy
    u = ctx.module('utility')
    P, LANE, RUN, START = ctx.workspace, u.LANE, u.RUN, u.START
    read, ref, load, point = u.read, u.ref, u.load, u.point
    plan_preview, feasibility_for = u.plan_preview, u.feasibility_for
    GUARD = Path(ctx.ref('guard')['path'])
    assert ref(GUARD)['sha256'] == u.GUARD_SHA
    assert ctx.ref('selector') == q['selector_ref']
    request_ref = ctx.stage['request_ref']
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import Snapshot, RunStore, json_value, write_json
    from quant_research.continuity import provider_pool, session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.provider_binding import load_binding, extend_binding, require_binding
    from quant_research.core.experiment import canonical_hash
    from quant_research.core.nas_paths import resolved_nas_unc
    from quant_research import runner
    assert q == read(request_ref)
    assert q['schema'] == 'Root_original_AER_append_prepared_cells_v1'
    assert q['author'] == '/root' and q['actual_owner_PID'] == os.getpid()
    assert q['append_preparation_only_authorized'] is True
    assert q['funds_authorized'] is q['PUBLIC_authorized'] is q['automatic_retry'] is False
    guard_module = load(ref(GUARD), '_Root_original_AER_append_guard')
    guard_module.configure_inspected_receipt(q['guard_receipt_ref'])
    guard = guard_module.no_financial_process
    guard()
    identity, pure = read(q['identity_ref']), read(q['Pure_ref'])
    assert runner.code_identity() == identity['code_identity']
    assert runtime_identity() == identity['runtime_identity']
    assert environment_identity() == identity['environment_identity']
    assert pure['schema'] == 'Root_original_AER_current_complete_Pure_v1'
    assert pure['same_current_runtime_full_NI_repreparation_exact'] is True
    assert pure['financial_calls'] == pure['PUBLIC_registration_calls'] == 0
    assert pure['Source_version'] == q['Source_version'] and pure['origin_Source_version'] == 180
    source = read(pure['Source_adoption_ref'])
    assert source['status'] == 'passed' and source['research_Source_ledger_writes'] == 0
    probe = read(source['current_readonly_contract_ref'])
    assert len(probe['rows']) == len(pure['rows']) == 5
    ledger = MySQLResearchLedger(LANE, workspace=P, store=CentralStore())
    status, body, before = point(ledger)
    assert before['Source_version'] == q['Source_version']
    assert before['session_revision'] == q['expected_body_revision']
    assert (before['run_id'], before['started_at']) == (RUN, START)
    assert ledger._preflight(status['state'])['status'] == 'passed'
    session.require_session(ledger, state=status['state'])
    previous = read(q['previous_binding_result_ref'])
    assert body['provider_execution_ref'] == previous['binding_ref']
    binding, pool, old_jobs = load_binding(previous['binding_ref'], P, lane=LANE)
    assert pool.core['runtime'] == runtime_identity() and pool.core['max_workers'] == 3
    requested = q['items']
    assert isinstance(requested, list) and requested and len(requested) == len(set(requested))
    assert requested == [row['item'] for row in pure['rows'] if row['item'] in set(requested)]
    assert all(pure.get('execution_models', {}).get(item, 'original_9_native_with_3_Base_aliases') in
               ('original_9_native_with_3_Base_aliases', 'original_9_native_plus_3_distinct_Base')
               for item in requested)
    families = {item.split('-')[0] for item in requested}
    assert len(families) == 1 and families == {pure['rows'][0]['item'].split('-')[0]}
    family = next(iter(families))
    out = Path(q['output_root'])
    assert resolved_nas_unc(out) is not None and not out.exists()
    out.mkdir()
    tick = time.perf_counter()
    for row in pure['rows']:
        original = next(r for r in probe['rows'] if r['item'] == row['item'])
        assert row['execution_native_full_NI'] == original['native_full_NI']
        expected_Base = original['actual_Base_full_NI']
        if pure.get('unbound_Base_repreparation_ref'):
            refreshed = read(pure['unbound_Base_repreparation_ref'])
            assert refreshed['schema'] == 'Root_authorized_unbound_AER_Base_runtime_repreparation_v1'
            assert refreshed['author'] == '/root' and refreshed['financial_calls'] == 0
            if row['item'] in refreshed['items']:
                expected_Base = refreshed['items'][row['item']]['base']
        assert {r['role']: r['actual_execution_Base'] for r in row['true_Base']} == expected_Base
        for ni in [*row['execution_native_full_NI'].values(), *original['actual_Base_full_NI'].values()]:
            assert canonical_hash(ni['identity']) == ni['account_id']
    adopted = dict(author='/root', schema='Root_current_original_AER_complete_Pure_adoption_v1',
        Pure_result_ref=q['Pure_ref'], actual_full_NI_read_and_adopted=True,
        current_readonly_contract_ref=source['current_readonly_contract_ref'],
        all_five_native_9_and_Base_3_NI_exact=True, review_mode='root_solo_user_authorized',
        independent_reviewer=False, new_subagents=0, Root_literal_judgment=q['Root_literal_judgment'],
        financial_calls=0, future_financial_authorized=False, automatic_retry=False)
    write_json(out/'Root-Pure-adoption.json', adopted)
    adopted_ref = ref(out/'Root-Pure-adoption.json')
    # Read the actual old Base books, including original loader audit/SHA checks.
    money = read(q['completed_M_ref'])
    summary = read(money['summary_ref'])
    spec = read(summary['comparison_spec_ref'])
    base_refs = []
    expected_bases = {r['role']: r['actual_execution_Base'] for r in pure['rows'][0]['true_Base']}
    for role, ni in expected_bases.items():
        assert spec['accounts'][role] == ni
        books, manifest = RunStore(spec['account_root']).load_account(ni['account_id'], ni['identity'], required=True)
        assert len(books) == len(manifest['tables']) == 7
        assert manifest['audit']['status'] == manifest['audit']['sources']['status'] == 'passed'
        folder = Path(spec['account_root'])/'accounts'/ni['account_id']
        base_refs.append(ref(folder/'manifest.json'))
        for table in manifest['tables'].values():
            rr = ref(folder/table['file'])
            assert rr['sha256'] == table['sha256']
            base_refs.append(rr)
    runtime = runtime_identity()
    bridge = dict(schema='Root_AER_same_current_runtime_identity_certificate_v1', author='/root',
        status='passed_original_AER_runtime_chain', Source_version=q['Source_version'],
        old_runtime=runtime, current_runtime=runtime, before_checkpoint=before, after_checkpoint=before,
        after_head=status['sha256'], after_sequence=status['sequence'], changed_mandate_fields=[],
        all_seven_original_tables_exact=True, actual_three_Base_table_refs=base_refs,
        completed_M_ref=q['completed_M_ref'], financial_replays=0, new_research_Source_values=0,
        new_Pure=0, new_M_N_PUBLIC=0, future_financial_authorized=False, automatic_retry=False,
        boundary='Same installed runtime, not a new Source transition; actual three cached Base NIs and 21 original table bytes reread.')
    write_json(out/'same-current-runtime-certificate.json', bridge)
    bridge_ref = ref(out/'same-current-runtime-certificate.json')
    write_json(out/'Root-current-append-authority.json', dict(author='/root', run_id=RUN, started_at=START,
        items=q['items'], max_compute_workers=3, sole_writer='Root', request_ref=request_ref,
        scope=('Append the four previously missing original 2024 cells only; no M, N or PUBLIC authorization.'
               if requested == ['AER244-01', 'AER244-02', 'AER244-03', 'AER244-04'] else
               'Append only the explicitly listed prepared original 2024 cells; no M, N or PUBLIC authorization.'),
        historical_parent_writer_identity_ref=pool.envelope['parent_writer_authority_ref'],
        historical_parent_scope_not_expanded=True, new_subagents=0, automatic_retry=False))
    auths, jobs, cells, graph = deepcopy(pool.envelope['authorizations']), deepcopy(old_jobs), [], {}
    with patch.object(runner, 'execute_account', side_effect=AssertionError('append cannot fund accounts')), \
         patch.object(runner, 'run_campaign', side_effect=AssertionError('append cannot run campaigns')), Snapshot.reuse_scope():
        for item in q['items']:
            guard()
            row = next(r for r in pure['rows'] if r['item'] == item)
            assert not any(s['candidate_id'] == row['candidate_id'] and s['window'] == row['window'] for s in body['comparisons'])
            prepared = prepare_cell(ctx, ledger, status, body, pure, item, q['selector_ref'], runtime_bridge_ref=bridge_ref)
            feasibility = feasibility_for(prepared, q['Pure_ref'], adopted_ref, pure['Source_adoption_ref'], body)
            plan, cid = plan_preview(ledger, prepared, feasibility)
            assert cid not in jobs['comparisons']
            write_json(out/(item+'-plan-preview.json'), plan)
            write_json(out/(item+'-feasibility.json'), feasibility)
            cell = dict(model_key=None, jobs={}, job_models={})
            for target in prepared['adapter'].target_directions:
                rows = [r for r in prepared['adapter'].account_jobs if r[1] == target]
                assert len(rows) == 3
                job = dict(schema='provider_pool_job_v1', job_id=item+'_'+target,
                    cell_id=row['candidate_id']+':2024:'+target, model_key='pending', lane=LANE,
                    provider=prepared['provider'], provider_sha256=canonical_hash(prepared['provider']),
                    request=prepared['native_request'], selection=dict(key=prepared['adapter'].keys[0],
                    direction=prepared['adapter'].target_directions[target]),
                    scenarios=[dict(name=role, cost=cost, delay=delay, withdrawal=withdrawal,
                        expected_identity=prepared['native'][role]['identity'])
                        for role, _, cost, delay, withdrawal in rows], computation_mode='native')
                actual = {**prepared['prepared'], 'targets':prepared['targets'][target][0], 'details':prepared['targets'][target][1]}
                contract = json_value(provider_pool.derive_execution_contract(actual, job, ['execution_rules']))
                model = 'AER2024_'+target+'3_'+canonical_hash(contract)[:10]
                assert pool.core['approved_models'][model] == dict(lane=LANE, execution_contract=contract)
                job['model_key'] = model
                job['financial_contract_sha256'] = canonical_hash(provider_pool._contract(job))
                inputs = {}
                for path, sha in provider_pool._nested_refs(provider_pool._contract(job)):
                    key = str(Path(path).absolute()).casefold(), sha
                    if key not in graph:
                        actual_ref = ref(path)
                        assert actual_ref['sha256'] == sha
                        graph[key] = dict(path=path, sha256=sha, bytes=actual_ref['bytes'])
                    inputs[key] = graph[key]
                job['input_refs'] = list(inputs.values())
                auth = auths[model]
                for key in auth:
                    if job[key] not in auth[key]:
                        auth[key].append(job[key])
                provider_pool._validate_job(job, pool.core, auth, rehash_inputs=False)
                write_json(out/(job['job_id']+'.json'), job)
                cell['jobs'][target] = ref(out/(job['job_id']+'.json'))
                cell['job_models'][target] = model
                if target == 'candidate':
                    cell['model_key'] = model
            if prepared.get('distinct_base_work'):
                job, contract = distinct_base_job(prepared, item)
                model = job['model_key']
                assert pool.core['approved_models'][model] == dict(lane=LANE, execution_contract=contract)
                inputs = {}
                for path, sha in provider_pool._nested_refs(provider_pool._contract(job)):
                    key = str(Path(path).absolute()).casefold(), sha
                    if key not in graph:
                        actual_ref = ref(path)
                        assert actual_ref['sha256'] == sha
                        graph[key] = dict(path=path, sha256=sha, bytes=actual_ref['bytes'])
                    inputs[key] = graph[key]
                job['input_refs'] = list(inputs.values())
                auth = auths[model]
                for key in auth:
                    if job[key] not in auth[key]:
                        auth[key].append(job[key])
                provider_pool._validate_job(job, pool.core, auth, rehash_inputs=False)
                write_json(out/(job['job_id']+'.json'), job)
                cell['jobs']['true_Base'] = ref(out/(job['job_id']+'.json'))
                cell['job_models']['true_Base'] = model
            jobs['comparisons'][cid] = cell
            cells.append(dict(item=item, candidate_id=row['candidate_id'], comparison_id=cid,
                plan_ref=ref(out/(item+'-plan-preview.json')), feasibility_ref=ref(out/(item+'-feasibility.json')),
                native=prepared['native'], true_Base=prepared['base'], aliases=json_value(prepared['aliases']),
                unique_NI=len({r['account_id'] for r in [*prepared['native'].values(), *prepared['base'].values()]})))
    profile = {**deepcopy(pool.envelope), 'authorizations':auths}
    write_json(out/'profile.json', profile)
    write_json(out/'jobs-inventory.json', jobs)
    new_binding = {**binding, 'profile_ref':ref(out/'profile.json'), 'jobs_ref':ref(out/'jobs-inventory.json')}
    write_json(out/'binding.json', new_binding)
    binding_ref = ref(out/'binding.json')
    extend_binding(previous['binding_ref'], binding_ref, body, status['state'], P)
    assert point(ledger) == (status, body, before)
    archive = ctx.module('archive').archive
    members = [request_ref, ctx.ref('legacy_append'), q['Pure_ref'], q['identity_ref'], q['guard_receipt_ref'],
        pure['Source_adoption_ref'], pure['authority_ref'], pure['scope_ref'], pure['plan_ref'],
        adopted_ref, bridge_ref, ref(out/'Root-current-append-authority.json'), binding_ref,
        ref(out/'profile.json'), ref(out/'jobs-inventory.json'), *base_refs]
    members += [r['request_ref'] for r in read(pure['authority_ref'])['requests']]
    members += [ref(p) for p in out.glob(family+'-*.json')]
    for frame in source['actual_original_new_receipt_frame_refs']:
        # These are exact original target/receipt files verified at Source/Pure.
        members.append(frame)
    archive(ledger.store, members, out/'pre-bind-readback', out/'pre-bind-archive.json',
        dict(proof_ref=adopted_ref, financial_calls=0, Source_changes=0))
    guard()
    session.prepare_session(ledger, run_id=RUN, resume=True, provider_execution_ref=binding_ref)
    after_status, after_body, after = point(ledger)
    assert after_status == status and after_body['provider_execution_ref'] == binding_ref
    assert after_body == _expected_appended_session(body, binding_ref)
    require_binding(after_body, ledger.mandate(status['state']), P, dispatch=True)
    guard()
    write_json(out/'result.json', dict(schema='Root_AER_original_finite_Pool_append_v1', author='/root', status='passed',
        binding_ref=binding_ref, profile_ref=ref(out/'profile.json'), execution_ref=pool.envelope['execution_ref'],
        jobs_ref=ref(out/'jobs-inventory.json'), cells=cells, checkpoint_before=before, checkpoint_after=after,
        runtime_bridge_ref=bridge_ref, Pure_ref=q['Pure_ref'], Root_Pure_adoption_ref=adopted_ref,
        Root_Source_adoption_ref=pure['Source_adoption_ref'], completed_origin_Source_version=q['Source_version'],
        completed_carry_refs=deepcopy(previous['completed_carry_refs']), zero_account_repair_refs={},
        financial_calls=0, Source_changes=0, N_calls=0, PUBLIC_calls=0, normal_samples_added=0,
        old_execution_core_groups_baselines_and_jobs_unchanged=True,
        new_subagents=0, automatic_retry=False, wall_seconds=time.perf_counter()-tick, human_seconds=None))

    return read(ref(out/'result.json'))



def prepare_runtime_binding(ctx, request):
    """Reprepare unchanged saved Pure identities and unstarted finite jobs.

    This prepares evidence only. It cannot revise Source, recover a Gate,
    install a binding, register a comparison, or execute an account.
    """
    from quant_research.adapters.storage import Snapshot, write_json
    from .period_aer import _original_runtime_bridge
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.continuity.provider_binding import load_binding
    from quant_research.continuity import provider_pool
    from quant_research.core.experiment import canonical_hash
    from ..cell_spec import nas_output
    u = ctx.module('utility')
    read, ref, point = u.read, u.ref, u.point
    guard = ctx.module('guard')
    assert ctx.ref('guard')['sha256'] == u.GUARD_SHA
    guard.configure_inspected_receipt(request['guard_receipt_ref'])
    guard.no_financial_process()
    assert request['author'] == '/root' and request['actual_owner_PID'] == os.getpid()
    assert request['financial_calls_authorized'] is request['automatic_retry'] is False
    old = read(request['old_binding_result_ref'])
    technical = read(request['technical_result_ref'])
    assert technical['status'] == 'passed_original_AER_same_mandate_cached_runtime_only'
    assert technical['financial_replays'] == technical['new_M_N_PUBLIC'] == 0
    assert technical['changed_mandate_fields'] == [] and technical['all_seven_original_tables_exact'] is True
    ledger = MySQLResearchLedger(u.LANE, workspace=ctx.workspace)
    status, body, before = point(ledger)
    assert before == technical['after_checkpoint']
    assert body['provider_execution_ref'] == old['binding_ref']
    old_binding, old_pool, old_inventory = load_binding(old['binding_ref'], ctx.workspace, lane=u.LANE)
    pure = read(old['Pure_ref'])
    authority = read(pure['authority_ref'])
    original_request = read(authority['requests'][0]['request_ref'])
    runtime = runtime_identity()
    assert runtime == technical['current_runtime']
    lineage = None
    if technical['old_runtime'] != old_pool.core['runtime']:
        # A saved binding may outlive several completed technical revisions.
        # Authenticate that exact binding version in the original ledger; do
        # not manufacture a direct receipt or rewrite any earlier checkpoint.
        old_source = old['checkpoint_after']['Source_version']
        previous_source = technical['before_checkpoint']['Source_version']
        active_source = before['Source_version']
        assert old_source < previous_source < active_source == previous_source + 1
        versions = status['state']['versions']
        assert versions[old_source]['runtime'] == old_pool.core['runtime']
        assert versions[previous_source]['runtime'] == technical['old_runtime']
        assert versions[active_source]['runtime'] == runtime
        check = read(request['financial_source_check_ref'])
        assert len(check['files']) == 38
        financial = {}
        for row in check['files']:
            assert ref(row['path'])['sha256'] == row['baseline_sha256']
            path = Path(row['path']).resolve()
            try:
                key = path.relative_to(ctx.workspace/'src/quant_research').as_posix()
            except ValueError:
                continue  # Frozen external providers are pinned by exact bytes above.
            financial[key] = row['baseline_sha256']
        assert financial
        mandate = ledger.mandate(status['state'])
        for version in versions[old_source:active_source+1]:
            assert version['mandate'] == mandate
            assert version['environment'] == versions[active_source]['environment']
            assert all(version['runtime'].get(key) == sha for key, sha in financial.items())
        lineage = dict(old_binding_Source=old_source, last_technical_before_Source=previous_source,
            current_Source=active_source, old_binding_ref=old['binding_ref'],
            technical_result_ref=request['technical_result_ref'],
            financial_source_check_ref=request['financial_source_check_ref'],
            all_intervening_mandates_environments_and_financial_sources_exact=True)
    else:
        assert technical['old_runtime'] == old_pool.core['runtime']
    prior_bridge = _original_runtime_bridge(old['runtime_bridge_ref'])
    assert original_request['runtime'] == prior_bridge['old_runtime']
    assert prior_bridge['current_runtime'] == old_pool.core['runtime']
    output = nas_output(request['output_root'])
    output.mkdir(exist_ok=False)
    tick = time.perf_counter()

    def save(name, value):
        path = output/name
        assert not path.exists()
        write_json(path, value)
        return ref(path)

    bridge = dict(schema='Root_original_AER_runtime_chain_v1', author='/root',
        status='passed_original_AER_runtime_chain', Source_version=before['Source_version'],
        before_checkpoint=prior_bridge['before_checkpoint'], after_checkpoint=before,
        after_head=before['ledger_sha256'], after_sequence=before['ledger_sequence'],
        old_runtime=original_request['runtime'], current_runtime=runtime,
        technical_result_ref=request['technical_result_ref'], changed_mandate_fields=[],
        all_seven_original_tables_exact=True, financial_replays=0, new_research_Source_values=0,
        new_Pure=0, new_M_N_PUBLIC=0, future_financial_authorized=False, automatic_retry=False)
    bridge_ref = save('runtime-chain.json', bridge)
    prepare_cell = ctx.function('prepare_current_cell')
    remaining = set(request['remaining_items'])
    assert remaining <= {c['item'] for c in old['cells']}
    registered = {c['comparison_id']: c for c in body['comparisons']}
    assert all(c['comparison_id'] not in registered for c in old['cells'] if c['item'] in remaining)
    bound_items = {cell['item'] for cell in old['cells']}
    assert bound_items <= {row['item'] for row in pure['rows']}
    prepared_cells = {}
    with Snapshot.reuse_scope():
        for row in pure['rows']:
            # A Pure may retain definitions that have never been admitted to
            # this binding. Their full-runtime Base identities belong to their
            # later admission, not to a repair of the existing finite jobs.
            # Keep every frozen Pure row below; do not dispatch or re-identify
            # an unbound definition as a side effect of technical continuation.
            if row['item'] not in bound_items:
                continue
            prepared = prepare_cell(ledger, status, body, pure, row['item'], ctx.ref('selector'), runtime_bridge_ref=bridge_ref)
            assert prepared['native'] == row['execution_native_full_NI']
            assert prepared['base'] == {v['role']: v['actual_execution_Base'] for v in row['true_Base']}
            if row['item'] in remaining:
                prepared_cells[row['item']] = prepared
    same_pure = deepcopy(pure)
    same_pure.update(Source_version=before['Source_version'], UTC=datetime.now(timezone.utc).isoformat(),
                     same_current_runtime_full_NI_repreparation_exact=True,
                     technical_runtime_repreparation_ref=bridge_ref)
    # Complete financial rows, source definitions, original authorizations and
    # receipts remain byte-for-byte JSON values; only technical metadata moves.
    assert same_pure['rows'] == pure['rows']
    point_models, point_jobs = {}, []
    if request.get('point_model_preparation'):
        point_request = request['point_model_preparation']
        assert set(point_request) == {'authorization_ref', 'contract_ref', 'items'}
        authorization = read(point_request['authorization_ref'])
        assert authorization['user_answer'] == '授权独立 Base 定点准入'
        assert authorization['model_key'] == 'AER2024_true_Base3_054ad8556b'
        original_contract = read(point_request['contract_ref'])['execution_contract']
        assert point_request['items'] and set(point_request['items']).isdisjoint(bound_items)
        refreshed = {}
        with Snapshot.reuse_scope():
            for item in point_request['items']:
                value = globals()['prepare_cell'](ctx, ledger, status, body, pure, item,
                    ctx.ref('selector'), runtime_bridge_ref=bridge_ref, reprepare_unbound_Base=True)
                job, contract = distinct_base_job(value, item)
                assert contract == original_contract and job['model_key'] == authorization['model_key']
                assert job['model_key'] not in old_pool.core['approved_models']
                point_models[job['model_key']] = dict(lane=u.LANE, execution_contract=contract)
                point_jobs.append(job)
                refreshed[item] = dict(native=value['native'], base=value['base'])
                row = next(r for r in same_pure['rows'] if r['item'] == item)
                for base_row in row['true_Base']:
                    base_row['actual_execution_Base'] = value['base'][base_row['role']]
        same_pure['unbound_Base_repreparation_ref'] = save('unbound-Base-runtime-repreparation.json', dict(
            schema='Root_authorized_unbound_AER_Base_runtime_repreparation_v1', author='/root',
            authorization_ref=point_request['authorization_ref'], contract_ref=point_request['contract_ref'],
            previous_Pure_ref=old['Pure_ref'], items=refreshed, runtime_bridge_ref=bridge_ref,
            financial_calls=0, old_accounts_relabelled=0))
    pure_ref = save('same-financial-Pure-current-runtime.json', same_pure)
    inventory = deepcopy(old_inventory)
    authorizations = deepcopy(old_pool.envelope['authorizations'])
    cells, links = deepcopy(old['cells']), []
    for cell in cells:
        old_id, old_plan_ref = cell['comparison_id'], cell['plan_ref']
        if cell['item'] in remaining:
            prepared = prepared_cells[cell['item']]
            plan, new_id = u.plan_preview(ledger, prepared, read(cell['feasibility_ref']))
            old_plan = read(old_plan_ref)
            for excluded, left, right in [({'code_files', 'delivery_contract'}, plan, old_plan),
                    ({'version'}, plan['delivery_contract'], old_plan['delivery_contract'])]:
                assert canonical_hash({k:v for k,v in left.items() if k not in excluded}) == canonical_hash({k:v for k,v in right.items() if k not in excluded})
            cell['comparison_id'] = new_id
            cell['plan_ref'] = save(cell['item']+'-plan.json', plan)
            entry = inventory['comparisons'].pop(old_id)
            for role, job_ref in entry['jobs'].items():
                original_job = read(job_ref)
                job = deepcopy(original_job)
                job['request']['runtime'] = runtime
                job['job_id'] += 'Round13Source'+str(before['Source_version'])
                job['financial_contract_sha256'] = canonical_hash(provider_pool._contract(job))
                graph = {}
                for path, sha in provider_pool._nested_refs(provider_pool._contract(job)):
                    actual = ref(path)
                    assert actual['sha256'] == sha
                    graph[(str(Path(path).absolute()).casefold(), sha)] = dict(path=path, sha256=sha, bytes=actual['bytes'])
                job['input_refs'] = list(graph.values())
                assert canonical_hash(provider_pool._resume_financial_projection(original_job)) == canonical_hash(provider_pool._resume_financial_projection(job))
                entry['jobs'][role] = save(job['job_id']+'.json', job)
                auth = authorizations[job['model_key']]
                for key in auth:
                    if job[key] not in auth[key]:
                        auth[key].append(job[key])
            inventory['comparisons'][new_id] = entry
            cell.update(aliases=prepared['aliases'], native=prepared['native'], true_Base=prepared['base'])
        links.append(dict(old_comparison_id=old_id, new_comparison_id=cell['comparison_id'],
                          old_plan_ref=old_plan_ref, new_plan_ref=cell['plan_ref'], failure_ref=None))
    # An append result lists its newly appended cells, while the immutable job
    # inventory still contains earlier completed families. Carry every one;
    # the original repair API rejects an incomplete comparison mapping.
    mapped = {row['old_comparison_id'] for row in links}
    from quant_research.continuity.contracts import verify_ref
    for comparison_id in old_inventory['comparisons']:
        if comparison_id in mapped:
            continue
        original_spec = registered[comparison_id]
        assert any(d.get('comparison_id') == comparison_id and d.get('status') == 'completed' and
                   d.get('economic_review_ref') for d in body['deliveries'])
        plan_ref = ref(verify_ref(original_spec['plan_ref'], ctx.workspace))
        assert plan_ref['sha256'] == original_spec['plan_ref']['sha256']
        links.append(dict(old_comparison_id=comparison_id, new_comparison_id=comparison_id,
                          old_plan_ref=plan_ref, new_plan_ref=plan_ref, failure_ref=None))
    core = {**deepcopy(old_pool.core), 'runtime': runtime}
    if point_models:
        core['approved_models'].update(point_models)
        for job in point_jobs:
            authorizations.setdefault(job['model_key'], dict(provider_sha256=[], financial_contract_sha256=[]))
            for key in authorizations[job['model_key']]:
                if job[key] not in authorizations[job['model_key']][key]:
                    authorizations[job['model_key']][key].append(job[key])
    else:
        assert {k:v for k,v in core.items() if k != 'runtime'} == {k:v for k,v in old_pool.core.items() if k != 'runtime'}
    result = dict(status='passed_original_full_NI_and_plan_runtime_only_preparation',
        author='/root', before_checkpoint=before, old_binding_result_ref=request['old_binding_result_ref'],
        original_binding_ref=old['binding_ref'], old_inventory_ref=old['jobs_ref'],
        Pure_ref=pure_ref, previous_Pure_ref=old['Pure_ref'], runtime_chain_ref=bridge_ref,
        new_inventory_ref=save('jobs-inventory.json', inventory),
        new_execution_ref=save('execution-core.json', core), authorizations=authorizations,
        original_cells=old['cells'], cells=cells, comparison_links=links,
        complete_Pure_financial_rows_exact=True, remaining_items=sorted(remaining),
        financial_calls=0, normal_samples=0, new_subagents=0,
        wall_seconds=time.perf_counter()-tick)
    guard.no_financial_process()
    assert point(ledger) == (status, body, before)
    if lineage is not None:
        result['verified_runtime_lineage_ref'] = save('verified-runtime-lineage.json', lineage)
    if point_models:
        result['point_model_preparation'] = deepcopy(request['point_model_preparation'])
        result['point_model_jobs_ref'] = save('point-model-prepared-jobs.json', point_jobs)
        result['complete_Pure_financial_rows_exact'] = False
        result['bound_Pure_financial_rows_exact'] = True
        result['unbound_Base_runtime_only_reprepared'] = True
    save('preparation.json', result)
    return result

