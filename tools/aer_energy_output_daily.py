"""Source131: actual market replay and retained-energy publication input qualification."""
from collections import Counter
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,shutil,subprocess,time
import numpy as np
import pandas as pd
import aer_energy_output_field_source as previous
from aer_energy_output_field_source import ROOT,OUT as SOURCE130,ref
from aer_energy_output_daily_fields import clock_record,daily
from aer_influenza_period_originals_review import Readback
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.lanes import aer_actual

OUT=ROOT/'artifacts/aer-energy-output-daily-v1';PREP=ROOT/'artifacts/aer-energy-output-daily-preparation-v1';MARKET=ROOT/'artifacts/aer-influenza-clock-replay-v1'
TRIAL='AER-ENERGY-OUTPUT-DAILY-131';DIRECTION='nbs-original-energy-output-daily-reopening';BEFORE='5c23abd90e041b112dfe837bf12804067503ce7c8e48911f8e7ddef7faaed5cb'
CAP=320*1024**2;SECONDS=2400
CODE=[Path(__file__),ROOT/'tools/aer_energy_output_daily_fields.py',ROOT/'docs/adaptive-etf-energy-output-daily.md',ROOT/'tools/aer_energy_output_fields_v3.py',*previous.CODE]

def source_hashes():
    names=subprocess.check_output(['git','ls-files','src'],cwd=ROOT,text=True).splitlines()
    return {name:file_hash(ROOT/name) for name in names}

