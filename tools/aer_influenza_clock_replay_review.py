"""Independent fresh-NAS/source-clock/actual-market and accounting audit for127."""
from collections import Counter
from copy import deepcopy
from datetime import datetime,date,timedelta,timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
import argparse,csv,io,json,re,subprocess
import numpy as np
import pandas as pd
from aer_influenza_clock_replay import ROOT,OUT as SOURCE,PREP,SOURCE126,SOURCE123,SOURCE120,MARKET,CODE,TRIAL,CAP,SECONDS,ref
from aer_influenza_clock_fields import clock_record,daily_diagnostics
from aer_influenza_period_originals_review import Readback
from aer_fed_balance_review import project_check
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.lanes import aer_actual

OUT=ROOT/'artifacts/aer-influenza-clock-replay-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-influenza-clock-replay.md',
 'tools/aer_influenza_clock_replay.py','tools/aer_influenza_clock_fields.py','tools/aer_influenza_clock_replay_review.py',
 'reports/aer-influenza-clock-replay.json','reports/aer-influenza-clock-replay-review.md']


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];old=read_json(PREP/'lane-before.json')['state']
    report=read_json(ROOT/'reports/aer-influenza-clock-replay.json');trial=state['trials'][TRIAL];h=l.handoff(compact=True)
    assert report['handoff']['ledger_sha256']==before['sha256'] and trial['status']=='completed' and not OUT.exists()
    assert state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and len(old['trials'])==126
    for k,v in old['trials'].items():assert state['trials'][k]==v
    for k,v in old['directions'].items():assert state['directions'][k]==v
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL and state['versions'][:-1]==old['versions']
    prior=l.mandate(old);actual=l.mandate(state);restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']:restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':107,'research':20}
    delta={'trials':1,'attempts':1,'data_calls':0,'seconds':0,'storage_bytes':0}
    for k,v in delta.items():assert actual['budget'][k]-prior['budget'][k]==v
    for k in ['trials','attempts']:assert state['used'][k]-old['used'][k]==1
    for k in ['seconds','data_calls','storage_bytes']:assert abs(state['used'][k]-old['used'][k]-report['usage'][k])<1e-6
    assert len(trial['attempts'])==1
    rb=Readback(s);bundles=[]
    for root in [SOURCE,PREP]:
        manifest=rb.manifest(root)
        for name,obj in manifest.items():rb.verify(root/name,obj)
        bundles.append({'bundle':ref(root/'artifact_bundle.json'),'members':len(manifest)})
    fm=rb.manifest(SOURCE);assert ref(SOURCE/'artifact_bundle.json')['sha256']==report['evidence_ref']['sha256']==trial['outcome']['evidence_refs'][0]['sha256']
    def raw(name):return (SOURCE/name).read_bytes()
    def frozen(name):return json.loads(raw(name))
    pf=frozen('provenance/preparation/preflight.json');contract=trial['source_contract']
    for name,obj in rb.manifest(PREP).items():assert fm['provenance/preparation/'+name]['sha256']==obj['sha256']
    for item in pf['actual_NAS_references']+frozen('NAS-readback.json')['references']:rb.verify(Path(item['path']),item)
    for key in ['market_ref','target_ref','history_ref','source126_audit_ref']:s.resolve(pf[key]['sha256'])
    dependency=rb.member(ROOT/'artifacts/aer-influenza-period-originals-review-v1','project/tools/aer_influenza_period_originals_review.py')
    assert file_hash(dependency)==file_hash(ROOT/'tools/aer_influenza_period_originals_review.py')
    cores=read_json(rb.member(SOURCE126,'core-inventory.json'));attachments=read_json(rb.member(SOURCE123,'attachment-inventory.json'));announcements=read_json(rb.member(SOURCE120,'announcements.json'))
    assert cores==pf['core_inventory'] and attachments==pf['attachment_inventory'] and announcements==pf['announcement_inventory']
    selected={k:v for k,v in rb.manifest(MARKET).items() if k.startswith('market110/')};assert selected==pf['market_selection'] and len(selected)==565
    for name,obj in selected.items():
        rb.verify(MARKET/name,obj);dest='market114/'+Path(name).relative_to('market110').as_posix();assert fm[dest]['sha256']==obj['sha256'] and (SOURCE/dest).stat().st_size==(MARKET/name).stat().st_size
    market=frozen('market-validation.json');oldroot=str(MARKET/'market110');newroot=str(SOURCE/'market114')
    def relocate(v):
        if isinstance(v,dict):return {k:relocate(x) for k,x in v.items()}
        if isinstance(v,list):return [relocate(x) for x in v]
        return newroot+v[len(oldroot):] if isinstance(v,str) and v.startswith(oldroot) else v
    config=relocate(pf['market']['actual_relocated_config']);assert market['actual_relocated_config']==config
    prepared=aer_actual.prepare({'config':config,'workspace':str(ROOT),'execution':actual['execution'],'constraints':actual['constraints'],'window':trial['window']})
    dates=prepared['sessions'];targets=prepared['targets'];codes=list(targets.columns);assert dates.strftime('%Y-%m-%d').tolist()==pf['formation_dates']==contract['formation_dates'] and len(dates)==1222 and len(codes)==44
    assert prepared['adapter'].snapshot.identity==market['snapshot_identity']=='07a42536d62a31c680994b91c6858b21e3eb229844f607ee8142a729e2f7cedb'
    expected=pd.read_parquet(SOURCE/'market114'/Path(pf['market_target_file']).relative_to('market110')).set_index('formation_date')
    pd.testing.assert_frame_equal(targets.sort_index(axis=1),expected.sort_index(axis=1),check_names=False,check_exact=True)
    library=pd.read_parquet(SOURCE/'market114/return-library44.parquet').set_index('trade_date');observed=pd.read_parquet(SOURCE/'market114/observed-components44.parquet').set_index('trade_date')
    library.index=pd.to_datetime(library.index);observed.index=pd.to_datetime(observed.index)
    assert library.index.equals(dates) and observed.index.equals(dates) and set(library)==set(observed)==set(codes) and np.isfinite(library.iloc[1:].to_numpy()).all()
    quote_checks=[]
    for field,frame in prepared['adapter'].quotes.items():
        assert frame.index.equals(dates) and set(frame)==set(codes) and np.isfinite(frame.to_numpy()).all()
        assert (frame.to_numpy()>=0).all() if field=='volume' else (frame.to_numpy()>0).all()
        quote_checks.append({'field':field,'shape':list(frame.shape),'finite_cells':int(frame.size),'zero_cells':int((frame==0).to_numpy().sum())})
    pd.testing.assert_frame_equal(prepared['adapter'].quotes['volume'].reindex(columns=codes).gt(0)&library.reindex(columns=codes).notna(),observed.reindex(columns=codes),check_names=False,check_exact=True)
    assert quote_checks==market['raw_quote_checks'] and market['source_preflight']==prepared['source_preflight'] and market['source_preflight']['execution_inputs_ready']
    assert len(config['permission_receipts'])==9 and all(x['status']=='verified' and x['points']<=8000 for x in config['permission_receipts'])
    assert market['base_target_cells_equal']==market['component_mask_cells_equal']==53768 and market['shared_market_files_verified_and_copied']==565
    inputs=frozen('clock-inputs.json');records=frozen('clock-inventory.json')['records'];rows=frozen('daily-clock-coverage.json')['records'];metrics=frozen('clock-diagnostics.json')['metrics']
    assert inputs['complete'] and inputs['new_requests']==0 and len(inputs['records'])==len(records)==265
    cmap={r['period']:r for r in cores['records']};amap={r['period']:r for r in announcements['records']}
    china=timezone(timedelta(hours=8));utc=timezone.utc
    def nextday(value):return datetime.combine(date.fromisoformat(value)+timedelta(days=1),datetime.min.time(),china).astimezone(utc)
    def independent_pdf_clock(value):
        assert re.fullmatch(r"D:\d{14}(Z(?:00'00')?|[+-]\d{2}'\d{2}')",value)
        stamp=datetime.strptime(value[2:16],'%Y%m%d%H%M%S');z=value[16:];offset=timedelta(0)
        if z[0]!='Z':
            hours,minutes=int(z[1:3]),int(z[4:6]);assert hours<=23 and minutes<=59;offset=timedelta(hours=hours,minutes=minutes)*(1 if z[0]=='+' else -1)
        return stamp.replace(tzinfo=timezone(offset)).astimezone(utc)
    def raw_header(root,body_name,text,obj):
        names=[n for n in rb.manifest(root) if Path(n).parent==Path(body_name).parent and Path(n).name=='headers.txt']
        if not names:assert text is obj is None;return None
        assert len(names)==1;p=rb.member(root,names[0]);assert text==p.read_text(encoding='latin-1') and file_hash(p)==obj['sha256']
        block=re.split(r'(?m)^HTTP/\S+\s+',text.replace('\r\n','\n'))[-1];assert block.startswith('200')
        values=re.findall(r'(?im)^last-modified:\s*([^\n]+)$',block);assert len(values)==1
        value=parsedate_to_datetime(values[0]);assert value.utcoffset() is not None;return value.astimezone(utc)
    for source,item,row in zip(attachments['records'],inputs['records'],records):
        period=item['period'];assert period==source['period']==row['period'] and item['core']==cmap[period] and item['catalog_date']==amap[period]['catalog_date']
        body=rb.member(Path(source['notice_source_root']),source['notice_file']);assert body.read_text(encoding='utf-8-sig')==item['notice_body'] and file_hash(body)==item['notice_ref']['sha256']==source['notice_sha256']
        assert item['notice_url']==source['notice_url'] and item['PDF_URL']==source['PDF_URL'] and row==clock_record(item)
        notice_clock=raw_header(Path(source['notice_source_root']),source['notice_file'],item['notice_headers'],item['notice_header_ref'])
        assert datetime.fromisoformat(row['announcement_at'])==nextday(item['catalog_date']) and row['publication_equals_catalog'] and not row['clock_errors']
        original=source['complete_original'];assert original==item['original']==row['original']==cmap[period].get('original')
        if original is None:assert period=='2021-W50' and row['fields'] is None and row['pdf_clock_bound'] is None;continue
        pdf=rb.member(Path(original['source_root']),original['file']);assert file_hash(pdf)==original['sha256'] and pdf.stat().st_size==original['bytes'] and item['metadata']==cmap[period]['metadata']
        pdf_http=raw_header(Path(original['source_root']),original['file'],item['PDF_headers'],item['PDF_header_ref']);assert pdf_http is not None
        stamps=[nextday(item['catalog_date']),pdf_http]
        for field in ['/CreationDate','/ModDate']+(['/SourceModified'] if item['metadata'].get('/SourceModified') else []):stamps.append(independent_pdf_clock(item['metadata'][field]))
        for url,pattern in [(item['PDF_URL'],r'/P0(\d{4})(\d{2})(\d{2})'),(item['notice_url'],r'/t(\d{4})(\d{2})(\d{2})_')]:
            m=re.search(pattern,url);assert m;stamps.append(nextday('-'.join(m.groups())))
        assert datetime.fromisoformat(row['pdf_clock_bound'])==max(stamps)
        assert row['notice_version_clock_bound']==(max(max(stamps),notice_clock).isoformat() if notice_clock else None)
        assert row['core_counts_pass']==all(c['pass'] for c in cmap[period]['core_count_checks'])
        assert row['fields']=={'counts':cmap[period]['core_counts'],'ILI':cmap[period]['ILI_percent']}
        assert row['prior_printed_percent_checks']==cmap[period]['printed_positive_percent_checks']
    regenerated,vector,boundaries=daily_diagnostics(records,dates)
    assert regenerated==rows and vector==frozen('independent-vector-selection.json') and boundaries==frozen('actual-clock-boundaries.json')['records'] and len(boundaries)==834
    def latest(field,cutoff,core=False):
        eligible=[r for r in records if r.get(field) is not None and datetime.fromisoformat(r[field])<=cutoff and (not core or r['core_counts_pass'])]
        return max(eligible,key=lambda r:r['period']) if eligible else None
    csvrows=list(csv.DictReader(io.StringIO(raw('daily-clock-coverage.csv').decode('utf-8'))));assert len(csvrows)==len(rows)==1222
    for row,csvrow in zip(rows,csvrows):
        cutoff=datetime.combine(date.fromisoformat(row['formation_date']),datetime.min.time(),china)+timedelta(hours=23,minutes=59)
        assert datetime.fromisoformat(row['cutoff'])==cutoff
        a=latest('announcement_at',cutoff);n=latest('pdf_clock_bound',cutoff,True);strict=latest('notice_version_clock_bound',cutoff,True)
        assert row['latest_announced_period']==a['period'] and row['nearest_retained_period']==n['period'] and row['nearest_with_notice_version_period']==(strict['period'] if strict else None)
        valid=a['original'] is not None and a['core_counts_pass'] and a['pdf_clock_bound'] is not None and datetime.fromisoformat(a['pdf_clock_bound'])<=cutoff
        assert row['current_report_readable_under_clock_envelope']==valid and row['current_fields']==(a['fields'] if valid else None) and row['current_source_sha256']==(a['original']['sha256'] if valid else None)
        assert row['nearest_retained_age_days']==(date.fromisoformat(row['formation_date'])-date.fromisocalendar(int(n['period'][:4]),int(n['period'][-2:]),7)).days
        for key,value in row.items():assert csvrow[key]==(json.dumps(value,ensure_ascii=False,sort_keys=True) if isinstance(value,(dict,list)) else '' if value is None else str(value))
        assert not any(row[k] for k in ['candidate_designed','source_ready_for_development','first_vintage_qualified'])
    for boundary in boundaries:
        field={'announcement':'announcement_at','PDF':'pdf_clock_bound','notice_version':'notice_version_clock_bound'}[boundary['clock']]
        chosen=latest(field,datetime.fromisoformat(boundary['cutoff']),boundary['clock']!='announcement');assert boundary['selected_period']==(chosen['period'] if chosen else None)
    expected_metrics={'periods':265,'originals':264,'announcement_clocks':265,'PDF_clock_bounds':264,'notice_version_clock_bounds':260,'clock_error_records':0,'formation_days':1222,
     'current_status':dict(Counter(r['current_status'] for r in rows)),'current_report_readable_days':sum(r['current_report_readable_under_clock_envelope'] for r in rows),
     'nearest_retained_present_days':sum(r['nearest_retained_period'] is not None for r in rows),'nearest_is_latest_days':sum(r['nearest_is_latest_announced'] for r in rows),
     'current_notice_version_within_cutoff_days':sum(r['current_notice_version_within_cutoff'] for r in rows),'maximum_retained_age_days':max(r['nearest_retained_age_days'] for r in rows),
     'actual_clock_boundary_queries':len(boundaries),'network_calls':0,'new_OCR_calls':0,'new_accounts':0}
    assert expected_metrics==metrics and metrics['current_status']=={'current_report_readable_under_clock_envelope':590,'latest_retained_version_after_cutoff':622,'latest_original_missing':5,'latest_core_count_failure':5}
    assert metrics['maximum_retained_age_days']==754 and metrics['nearest_retained_present_days']==1222 and metrics['current_notice_version_within_cutoff_days']==0
    detail=frozen('coverage-review-detail.json');assert detail['overlapping_failure_reasons']==dict(Counter(x for r in rows for x in r['current_failure_reasons']))=={'retained_version_after_cutoff':627,'original_missing':5,'core_count_failure':5}
    assert detail['maximum_age_case']==max(rows,key=lambda r:r['nearest_retained_age_days']) and detail['maximum_age_case']['formation_date']=='2026-01-23'
    assert dict(Counter(r['notice_HTTP']['status'] for r in records))==detail['notice_header_status_counts']=={'not_recorded':4,'parsed':261}
    assert all(r['notice_HTTP']['last_modified'][:10]=='2026-08-17' for r in records if r['notice_HTTP']['last_modified'])
    assert report['result']==trial['outcome']['finding']==frozen('review.json') and not report['result']['candidate_designed'] and not report['result']['source_ready_for_development']
    for path in CODE:assert file_hash(path)==contract['code_refs'][path.name]['sha256']
    assert report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP and report['usage']['seconds']<=SECONDS and report['usage']['data_calls']==0
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    proof={'bundles':bundles,'member_refs_verified':len(rb.references),'unique_NAS_objects_verified':len(rb.verified),'old_trials_preserved':126,'old_directions_preserved':True,
     'science_exposure_confirmations_rounds_preserved':True,'budget_delta':delta,'usage':report['usage'],'source_metrics':metrics,'market':market,
     'readback_policy':'Fresh NAS catalog,length and full hash; every127/preparation member, actual265HTML/264PDF and captured headers,126core bindings,565shared/copied market files. Independent raw-clock maxima and all1222selections plus834actual event-boundary queries. Actual market prepare repeated without accounts.',
     'new_accounts':0,'candidate_designed':False,'source_ready_for_development':False,'full_candidate_return':None,'deployment_allowed':False,'cleanup':frozen('execution-completion.json')}
    OUT.mkdir();write_json(OUT/'lane-before-audit.json',before);write_json(OUT/'readback.json',proof);write_json(OUT/'verified-objects.json',{'objects':rb.verified,'references':rb.references})
    write_json(OUT/'project-checks.json',project_check(OUT/'project',PROJECT));subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    assert not subprocess.check_output(['git','diff','--','src','tools/aer_development_evaluation.py'],cwd=ROOT).strip() and l.status()==before
    bundle=s.freeze_tree(OUT)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (OUT/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    reflection=deepcopy(trial['reflection']);reflection.update(trial_id=TRIAL,learning_refs=[bundle],independent_source_readback=ref(OUT/'readback.json'));l.reflect(reflection);after=l.status()
    for k in state:
        if k!='trials':assert after['state'][k]==state[k]
    for k,v in state['trials'].items():
        if k!=TRIAL:assert after['state']['trials'][k]==v
        else:
            a=deepcopy(v);b=deepcopy(after['state']['trials'][k])
            for x in [a,b]:x.pop('reflection',None);x.pop('reflections',None)
            assert a==b
    final={'review_ref':bundle,'source_ref':report['evidence_ref'],'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)}
    path=ROOT/'reports/aer-influenza-clock-replay-review.json';write_json(path,final);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'bundle':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':proof['member_refs_verified']}))


def checks(postcommit=False):
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);report=read_json(ROOT/'reports/aer-influenza-clock-replay-review.json')
    assert l.status()['sha256']==report['ledger_sha256'];manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks';out=ROOT/'artifacts'/('aer-influenza-clock-replay-'+kind+'-v1');assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-influenza-clock-replay-review.json'];checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip();assert parent=='1dd90454d35d25e8e319f63363523d0ab9adc062'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines();assert set(changed)==set(files)
        info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info);bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit'])
    {'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
