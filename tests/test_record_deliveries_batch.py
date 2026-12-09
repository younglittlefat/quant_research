"""Finite batch bindings against real synthetic account/review fixtures."""
import ast
from copy import deepcopy
import json
from pathlib import Path

import pytest
from quant_research.continuity import session, delivery
from quant_research.adapters.storage import read_json, write_json
from quant_research.core.experiment import canonical_hash, EvidenceError
from test_round_delivery import native_round, run_candidate


def prepared(tmp_path, monkeypatch, count=2):
    ledger, dates = native_round(tmp_path)
    entries = []
    original = session.record_delivery
    with monkeypatch.context() as m:
        m.setattr(session, 'record_delivery', lambda ledger, **kw: entries.append(kw))
        for i in range(count):
            run_candidate(ledger, dates, i)
    assert session.record_delivery is original
    return ledger, entries


def events(ledger):
    body, _, _ = session.load_session(ledger)
    return [json.loads(x) for x in Path(body['timing_path']).read_text('utf8').splitlines()
            if json.loads(x)['event'] in ('research_delivery', 'evidence_available')]


def signed_mandate(ledger, monkeypatch):
    original = ledger.mandate
    monkeypatch.setattr(ledger, 'mandate', lambda state: {
        **original(state), 'efficiency_policy': {'execution_mode': 'signed_service_batch_v1'}})


def incomplete_saved_review(ledger, entry, tmp_path):
    """Model the formerly committed partial review without changing account books."""
    body, path, revision = session.load_session(ledger)
    new = read_json(entry['economic_review_ref']['path'])
    old = deepcopy(new)
    key = next(iter(old['comparisons']))
    old['comparisons'].pop(key)
    old['cohorts'].pop(key)
    old['complete'] = False
    old['errors'] = [{'role': key, 'reason': 'candidate and comparison conditions differ'}]
    old_path = tmp_path/'old-economic-review.json'
    write_json(old_path, old)
    old_ref = session.reference(old_path)
    body['deliveries'][0]['economic_review_ref'] = old_ref
    session._save(ledger, body, path, expected=revision)
    return old_ref, old_path.read_bytes()


def test_real_batch_audits_every_review_before_one_save_and_keeps_item_events(tmp_path, monkeypatch):
    ledger, entries = prepared(tmp_path, monkeypatch)
    counts = dict(state=0, load=0, save=0, inspect=0, review=0)
    def wrap(obj, name, counter):
        original = getattr(obj, name)
        def call(*a, **kw):
            counts[counter] += 1
            return original(*a, **kw)
        monkeypatch.setattr(obj, name, call)
    wrap(ledger, 'status', 'state'); wrap(session, 'load_session', 'load')
    wrap(session, '_save', 'save'); wrap(delivery, 'inspect_comparison', 'inspect')
    wrap(delivery, 'verify_review', 'review')
    rows = session.record_deliveries(ledger, deliveries=entries)
    assert counts == dict(state=1, load=1, save=1, inspect=2, review=2)
    assert [r['item_id'] for r in rows] == ['T0', 'T1']
    actual = events(ledger)
    assert [e['item_id'] for e in actual if e['event'] == 'research_delivery'] == ['T0','T1']
    assert len([e for e in actual if e['event'] == 'evidence_available']) == 2
    assert all(e['root_run_id'] == 'round' for e in actual)


def test_bad_later_real_review_leaves_body_revision_and_delivery_clock_unchanged(tmp_path, monkeypatch):
    ledger, entries = prepared(tmp_path, monkeypatch)
    body, path, revision = session.load_session(ledger); before=path.read_bytes()
    before_events=events(ledger)
    bad=read_json(entries[1]['economic_review_ref']['path'])
    bad['comparisons']['research_champion:normal']['annual_return_gap'] = 99
    fake=tmp_path/'wrong-review.json';write_json(fake,bad)
    entries[1]['economic_review_ref']=session.reference(fake)
    with pytest.raises(EvidenceError, match='actual accounts'):
        session.record_deliveries(ledger, deliveries=entries)
    assert path.read_bytes() == before
    assert session.load_session(ledger)[2] == revision
    assert events(ledger) == before_events


