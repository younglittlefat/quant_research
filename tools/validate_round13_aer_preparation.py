"""Real src preparation regression in an independent, writable NAS fixture.

This cannot adopt production code or publish a production comparison. Current
runtime identities are real; original producers receive the same frozen input.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

from round13_fixture_storage import NASFixtureStore, NASFixtureLedger, fixture_output_root, fixture_session_loader


def reference(path):
    import hashlib
    path = Path(path).resolve(strict=True)
    raw = path.read_bytes()
    return dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))


def read(ref):
    actual = reference(ref['path'])
    assert all(actual[key] == value for key, value in ref.items())
    return json.loads(Path(ref['path']).read_bytes())


def save(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
    return reference(path)


def load(name, path):
    description = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(description)
    description.loader.exec_module(module)
    return module


def source_pair(q):
    # Match fresh production owners: import the live parent/class before a
    # frozen provider can temporarily mount the same economic module name.
    # No method-identity assertion is patched or replaced.
    from quant_research.lanes import aer_actual as live_actual
    from quant_research.adapters import central
    from quant_research.continuity import session, central_ledger
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.cell_spec import load_spec
    from quant_research.continuity.stage_context import StageContext
    from quant_research.core.experiment import canonical_hash
    from quant_research import runner
    from quant_research.continuity.models import period_aer_source as candidate
    from benchmark_round13_stages import exact

    # Validate fixture-only clocks before constructing or revising the copy.
    # Python 3.9 accepts six decimal digits; ISO producers may omit trailing
    # zeroes. Preserve the same instant without touching financial clocks.
    stamp = q['producer_UTC']
    if '.' in stamp:
        prefix, fraction = stamp.split('.', 1)
        offset = next((i for i, char in enumerate(fraction) if char in '+-Z'), len(fraction))
        stamp = prefix+'.'+fraction[:offset].ljust(6, '0')+fraction[offset:]
    fixed = datetime.fromisoformat(stamp)
    guard_ref = q['dependencies']['guard']['module_ref']
    assert reference(guard_ref['path']) == guard_ref
    guard = load('_r13_fixture_preflight_guard', guard_ref['path'])
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    guard.no_financial_process()
    root = fixture_output_root(q['output_root'])
    assert not root.exists() and q['author'] == '/root'
    assert q['financial_calls_authorized'] is q['production_Central_writes_authorized'] is False
    root.mkdir(parents=True)
    seed = read(q['seed_ref'])
    body = deepcopy(seed['session'])
    body['timing_path'] = str(root/'fixture-task-clock.jsonl')
    Path(body['timing_path']).touch(exist_ok=False)
    store = NASFixtureStore(root/'central', body, canonical_hash(body))
    ledger = NASFixtureLedger(body['lane'], workspace=Path.cwd(), store=store, seed_rows=seed['rows'])
    del seed
    authority_ref = save(root/'engineering-state-preparation.json', dict(
        author='/root', engineering_fixture=True, production_registration=False,
        reason='Prepare current real runtime in the isolated ledger for same-input Source/Pure regression.'))
    original_session_load = session.load_session
    legacy_dir = Path(q['legacy_source_pure_ref']['path']).parent
    assert str(legacy_dir) not in sys.path
    with ExitStack() as stack:
        sys.path.insert(0, str(legacy_dir))
        stack.callback(lambda: sys.path.remove(str(legacy_dir)))
        stack.enter_context(patch.object(central, 'CentralStore', lambda *args, **kwargs: store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *args, **kwargs: ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_session_load, store)))
        with store.batch_connections():
            state = ledger.status()['state']
            assert state['active_version'] == q['expected_seed_Source']
            transition = ledger.revise(dict(mandate=ledger.mandate(state),
                reason='Independent engineering state only; no production Source registration.',
                authorization_ref=authority_ref))
            source = transition['state']['active_version']
            identity_ref = save(root/'actual-current-identity.json', dict(
                code_identity=runner.code_identity(), runtime_identity=runtime_identity(),
                environment_identity=environment_identity()))
            template = read(q['readonly_template_ref'])
            template.update(actual_owner_PID=os.getpid(), Source_version=source,
                expected_body_revision=store.revision, identity_ref=identity_ref,
                guard_receipt_ref=q['guard_receipt_ref'], items=q['saved_items'],
                output_root=str(root/'readonly-contract'))
            template_ref = save(root/'readonly-request.json', template)
            if q.get('reuse_readonly_result_ref') is None:
                readonly = load('_r13_original_readonly_preparation', q['legacy_readonly_ref']['path'])
                readonly.main(template_ref)
                probe_ref = reference(root/'readonly-contract/result.json')
            else:
                probe_ref = q['reuse_readonly_result_ref']
                previous_probe = read(probe_ref)
                previous_identity = read(read(previous_probe['request_ref'])['identity_ref'])
                assert previous_identity == read(identity_ref)
                assert previous_probe['Source_version'] == source
                assert [row['item'] for row in previous_probe['rows']] == q['saved_items']
                save(root/'verified-successful-preparation-reuse.json', dict(
                    ref=probe_ref, actual_runtime_environment_and_code_exact=True,
                    Source_version=source, new_readonly_preparation_calls=0,
                    reason='Continue after the verified successful phase; do not replay preparation.'))
            assert sys.modules['quant_research.lanes.aer_actual'] is live_actual
            save(root/'economic-module-preflight.json', dict(
                live_economic_module_imported_before_frozen_provider=True,
                original_audit_assertion_unchanged=True,
                actual_ref=reference(live_actual.__file__)))
            old_adoption = read(q['old_inheritance_adoption_ref'])
            request = dict(schema='Root_original_AER_same_inputs_source_and_Pure_request_v1',
                author='/root', actual_owner_PID=os.getpid(),
                Root_source_inheritance_and_Pure_only_authorized=True,
                funds_authorized=False, PUBLIC_authorized=False, automatic_retry=False,
                identity_ref=identity_ref, readonly_contract_ref=probe_ref,
                original_Source_values_ref=old_adoption['original_Source_values_ref'],
                original_Source_adoption_ref=old_adoption['original_Source_adoption_ref'],
                Source_version=source, expected_body_revision=store.revision,
                output_root=str(root/'canonical-source-pure'), window=template['window'],
                ordinary_catalog_ref=template['ordinary_catalog_ref'], guard_receipt_ref=q['guard_receipt_ref'],
                Root_literal_source_judgment=q['Root_literal_source_judgment'])
            request_ref = save(root/'same-input-request.json', request)
            stage = dict(name='Pure', module_ref=reference(candidate.__file__),
                function_ref=dict(module=candidate.__name__, function='source_and_pure', stage_version=candidate.STAGE_VERSION),
                request_ref=request_ref,
                accepted_status='actual_current_original_AER_PUBLIC_Pure_original_frames_and_final_Base_NI_NOT_admitted')
            probe = read(probe_ref)
            cell = dict(cell_id='saved_Source_Pure_same_input', lane=body['lane'],
                execution_model='original_9_native_with_3_Base_aliases', cohort='cash_start_2024',
                roles=probe['rows'][0]['native_full_NI'], definition_ref=probe_ref,
                base_lineage_ref=q['old_inheritance_adoption_ref'], stages=[stage])
            spec = dict(schema='research_cell_batch_v2', author='/root', purpose='engineering_fixture',
                new_subagents=0, max_workers=3, automatic_retry=False, Backtesting_imported75='deferred',
                dependencies=q['dependencies'], parameters={}, cells=[cell])
            spec = load_spec(save(root/'actual-src-spec.json', spec))
            ctx = StageContext(spec, spec['cells'][0], spec['cells'][0]['stages'][0])
            legacy = load('_r13_original_source_pure', q['legacy_source_pure_ref']['path'])
            class FrozenDateTime(datetime):
                @classmethod
                def now(cls, tz=None):
                    return fixed.astimezone(tz) if tz is not None else fixed.replace(tzinfo=None)
            producer_clock = SimpleNamespace(perf_counter=lambda: 0.)
            records = []
            before = ledger.status(), deepcopy(store.body), store.revision
            for arm, module in [('A', legacy), ('B', candidate)]:
                with patch.object(module, 'time', producer_clock), patch.object(module, 'datetime', FrozenDateTime):
                    tick = time.perf_counter()
                    if arm == 'A':
                        legacy.main(request_ref)
                    else:
                        ctx.callable()(ctx, read(request_ref))
                    seconds = time.perf_counter()-tick
                canonical = Path(request['output_root'])
                retained = root/('arm-'+arm)
                assert canonical.parent == root and retained.parent == root and not retained.exists()
                canonical.rename(retained)
                records.append(dict(arm=arm, wall_seconds=seconds, request_ref=request_ref,
                    output_root=str(retained), actual_src_entry=(arm=='B'),
                    module_ref=reference(module.__file__)))
                assert (ledger.status(), store.body, store.revision) == before
            left, right = root/'arm-A', root/'arm-B'
            paths = sorted(p.relative_to(left) for p in left.rglob('*') if p.is_file())
            assert paths == sorted(p.relative_to(right) for p in right.rglob('*') if p.is_file())
            counts = dict(nodes=0, leaves=0)
            for relative in paths:
                assert relative.suffix == '.json'
                exact(json.loads((left/relative).read_bytes()), json.loads((right/relative).read_bytes()), counts=counts)
            ratio = records[1]['wall_seconds']/records[0]['wall_seconds']
            result = dict(schema='round13_AER_Source_Pure_saved_migration_pair_v1', author='/root',
                status='passed' if ratio <= 1.10 else 'timing_regression_requires_AB_BA_AB',
                records=records, B_over_A=ratio, maximum_B_over_A=1.10,
                all_fields_including_nonfinancial_exact=True, comparison_counts=counts,
                source_items=q['saved_items'], actual_src_entry_identity=True,
                historical_runtime_identity_override=False,
                fixture_Source_version=source, production_Source_registered=False,
                production_Central_writes=0, financial_calls=0, normal_samples_added=0,
                scope='Source/Pure preparation only; not complete production-write chain acceptance')
            save(root/'result.json', result)
            print(json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    args = parser.parse_args()
    authority = json.loads(args.input.read_bytes())
    q = read(authority)
    assert q['mode'] == 'source_pair'
    source_pair(q)


if __name__ == '__main__':
    main()