def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and not OUT.exists() and not PREP.exists()
    assert state['used']['trials']==old['budget']['trials']==130 and state['used']['attempts']==old['budget']['attempts']==129 and old['plan_allocation']=={'engineering':110,'research':20}
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP and h['budget_remaining']['data_calls']==0
    rb=Readback(s);source=state['trials'][previous.TRIAL]['outcome']['evidence_refs'][0];assert source['sha256']==ref(SOURCE130/'artifact_bundle.json')['sha256'];sm=rb.manifest(SOURCE130)
    selected={n:o for n,o in sm.items() if n.startswith('raw/') or n in ['capture.json','fields-v3.json','numeric-semantic-review.json','corrected-original-inventory.json','correction-plan-v3.json','correction-code/aer_energy_output_fields_v3.py']}
    assert len([n for n in selected if n.startswith('raw/')])==340
    capture=read_json(rb.member(SOURCE130,'capture.json'));semantics=read_json(rb.member(SOURCE130,'numeric-semantic-review.json'));fielddata=read_json(rb.member(SOURCE130,'fields-v3.json'))
    assert semantics['core_numeric_semantics_verified'] and semantics['all68_originals_available'] and len(fielddata['records'])==len(capture['records'])==68
    assert file_hash(CODE[3])==sm['correction-code/aer_energy_output_fields_v3.py']['sha256']
    oldplan=read_json(rb.member(SOURCE130,'plan.json'))
    for p in previous.CODE:assert file_hash(p)==oldplan['source_contract']['code_refs'][p.name]['sha256']
    pf130=read_json(rb.member(SOURCE130,'provenance/preparation/preflight.json'));audit=ref(ROOT/'artifacts/aer-energy-output-fields-review-v1/artifact_bundle.json');am=read_json(s.resolve(audit['sha256']))['files'];assert read_json(s.resolve(am['readback.json']['sha256']))['core_numeric_semantics_verified']
    market_manifest=rb.manifest(MARKET);market=read_json(rb.member(MARKET,'market-validation.json'));assert market==pf130['market']
    selection={n:o for n,o in market_manifest.items() if n.startswith('market114/')};assert len(selection)==565
    market_pf=read_json(rb.member(MARKET,'provenance/preparation/preflight.json'));target=market_pf['target_ref'];target_names=[n for n,o in selection.items() if o['sha256']==target['sha256']];assert len(target_names)==1
    dates=pd.read_parquet(s.resolve(target['sha256']))['formation_date'].astype(str).tolist();assert len(dates)==1222 and dates==market_pf['formation_dates']
    gold=state['trials']['AER-GOLD-MONTHLY-COMPLETION-73'];assert gold['outcome']['finding']['source_ready_for_development']
    gold_ref=gold['outcome']['evidence_refs'][0];s.resolve(gold_ref['sha256']);gold_contract=ref(ROOT/'docs/adaptive-etf-gold-monthly-source.md');s.resolve(gold_contract['sha256'])
    assert not subprocess.check_output(['git','diff','--','src','tools/aer_development_evaluation.py'],cwd=ROOT).strip()
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[2])
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'mandate.json',mandate);code_refs={p.name:ref(p) for p in CODE}
    write_json(PREP/'preflight.json',{'source130_ref':source,'source130_audit_ref':audit,'source_selection':selected,'source130_field_ref':sm['fields-v3.json'],'source130_semantic_ref':sm['numeric-semantic-review.json'],
     'market':market,'market_ref':market_manifest['market-validation.json'],'market_bundle_ref':ref(MARKET/'artifact_bundle.json'),'market_selection':selection,'market_target_file':target_names[0],'target_ref':target,'formation_dates':dates,
     'history_ref':pf130['history_ref'],'conditional_qualification_precedent':gold_ref,'conditional_qualification_contract':gold_contract,'code_refs':code_refs,'tracked_source_hashes':source_hashes(),
     'git_parent':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'evaluator_ref':ref(ROOT/'tools/aer_development_evaluation.py'),'actual_NAS_references':rb.references,
     'previous_goal_turn':'Progress:130filled68original periods andverified340core product pairs,1956numbers; alloldversions and24auxiliary prose gaps retained; commitd865ed4fcbe26568b5a6ba5d8a9d6b2cca74c114.'})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    prep=s.freeze_tree(PREP);memory=state['trials'][previous.TRIAL]['memory_application']
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':dates[0],'end':dates[-1]},'resources':{'seconds':float(SECONDS),'data_calls':0,'storage_bytes':CAP},
     'expected':'Test all1222actualBase days for core retained-energy latestreport,12report prefix andsame-period prior-year input under fixed ownpublication clocks; independently show conservative current-version gaps andverify565actualmarketfiles.',
     'falsifier':'Any missing orconflicting ownclock,core field,12report prefix,prior-year reference oractualmarket input prevents declared-scope conditionalreadiness. URL/HTTP envelope failure remains separately visible andcannotbe oldreport-filled.',
     'diagnostic_question':'Are exactcore fields fullyusable for conditional retained-publication development across everyactualBase date, andwhere do current-version clock bounds disagree?',
     'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[source,audit,prep,pf130['history_ref'],gold_ref,gold_contract,mandate['requirements_ref']],
     'source_contract':{'code_refs':code_refs,'network_calls':0,'new_accounts':0,'originals':68,'formation_dates':dates,'formation_cutoff':'23:59 Asia/Shanghai','date_only_bound':'next00:00 Asia/Shanghai',
      'conditional_clock_policy':'Own visiblepublication andPubDate, requiring no conflicts; day-only remains nextmidnight even withsame-day metadata minute. Current retainedarticle identity only.',
      'conservative_clock_policy':'max ownpublication,URLdate nextmidnight,actualHTTP Last-Modified; diagnostic nothistorical-nonpublication proof.',
      'qualified_field_scope':['five_core_current_quantities_original_units','five_official_comparable_yoy','latest12complete_report_prefix','prior_calendar_year_same_period_reference','conditional_available_at'],
      'excluded_scope':['19unprinted_dailymeans','five_June2023_monthly_powergrowth','arbitrary_longer_warmup','immutable_first_vintage','opening_depth','production_equivalence'],
      'loop_vector_and_actual_boundary_checks':True,'shared_market_members':565,'copy_shared_market_to_run':True,'conditional_qualification_precedent':gold_ref,'candidate_designed':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'130verifiedall68current originals and340corepairs; add1engineeringplan/attempt foractual dailyclock/market qualification,zero requests. Otherceilings,oldcosts andscientificrules unchanged.'})
    after=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions'];original=state['directions'][previous.DIRECTION];direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Same originalsource, actualBase-date conditional andconservative-clock qualification before economic design.',first_falsifier=plan['falsifier'],priority_reason=plan['expected'],memory_application=memory,history_refs=plan['data_refs'],reopening={'reason':plan['expected'],'evidence_refs':[source,prep]})
    l.direction(direction);l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Verify68source originals and565marketmembers, replay all1222dates andactualclock boundaries withoutcandidate design.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-energy-output-daily',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});shutil.copytree(PREP,OUT/'provenance/preparation')
    print(json.dumps({'trial':TRIAL,'source_originals':68,'market_members':565,'formation_dates':1222,'network_calls':0}),flush=True)