def test_single_matches_preserved_parent_implementation_and_batch_is_idempotent(tmp_path, monkeypatch):
    ledger, entries=prepared(tmp_path,monkeypatch,count=1)
    body,path,revision=session.load_session(ledger); original=path.read_bytes(); timing=Path(body['timing_path']);clock=timing.read_bytes()
    source=Path(__file__).resolve().parents[1]/'reports/all-lane-period-coverage-20261006/pilot-gaps/c14/session.parent-baseline.py'
    tree=ast.parse(source.read_text('utf8')); node=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='record_delivery')
    namespace=vars(session).copy();exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),namespace)
    old=namespace['record_delivery'](ledger,**entries[0]);stored=read_json(path)
    old_events=events(ledger)
    path.write_bytes(original);timing.write_bytes(clock)
    new=session.record_delivery(ledger,**entries[0])
    assert new==old and read_json(path)==stored
    normalize=lambda rows:[{k:v for k,v in e.items() if k!='at'} for e in rows]
    assert normalize(events(ledger))==normalize(old_events)
    before=path.read_bytes();clock=timing.read_bytes()
    assert session.record_deliveries(ledger,deliveries=entries)==[new]
    assert path.read_bytes()==before and timing.read_bytes()==clock
    with pytest.raises(EvidenceError,match='delivery changed'):
        session.record_deliveries(ledger,deliveries=[dict(entries[0],classification='variant')])
    assert path.read_bytes()==before and timing.read_bytes()==clock


def test_blocked_then_completed_registers_only_first_completed_returns(tmp_path,monkeypatch):
    ledger,entries=prepared(tmp_path,monkeypatch,count=1)
    blocked=dict(entries[0],item_id='blocked',status='blocked')
    completed=dict(entries[0],item_id='completed')
    repeated=dict(entries[0],item_id='another-review')
    session.record_deliveries(ledger,deliveries=[blocked,completed,repeated])
    actual=events(ledger)
    assert [x['item_id'] for x in actual if x['event']=='research_delivery']==['blocked','completed','another-review']
    assert sum(x['event']=='evidence_available' for x in actual)==1


def test_concurrent_session_revision_rejected_without_projection_or_clock_write(tmp_path,monkeypatch):
    ledger,entries=prepared(tmp_path,monkeypatch,count=1)
    body,path,revision=session.load_session(ledger);before=path.read_bytes();before_events=events(ledger)
    class ConcurrentStore:
        def get(self,kind,key):return deepcopy(body),revision
        def stage_object(self,*args):return {}
        def register_objects(self,*args):pass
        def put(self,kind,key,value,expected=None):
            assert expected==revision
            current=canonical_hash(dict(body,round_scope='Concurrent owner update'))
            session.require(expected==current,'central record revision conflict')
    ledger.store=ConcurrentStore()
    with pytest.raises(EvidenceError,match='revision conflict'):
        session.record_deliveries(ledger,deliveries=entries)
    ledger.store=None
    assert path.read_bytes()==before and events(ledger)==before_events


def test_period_plan_loaded_once_and_passed_to_each_item_inspection(tmp_path,monkeypatch):
    ledger,entries=prepared(tmp_path,monkeypatch)
    body,path,revision=session.load_session(ledger)
    body['period_coverage_policy']={'fixture':'shared'};body['period_plan_ref']={'fixture':'plan'}
    session._save(ledger,body,path,expected=revision)
    from quant_research.continuity import period_coverage
    plan=({'fixture':'verified plan'},[{'fixture':'refs'}]);calls=[];seen=[]
    monkeypatch.setattr(period_coverage,'load_plan',lambda *a,**kw:calls.append((a,kw)) or plan)
    original=delivery.inspect_comparison
    def inspect(spec,body,state,workspace,*,loaded_period_plan=None):
        seen.append(loaded_period_plan)
        # Account and review audit still use the real fixture; only the shared
        # plan handoff is isolated here from unrelated period slicing tests.
        return original(spec,{k:v for k,v in body.items() if k not in ('period_plan_ref','period_coverage_policy')},state,workspace)
    monkeypatch.setattr(delivery,'inspect_comparison',inspect)
    session.record_deliveries(ledger,deliveries=entries)
    assert len(calls)==1 and seen==[plan,plan]


