import pytest
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.execution import compute, request_for, complete_evaluation
from quant_research.continuity.publication import resume_publication, diagnostic_finish
from quant_research.core.experiment import EvidenceError
from test_continuity import setup_case, trial, reflection


def test_computed_accounts_survive_failed_publish_without_replay(tmp_path,monkeypatch):
    ledger,_,dates=setup_case(tmp_path);ledger.plan(trial(ledger,dates))
    token=ledger.claim('T1',owner='test')['token']; root=tmp_path/'sealed'
    compute(request_for(ledger.status()['state'],'T1',tmp_path),root,tmp_path)
    original=ledger._change
    def fail_publish(operation,*args,**kwargs):
        if operation=='evaluated':raise ConnectionError('injected publication fault')
        return original(operation,*args,**kwargs)
    monkeypatch.setattr(ledger,'_change',fail_publish)
    with pytest.raises(ConnectionError):complete_evaluation(ledger,token,root,
        usage={'seconds':1,'data_calls':0,'storage_bytes':1000},reflection=reflection())
    ledger.fail(token,kind='implementation',reason='publish failed')
    original_bundle=read_json(root/'accounts.json')
    monkeypatch.setattr(ledger,'_change',original)
    monkeypatch.setattr('quant_research.continuity.execution.compute',lambda *a:pytest.fail('must not replay'))
    resumed=resume_publication(ledger,'T1',destination=root)
    assert resumed['handoff']['work_counts']['full_evaluations']==1
    assert read_json(root/'accounts.json')==original_bundle
    state=ledger.status()['state']
    assert state['used']['trials']==1 and state['used']['attempts']==2
    assert state['used']['seconds'] < 30  # no repeated full reservations or double settlement
    assert state['trials']['T1']['attempts'][0]['status']=='failed'
    before=ledger.status()['sha256'];assert resume_publication(ledger,'T1')['already_published']
    assert ledger.status()['sha256']==before


def test_diagnostic_publish_receipt_and_unrelated_pause(tmp_path,monkeypatch):
    ledger,_,dates=setup_case(tmp_path);p=trial(ledger,dates,kind='diagnostic');p['diagnostic_question']='receipt'
    ledger.plan(p);token=ledger.claim('T1',owner='test')['token']
    finish=ledger.finish
    monkeypatch.setattr(ledger,'finish',lambda *a,**k:(_ for _ in ()).throw(ConnectionError('fault')))
    with pytest.raises(ConnectionError):diagnostic_finish(ledger,token,tmp_path/'receipt',
        outcome={'finding':{},'evidence_refs':p['data_refs']},usage={'seconds':1,'data_calls':0,'storage_bytes':1},reflection=reflection())
    ledger.fail(token,kind='implementation',reason='publish failed')
    monkeypatch.setattr(ledger,'finish',finish)
    ledger.decide({'mode':'paused','reason':'manual budget review','next_action':'wait','resume_condition':'new authorization'})
    with pytest.raises(EvidenceError,match='pause is not'):resume_publication(ledger,'T1')
