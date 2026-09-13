"""Independent H66 exact-history and specific-input acceptance."""
from copy import deepcopy
from pathlib import Path
from decimal import Decimal
from collections import Counter
import ast,csv,io,json,subprocess,sys
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.storage_cli import search_continuous_trials
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import EvidenceError
from aer_dividend_history import occurrences
from aer_household_consumption_history import ROOT,OUT as HISTORY,PREP,BEFORE,PARENT,QUERIES,ref
from aer_household_consumption_application import NEXT

OUT=ROOT/'artifacts/aer-household-consumption-review-v1';POST=ROOT/'artifacts/aer-household-consumption-post-v1'
KEY='adaptive_etf_rotation/household-consumption-history-v66';REPORT='reports/aer-household-consumption-review.json'
PROJECT=['tools/aer_household_consumption_history.py','tools/aer_household_consumption_recall.py','tools/aer_household_consumption_application.py',
    'tools/aer_household_consumption_review.py','reports/aer-household-consumption-review.md','docs/agent-handoff.md','docs/development-plan.md']


def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();assert before==read_json(HISTORY/'lane-before.json') and before['sha256']==BEFORE
    h=l.handoff(compact=True);assert h['mode']=='broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round']==215 and git('rev-parse','HEAD')==PARENT and not OUT.exists()
    assert not (HISTORY/'artifact_bundle.json').exists();history=s.freeze_tree(HISTORY);objects={};references=[]
    def check(p,obj):
        assert file_hash(p)==obj['sha256']
        if 'byte_size' in obj:assert p.stat().st_size==obj['byte_size']
        if obj['sha256'] not in objects:
            assert p.read_bytes()==s.resolve(obj['sha256']).read_bytes();objects[obj['sha256']]=p.stat().st_size
        references.append(obj['sha256'])
    for folder,obj in [(HISTORY,history),(PREP,read_json(HISTORY/'preparation-ref.json'))]:
        for name,item in read_json(s.resolve(obj['sha256']))['files'].items():check(folder/name,item)
    app=read_json(HISTORY/'history-application.json');full=read_json(HISTORY/'full-continuous-recall.json');classes=read_json(HISTORY/'continuous-classification.json')
    assert app['ledger_sha256_before']==BEFORE and app['next_action']==NEXT and app['source_ready_for_declared_latest_fields'] and not app['candidate_designed']
    assert app['new_plans']==app['new_attempts']==app['new_accounts']==app['new_provider_requests']==0
    for name,refname in [('tools/aer_household_consumption_history.py',PREP/'plan.json'),('tools/aer_household_consumption_recall.py',HISTORY/'full-continuous-scan-plan-v2.json')]:
        assert file_hash(ROOT/name)==read_json(refname)['driver_ref']['sha256']
    assert file_hash(ROOT/'tools/aer_household_consumption_application.py')==file_hash(HISTORY/'application-driver.py')
    failure=read_json(HISTORY/'full-recall-order-failure.json');assert file_hash(HISTORY/'full-recall-before-order-fix.py')==failure['failed_code_sha256']==read_json(HISTORY/'full-continuous-scan-plan.json')['driver_ref']['sha256']
    assert list(before['state']['trials'])!=list(read_json(HISTORY/'lane-before.json')['state']['trials'])
    all_pairs=[]
    for i,query in enumerate(QUERIES):
        data=read_json(HISTORY/f'{i:02}-search.json');result=data['result'];process=read_json(HISTORY/f'{i:02}-process.json')
        assert process['returncode']==0 and process['query']==data['query']==query and json.loads((HISTORY/f'{i:02}-stdout.txt').read_text('utf-8-sig'))==result
        assert not result['current'] and not result['legacy']['results_truncated'] and len(result['legacy']['external_scan']['skipped_documents'])==10
        assert search_continuous_trials(before,query=query,limit=50)==result['continuous']
        matches=[]
        for tid,trial in reversed(list(before['state']['trials'].items())):
            fields={k:trial.get(k) for k in ['experiment','expected','falsifier','memory_application','outcome']}
            fields.update(trial_id=tid,direction=before['state']['directions'].get(trial['direction_id'],{}),reflection=trial.get('reflection') or {},reflections=trial.get('reflections',[]))
            if query.casefold() in json.dumps(fields,ensure_ascii=False).casefold():
                expected=occurrences(fields,query);stored=next(x for x in full['rows'] if x['query']==query and x['trial_id']==tid)
                assert stored['occurrences']==expected and stored['plan_hash']==trial['plan_hash'];matches.append(tid);all_pairs.append((tid,query))
        assert [m['trial_id'] for m in result['continuous']['matches']]==matches[:50]
        summary=next(x for x in full['queries'] if x['query']==query);assert summary['all_current_trial_matches']==len(matches)
    assert len(before['state']['trials'])==full['all_trials_scanned']==164 and len(all_pairs)==115 and len(full['rows'])==115
    assert {r['trial_id'] for r in full['rows']}=={r['trial_id'] for r in classes['rows']} and len(classes['rows'])==115
    for r in classes['rows']:
        stored=next(v for v in full['rows'] if v['trial_id']==r['trial_id']);semantic=[v for v in stored['occurrences'] if not v['path'].endswith('.memory_application') and not v['path'].startswith(('.direction.local_lessons','.direction.inherited_lessons'))]
        assert r['semantic_occurrences']==semantic and r['all_occurrence_count']==len(stored['occurrences'])
        if r['classification']=='inherited_memory_only':assert not semantic
        if r['classification']=='old_experiment_scope_exclusion':assert all(not v['path'].startswith('.experiment') or v['path']=='.experiment.historical_delta' for v in semantic)
    assert dict(Counter(r['classification'] for r in classes['rows']))==app['classification_counts']==classes['counts']
    exact=read_json(HISTORY/'exact-review.json');assert exact['exact_documents']==5 and exact['raw_verified']==1
    with s.connection() as connection,connection.cursor() as cursor:
        for item in exact['documents']:
            metadata=read_json(HISTORY/f"exact-{item['index']:03}-metadata.json")
            cursor.execute('SELECT content_json,content_text,object_uri,sha256 FROM research_artifact_document WHERE run_id=%s AND logical_name=%s',(item['run_id'],item['logical_name']))
            row=cursor.fetchone();assert row and row[3]==item['sha256']==metadata['sha256'] and row[2]==metadata['object_uri'] and (json.loads(row[0]) if row[0] else row[1])==metadata['body']
        connection.rollback()
    for item in exact['documents']:
        if item['raw_verified']:check(HISTORY/f"exact-{item['index']:03}-original.bin",{'sha256':item['sha256']})
        else:
            try:s.resolve(item['sha256'])
            except EvidenceError as exc:assert 'object is not registered' in str(exc)
            else:raise AssertionError('Old original registration changed; update exact gap assessment')
    legacy=read_json(HISTORY/'legacy-classification.json');cards=list(csv.DictReader(io.StringIO((HISTORY/'exact-000-original.bin').read_bytes().decode('utf-8-sig'))))
    assert legacy['median_items']==[r for r in cards if any('中位数' in v for v in r.values())]
    for r in legacy['source_only_runs']:
        b=read_json(HISTORY/f"exact-{r['index']:03}-metadata.json")['body'];assert r['objective']==b['objective'] and r['conclusion']==b['conclusion'] and r['ledger_rows']==b['source_gate'].get('ledger_rows',[]) and not b['source_gate']['return_smoke_run']
    copies=read_json(HISTORY/'source-recall/copy-receipt.json');assert copies['members']==app['source_recall_members']==19 and copies['bytes']==app['source_recall_bytes']==767201
    for r in copies['rows']:
        members=read_json(s.resolve(r['source_bundle']['sha256']))['files'];assert members[r['member']]==r['ref'];check(HISTORY/r['destination'],r['ref'])
    d=HISTORY/'source-recall';definitions=read_json(HISTORY/'old-economic-definitions.json')['experiments']
    for r in definitions:
        assert r['experiment']==before['state']['trials'][r['trial_id']]['experiment']
        assert r['candidate_full_return'] is None
    a213=read_json(d/'A213/result.json');a214=read_json(d/'A214/result.json');assert len(a213['gates'])==4 and all(not g['passed'] for g in a213['gates'].values()) and a214['target_activity']['fixed_bank']['interventions']==10 and a214['development_accounts']==0
    readiness=read_json(HISTORY/'specific-input-readiness.json');original=pd.read_parquet(d/'source164/original-report-input.parquet');daily=pd.read_parquet(d/'source164/daily-page-publication-input.parquet');stats=read_json(d/'source164/original-statistics.json')['rows']
    for r in readiness['national_fields']:
        ordinal=1 if r['field']=='row_01_yuan' else 11;stat=next(v for v in stats if v['period']==r['period'] and v['numeric_row']==ordinal)
        assert stat['yuan']==r['printed_yuan'];source=original.loc[original.period.eq(r['period'])].iloc[0]
        assert source[r['field']]==float(Decimal(r['printed_yuan'])) and source.primary_sha256==r['primary_sha256'] and source.period_basis==r['period_basis']
    checked=0
    for r in daily.to_dict('records'):
        visible=original.loc[original.available_at.le(r['cutoff'])].sort_values('period');chosen=visible.iloc[-1]
        assert r['usable'] and r['period']==chosen.period and r['publication_age_days']<=120
        for f in ['row_01_yuan','row_11_yuan']:assert r[f]==chosen[f];checked+=1
    assert checked==readiness['daily_values_equal']==2444 and len(readiness['national_fields'])==44
    targets=pd.read_parquet(d/'source164/prepared-base-targets.parquet');carriers=set(targets)-{'formation_date'};u=read_json(d/'source164/inputs/market150/snapshot44/universe_selection.json')
    assert sorted(carriers)==readiness['actual_carriers'] and len(carriers)==44 and len(targets)==1222
    for family,key in [('consumption','consumption_carriers'),('govt_10y','government_bond_carriers'),('healthcare','healthcare_carriers')]:assert readiness[key]==[r for r in u['selected'] if r['family']==family and r['ts_code'] in carriers]
    assert [r['ts_code'] for r in readiness['consumption_carriers']]==['159928.SZ'] and '512600.SH' not in carriers
    assert readiness['conditional_page_version_only'] and not readiness['strict_first_vintage'] and not readiness['new_candidate_formula_or_targets']
    assert l.status()==before;OUT.mkdir()
    proof={'history_ref':history,'preparation_ref':read_json(HISTORY/'preparation-ref.json'),'NAS_references_verified':len(references),'unique_NAS_objects':len(objects),'NAS_unique_bytes':sum(objects.values()),
        'queries':10,'current_memory_matches':0,'exact_metadata_documents':5,'raw_originals_verified':1,'raw_originals_unregistered':4,'full_current_trials_scanned':164,'full_current_matches':115,'extra_beyond_CLI50':65,
        'classification_counts':app['classification_counts'],'source_recall_members':19,'source_recall_bytes':767201,'national_original_values_equal':44,'national_daily_values_equal':2444,
        'available_consumption_code':'159928.SZ','carrier_identity':'中证主要消费ETF','actual_fullBase_dates':1222,'actual_fullBase_carriers':44,'first_vintage_certified':False,'candidate_designed':False,
        'new_accounts':0,'new_plans':0,'new_attempts':0,'new_provider_requests':0,'budget_unchanged':True,'old_economic_failures_preserved':4,'live_order_recall_failure_preserved':True,'next_action':NEXT}
    write_json(OUT/'readback.json',proof);write_json(OUT/'lane-before-audit.json',before);write_json(OUT/'NAS-objects.json',{'references':references,'objects':objects})
    print(json.dumps({k:v for k,v in proof.items() if k!='next_action'},ensure_ascii=False),flush=True)