def test_signed_service_finishes_before_save_and_failure_writes_nothing(tmp_path, monkeypatch):
    ledger, entries = prepared(tmp_path, monkeypatch, count=1)
    signed_mandate(ledger, monkeypatch)
    body, path, revision = session.load_session(ledger)
    before, before_events = path.read_bytes(), events(ledger)
    from quant_research.continuity import provider_binding
    monkeypatch.setattr(provider_binding, 'finish_delivery',
                        lambda *a, **kw: (_ for _ in ()).throw(EvidenceError('continuity', 'signed audit failed')))
    with pytest.raises(EvidenceError, match='signed audit failed'):
        session.record_deliveries(ledger, deliveries=entries)
    assert path.read_bytes() == before and session.load_session(ledger)[2] == revision
    assert events(ledger) == before_events

    order = []
    original_save = session._save
    monkeypatch.setattr(provider_binding, 'finish_delivery',
                        lambda *a, **kw: order.append(('finish', kw['correct'], len(kw['evidence_refs']))))
    def save(*a, **kw):
        order.append(('save',))
        return original_save(*a, **kw)
    monkeypatch.setattr(session, '_save', save)
    session.record_deliveries(ledger, deliveries=entries)
    assert order[0][0] == 'finish' and order[0][1] is True and order[0][2] > 1
    assert order[1] == ('save',)


def test_signed_review_repair_is_preverified_and_does_not_duplicate_delivery(tmp_path, monkeypatch):
    ledger, entries = prepared(tmp_path, monkeypatch, count=1)
    session.record_deliveries(ledger, deliveries=entries)
    old_ref, old_bytes = incomplete_saved_review(ledger, entries[0], tmp_path)
    signed_mandate(ledger, monkeypatch)
    body, path, revision = session.load_session(ledger)
    before, before_events = path.read_bytes(), events(ledger)
    repaired = {**entries[0], 'previous_economic_review_ref': old_ref}
    from quant_research.continuity import provider_binding
    monkeypatch.setattr(provider_binding, 'finish_delivery',
                        lambda *a, **kw: (_ for _ in ()).throw(EvidenceError('continuity', 'signed audit failed')))
    with pytest.raises(EvidenceError, match='signed audit failed'):
        session.record_deliveries(ledger, deliveries=[repaired])
    assert path.read_bytes() == before and session.load_session(ledger)[2] == revision
    assert events(ledger) == before_events

    calls = []
    monkeypatch.setattr(provider_binding, 'finish_delivery',
                        lambda *a, **kw: calls.append((kw['correct'], len(kw['evidence_refs']))))
    assert session.record_deliveries(ledger, deliveries=[repaired])[0]['economic_review_ref'] == entries[0]['economic_review_ref']
    body, _, _ = session.load_session(ledger)
    assert len(body['deliveries']) == 1 and calls == [(True, body['delivery_review_revisions'][0]['evidence_count'])]
    exposure = [entries[0]['result_ref'], *read_json(entries[0]['economic_review_ref']['path'])['account_refs']]
    assert body['delivery_review_revisions'] == [{
        'item_id': repaired['item_id'], 'comparison_id': body['deliveries'][0]['comparison_id'],
        'previous_economic_review_ref': old_ref, 'economic_review_ref': entries[0]['economic_review_ref'],
        'previous_session_revision': revision,
        'evidence_sha256': canonical_hash(exposure), 'evidence_count': len(exposure)}]
    after_events = events(ledger)
    assert len(after_events) == len(before_events) + 1
    assert after_events[-1]['event'] == 'evidence_available'
    assert after_events[-1]['comparison_id'] == body['deliveries'][0]['comparison_id']
    assert after_events[-1]['evidence_refs'] == exposure
    assert (tmp_path/'old-economic-review.json').read_bytes() == old_bytes
    assert session.record_deliveries(ledger, deliveries=[repaired]) == body['deliveries']
    assert events(ledger) == after_events
    assert len(calls) == 1


