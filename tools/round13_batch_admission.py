"""Saved-seed technical continuation and actual preparation A/B, NAS only.

All research writers are original APIs bound to an isolated Central store.
The source stage, arithmetic and checks live in src or immutable legacy code.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import pinned
from quant_research.continuity.stage_context import StageContext
from quant_research.continuity.batch_policy import authorized_batch
from quant_research.continuity.process_guard import wait_for_original_guard
from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger, ReadOnlyProduction,
    fixture_output_root, fixture_session_loader, readonly_pool_factory)
from validate_round13_dispatch_chain import technical
from validate_round13_aer_preparation import load
from run_native_aer_batch import removed_external_process_guard, removed_process_guard_scope


def read(ref):
    return read_json(pinned(ref))


def source_readiness_preflight(q):
    """Reproduce only an explicitly restored, unadopted candidate fixture."""
    from quant_research.continuity.models import period_aer_source_readiness
    proof = read(q['source_readiness_ref'])
    assert proof['status'] == 'passed' and proof['all_fields_exact']
    assert proof['B_entry_ref'] == reference(period_aer_source_readiness.__file__)
    request = read(reference(Path(proof['B_ref']['path']).parent.parent/'request-B.json'))
    assert q['cohort'] == request['cohort'] and q['window'] == request['window']
    ready = read(proof['ready_queue_ref'])
    classification = read(proof['B_ref'])
    assert ready['Source_adopted'] is False and ready['financial_calls'] == 0
    assert ready['source_classification_ref'] == proof['B_ref']
    assert ready['cells'] == [row for row in classification['rows']
        if row['status'] == 'original_source_prepared_pending_full_admission']
    rows = {row['item']:row for row in ready['cells']}
    assert set(q['items']) <= set(rows)
    if q.get('source_extension_ref'):
        extension = read(q['source_extension_ref'])
        assert not extension['failures'] and set(extension['accepted']) <= set(rows)


def normalize(value, root, request_ref):
    """Map generated fixture roots and their own derived bootstrap reference."""
    if isinstance(value, dict):
        if value == request_ref:
            original = read(request_ref)
            mapped = normalize(original, root, None)
            raw = json.dumps(mapped, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf8')
            return dict(path='$PREPARATION_REQUEST', sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
        return {key:normalize(member, root, request_ref) for key,member in value.items()}
    if isinstance(value, list):
        return [normalize(member, root, request_ref) for member in value]
    if isinstance(value, str):
        return value.replace(str(root), '$PREPARATION_OUTPUT')
    return value


def exact(left, right, location='$', counts=None):
    counts = counts if counts is not None else dict(nodes=0, leaves=0)
    counts['nodes'] += 1
    assert type(left) is type(right), ('type', location, type(left).__name__, type(right).__name__)
    if isinstance(left, dict):
        assert set(left) == set(right), ('keys', location, set(left)^set(right))
        for key in left:
            exact(left[key], right[key], location+'.'+key, counts)
    elif isinstance(left, list):
        assert len(left) == len(right), ('length', location, len(left), len(right))
        for index, (a,b) in enumerate(zip(left,right)):
            exact(a,b,location+'['+str(index)+']',counts)
    else:
        counts['leaves'] += 1
        assert left == right, ('value', location, str(left)[:160], str(right)[:160])
    return counts


class ProducerClock:
    """Declared identical producer clocks; real external timing is separate."""
    def __init__(self):
        self.calls = 0
    def perf_counter(self):
        self.calls += 1
        return 1000.0 if self.calls == 1 else 1100.0


def run(path):
    from quant_research import runner
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import session, central_ledger, provider_pool
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.models import period_aer_batch
    from quant_research.core.experiment import canonical_hash
    q = read_json(path)
    root = fixture_output_root(q['output_root'])
    resume = q.get('resume_after_technical', False)
    assert root.exists() if resume else not root.exists()
    if not resume:
        root.mkdir(parents=True)
        (root/'executed-admission-driver.py').write_bytes(Path(__file__).read_bytes())
        write_json(root/'input-ref.json', reference(path))
    template = read(q['technical_context_template_ref'])
    original_module = StageContext.module
    guard_ref = template['dependencies']['guard']['module_ref']
    guard_module = removed_external_process_guard(q['external_process_policy_ref'])
    guard_module.configure_inspected_receipt(q['guard_receipt_ref'])
    wait_for_original_guard(guard_module, root/'external-guard-STOPs')
    seed = read(q['seed_ref'])
    production = ReadOnlyProduction()
    with production.batch_connections():
        body, revision = production.get('research_session', 'adaptive_etf_rotation/research-period-aer-20261006')
        assert body == seed['session'] and revision == seed['revision']
        with production.connection() as connection, connection.cursor() as cursor:
            signatures = production.stream_row_signatures(cursor, 'lane:adaptive_etf_rotation')
        expected = [(sequence, digest, hashlib.sha256(raw.encode('utf8')).hexdigest())
                    for sequence,raw,digest in seed['rows']]
        assert [tuple(row) for row in signatures] == expected
    if resume:
        technical_result = read(read_json(root/'technical-complete.json')['result_ref'])
        checkpoint = technical_result['after_checkpoint']
        store = NASFixtureStore.resume(root/'central', production=production)
        ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
            expected_head=checkpoint['ledger_sha256'], expected_sequence=checkpoint['ledger_sequence'])
    else:
        store = NASFixtureStore(root/'central', seed['session'], seed['revision'], production=production)
        ledger = NASFixtureLedger('adaptive_etf_rotation', workspace=Path.cwd(), store=store, seed_rows=seed['rows'])
    del seed
    before_production = dict(session_revision=revision, signatures=expected)
    original_load = session.load_session

    def guarded_module(context, name):
        module = original_module(context, name)
        if name != 'guard':
            return module
        return SimpleNamespace(configure_inspected_receipt=module.configure_inspected_receipt,
            no_financial_process=lambda:wait_for_original_guard(module, root/'external-guard-STOPs'),
            UnexpectedPythonProcessError=module.UnexpectedPythonProcessError)

    with ExitStack() as stack:
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k: store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k: ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_load, store)))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', readonly_pool_factory(
            provider_pool, PerformanceGate, root/'binding-reader', output_namespace=root)))
        stack.enter_context(patch.object(StageContext, 'module', guarded_module))
        stack.enter_context(authorized_batch(q['policy_ref'], root/'flow'))
        if not resume:
            with store.batch_connections():
                technical_ref = technical(template, store, ledger, q, root)
            write_json(root/'technical-complete.json', dict(result_ref=technical_ref, production_writes=0))
        status = ledger.status()
        compact, _, current_revision = session.load_session(ledger, state=status['state'], materialize_accounts=False)
        current_identity = dict(code_identity=runner.code_identity(), runtime_identity=runtime_identity(),
                                environment_identity=environment_identity())
        identity_ref = reference_path = root/'batch-current-identity.json'
        if reference_path.exists():
            assert read_json(reference_path) == current_identity
        else:
            write_json(reference_path, current_identity)
        identity_ref = reference(reference_path)
        if q.get('qualify_finite_selection'):
            from round13_finite_selection import qualify
            template_request = read(read(q['preparation_request_template_ref'])['request_template_ref'])
            template_request['runtime'] = runtime_identity()
            template_request['environment'] = environment_identity()
            selection_ref = qualify(template_request=template_request, mandate=ledger.mandate(status['state']),
                legacy_selector_ref=q['legacy_selector_ref'], output=root/'finite-selection-full-fields',
                guard=lambda:wait_for_original_guard(guard_module, root/'external-guard-STOPs'))
            write_json(root/'finite-selection-complete.json', dict(result_ref=selection_ref))
        if q.get('baseline_current_production'):
            production_spec = read(q['production_preparation_spec_ref'])
            production_stage = production_spec['cells'][0]['stages'][0]
            assert production_spec['purpose'] == 'research'
            assert production_stage['module_ref'] == reference(period_aer_batch.__file__)
            assert production_stage['function_ref'] == dict(module=period_aer_batch.__name__,
                function='prepare_contract', stage_version=period_aer_batch.STAGE_VERSION)
            baseline = period_aer_batch
        else:
            baseline = load('_native_batch_actual_original_reader', q['legacy_preparation_ref']['path'])
            assert reference(baseline.__file__) == q['legacy_preparation_ref']
        old_sys_path = list(sys.path)
        sys.path.insert(0, str(Path(template['dependencies']['utility']['module_ref']['path']).parent))
        stack.callback(lambda:sys.path.__setitem__(slice(None), old_sys_path))
        import importlib
        legacy_utility = importlib.import_module('aer_original_native_pool_Root_only')
        original_legacy_load = legacy_utility.load
        def waitable_legacy_load(reference, name):
            if reference['sha256'] == guard_ref['sha256']:
                return guard_module
            return original_legacy_load(reference, name)
        stack.enter_context(patch.object(legacy_utility, 'load', waitable_legacy_load))
        preparation_root = root/q.get('preparation_attempt', 'preparation-initial')
        assert not preparation_root.exists()
        preparation_root.mkdir()
        values, clocks, refs = [], [], []
        fixed_date = datetime.now(timezone.utc)
        class FixedDate(datetime):
            @classmethod
            def now(cls, tz=None):
                return fixed_date if tz is not None else fixed_date.replace(tzinfo=None)
        for arm in (('B',) if q.get('candidate_only') else ('A', 'B')):
            request = deepcopy(read(q['preparation_request_template_ref']))
            request.update(actual_owner_PID=os.getpid(), Source_version=status['state']['active_version'],
                expected_body_revision=current_revision, identity_ref=identity_ref,
                guard_receipt_ref=q['guard_receipt_ref'], items=q['items'], cohort=q['cohort'], window=q['window'],
                output_root=str(preparation_root/('prepare-'+arm)))
            if q.get('catalog_ref'):
                request['ordinary_catalog_ref'] = q['catalog_ref']
            request_path = preparation_root/('prepare-'+arm+'-request.json')
            write_json(request_path, request)
            request_ref = reference(request_path)
            tick = time.perf_counter()
            clock = ProducerClock()
            module = baseline if arm == 'A' else period_aer_batch
            with patch.object(module, 'time', clock), patch.object(module, 'datetime', FixedDate):
                if arm == 'A' and not q.get('baseline_current_production'):
                    baseline.main(request_ref)
                else:
                    if arm == 'B' and q.get('source_readiness_ref'):
                        source_readiness_preflight(q)
                    spec = deepcopy(template)
                    spec['purpose'] = 'engineering_fixture'
                    spec['parameters']['account_cache'] = ledger.mandate(status['state'])['account_cache']
                    stage = spec['cells'][0]['stages'][0]
                    stage.update(module_ref=reference(module.__file__), request_ref=request_ref,
                        function_ref=dict(module=module.__name__, function='prepare_contract', stage_version=module.STAGE_VERSION))
                    spec['dependencies']['selector'] = dict(module_ref=q['selector_ref'], function='prepare')
                    context = StageContext(spec, spec['cells'][0], stage)
                    context.callable()(context, request)
            clocks.append(time.perf_counter()-tick)
            result_ref = reference(preparation_root/('prepare-'+arm)/'result.json')
            values.append(normalize(read(result_ref), preparation_root/('prepare-'+arm), request_ref))
            refs.append(result_ref)
        if q.get('candidate_only'):
            result = dict(schema='native_batch_actual_source_preparation_v1',
                status='prepared_candidate_pending_saved_chain', source_results=refs,
                actual_entry_B_ref=reference(period_aer_batch.__file__), B_seconds=clocks[0],
                financial_calls=0, production_writes=0, cohort=q['cohort'], items=q['items'],
                Source=status['state']['active_version'], all_fields_exact=False,
                producer_clocks_frozen=True, producer_wall_seconds=100.0,
                reason='New source/cohort input: exact migration qualification is separately retained; no old unsupported entry is reported as executed.')
            write_json(preparation_root/'preparation-result.json', result)
            print(json.dumps(result), flush=True)
            return
        count = exact(values[0], values[1])
        ratio = clocks[1]/clocks[0]
        result = dict(schema='native_batch_preparation_migration_AB_v1',
            status='passed' if ratio <= 1.10 else 'timing_regression_requires_AB_BA_AB',
            all_fields_exact=True, **count, actual_entry_A_ref=reference(baseline.__file__),
            actual_entry_B_ref=reference(period_aer_batch.__file__), source_results=refs,
            A_seconds=clocks[0], B_seconds=clocks[1], B_over_A=ratio,
            producer_clocks_frozen=True, producer_wall_seconds=100.0,
            scope='One pair for actual read-only preparation only; no full-cell speed estimate.',
            baseline_current_production=q.get('baseline_current_production', False),
            production_preparation_spec_ref=q.get('production_preparation_spec_ref'),
            Source=status['state']['active_version'], cohort=q['cohort'], items=q['items'],
            financial_calls=0, production_writes=0, M_admitted=False)
        write_json(preparation_root/'preparation-AB-result.json', result)
        print(json.dumps(result), flush=True)
    with production.batch_connections():
        assert production.get('research_session', 'adaptive_etf_rotation/research-period-aer-20261006') == (body, revision)
    write_json(root/'production-readonly-check.json', dict(status='passed',
        original_session_revision=before_production['session_revision'], production_writes=0,
        complete_write_chain_passed=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    selected = parser.parse_args().input
    with removed_process_guard_scope(read_json(selected)['external_process_policy_ref']):
        run(selected)
