import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace

from quant_research.adapters.storage import read_json,write_json,ResearchTiming
from quant_research.adapters.research_efficiency import summarize


def wrapper(monkeypatch):
    tools=Path(__file__).resolve().parents[1]/'tools'
    monkeypatch.syspath_prepend(str(tools))
    spec=importlib.util.spec_from_file_location('r2_wrapper',tools/'research_efficiency_round2.py')
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def test_frozen_child_contract_ignores_parent_context_and_restores_it(tmp_path,monkeypatch):
    module=wrapper(monkeypatch)
    inherited=json.dumps({'run_id':'parent','root_run_id':'parent','lane':'aer'})
    monkeypatch.setenv('QR_RESEARCH_CONTEXT',inherited)
    check=module.check_legacy_event_contract(tmp_path)
    assert check['economic_accounts']==0 and Path(check['event_ref']['path']).name=='events.jsonl'
    seen=[]
    monkeypatch.setattr(module.baseline,'run_child',lambda *args:seen.append(os.environ.get('QR_RESEARCH_CONTEXT')))
    original=module.baseline.run_child
    with module.legacy_worker_environment(): module.baseline.run_child(None,None,None)
    assert seen==[None] and os.environ['QR_RESEARCH_CONTEXT']==inherited
    assert module.baseline.run_child is original


def test_legacy_projection_keeps_sources_and_root_counts(tmp_path,monkeypatch):
    module=wrapper(monkeypatch)
    session_path=tmp_path/'session/session.json'; write_json(session_path,{})
    timer=ResearchTiming(session_path.parent/'clock.jsonl',run_id='root',lane='lane');timer.start_task()
    source=tmp_path/'attempt/cold/events.jsonl';source.parent.mkdir(parents=True)
    source.write_text(json.dumps({'phase':'account_result','at':'2026-01-01T00:00:00Z','new_accounts':1,'reused_accounts':0})+'\n')
    original=source.read_bytes()
    module.register_legacy_logs(SimpleNamespace(attempt_root=tmp_path/'attempt'),{'run_id':'root','lane':'lane'},session_path)
    links=[json.loads(r)['path'] for r in (session_path.parent/'timing-links.jsonl').read_text().splitlines()]
    result=summarize([timer.path,*links])
    assert len(result['overview'])==1 and result['overview'][0]['new_accounts']==1
    assert source.read_bytes()==original


def test_completed_phases_resume_only_report_and_archive(tmp_path,monkeypatch):
    module=wrapper(monkeypatch)
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.core.experiment import canonical_hash
    args=SimpleNamespace(attempt_root=tmp_path/'attempt',output_root=tmp_path/'out',protocol=tmp_path/'protocol.json',run_id='tail')
    write_json(args.protocol,{'workload':{'account_tasks':2}})
    rows={}
    for mode in ('cold','warm'):
        computed=2 if mode=='cold' else 0
        row={'status':'completed','runtime_sha256':canonical_hash(runtime_identity()),'account_tasks':2,'unique_accounts':2,
             'replay_events':computed,'computed_accounts':computed,'reused_accounts':2-computed}
        rows[mode]=row
        phase=args.attempt_root/'evidence'/mode;write_json(phase/'worker-summary.json',row)
        events=phase/'run/events.jsonl';events.parent.mkdir()
        events.write_text(''.join(json.dumps({'phase':'completed','stage':'account_replay_and_audit'})+'\n' for _ in range(computed)))
    monkeypatch.setattr(module.baseline,'run_child',lambda *a: (_ for _ in ()).throw(AssertionError('no replay')))
    calls=[]
    monkeypatch.setattr(module.baseline,'make_report',lambda *a: (calls.append('report'),rows)[1])
    monkeypatch.setattr(module.baseline,'archive_and_publish',lambda *a: (calls.append('archive'),{'archive':{},'record_key':'fixture','revision':'fixture'})[1])
    timer=ResearchTiming(tmp_path/'tail.jsonl',run_id='tail',lane='fixture')
    result=module.finish_existing_phases(args,timer)
    assert calls==['report','archive'] and result['task_wall_seconds'] is None
