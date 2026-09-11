"""Resume source86 after rejected lease duration; preserve the original planned controller."""
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote
import json
import shutil
import time
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref
from aer_drought_input import ROOT, OUT, PREP, TRIAL, MAX_CALLS, RECEIVE_CAP, Links, allowed, request

def main():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    current=ledger.status(); trial=current['state']['trials'][TRIAL]
    assert current['sha256']=='6de9adc2ac96cb7bb6bc8577630186828791461d7569a27d2543be8062df1542'
    assert trial['status']=='planned' and not trial['attempts'] and current['state']['lease'] is None
    assert trial['diagnostic_code_ref']['sha256']==file_hash(ROOT/'tools/aer_drought_input.py')
    assert current['state']['used']['trials']==86 and current['state']['used']['attempts']==84
    assert not OUT.exists()
    original=current['state']['trials']['AER-DROUGHT-SOURCE-85']; oldref=original['outcome']['evidence_refs'][0]
    manifest=read_json(store.resolve(oldref['sha256'])); old_files={}
    for rel,obj in manifest['files'].items():
        actual=store.resolve(obj['sha256']); assert file_hash(actual)==obj['sha256'] and actual.stat().st_size==obj['byte_size']; old_files[rel]=actual
    directories=read_json(old_files['observed-week-directories.json'])
    oldreceipt=read_json(old_files['capture-receipt.json']); reused={r['url']:r for r in oldreceipt['sources'] if r['status']=='received'}
    recovery=ROOT/'artifacts/aer-drought-input-lease-recovery-v1'; assert not recovery.exists(); recovery.mkdir()
    write_json(recovery/'lane-before-claim.json',current)
    write_json(recovery/'lease-claim-failure.json',{'error_type':'EvidenceError','error':'invalid lease',
        'cause':'original controller requested7200s lease, publicAPI maximum3600s;7200s resource ceiling is separate',
        'plan_already_registered':True,'attempts_before_claim':0,'requests_before_claim':0,
        'plan_revision_direction_and_budget_not_repeated':True,'replacement_lease_seconds':3600,'heartbeat_interval_seconds':600,
        'planned_controller_ref':trial['diagnostic_code_ref'],'actual_capture_code_ref':ref(__file__),
        'numeric_or_publication_contract_change':False})
    shutil.copyfile(__file__,recovery/Path(__file__).name)
    recovery_ref=store.freeze_tree(recovery)
    assert ledger.status()==current
    plan={k:v for k,v in trial.items() if k not in ['version','status','attempts','planned_at','plan_hash']}
    token=ledger.claim(TRIAL,owner='primary-agent-drought-input',lease_seconds=3600)['token']
    OUT.mkdir(); (OUT/'raw').mkdir(); (OUT/'reuse').mkdir()
    write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat(),'actual_capture_code_ref':ref(__file__),'planned_controller_ref':current['state']['trials'][TRIAL]['diagnostic_code_ref'],'lease_recovery_ref':recovery_ref})
    write_json(OUT/'plan.json',plan); shutil.copyfile(ROOT/'tools/aer_drought_input.py',OUT/'aer_drought_input.py'); shutil.copyfile(__file__,OUT/Path(__file__).name)
    # Retain all original CSV rows and prior source metadata with verified NAS provenance.
    mapping=[]
    for rel,actual in old_files.items():
        if rel.startswith('raw/') or rel in ['capture-receipt.json','api-original-rows.json','api-year-overlaps.json',
            'retained-inspection.json','observed-week-directories.json','pdf-extraction.json','review.json']:
            dest=OUT/'reuse'/rel; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(actual,dest)
            assert file_hash(dest)==manifest['files'][rel]['sha256']
            mapping.append({'original_bundle':oldref['sha256'],'member':rel,'destination':dest.relative_to(OUT).as_posix(),
                **manifest['files'][rel]})
    write_json(OUT/'nas-reuse-mapping.json',mapping)
    rows=[]; received=0; calls=0; sequence=0; started=time.perf_counter(); skipped=[]; last_heartbeat=started
    def save():
        write_json(OUT/'capture-receipt.json',{'sources':rows,'calls':calls,'received_bytes':received,'complete':False,'skipped':skipped})
    def batch(items):
        nonlocal received,calls,sequence,last_heartbeat
        jobs=[]
        for item in items:
            if item['url'] in reused:
                oldsrc=reused[item['url']]
                rows.append({**oldsrc,**item,'status':'nas_reused','request_performed':False,'file':'reuse/'+oldsrc['file'],
                    'original_bundle':oldref['sha256']})
            else: jobs.append(item)
        iterator=iter(jobs); exhausted=False
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending={}
            while pending or not exhausted:
                if time.perf_counter()-last_heartbeat>600:
                    ledger.heartbeat(token,lease_seconds=3600); last_heartbeat=time.perf_counter()
                while len(pending)<2 and not exhausted:
                    try: item=next(iterator)
                    except StopIteration: exhausted=True; break
                    if calls>=MAX_CALLS or received+16777218>RECEIVE_CAP or time.perf_counter()-started>6000:
                        skipped.append({**item,'reason':'bounded_capture_cap'}); skipped.extend({**r,'reason':'bounded_capture_cap'} for r in iterator)
                        exhausted=True; break
                    item={**item,'sequence':sequence}; sequence+=1; calls+=1
                    future=pool.submit(request,item); pending[future]=item
                if not pending: break
                done,_=wait(pending,return_when=FIRST_COMPLETED)
                for future in done:
                    row=future.result(); pending.pop(future); rows.append(row); received+=row.get('bytes',0)
                    if len(rows)%20==0:
                        save(); print(json.dumps({'processed':len(rows),'calls_dispatched':calls,'received_bytes':received,
                            'unavailable':sum(r['status']=='unavailable' for r in rows)}),flush=True)
        save()
    batch([{'kind':'week_directory','url':d['url'],'map_date':d['map_date'],
        'parent':{'sha256':d['parent_sha256'],'observed_href':d['observed_href']}} for d in directories])
    pdfjobs=[]; directory_checks=[]
    for row in list(rows):
        if row['kind']!='week_directory' or row['status'] not in ['received','nas_reused']: continue
        parser=Links(); parser.feed((OUT/row['file']).read_text(encoding='utf-8'))
        expected={row['map_date']+'_'+area+'_'+form+'.pdf' for area in ['conus','total'] for form in ['cat','trd']}
        found={}
        for href in parser.links:
            url=urljoin(row.get('final_url',row['url']),href); name=unquote(urlsplit(url).path).rsplit('/',1)[-1]
            if name in expected and allowed(url): found.setdefault(name,set()).add(url)
        valid=set(found)==expected and all(len(values)==1 for values in found.values())
        directory_checks.append({'map_date':row['map_date'],'source_sha256':row['sha256'],
            'exact_four_unique_files':valid,'found':{k:sorted(v) for k,v in found.items()}})
        if valid:
            for name,urls in sorted(found.items()):
                pdfjobs.append({'kind':'national_pdf','url':next(iter(urls)),'map_date':row['map_date'],'pdf_name':name,
                    'parent':{'url':row.get('final_url',row['url']),'sha256':row['sha256']}})
    write_json(OUT/'directory-checks.json',directory_checks)
    assert len(pdfjobs)<=1156 and calls+sum(j['url'] not in reused for j in pdfjobs)<=MAX_CALLS
    batch(pdfjobs)
    write_json(OUT/'capture-receipt.json',{'sources':rows,'calls':calls,'received_bytes':received,
        'complete':not skipped,'skipped':skipped,'directory_checks_complete':len(directory_checks)==289 and all(r['exact_four_unique_files'] for r in directory_checks),
        'pdf_jobs':len(pdfjobs),'successful_pdf_tables':sum(r['kind']=='national_pdf' and r['status'] in ['received','nas_reused'] for r in rows)})
    print(json.dumps({'capture_complete':not skipped,'calls':calls,'received_bytes':received,
        'successful_pdf_tables':sum(r['kind']=='national_pdf' and r['status'] in ['received','nas_reused'] for r in rows)}),flush=True)

if __name__=='__main__': main()
