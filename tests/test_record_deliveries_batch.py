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