def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');pf=read_json(PREP/'preflight.json');assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'daily-input.json').exists()
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    assert source_hashes()==pf['tracked_source_hashes'];rb=Readback(s);last=time.perf_counter()
    def heartbeat():
        nonlocal last
        if time.perf_counter()-last>300:l.heartbeat(read_json(OUT/'execution.json')['token'],lease_seconds=3600);last=time.perf_counter()
    for source,selection,destination,prefix in [(SOURCE130,pf['source_selection'],OUT/'source130',None),(MARKET,pf['market_selection'],OUT/'market127','market114')]:
        for name,obj in selection.items():
            original=rb.verify(source/name,obj);path=destination/(Path(name).relative_to(prefix) if prefix else name);path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(original,path);assert file_hash(path)==obj['sha256'];heartbeat()
    oldroot=str(MARKET/'market114');newroot=str(OUT/'market127')
    def relocate(v):
        if isinstance(v,dict):return {k:relocate(x) for k,x in v.items()}
        if isinstance(v,list):return [relocate(x) for x in v]
        if isinstance(v,str) and v.startswith(oldroot):return newroot+v[len(oldroot):]
        return v
    state=l.status()['state'];mandate=l.mandate(state);config=relocate(pf['market']['actual_relocated_config']);prepared=aer_actual.prepare({'config':config,'workspace':str(ROOT),'execution':mandate['execution'],'constraints':mandate['constraints'],'window':plan['window']})
    dates=prepared['sessions'];targets=prepared['targets'];codes=list(targets.columns);assert len(dates)==1222 and len(codes)==44 and prepared['source_preflight']['execution_inputs_ready']
    assert dates.strftime('%Y-%m-%d').tolist()==pf['formation_dates'];expected=pd.read_parquet(OUT/'market127'/Path(pf['market_target_file']).relative_to('market114')).set_index('formation_date');pd.testing.assert_frame_equal(targets.sort_index(axis=1),expected.sort_index(axis=1),check_names=False,check_exact=True)
    library=pd.read_parquet(OUT/'market127/return-library44.parquet').set_index('trade_date');observed=pd.read_parquet(OUT/'market127/observed-components44.parquet').set_index('trade_date');library.index=pd.to_datetime(library.index);observed.index=pd.to_datetime(observed.index)
    assert library.index.equals(dates) and observed.index.equals(dates) and set(library)==set(observed)==set(codes) and np.isfinite(library.iloc[1:].to_numpy()).all();quotes=[]
    for field,frame in prepared['adapter'].quotes.items():
        assert frame.index.equals(dates) and set(frame)==set(codes) and np.isfinite(frame.to_numpy()).all();assert (frame.to_numpy()>=0).all() if field=='volume' else (frame.to_numpy()>0).all()
        quotes.append({'field':field,'shape':list(frame.shape),'finite_cells':int(frame.size),'zero_cells':int((frame==0).to_numpy().sum())})
    reconstructed=prepared['adapter'].quotes['volume'].reindex(columns=codes).gt(0)&library.reindex(columns=codes).notna();pd.testing.assert_frame_equal(reconstructed,observed.reindex(columns=codes),check_names=False,check_exact=True)
    permissions=config['permission_receipts'];assert len(permissions)==9 and all(r['status']=='verified' and r['points']<=8000 for r in permissions)
    write_json(OUT/'market-validation.json',{'carriers':44,'formation_dates':1222,'actual_relocated_config':config,'snapshot_identity':prepared['adapter'].snapshot.identity,'source_preflight':prepared['source_preflight'],'permission_receipts':permissions,'base_target_cells_equal':53768,'component_mask_cells_equal':53768,'all_nonzero_base_targets_preserved':True,'raw_quote_checks':quotes,'shared_market_files_verified_and_copied':565,'new_accounts':0,'first_vintage_or_opening_depth_certified':False})
    write_json(OUT/'market-relocation.json',{'source_root':oldroot,'destination_root':newroot,'target_file':pf['market_target_file']});heartbeat()
    captures=read_json(OUT/'source130/capture.json')['records'];fieldrows={r['period']:r for r in read_json(OUT/'source130/fields-v3.json')['records']};records=[]
    for row in captures:
        period=row['period'];directory=OUT/'source130/raw'/period;parsed=read_json(directory/'inspection.json');headers=(directory/'headers.txt').read_text(encoding='latin-1')
        records.append(clock_record(period,row['url'],parsed,headers,ref(directory/'response.body'),ref(directory/'inspection.json'),ref(directory/'headers.txt'),fieldrows[period]))
    write_json(OUT/'clock-inventory.json',{'records':records,'complete':True,'network_calls':0});rows,vector,boundaries=daily(records,pf['formation_dates'])
    write_json(OUT/'daily-input.json',{'records':rows,'complete':True,'qualification_scope':plan['source_contract']['qualified_field_scope'],'source_ready_for_development':False});write_json(OUT/'independent-vector-selection.json',vector);write_json(OUT/'actual-clock-boundaries.json',{'records':boundaries,'queries':len(boundaries),'all_loop_vector_equal':True})
    metrics={'original_periods':68,'formation_dates':len(rows),'clock_error_records':sum(bool(r['clock_errors']) for r in records),'conditional_complete_days':sum(r['conditional_input_complete'] for r in rows),'twelve_report_prefix_complete_days':sum(r['twelve_report_prefix_complete'] for r in rows),'prior_calendar_year_complete_days':sum(r['prior_calendar_year_period_complete'] for r in rows),
     'conservative_latest_report_available_days':sum(r['conservative_latest_report_available'] for r in rows),'conservative_twelve_report_prefix_complete_days':sum(r.get('conservative_twelve_report_prefix_complete',False) for r in rows),'conservative_latest_report_gap_days':sum(not r['conservative_latest_report_available'] for r in rows),
     'conditional_publication_max_age_days':max(r.get('publication_age_days',0) for r in rows),'conditional_reporting_period_max_age_days':max(r.get('reporting_period_age_days',0) for r in rows),'nearest_recorded_version_max_publication_age_days':max(r['nearest_recorded_version_publication_age_days'] or 0 for r in rows),
     'actual_boundary_queries':len(boundaries),'new_accounts':0,'network_calls':0}
    ready=all(metrics[k]==1222 for k in ['formation_dates','conditional_complete_days','twelve_report_prefix_complete_days','prior_calendar_year_complete_days']) and not metrics['clock_error_records']
    write_json(OUT/'input-qualification.json',{'metrics':metrics,'conditional_retained_publication_input_ready':ready,'source_qualified_fields':plan['source_contract']['qualified_field_scope'],'source_ready_for_development':ready,'immutable_first_vintage_certified':False,'deployment_allowed':False,'candidate_designed':False,'auxiliary_prose_gaps_preserved':24})
    write_json(OUT/'NAS-readback.json',{'references':rb.references,'objects':rb.verified});print(json.dumps({'metrics':metrics,'conditional_input_ready':ready}),flush=True)

def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json');plan=read_json(OUT/'plan.json');qualification=read_json(OUT/'input-qualification.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and review['status']=='inconclusive' and not review['candidate_designed'] and review['source_ready_for_development']==qualification['source_ready_for_development'] and read_json(OUT/'daily-input.json')['complete']
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    assert source_hashes()==read_json(PREP/'preflight.json')['tracked_source_hashes'];l.heartbeat(execution['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT)
    usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())};assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action'],'status':'inconclusive'})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)};path=ROOT/'reports/aer-energy-output-daily.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']}),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','run','finish']);{'start':start,'run':run,'finish':finish}[p.parse_args().action]()
