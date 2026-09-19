"""Independent regression cases from real retry and central search QA."""
import json
from types import SimpleNamespace

from quant_research.adapters import storage_cli
from quant_research.adapters.storage import file_hash
from quant_research.continuity import session
from quant_research.adapters.research_efficiency import summarize
from test_round_delivery_retry import test_fenced_retry_completes_one_candidate_but_both_attempts_need_review as run_retry_case


def test_result_and_review_after_fenced_retry_share_one_efficiency_identity(tmp_path, monkeypatch):
    original=session.record_delivery
    results=set()
    def record(ledger, **kwargs):
        trial=kwargs.get('trial_id')
        if kwargs.get('economic_review_ref') and trial not in results:
            results.add(trial)
            original(ledger,item_id='result-'+trial,trial_id=trial,classification='new',
                     status='completed',result_ref=kwargs['result_ref'])
        value=original(ledger,**kwargs)
        body,path,_=session.load_session(ledger)
        timing=summarize(session.task_logs(body,path))['overview'][0]
        assert timing['delivered_mechanisms']==1, timing
        return value
    monkeypatch.setattr(session,'record_delivery',record)
    run_retry_case(tmp_path,monkeypatch,'retry')


def test_search_out_keeps_real_shaped_large_findings_in_file_only(tmp_path, monkeypatch):
    context = {'lane': 'adaptive_etf_rotation', 'mode': 'broad_search',
               'next_action': 'Read financial attribution and continue research.',
               'last_outcomes': [{'trial_id': 'AER218-05', 'outcome': {
                   'status': 'diagnostic', 'finding': {'status': 'insufficient_effective_sample',
                       'targets': [{'account': 'information:normal', 'targets': ['retained'] * 10000}]}}}]}
    monkeypatch.setattr(storage_cli, 'CentralStore', lambda: SimpleNamespace(
        legacy_search=lambda **kw: {}, search_documents=lambda **kw: {}))
    monkeypatch.setattr(storage_cli, 'published_memory', lambda **kw: {'source_sha256': 'a' * 64})
    monkeypatch.setattr(storage_cli, 'search_memory', lambda *a, **kw: [])
    monkeypatch.setattr(storage_cli, 'continuous_trial_search', lambda *a, **kw: {})
    monkeypatch.setattr(storage_cli, 'continuity_context', lambda *a: context)
    output = tmp_path / 'search.json'
    args = SimpleNamespace(action='search', query='月末', lane='adaptive_etf_rotation',
                           limit=8, run=None, out=output)
    compact = storage_cli.dispatch(args)
    stored = json.loads(output.read_text(encoding='utf-8'))
    assert stored['continuity_context'] == context
    assert compact['result_ref']['sha256'] == file_hash(output)
    assert compact['continuity_context']['next_action'] == context['next_action']
    assert compact['continuity_context']['last_outcomes'] == [{
        'trial_id': 'AER218-05', 'status': 'diagnostic',
        'finding_status': 'insufficient_effective_sample'}]
    assert len(json.dumps(compact)) < 2000
    args.out = None
    assert storage_cli.dispatch(args)['continuity_context'] == context
