"""Publish the finite historical batch, leaving all original decisions intact."""
from pathlib import Path
from datetime import datetime,timezone
import time,shutil,json
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'artifacts/aer-historical-cohorts-recovery-v1'
REPORT=ROOT/'artifacts/aer-historical-cohorts-report-v1'

def main():
    start=time.perf_counter(); s=CentralStore(); l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    summary=read_json(REPORT/'comparison.json'); completion=read_json(RUN/'run-completion.json')
    assert l.status()['state']['lease']['trial_id']=='AER-HISTORICAL-COHORTS-171'
    protocol=read_json(ROOT/'artifacts/aer-historical-cohorts-recovery-preparation-v1/protocol.json')
    for relative,digest in protocol['runtime'].items():
        source=ROOT/'src/quant_research'/relative
        assert file_hash(source)==digest
        target=RUN/'runtime_source'/relative; target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target)
    shutil.copyfile(ROOT/'tools/aer_historical_cohorts_report.py',REPORT/'report-driver.py')
    bundles=[]
    for folder in [RUN,REPORT,ROOT/'artifacts/aer-historical-cohorts-profile-v1',
                   ROOT/'artifacts/aer-historical-cohorts-replay-profile-v1',ROOT/'artifacts/aer-historical-cohorts-replay-benchmark-v1']:
        begin=time.perf_counter(); b=s.freeze_tree(folder)
        manifest=read_json(s.resolve(b['sha256']))
        for name,r in manifest['files'].items():
            assert s.resolve(r['sha256']).stat().st_size==r['byte_size']
            assert file_hash(folder/name)==r['sha256']
        bundles.append({'bundle':b,'seconds':time.perf_counter()-begin,'members':len(manifest['files'])})
        print('ARCHIVED',folder.name,len(manifest['files']),flush=True)
    end=datetime.now(timezone.utc)
    state=l.status()['state']; attempt=state['trials']['AER-HISTORICAL-COHORTS-171']['attempts'][-1]
    wall=(end-datetime.fromisoformat(attempt['at'])).total_seconds()
    rows=summary['rows']; normal=[r for r in rows if r['scenario']=='normal']
    finding={'status':'inconclusive','historical_batch_completed':True,'complete_items':completion['complete_items'],
        'data_blocks':completion['data_blocks'],'unique_accounts':completion['unique_accounts'],
        'comparison_rows':len(rows),'four_numeric_passes':{c:sum(r['four_numeric_conditions'] for r in normal if r['cohort']==c) for c in sorted({r['cohort'] for r in normal})},
        'deployment_qualified':False,'new_economic_mechanisms':0,'future_confirmations_used':0,
        'timing_scope':'Usage seconds are elapsed owned-attempt wall time including debugging and archival; phase logs separate compute and interruptions.'}
    reflection={'observed':'Historical paired comparisons completed for '+str(len(completion['complete_items']))+' frozen parents; one retained missing-price block.',
        'explanation':'Frozen signal history generated once, recent slices reuse continuous accounts, two independent cash starts replay separately. Original failure evidence and versions retained.',
        'next_action':'Complete the user-requested prior-efficiency review and measured timing discipline, then pause.',
        'memory_application':'No new mechanism, no formula tuning, no historical evidence relabeled independent OOS.',
        'asset_attribution':bundles[1]['bundle'],'regime_attribution':bundles[1]['bundle'],
        'bad_windows':'All predefined annual and recent windows reported, no favorable-window selection.',
        'concentration':bundles[1]['bundle'],'information_clock':'Original conditional historical source vintages; no first-publication certification.',
        'control_findings':bundles[1]['bundle'],'failure_boundary':'Numeric improvements do not certify deployment; development gates and future confirmations unchanged.'}
    usage={'seconds':wall,'data_calls':0,'storage_bytes':sum(p.stat().st_size for f in [RUN,REPORT] for p in f.rglob('*') if p.is_file())}
    l.finish(completion['token'],outcome={'finding':finding,'evidence_refs':[r['bundle'] for r in bundles]},usage=usage,reflection=reflection)
    l.converge({'direction_id':'authorized-historical-cohorts-execution-repair','verdict':'inconclusive',
        'reason':'Descriptive historical batch complete; no formal replacement qualification.',
        'failure_boundary':'Original failures and A196-01 missing quote remain; no independent future evidence.',
        'reopen_condition':'User-authorized additional evidence with fixed definitions; do not retune observed winners.',
        'next_action':'Finish efficiency retrospective and timing record implementation, then pause.'})
    dest=ROOT/'reports/aer-historical-cohorts-v1'; dest.mkdir(exist_ok=True)
    shutil.copyfile(REPORT/'comparison.md',dest/'README.md')
    write_json(dest/'release.json',{'finding':finding,'bundles':bundles,'archive_and_publish_seconds':time.perf_counter()-start,
        'usage':usage,'handoff':l.handoff(compact=True)})
    obj=s.stage_object(dest/'release.json'); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256']))==read_json(dest/'release.json')
    print('PUBLISHED',json.dumps(finding,ensure_ascii=False),flush=True)

if __name__=='__main__': main()
