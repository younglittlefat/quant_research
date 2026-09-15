"""Independent source131 actual-market and dual-clock input qualification readback."""
from collections import Counter
from copy import deepcopy
from datetime import datetime,date
from decimal import Decimal
from html import unescape
from pathlib import Path
import argparse,calendar,csv,io,json,re,subprocess
from bisect import bisect_right
from datetime import timedelta,timezone
from email.utils import parsedate_to_datetime
import numpy as np
import pandas as pd
from aer_energy_output_daily import ROOT,OUT as SOURCE,PREP,SOURCE130,MARKET,CODE,TRIAL,CAP,SECONDS,ref,source_hashes,clock_record,daily,aer_actual
from aer_energy_output_source import inspect
from aer_influenza_period_originals_review import Readback
from aer_fed_balance_review import project_check
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import EvidenceError

OUT=ROOT/'artifacts/aer-energy-output-daily-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-energy-output-daily.md',
 'tools/aer_energy_output_daily.py','tools/aer_energy_output_daily_fields.py','tools/aer_energy_output_daily_review.py','reports/aer-energy-output-daily.json','reports/aer-energy-output-daily-review.md']


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];old=read_json(PREP/'lane-before.json')['state']
    report=read_json(ROOT/'reports/aer-energy-output-daily.json');trial=state['trials'][TRIAL];h=l.handoff(compact=True)
    assert report['handoff']['ledger_sha256']==before['sha256'] and trial['status']=='completed' and not OUT.exists()
    assert state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and len(old['trials'])==130
    for k,v in old['trials'].items():assert state['trials'][k]==v
    for k,v in old['directions'].items():assert state['directions'][k]==v
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL and state['versions'][:-1]==old['versions']
    prior=l.mandate(old);actual=l.mandate(state);restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']:restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':111,'research':20}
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
    def frozen(name):return read_json(SOURCE/name)
    pf=frozen('provenance/preparation/preflight.json');contract=trial['source_contract'];sm=rb.manifest(SOURCE130);mm=rb.manifest(MARKET)
    assert ref(SOURCE130/'artifact_bundle.json')['sha256']==pf['source130_ref']['sha256'] and ref(MARKET/'artifact_bundle.json')['sha256']==pf['market_bundle_ref']['sha256']
    for name,obj in rb.manifest(PREP).items():assert fm['provenance/preparation/'+name]['sha256']==obj['sha256']
    for root,selection,prefix,strip in [(SOURCE130,pf['source_selection'],'source130/',None),(MARKET,pf['market_selection'],'market127/','market114')]:
        original_manifest=rb.manifest(root)
        for name,obj in selection.items():
            assert original_manifest[name]==obj;original=rb.verify(root/name,obj);dest=prefix+(Path(name).relative_to(strip).as_posix() if strip else name)
            assert fm[dest]['sha256']==obj['sha256'] and (SOURCE/dest).read_bytes()==original.read_bytes()
    assert len(pf['market_selection'])==565 and len([n for n in pf['source_selection'] if n.startswith('raw/')])==340
    dependency=rb.member(ROOT/'artifacts/aer-influenza-period-originals-review-v1','project/tools/aer_influenza_period_originals_review.py');assert file_hash(dependency)==file_hash(ROOT/'tools/aer_influenza_period_originals_review.py')
    assert read_json(s.resolve(pf['market_ref']['sha256']))==pf['market'];s.resolve(pf['history_ref']['sha256']);s.resolve(pf['target_ref']['sha256'])
    precedent=old['trials']['AER-GOLD-MONTHLY-COMPLETION-73'];assert precedent['outcome']['finding']['source_ready_for_development'] and precedent['outcome']['evidence_refs'][0]==pf['conditional_qualification_precedent']==contract['conditional_qualification_precedent']
    s.resolve(pf['conditional_qualification_precedent']['sha256']);assert s.resolve(pf['conditional_qualification_contract']['sha256']).read_bytes()==Path(pf['conditional_qualification_contract']['path']).read_bytes()
    audit130=read_json(s.resolve(pf['source130_audit_ref']['sha256']))['files'];proof130=read_json(s.resolve(audit130['readback.json']['sha256']));assert proof130['core_numeric_semantics_verified']
    assert source_hashes()==pf['tracked_source_hashes'] and file_hash(ROOT/'tools/aer_development_evaluation.py')==pf['evaluator_ref']['sha256']
    market=frozen('market-validation.json');oldroot=str(MARKET/'market114');newroot=str(SOURCE/'market127')
    def relocate(v):
        if isinstance(v,dict):return {k:relocate(x) for k,x in v.items()}
        if isinstance(v,list):return [relocate(x) for x in v]
        return newroot+v[len(oldroot):] if isinstance(v,str) and v.startswith(oldroot) else v
    config=relocate(pf['market']['actual_relocated_config']);assert market['actual_relocated_config']==config
    prepared=aer_actual.prepare({'config':config,'workspace':str(ROOT),'execution':actual['execution'],'constraints':actual['constraints'],'window':trial['window']})
    dates=prepared['sessions'];targets=prepared['targets'];codes=list(targets.columns);assert dates.strftime('%Y-%m-%d').tolist()==pf['formation_dates']==contract['formation_dates'] and len(dates)==1222 and len(codes)==44
    assert prepared['adapter'].snapshot.identity==market['snapshot_identity']=='07a42536d62a31c680994b91c6858b21e3eb229844f607ee8142a729e2f7cedb'
    expected=pd.read_parquet(SOURCE/'market127'/Path(pf['market_target_file']).relative_to('market114')).set_index('formation_date')
    pd.testing.assert_frame_equal(targets.sort_index(axis=1),expected.sort_index(axis=1),check_names=False,check_exact=True)
    library=pd.read_parquet(SOURCE/'market127/return-library44.parquet').set_index('trade_date');observed=pd.read_parquet(SOURCE/'market127/observed-components44.parquet').set_index('trade_date')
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
    clocks=frozen('clock-inventory.json')['records'];rows=frozen('daily-input.json')['records'];qualification=frozen('input-qualification.json');metrics=qualification['metrics'];captures=frozen('source130/capture.json')['records'];fieldrows={r['period']:r for r in frozen('source130/fields-v3.json')['records']}
    semantics=frozen('source130/numeric-semantic-review.json');assert semantics['core_numeric_semantics_verified'] and semantics['all68_originals_available'] and semantics['counts']['numeric_readings']==1956
    expected=[f'{y}-{m:02}' for y in range(2020,2027) for m in range(2,13) if '2020-05'<=f'{y}-{m:02}'<='2026-06'];assert [r['period'] for r in clocks]==expected and len(expected)==68
    china=timezone(timedelta(hours=8));bytecount=0
    def own_minute(t):
        parts=list(map(int,re.findall(r'\d+',t)));assert len(parts)==5;return datetime(*parts,tzinfo=china)
    for capture,c in zip(captures,clocks):
        period=c['period'];directory=SOURCE/'source130/raw'/period;raw=(directory/'response.body').read_bytes();bytecount+=len(raw);parsed=read_json(directory/'inspection.json');headers=(directory/'headers.txt').read_text(encoding='latin-1')
        assert inspect(raw,c['source_url'])==parsed and c['source_ref']==ref(directory/'response.body') and c['inspection_ref']==ref(directory/'inspection.json') and c['header_ref']==ref(directory/'headers.txt')
        assert c['source_ref']['sha256']==capture['body_ref']['sha256'] and c['source_url']==capture['url'] and c==clock_record(period,c['source_url'],parsed,headers,c['source_ref'],c['inspection_ref'],c['header_ref'],fieldrows[period])
        metadata={x.get('name'):x.get('content') for x in parsed['metadata'] if x.get('name')};components=[];visible=parsed['visible_datetime_strings']
        if visible:components.append(own_minute(visible[0]))
        if metadata.get('PubDate'):components.append(own_minute(metadata['PubDate']))
        document=re.findall(r'成文日期\s*(20\d{2}年\s*\d{1,2}月\s*\d{1,2}日)','\n'.join(parsed['visible_text']))
        if document:components.append(datetime(*map(int,re.findall(r'\d+',document[0])),tzinfo=china)+timedelta(days=1))
        own=max(components);assert c['conditional_publication_at']==own.isoformat() and own>datetime.fromisoformat(c['period_end']) and not c['clock_errors']
        encoded=re.search(r'/t(\d{4})(\d{2})(\d{2})_',c['source_url']);url_date=datetime(*map(int,encoded.groups()),tzinfo=china)+timedelta(days=1)
        lm=re.findall(r'(?im)^last-modified:\s*(.+)$',headers);last=parsedate_to_datetime(lm[0]).astimezone(china) if lm else None;values=[own,url_date]+([last] if last else [])
        assert c['URL_date_next_midnight']==url_date.isoformat() and c['HTTP_Last_Modified_strings']==lm and c['HTTP_Last_Modified_at']==(last.isoformat() if last else None) and c['conservative_recorded_version_bound']==max(values).isoformat()
        assert c['core_fields']=={i['field']:{k:i['matches'][0][k] for k in ['amount','unit','reported_yoy_percent']} for i in fieldrows[period]['current_products']}
        assert not c['first_vintage_certified'] and not c['deployment_allowed']
    assert bytecount==7069961
    generated,vector,boundaries=daily(clocks,pf['formation_dates']);assert generated==rows and vector==frozen('independent-vector-selection.json') and boundaries==frozen('actual-clock-boundaries.json')['records'] and len(boundaries)==312
    own=[datetime.fromisoformat(c['conditional_publication_at']) for c in clocks];version=[datetime.fromisoformat(c['conservative_recorded_version_bound']) for c in clocks]
    assert own==sorted(own);ordered=sorted((stamp,i) for i,stamp in enumerate(version));version_stamps=[p[0] for p in ordered];prefix=[];best=-1
    for _,index in ordered:best=max(best,index);prefix.append(best)
    def pick(cutoff):
        i=bisect_right(own,cutoff)-1;j=bisect_right(version_stamps,cutoff)-1;return i,prefix[j] if j>=0 else -1
    for datevalue,row in zip(pf['formation_dates'],rows):
        cutoff=datetime.strptime(datevalue,'%Y-%m-%d').replace(hour=23,minute=59,tzinfo=china);latest,nearest=pick(cutoff);c=clocks[latest]
        assert row['formation_date']==datevalue and row['formation_cutoff']==cutoff.isoformat() and latest>=11 and nearest>=0
        assert row['conditional_latest_period']==c['period'] and row['conditional_available_at']==c['conditional_publication_at'] and row['conditional_source_ref']==c['source_ref'] and row['conditional_core_fields']==c['core_fields'] and row['conditional_input_complete']
        assert row['publication_age_days']==(cutoff.date()-own[latest].date()).days and row['reporting_period_age_days']==(cutoff.date()-datetime.fromisoformat(c['period_end']).date()).days
        history=clocks[latest-11:latest+1];assert len(history)==12 and row['twelve_report_prefix']==[{'period':r['period'],'source_ref':r['source_ref'],'available_at':r['conditional_publication_at']} for r in history]
        assert row['twelve_report_prefix_complete']==all(datetime.fromisoformat(r['conditional_publication_at'])<=cutoff for r in history)
        y,m=map(int,c['period'].split('-'));prior=next(r for r in clocks if r['period']==f'{y-1}-{m:02}');assert row['prior_calendar_year_period']==prior['period'] and row['prior_calendar_year_period_complete']==(datetime.fromisoformat(prior['conditional_publication_at'])<=cutoff)
        admitted=version[latest]<=cutoff;assert row['conservative_latest_report_available']==admitted and row['conservative_latest_core_fields']==(c['core_fields'] if admitted else None)
        assert row['conservative_current_version_bound']==c['conservative_recorded_version_bound'] and row['conservative_twelve_report_prefix_complete']==all(version[i]<=cutoff for i in range(latest-11,latest+1))
        assert row['nearest_recorded_version_period']==clocks[nearest]['period'] and row['nearest_recorded_version_publication_age_days']==(cutoff.date()-own[nearest].date()).days
        assert not row['first_vintage_certified'] and not row['deployment_allowed']
    for boundary in boundaries:
        cutoff=datetime.fromisoformat(boundary['cutoff']);i,j=pick(cutoff);assert boundary['conditional_period']==(clocks[i]['period'] if i>=0 else None) and boundary['conservative_nearest_period']==(clocks[j]['period'] if j>=0 else None) and boundary['loop_vector_equal']
    expected_metrics={'original_periods':68,'formation_dates':len(rows),'clock_error_records':sum(bool(r['clock_errors']) for r in clocks),'conditional_complete_days':sum(r['conditional_input_complete'] for r in rows),'twelve_report_prefix_complete_days':sum(r['twelve_report_prefix_complete'] for r in rows),'prior_calendar_year_complete_days':sum(r['prior_calendar_year_period_complete'] for r in rows),
     'conservative_latest_report_available_days':sum(r['conservative_latest_report_available'] for r in rows),'conservative_twelve_report_prefix_complete_days':sum(r['conservative_twelve_report_prefix_complete'] for r in rows),'conservative_latest_report_gap_days':sum(not r['conservative_latest_report_available'] for r in rows),
     'conditional_publication_max_age_days':max(r['publication_age_days'] for r in rows),'conditional_reporting_period_max_age_days':max(r['reporting_period_age_days'] for r in rows),'nearest_recorded_version_max_publication_age_days':max(r['nearest_recorded_version_publication_age_days'] for r in rows),'actual_boundary_queries':len(boundaries),'new_accounts':0,'network_calls':0}
    assert expected_metrics==metrics==report['result']['observed']['metrics'] and metrics['conservative_latest_report_gap_days']==425 and metrics['conservative_latest_report_available_days']==797
    detail=frozen('coverage-review-detail.json');missing=[r for r in rows if not r['conservative_latest_report_available']]
    assert detail['conservative_gap_days_by_year']==dict(Counter(r['formation_date'][:4] for r in missing))=={'2021':125,'2022':242,'2023':28,'2024':14,'2025':10,'2026':6}
    assert detail['first_conservative_gap']==missing[0] and detail['last_conservative_gap']==missing[-1] and detail['maximum_stale_recorded_version_case']==max(rows,key=lambda r:r['nearest_recorded_version_publication_age_days'])
    assert detail['maximum_stale_recorded_version_case']['formation_date']=='2023-02-03' and detail['maximum_stale_recorded_version_case']['nearest_recorded_version_period']=='2020-05' and metrics['nearest_recorded_version_max_publication_age_days']==962
    assert detail['no_old_period_substitution'] and all(r['conservative_latest_core_fields'] is None for r in missing)
    assert detail['conditional_publication_date_only_periods']==[r['period'] for r in clocks if r['document_date_strings']]==['2020-05','2024-12'] and detail['clock_metadata_periods']==sum(r['metadata_PubDate'] is not None for r in clocks)==18
    assert detail['missing_HTTP_Last_Modified']==sum(not r['HTTP_Last_Modified_strings'] for r in clocks)==63 and detail['conditional_selected_periods']==len(set(r['conditional_latest_period'] for r in rows))==57
    ready=all(metrics[k]==1222 for k in ['formation_dates','conditional_complete_days','twelve_report_prefix_complete_days','prior_calendar_year_complete_days']) and market['source_preflight']['execution_inputs_ready'] and not metrics['clock_error_records']
    assert ready and qualification['conditional_retained_publication_input_ready']==qualification['source_ready_for_development']==ready and qualification['source_qualified_fields']==contract['qualified_field_scope'] and qualification['auxiliary_prose_gaps_preserved']==24
    assert report['result']==trial['outcome']['finding']==frozen('review.json') and report['result']['source_ready_for_development'] and report['result']['status']=='inconclusive' and not any(report['result'][k] for k in ['candidate_designed','first_vintage_certified','deployment_allowed'])
    for path in CODE:assert file_hash(path)==contract['code_refs'][path.name]['sha256']
    assert source_hashes()==pf['tracked_source_hashes'] and file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    assert report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP and report['usage']['seconds']<=SECONDS and report['usage']['data_calls']==0
    proof={'bundles':bundles,'member_refs_verified':len(rb.references),'unique_NAS_objects_verified':len(rb.verified),'old_trials_preserved':130,'old_directions_preserved':True,'science_exposure_confirmations_rounds_preserved':True,
     'budget_delta':delta,'usage':report['usage'],'source_metrics':metrics,'market':market,'source_ready_for_development':True,'qualified_scope':contract['qualified_field_scope'],'first_vintage_certified':False,
     'readback_policy':'Fresh NAS catalog,length/fullhash for131source/preparation andoriginal130/127copiedmembers; actual44carrierprepare repeated; independent rawclock maxima andbisect selection verifyall1222dates and312actualboundary queries. Conditionalretainedpublication and425conservativegap days remain distinct.',
     'actual_market_prepare_repeated':True,'actual_bisect_selection_dates':1222,'actual_boundary_queries':312,'new_accounts':0,'candidate_designed':False,'full_candidate_return':None,'deployment_allowed':False,'cleanup':frozen('execution-completion.json')}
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
    path=ROOT/'reports/aer-energy-output-daily-review.json';write_json(path,final);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'bundle':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':proof['member_refs_verified']}))


def checks(postcommit=False):
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);report=read_json(ROOT/'reports/aer-energy-output-daily-review.json')
    assert l.status()['sha256']==report['ledger_sha256'];manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks';out=ROOT/'artifacts'/('aer-energy-output-daily-'+kind+'-v1');assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-energy-output-daily-review.json'];checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip();info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip();assert parent=='d865ed4fcbe26568b5a6ba5d8a9d6b2cca74c114'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines();assert set(changed)==set(files)
        info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info);bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit']);{'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