def publish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=read_json(OUT/'lane-before-audit.json');assert l.status()==before;proof=read_json(OUT/'readback.json');app=read_json(HISTORY/'history-application.json')
    for n in PROJECT:
        data=(ROOT/n).read_bytes();text=data.decode('utf-8-sig');assert '\ufffd' not in text and '\x00' not in text
        if n.endswith('.py'):ast.parse(text)
        dest=OUT/'project'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);bundle=s.freeze_tree(OUT)
    for n,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (OUT/n).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    body={**app,'category':'administrative_history_review','history_ref':proof['history_ref'],'review_ref':bundle,'readback':proof,'git_parent':PARENT}
    revision=s.seed('history_review',KEY,body);assert s.get('history_review',KEY)==(body,revision)
    l.decide({'mode':'broad_search','reason':app['finding'],'next_action':NEXT,'history_review':{'kind':'history_review','key':KEY,'revision':revision},'evidence_refs':[bundle,proof['history_ref']]})
    after=l.status();a=deepcopy(before['state']);b=deepcopy(after['state'])
    for x in [a,b]:
        for k in ['mode','next_reason','next_action','resume_condition','notifications']:x.pop(k,None)
    assert a==b
    report={'central_body':body,'history_review_key':KEY,'history_review_revision':revision,'history_ref':proof['history_ref'],'review_ref':bundle,'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)}
    write_json(ROOT/REPORT,report);obj=s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'history_ref':proof['history_ref'],'review_ref':bundle,'ledger_sha256':after['sha256']}),flush=True)


def post():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);report=read_json(ROOT/REPORT);assert l.status()['sha256']==report['ledger_sha256'] and s.get('history_review',KEY)==(report['central_body'],report['history_review_revision'])
    assert not git('status','--porcelain') and git('rev-parse','HEAD^')==PARENT and set(git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines())==set(PROJECT+[REPORT])
    members=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for n in PROJECT:assert file_hash(ROOT/n)==members['project/'+n]['sha256']
    h=l.handoff(compact=True);assert h['next_round']==215 and h['lease'] is None and not h['pending_trials'] and h['plan_allocation']=={'engineering':140,'research':24}
    assert not POST.exists();POST.mkdir();obj=s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    proof={'git_head':git('rev-parse','HEAD'),'parent':PARENT,'ledger_sha256':report['ledger_sha256'],'git_clean':True,'project_hashes_match':True,'report_ref':obj,'handoff':h}
    write_json(POST/'validation.json',proof);bundle=s.freeze_tree(POST);print(json.dumps({'post_ref':bundle,'git_head':proof['git_head'],'ledger_sha256':report['ledger_sha256']}),flush=True)


if __name__=='__main__':{'audit':audit,'publish':publish,'post':post}[sys.argv[1]]()
