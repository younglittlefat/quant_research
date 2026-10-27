"""One-pair saved FIRE preparation regression, using the actual Src entry.

Both arms are read-only against the independent NAS fixture. The old producer's
requests, complete NI, target/details frames, dependencies and plan are compared;
opaque Python adapter objects are represented by their original public contract.
"""
import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback
from unittest.mock import patch

import pandas as pd

from quant_research.adapters.storage import json_value
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import pinned
from quant_research.continuity.stage_context import StageContext
from round13_fixture_storage import fixture_output_root
from run_native_fire_batch import read, save, resume_fixture


def arm(q, kind, root):
    from quant_research import runner
    from quant_research.adapters.central import read_evidence_operation
    from quant_research.continuity import session
    from quant_research.continuity.batch_policy import authorized_batch
    from quant_research.continuity.contracts import runtime_identity, environment_identity, verify_ref
    from quant_research.continuity.models import period_fire_batch
    from quant_research.adapters.storage import Snapshot

    assert reference(period_fire_batch.__file__) == q['candidate_stage_ref']
    store, ledger, patches = resume_fixture(q['fixture_receipt_ref'])
    stage = dict(module_ref=q['candidate_stage_ref'], request_ref=q['contract_ref'],
        function_ref=dict(module=period_fire_batch.__name__, function='prepare_pool',
                          stage_version=period_fire_batch.STAGE_VERSION))
    config = dict(purpose='engineering_fixture', parameters=q['parameters'],
                  dependencies=q['dependencies'], cells=[])
    ctx = StageContext(config, {}, stage)
    original = ctx.module('original_M')
    contract = read(q['contract_ref'])
    rows = {row['item']: row for row in contract['rows']}
    row = rows[q['item']]
    frames = {}

    def freeze(value, key):
        if isinstance(value, pd.DataFrame):
            name = hashlib.sha256(key.encode()).hexdigest()[:20]+'.parquet'
            value.to_parquet(root/name, index=True)
            frames[key] = reference(root/name)
            return dict(kind='DataFrame', field=key)
        if isinstance(value, pd.Index):
            return dict(kind=type(value).__name__, dtype=str(value.dtype),
                        names=list(value.names), values=json_value(value.tolist()))
        if isinstance(value, dict):
            return {name: freeze(value[name], key+'/'+name) for name in sorted(value)}
        if isinstance(value, (list, tuple)):
            return [freeze(member, key+'/'+str(i)) for i, member in enumerate(value)]
        return json_value(value)

    def deny(*args, **kwargs):
        raise AssertionError('Saved preparation cannot execute financial accounts')

    with ExitStack() as stack:
        for module, name, replacement in patches:
            stack.enter_context(patch.object(module, name, replacement))
        stack.enter_context(patch.object(runner, 'execute_account', deny))
        stack.enter_context(patch.object(runner, 'run_campaign', deny))
        stack.enter_context(read_evidence_operation())
        stack.enter_context(authorized_batch(q['policy_ref'], root/'flow', lane='bank_fire_cashflow'))
        stack.enter_context(store.batch_connections())
        before = ledger.status()
        body, _, revision = session.load_session(ledger, state=before['state'], materialize_accounts=False)
        assert contract['Source_version'] == before['state']['active_version']
        assert contract['body_revision'] == revision
        assert before['state']['versions'][before['state']['active_version']]['runtime'] == runtime_identity()
        # Input assembly resolves only unchanged original reference bytes by
        # the existing NAS CAS API. The timed original function is unpatched.
        def original_read(ref):
            resolved = verify_ref(ref, ctx.workspace)
            assert 'bytes' not in ref or resolved.stat().st_size == ref['bytes']
            return json.loads(resolved.read_bytes())
        setup = time.perf_counter()
        with patch.object(original, 'read_ref', original_read):
            frozen = original.load_original_cell(q['item'])
        input_seconds = time.perf_counter()-setup
        save(root/'frozen-original-prepare-input.json', frozen)
        tick = time.perf_counter()
        with Snapshot.reuse_scope():
            if kind == 'A':
                prepared = original.prepare_original_cell(ledger, before['state'], body,
                                                          frozen, row['actual_Base_full_NI'])
            else:
                prepared = period_fire_batch.prepare_one(ctx, ledger, before, body, contract, row)
        elapsed = time.perf_counter()-tick
        adapter = prepared['adapter']
        # These are derived interface fields, not ignored fields: the old
        # constraints are the full native request's constraints; the new
        # provider is the unchanged frozen original provider argument.
        prepared = dict(prepared)
        prepared.setdefault('constraints', prepared['native_request']['constraints'])
        prepared.setdefault('provider', frozen['provider'])
        assert prepared['provider'] == frozen['provider'] == contract['provider']
        assert prepared['constraints'] == prepared['native_request']['constraints']
        public = {name: getattr(adapter, name) for name in
                  ('lane', 'initial_cash', 'keys', 'account_jobs', 'target_directions',
                   'sources', 'session', 'account_window')}
        public.update(specs=[spec.to_dict() for spec in adapter.specs],
                      engine=type(adapter).__name__)
        prepared['adapter'] = public
        nested = prepared['prepared']
        assert nested['adapter'] is adapter
        prepared['prepared'] = {**nested, 'adapter': public}
        value = freeze(prepared, 'prepared')
        readiness = read(q['feasibility_ref'])
        feasibility = readiness['feasibility']
        assert set(feasibility) == {q['item']}
        assert feasibility[q['item']]['effective_events'] == readiness['original_target_difference_events']
        plan, cid = original.preview_campaign_plan(ledger,
            {**prepared, 'adapter': adapter}, feasibility)
        value['original_plan'] = freeze(plan, 'original_plan')
        value['original_comparison_id'] = cid
        current, _, current_revision = session.load_session(ledger, materialize_accounts=False)
        assert before == ledger.status() and current == body and current_revision == revision
    result = dict(status='passed_readonly_arm', arm=kind, value=value, frames=frames,
        stage_seconds=elapsed, input_preparation_seconds=input_seconds,
        runtime=runtime_identity(), environment=environment_identity(),
        actual_entry_ref=q['original_entry_ref'] if kind == 'A' else q['candidate_stage_ref'],
        financial_calls=0, production_writes=0)
    save(root/'result.json', result)


