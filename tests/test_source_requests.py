from quant_research.adapters.source_requests import collect_sources
from quant_research.adapters.storage import read_json
from quant_research.core.experiment import EvidenceError
import pytest


def test_each_response_persists_and_retry_budget_cannot_reset(tmp_path):
    requests=[{'id':k,'url':'https://example.invalid/'+k,'expected':'pdf'} for k in ['good','http418','html']]
    calls=[]
    def fetch(url,**kwargs):
        calls.append(url)
        if url.endswith('http418'):return 418,'text/html',b'<html>denied</html>'
        if url.endswith('html'):return 200,'text/html',b'<html>not PDF</html>'
        return 200,'application/pdf',b'%PDF-1.4\nfixture\n%%EOF'
    result=collect_sources(requests,tmp_path,max_calls=4,max_seconds=10,max_bytes=10000,fetch=fetch)
    assert len(result['requests'])==3 and result['requests'][0]['status']=='received'
    assert result['pending']==['http418','html']
    assert (tmp_path/'good.pdf').exists()
    result=collect_sources(requests,tmp_path,max_calls=4,max_seconds=10,max_bytes=10000,fetch=fetch)
    assert len(calls)==4 and len(result['requests'])==4
    assert calls.count('https://example.invalid/good')==1
    with pytest.raises(EvidenceError):collect_sources(requests,tmp_path,max_calls=100,max_seconds=10,max_bytes=10000,fetch=fetch)


def test_exception_and_url_query_are_not_logged(tmp_path):
    def fetch(*args,**kwargs): raise RuntimeError('token=PRIVATE_SECRET')
    collect_sources([{'id':'r','url':'https://example.invalid/doc?token=PRIVATE_SECRET','expected':'html'}],
        tmp_path,max_calls=1,max_seconds=2,max_bytes=10000,fetch=fetch)
    assert all('PRIVATE_SECRET' not in p.read_text(encoding='utf-8') for p in tmp_path.glob('*.json'))
    assert read_json(tmp_path/'source-receipts.json')[0]['error_type']=='RuntimeError'


def test_registered_source_failure_keeps_evidence_and_blocks_dependents(tmp_path,monkeypatch):
    from quant_research.continuity.source_work import run_source_check
    from test_continuity import setup_case,trial
    ledger,_,dates=setup_case(tmp_path);plan=trial(ledger,dates,kind='diagnostic')
    plan.update(stage='source_check',diagnostic_question='permission probe',source_requests=[
        {'id':'good','url':'https://example.invalid/good','expected':'html'},
        {'id':'bad','url':'https://example.invalid/bad','expected':'pdf'}])
    plan['resources']['data_calls']=2
    ledger.plan(plan)
    def collect(requests,root,**budget):
        return collect_sources(requests,root,**budget,fetch=lambda url,**kw:
            (200,'text/html',b'<html>evidence</html>') if url.endswith('good') else (418,'text/html',b'<html>blocked</html>'))
    monkeypatch.setattr('quant_research.continuity.source_work.collect_sources',collect)
    handoff=run_source_check(ledger,'T1')
    assert handoff['mode']=='paused' and handoff['work_counts']['execution_completed']==0
    t=ledger.status()['state']['trials']['T1']
    assert t['status']=='blocked' and len(t['reflection']['learning_refs'])==3
    assert ledger.status()['state']['used']['data_calls']==2
