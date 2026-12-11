"""Register the candidate's economic review and result through the central session API."""
import argparse
import json
from pathlib import Path

from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import economic_reviews, load_session, record_deliveries, reference


def deliver(root,cohorts,early=False):
    ledger=MySQLResearchLedger('trend_following',workspace=Path.cwd())
    task,_,_=load_session(ledger,materialize_accounts=False)
    if task['run_id']!=root.name:
        raise ValueError('unexpected active task')
    prior={d['comparison_id'] for d in task['deliveries'] if d.get('status')=='completed' and d.get('economic_review_ref')}
    docs=Path('reports')/task['run_id']/'candidates'
    diagnostics=root/'phase2b-diagnostics'
    analysis=json.loads((diagnostics/('early-analysis.json' if early else 'analysis.json')).read_bytes())
    classifications={'TS89-01':'reopening','TS89-02':'variant','TS89-03':'variant','TS89-04':'variant','TS89-05':'reopening'}
    for cohort in cohorts:
        pending=[]
        deliveries=[]
        for spec in task['comparisons']:
            role=spec['item_id']
            if role not in analysis or spec['comparison_id'] in prior:
                continue
            if spec['accounts']['candidate:normal']['identity']['cohort']!=cohort:
                continue
            folder=Path(spec['result_path']).parent
            source=root/'phase2b-service'/cohort
            evidence=[reference(source/'account-checks.json'),reference(source/'verified.json')]
            if not early:
                evidence.append(reference(diagnostics/'diagnostics.json'))
                evidence.extend(reference(path) for path in sorted((root/'phase2b-companions').glob('*/*/service/verified.json')))
                if cohort.startswith('cash_start_') and cohort!='cash_start_2026':
                    evidence.append(reference(root/('phase2b-incumbent-verified-'+cohort+'.json')))
            pending.append(dict(comparison_id=spec['comparison_id'],report_ref=reference(docs/role/('early-review.md' if early else 'review.md')),
                                analysis=analysis[role],evidence_refs=evidence,output=str(folder/'economic-review.json')))
            deliveries.append(dict(item_id=role+'-'+cohort,classification=classifications[role],status='completed',
                                   comparison_id=spec['comparison_id'],result_ref=reference(spec['result_path'])))
        if pending:
            refs=economic_reviews(ledger,reviews=pending)
            for row,ref in zip(deliveries,refs,strict=True):
                review=json.loads(Path(ref['path']).read_bytes())
                if not review['complete'] or review['errors'] or len(review.get('implementation_readback',{}))!=3:
                    raise ValueError((row['item_id'],review['errors']))
                row['economic_review_ref']=ref
            record_deliveries(ledger,deliveries=deliveries)
            print(cohort,len(deliveries),'economic reviews delivered',flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    cli.add_argument('cohorts',nargs='+')
    cli.add_argument('--early-only',action='store_true')
    args=cli.parse_args()
    deliver(args.root,args.cohorts,args.early_only)