def exact(a, b, path='$'):
    assert type(a) is type(b), (path, type(a).__name__, type(b).__name__)
    if isinstance(a, dict):
        assert set(a) == set(b), (path, 'keys', sorted(set(a)^set(b)))
        return 1+sum(exact(a[k], b[k], path+'.'+k) for k in a)
    if isinstance(a, list):
        assert len(a) == len(b), (path, 'length')
        return 1+sum(exact(x, y, path+'['+str(i)+']') for i, (x, y) in enumerate(zip(a, b)))
    assert a == b, (path, a, b)
    return 1


def main(path, kind):
    q = json.loads(path.read_bytes())
    assert q['author'] == '/root' and q['production_writes_authorized'] is False
    root = fixture_output_root(q['output_root'])
    if kind:
        root = root/kind
        root.mkdir()
        try:
            arm(q, kind, root)
        except BaseException:
            save(root/'STOP.json', dict(error=traceback.format_exc(), automatic_retry=False,
                                       financial_calls=0, production_writes=0))
            raise
        return
    assert not root.exists()
    root.mkdir(parents=True)
    save(root/'input-ref.json', reference(path))
    (root/'executed-qualifier.py').write_bytes(Path(__file__).read_bytes())
    for which in ('A', 'B'):
        with (root/(which+'.stdout.log')).open('x', encoding='utf8') as out, \
             (root/(which+'.stderr.log')).open('x', encoding='utf8') as err:
            subprocess.run([sys.executable, '-u', '-B', str(Path(__file__).resolve()),
                            '--input', str(path), '--arm', which], stdout=out, stderr=err, check=True)
    a, b = (read(reference(root/which/'result.json')) for which in ('A', 'B'))
    nodes = exact(a['value'], b['value'])
    assert a['runtime'] == b['runtime'] and a['environment'] == b['environment']
    assert set(a['frames']) == set(b['frames'])
    for name in a['frames']:
        pd.testing.assert_frame_equal(pd.read_parquet(pinned(a['frames'][name])),
                                      pd.read_parquet(pinned(b['frames'][name])), check_exact=True)
    ratio = b['stage_seconds']/a['stage_seconds']
    save(root/'result.json', dict(status='passed' if ratio <= 1.10 else 'exact_timing_needs_three_pairs',
        full_producer_contract_exact=True, nodes=nodes, typed_frames=len(a['frames']),
        A_seconds=a['stage_seconds'], B_seconds=b['stage_seconds'], B_over_A=ratio,
        A_ref=reference(root/'A/result.json'), B_ref=reference(root/'B/result.json'),
        interface_mapping=dict(constraints='native_request.constraints', provider='frozen.provider'),
        financial_calls=0, production_writes=0, production_adopted=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--arm', choices=('A', 'B'))
    args = parser.parse_args()
    main(args.input, args.arm)
