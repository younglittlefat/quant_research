"""Exercise the real AER helper with the public round inventory and economic review."""
from quant_research.adapters.storage import file_hash
from quant_research.continuity import session
from quant_research.continuity.delivery import ANALYSIS_FIELDS
from test_aer_development_gate import descriptive_case
from test_continuity import direction

PUBLIC_REGISTER = session.register_comparison
PUBLIC_EVIDENCE = session.record_evidence


def test_aer_low_activity_counts_one_comparison_only_after_real_review(descriptive_case, monkeypatch):
    tool,ledger,mandate,plan,providers,out,_=descriptive_case
    # The AER contract has one actual Base. The generic test fixture starts with
    # an extra champion; do not silently omit it from a claimed full comparison.
    mandate['benchmarks']={'deployed':mandate['benchmarks']['deployed']}
    ledger.revise({'mandate':mandate,'reason':'Use the AER fixture Base roles explicitly',
                  'authorization_ref':{'path':'prices.csv','sha256':file_hash(ledger.workspace/'prices.csv')}})
    ledger.direction(direction('D3'))
    ledger.decide({'mode':'focused','direction_id':'D3','reason':'fixture','next_action':'register'})
    plan['direction_id']='D3'
    session.prepare_session(ledger,run_id='aer-round',round_scope='Synthetic AER protocol integration, not real research.')
    monkeypatch.setattr(session,'register_comparison',PUBLIC_REGISTER)
    monkeypatch.setattr(session,'record_evidence',PUBLIC_EVIDENCE)
    ledger.plan(plan)
    result,_,_,_=tool.evaluate(ledger,ledger.workspace,out,mandate,providers,plan,'control')
    progress=session.task_progress(ledger)
    assert (progress['N'],progress['M'],progress['R'])==(1,1,0)
    assert not result['full_candidate_replay_allowed'] and ledger.status()['state']['confirmations']==0
    report=ledger.workspace/'reports/aer-round/candidates/T1/review.md'
    report.parent.mkdir(parents=True)
    report.write_text('# AER fixture economic review\nFour observed interventions cannot establish the unchanged qualification.',encoding='utf-8')
    review=session.economic_review(ledger,trial_id='T1',report_ref=session.reference(report),
        analysis={name:'Synthetic fixture explanation: '+name for name in ANALYSIS_FIELDS},
        evidence_refs=[result['economic_review_ref'],result['comparison_ref']],output=report.with_suffix('.json'))
    session.record_delivery(ledger,item_id='T1',trial_id='T1',classification='new',status='completed',
        result_ref=session.reference(out/'result.json'),economic_review_ref=review)
    progress=session.task_progress(ledger)
    assert (progress['N'],progress['M'],progress['R'])==(1,1,1) and not progress['ready']
    from quant_research.adapters.research_efficiency import summarize
    body, path, _ = session.load_session(ledger)
    timing = summarize(session.task_logs(body, path))['overview'][0]
    assert timing['delivered_mechanisms'] == 1
    assert timing['first_comparable_evidence_seconds'] is not None
