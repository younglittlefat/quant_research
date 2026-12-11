"""Deliver the verified, separately funded deployed benchmarks on the original research task."""
import argparse
import json
from pathlib import Path

import pandas as pd

from ops.backtest_service.admit_research_orders import immutable
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import load_session, record_delivery, reference
from quant_research.continuity.contracts import verify_ref
from quant_research_backtest_service.protocol import receipt_authority
from quant_research_backtest_service.daily import daily_release
from search_score import table


def deliver(root):
    read=lambda p:json.loads(p.read_bytes())
    ledger=MySQLResearchLedger('trend_following',workspace=Path.cwd())
    task,_,_=load_session(ledger,materialize_accounts=False)
    if task['run_id']!=root.name:
        raise ValueError('wrong central task')
    recent=read(root/'phase2b-incumbent-refs.json')
    config=read(daily_release()/'installation.json')
    job_for=receipt_authority(config)
    objects=[]
    periods={}
    for cohort in ['continuous_2020',*[f'cash_start_{y}' for y in range(2020,2027)]]:
        extended=cohort in ('continuous_2020','cash_start_2026')
        former='continuous' if cohort=='continuous_2020' else cohort
        old=recent[former]
        origin=read(verify_ref(old['central_result_ref'],Path.cwd()))
        if origin['signed_service']['service_artifact_ref']!=old['proof']['service_artifact_ref']:
            raise ValueError('historical result differs from its retained service artifact')
        folder=root/'phase2b-companions/incumbent_extension'/cohort/'service'
        path=folder/'verified.json' if extended else root/('phase2b-incumbent-verified-'+cohort+'.json')
        receipt=read(path)
        job=job_for(receipt['run_id'])
        if not job or job['state']!='succeeded':
            raise ValueError('deployed reference has no completed job')
        manifest=job['attestation']['manifest']
        if manifest['artifact_ref']!=receipt['artifact'] or (extended and manifest['task_id']!=task['run_id']):
            raise ValueError('deployed reference receipt differs')
        if not extended and old['run_id']!=job['run_id']:
            raise ValueError('historical period came from a different central delivery')
        dates=read(root/'phase2b-studies'/(cohort+'-market.json'))['sessions']
        rows={}
        for a in receipt['accounts']:
            if a['role'] not in ('family_mix','t43'):
                continue
            native,=[b for b in manifest['accounts'] if b['computation_id']==a['computation_id']]
            if any(native[k]!=a[k] for k in ('role','scenario','cohort')):
                raise ValueError('deployed reference identity differs')
            refs={r['path'].split('/')[-1]:r for r in native['evidence']}
            for t in a['tables']:
                if t['sha256']!=refs[t['name']]['sha256']:
                    raise ValueError('deployed reference table differs')
            book=table(a,'daily_account',Path(ledger.store.archive_root))
            positions=table(a,'positions',Path(ledger.store.archive_root))
            if (book.trade_date.astype(str).tolist()!=dates or book.cash_before.iloc[0]!=100000.
                    or positions.loc[positions.trade_date.astype(str).eq(dates[0]),'position_before'].ne(0).any()):
                raise ValueError('deployed funding or trading calendar differs')
            nav=book.reported_nav
            rows[a['role']+'/'+a['scenario']]=dict(account_id=a['computation_id'],sessions=len(dates),
                total_return=float(nav.iloc[-1]/100000.-1),calendar_cagr=float((nav.iloc[-1]/100000.)**(
                    365.25/(pd.Timestamp(dates[-1])-pd.Timestamp(dates[0])).days)-1),max_drawdown=float((nav/nav.cummax()-1).min()))
        if len(rows)!=6:
            raise ValueError('deployed reference scenarios missing')
        periods[cohort]=dict(run_id=job['run_id'],artifact=receipt['artifact'],current_result_ref=old['central_result_ref'],
                             extended_with_r89_execution=extended,verified_ref=reference(path),accounts=rows)
        objects.append(reference(path))
    output=root/'phase2b-incumbents/deployed-results.json'
    immutable(output,dict(task_id=task['run_id'],periods=periods,policy_readback_ref=reference(root/'phase2b-incumbents/readback.json')))
    ledger.store.archive_evidence([*objects,reference(output),reference(root/'phase2b-incumbents/readback.json')],Path.cwd())
    record_delivery(ledger,item_id='formed-deployed-references',classification='inherited',status='completed',
                    result_ref=reference(output))
    print(len(periods)*6,reference(output),flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    deliver(cli.parse_args().root)
