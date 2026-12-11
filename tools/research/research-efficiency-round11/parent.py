"""Round11 parent acceptance reuses established raw-account audit and shared summaries."""
import argparse
import importlib.util
from pathlib import Path
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.delivery import inspect_accounts,verify_review
from quant_research.continuity.session import reference

ROOT=Path(__file__).resolve().parents[3]
REPORT=ROOT/'reports/research-efficiency-round11/receipts'
PREVIOUS={'trend_following':'research-e1380638514a4835b577481bf542d387',
 'bank_fire_cashflow':'research-f48dd1bfd38549578a63e1fe48607831',
 'adaptive_etf_rotation':'research-b6082933c3a34069906a2dc5988c3ced'}


def main(lane,run_id):
    script=ROOT/'tools/research/three-lane-research-20260922/audit.py'
    spec=importlib.util.spec_from_file_location('round11_parent_native_audit',script)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.ROOT,module.REPORT=ROOT,REPORT
    if not (REPORT/(lane+'-acceptance.json')).exists(): module.audit(lane,run_id)
    store=CentralStore();body,revision=store.get('research_session',lane+'/'+run_id)
    assert body['status']=='completed'
    history=read_json(store.resolve(body['history_ref']['sha256']))
    previous=history['previous_completed_task'];assert previous['run_id']==PREVIOUS[lane]
    rows=[];all_refs=[]
    for comp in body['comparisons']:
        observed=inspect_accounts(comp)
        if not observed['backtested']:continue
        refs=[d['economic_review_ref'] for d in body['deliveries'] if d.get('economic_review_ref') and
            ((comp.get('trial_id') and d.get('trial_id')==comp['trial_id']) or
             d.get('comparison_id')==comp.get('comparison_id'))]
        assert refs,comp['comparison_id']
        ref=refs[-1];review=read_json(store.resolve(ref['sha256']))
        assert review['summary_version']==2
        checked=verify_review(ref,comp,observed,ROOT);all_refs.extend(checked)
        rows.append({'comparison_id':comp['comparison_id'],'trial_id':comp.get('trial_id'),
            'item_id':comp.get('item_id'),'review_ref':ref,'complete':observed['complete'],
            'account_summary_roles':len(observed['account_summary']['roles']),
            'missing_roles':observed['missing_roles'],'errors':observed['errors'],
            'summary_rebuilt_from_native_accounts':True})
    store.resolve_many(r['sha256'] for r in all_refs)
    ledger=MySQLResearchLedger(lane,workspace=ROOT);state=ledger.status()['state']
    assert not state['lease'] and not any(t['status'] in ('planned','running','retryable') for t in state['trials'].values())
    output=REPORT/(lane+'-round11-check.json');assert not output.exists()
    write_json(output,{'lane':lane,'run_id':run_id,'session_revision':revision,
        'previous_completed_run_id':previous['run_id'],'checks':rows,'all_review_refs_read_back':True,
        'scope':'Independent reconstruction of summary periods, exposures, native fees/PnL and implementation receipts; language-level economic judgments are reviewed separately.'})
    store.archive_evidence([reference(output)],ROOT)
    print(lane,'all account summaries verified:',len(rows),'comparisons',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--lane',required=True,choices=PREVIOUS)
    parser.add_argument('--run-id',required=True);args=parser.parse_args();main(args.lane,args.run_id)