def test_signed_review_repair_rejects_changed_analysis_or_wrong_previous_ref(tmp_path, monkeypatch):
    ledger, entries = prepared(tmp_path, monkeypatch, count=1)
    session.record_deliveries(ledger, deliveries=entries)
    old_ref, _ = incomplete_saved_review(ledger, entries[0], tmp_path)
    signed_mandate(ledger, monkeypatch)
    body, path, revision = session.load_session(ledger)
    before, before_events = path.read_bytes(), events(ledger)
    from quant_research.continuity import provider_binding
    monkeypatch.setattr(provider_binding, 'finish_delivery',
                        lambda *a, **kw: pytest.fail('rejected repair reached signed finish'))
    with pytest.raises(EvidenceError, match='explicit economic review repair'):
        session.record_deliveries(ledger, deliveries=[{**entries[0],
            'previous_economic_review_ref': entries[0]['economic_review_ref']}])
    altered = deepcopy(read_json(entries[0]['economic_review_ref']['path']))
    key = next(iter(altered['analysis']))
    altered['analysis'][key] += ' changed'
    path_changed = tmp_path/'changed-review.json'; write_json(path_changed, altered)
    with pytest.raises(EvidenceError, match='changed frozen account or analysis evidence'):
        session.record_deliveries(ledger, deliveries=[{**entries[0],
            'economic_review_ref': session.reference(path_changed),
            'previous_economic_review_ref': old_ref}])
    assert path.read_bytes() == before and session.load_session(ledger)[2] == revision
    assert events(ledger) == before_events


def test_signed_review_repair_recovers_event_after_saved_revision(tmp_path, monkeypatch):
    ledger, entries = prepared(tmp_path, monkeypatch, count=1)
    session.record_deliveries(ledger, deliveries=entries)
    old_ref, _ = incomplete_saved_review(ledger, entries[0], tmp_path)
    signed_mandate(ledger, monkeypatch)
    repaired = {**entries[0], 'previous_economic_review_ref': old_ref}
    from quant_research.continuity import provider_binding
    monkeypatch.setattr(provider_binding, 'finish_delivery', lambda *a, **kw: None)
    original_event = session.ResearchTiming.event
    with monkeypatch.context() as m:
        def interrupted(timer, name, **fields):
            if fields.get('review_repair_id'):
                session.require(False, 'repair event interrupted')
            return original_event(timer, name, **fields)
        m.setattr(session.ResearchTiming, 'event', interrupted)
        with pytest.raises(EvidenceError, match='repair event interrupted'):
            session.record_deliveries(ledger, deliveries=[repaired])
    body, _, _ = session.load_session(ledger)
    assert body['deliveries'][0]['economic_review_ref'] == entries[0]['economic_review_ref']
    assert len(body['delivery_review_revisions']) == 1
    before = events(ledger)
    assert session.record_deliveries(ledger, deliveries=[repaired]) == body['deliveries']
    after = events(ledger)
    assert len(after) == len(before) + 1 and after[-1]['review_repair_id'] == canonical_hash(body['delivery_review_revisions'][0])
    assert session.record_deliveries(ledger, deliveries=[repaired]) == body['deliveries']
    assert events(ledger) == after

def test_p19_stale_round_snapshot_rejects_reviews_and_deliveries(tmp_path, monkeypatch):
    ledger, entries = prepared(tmp_path, monkeypatch, count=1)
    _, path, revision = session.load_session(ledger)
    before = path.read_bytes()
    with pytest.raises(EvidenceError, match='review revision differs'):
        session.economic_reviews(ledger, reviews=[{}], expected_revision='stale')
    with pytest.raises(EvidenceError, match='delivery revision differs'):
        session.record_deliveries(ledger, deliveries=entries, expected_revision='stale')
    assert path.read_bytes() == before and session.load_session(ledger)[2] == revision
