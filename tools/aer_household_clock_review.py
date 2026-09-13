"""Independent raw catalog, alias fields and publication-clock audit for Source162."""
from copy import deepcopy
from decimal import Decimal
from html import unescape
from pathlib import Path
from urllib.parse import urljoin
import ast, json, re, subprocess, sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_household_clock_source import ROOT, OUT as SOURCE, PREP, DISCOVERY, TRIAL, PARENT, CAP, SECONDS, PERIODS, ref

OUT=ROOT/'artifacts/aer-household-clock-review-v1';POST=ROOT/'artifacts/aer-household-clock-post-v1'
REPORT='reports/aer-household-clock-review.json';KEY='adaptive_etf_rotation/household-clock-source-162'
PROJECT=['tools/aer_household_clock_discovery.py','tools/aer_household_clock_source.py','tools/aer_household_clock_review.py',
    'docs/adaptive-etf-household-clock-source.md','reports/aer-household-clock-source.json','reports/aer-household-clock-review.md','docs/agent-handoff.md','docs/development-plan.md']
NEXT=('Source162 capturedandverifiedfour actualcatalog/detailpairs. Allfouraliases retainSource161originalnumericrows andself-consumption scope; ownvisibleclocksare2022Q1 April18 10:00,2022Q3 Oct24 09:30,2022annual Jan17 10:00 and2024Q1 April16 10:00. '
    'All21periods now have originalfieldproof plusvisible/metadata publicationclock, while originalfourdate-only wrappers, changedpagination, emptysearchvariants, unsupportedbrowserexport andallpriorfailuresremain. '
    'Next freeze a same-ledger boundedfullactualhouseholdinput preparation beforeA215design. Restoreall565marketmembers/193932447bytes fromSource158, actual44carriers/1222formationdates/53768Basecells and9verifiedpermissions<=8000; preserve all nonzeroBase targets. '
    'Useall21report originals andfourclockaliases withraw field/version identities. Preserve49rows perperiod,originalnominal/realrates and annualvsYTDself-consumption scope; noannualminusQ3derivedquarter,nohouseholdMPCorretail/ETFprofit substitution. '
    'Keep ownpage-clock and actualcapture/version-clock views distinct;noimmutablefirstvintage,deploymentorindependenthistoricalOOS claim. Explicitly freezepublicationage/missingnessandwhether latestreportonly orany lagdependence before preparing; newdependency needs fullactualevidence. '
    'RetainA200/A213/A214,H60/H65failures,162plan/161attemptcharges,138engineering/24researchallocation,allhistoricexposureandmax2futureconfirmations each>=252unoccurredtradingdays. NoA215formula/accounts/returns/powerorqualifiedreplacement.')


def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()
def clean(markup):return re.sub(r'\s+','',unescape(re.sub(r'<[^>]*>','',markup)))


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();report=read_json(ROOT/'reports/aer-household-clock-source.json')
    assert before['sha256']==report['handoff']['ledger_sha256'] and before['state']['lease'] is None and not l.handoff(compact=True)['pending_trials']
    assert git('rev-parse','HEAD')==PARENT and not OUT.exists();OUT.mkdir();objects={};references=[]
    def bundle(folder,obj):
        manifest=read_json(s.resolve(obj['sha256']))['files']
        for name,item in manifest.items():
            p=s.resolve(item['sha256']);assert file_hash(p)==item['sha256'] and (folder/name).read_bytes()==p.read_bytes()
            if 'byte_size' in item:assert p.stat().st_size==item['byte_size']
            references.append(item);objects[item['sha256']]=p.stat().st_size
        return manifest
    source_members=bundle(SOURCE,report['evidence_ref']);bundle(PREP,report['preparation_ref']);bundle(DISCOVERY,report['discovery_ref'])
    original_members=read_json(s.resolve(report['source161_ref']['sha256']))['files'];review_members=read_json(s.resolve(report['review161_ref']['sha256']))['files']
    pf=read_json(PREP/'preflight.json')
    for member in read_json(SOURCE/'input-provenance.json')['copies']:
        expected=(original_members if member['group']=='source161' else review_members)[member['name']];assert member['original_ref']==expected
        p=SOURCE/'inputs'/member['group']/member['name'];actual=s.resolve(expected['sha256']);assert p.read_bytes()==actual.read_bytes();references.append(expected);objects[expected['sha256']]=actual.stat().st_size
    for name,obj in pf['code_refs'].items():assert file_hash(ROOT/name)==obj['sha256']
    for name,digest in pf['tracked_source_hashes'].items():assert file_hash(ROOT/name)==digest
    old=read_json(PREP/'lane-before.json')['state'];state=before['state'];trial=state['trials'][TRIAL]
    assert trial['status']=='completed' and trial['outcome']['finding']==report['result'] and trial['outcome']['evidence_refs']==[report['evidence_ref']]
    for key,value in old['trials'].items():assert state['trials'][key]==value
    directions=deepcopy(old['directions'])
    for d in directions.values():
        if d['status'] in ['active','proposed','converged_positive']:d['status']='prior_mandate'
    for key,value in directions.items():assert state['directions'][key]==value
    assert len(state['trials'])==len(old['trials'])+1 and len(state['directions'])==len(old['directions'])+1
    assert state['rounds']==old['rounds'] and state['confirmations']==old['confirmations'] and state['exposures']==old['exposures']+[{**trial['window'],'reason':'planned diagnostic','trial_id':TRIAL}]
    expected=deepcopy(l.mandate(old));expected['budget']['trials']+=1;expected['budget']['attempts']+=1;expected['plan_allocation']['engineering']+=1;expected['requirements_ref']=read_json(PREP/'mandate.json')['requirements_ref']
    assert l.mandate(state)==expected and state['versions'][:-1]==old['versions']
    delta={k:state['used'][k]-old['used'][k] for k in old['used']};assert delta['trials']==delta['attempts']==1 and delta['data_calls']==8 and 0<delta['seconds']<=SECONDS
    assert delta['seconds']==report['usage']['seconds'] and delta['storage_bytes']==report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP
    calls=read_json(SOURCE/'capture.json');assert calls['complete'] and calls['calls']==8 and len(calls['sources'])==8
    records=read_json(SOURCE/'inputs/review161/original-review.json')['sources'];old_stats=read_json(SOURCE/'inputs/review161/original-statistics.json')['rows']
    comparisons=[];catalogs=[];all_new=[];raw_cells=0;unique_cells=0
    for i,call in enumerate(calls['sources']):
        folder=SOURCE/'raw'/f'{i:03}';raw=(folder/'response.body').read_bytes();decoded=(folder/'decoded.html').read_bytes().decode('utf-8');inspection=read_json(folder/'inspection.json')
        assert call['status']=='received' and call['returncode']==0 and call['http_status']==200 and call['redirects']==0 and call['url']==pf['pages'][i]['url']
        assert len(raw)==call['bytes'] and file_hash(folder/'response.body')==call['body_ref']['sha256'] and decoded==raw.decode(inspection['encoding'])
        curl=read_json(folder/'curl-stdout.json');assert curl['http_code']==200 and curl['ssl_verify_result']==0 and curl['num_redirects']==0
        if i<4:
            links=[]
            for attrs,body in re.findall(r'<a\b([^>]*)>(.*?)</a\s*>',decoded,re.I|re.S):
                match=re.search(r'\bhref\s*=\s*["\']([^"\']+)["\']',attrs,re.I)
                if match and clean(body)==clean(call['title']):links.append(urljoin(call['url'],unescape(match.group(1))))
            assert links and set(links)=={call['expected_detail_url']}
            route=pf['routes'][i];assert route['catalog_date'] in inspection['visible_text']
            catalogs.append({'period':call['period'],'catalog_url':call['url'],'raw_ref':call['body_ref'],'exact_title':call['title'],'resolved_links':links,'expected_alias':call['expected_detail_url'],'catalog_date':route['catalog_date']})
            continue
        period=call['period'];old_record=next(r for r in records if r['period']==period);assert old_record['publication_clock_gap']
        meta={m['name']:m.get('content','') for m in inspection['metadata'] if 'name' in m}
        assert call['title'] in [h['text'].strip() for h in inspection['headings']]+[meta.get('ArticleTitle','')]
        tables=[]
        for table in re.findall(r'<table\b[^>]*>(.*?)</table\s*>',decoded,re.I|re.S):
            rows=[]
            for row in re.findall(r'<tr\b[^>]*>(.*?)</tr\s*>',table,re.I|re.S):
                values=[clean(c) for c in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]\s*>',row,re.I|re.S)]
                if values:rows.append(values)
            if rows:tables.append(rows)
        assert tables==inspection['regex_tables']==[[[c['text'] for c in row] for row in t] for t in inspection['tables']]
        assert inspection['two_table_parsers_equal'] and inspection['nested_tables']==0
        distinct=[]
        for t in tables:
            if t not in distinct:distinct.append(t)
        assert len(tables)==4 and len(distinct)==2
        raw_count=sum(len(r) for t in tables for r in t);unique_count=sum(len(r) for t in distinct for r in t);raw_cells+=raw_count;unique_cells+=unique_count
        current=[]
        for ti,t in enumerate(distinct):
            for ri,row in enumerate(t):
                if len(row)!=3 or not re.fullmatch(r'[+-]?\d+(?:\.\d+)?',row[1]):continue
                assert re.fullmatch(r'[+-]?\d+(?:\.\d+)?(?:[（(][+-]?\d+(?:\.\d+)?[）)])?',row[2])
                rates=[str(Decimal(v)) for v in re.findall(r'[+-]?\d+(?:\.\d+)?',row[2])]
                current.append({'period':period,'unique_table':ti,'row':ri,'label':row[0],'yuan':str(Decimal(row[1])),'growth_text':row[2],'numeric_rates':rates})
        previous=[r for r in old_stats if r['period']==period];assert len(current)==len(previous)==49
        assert [{k:r[k] for k in ['label','yuan','numeric_rates']} for r in current]==[{k:r[k] for k in ['label','yuan','numeric_rates']} for r in previous]
        text_differences=[]
        old_tables=old_record['unique_table_text'];assert len(old_tables)==len(distinct)
        for ti,(a,b) in enumerate(zip(old_tables,distinct)):
            if a!=b:text_differences.append({'table':ti,'old_table':a,'new_table':b})
        notes=list(dict.fromkeys(inspection['source_notes']['自产自用']));assert notes==old_record['self_consumption_scope_paragraphs']
        dates=inspection['visible_date_strings'];assert len(dates)==1 and re.fullmatch(r'20\d{2}/\d{2}/\d{2} \d{2}:\d{2}',dates[0]);clock=dates[0].replace('/','-')
        composition=old_record['document_composition_date'];assert len(composition)==1
        document_date=composition[0].replace('年','-').replace('月','-').replace('日','');assert clock[:10]==document_date==call['catalog_date']
        own_meta=meta.get('PubDate');assert own_meta is None or own_meta==dates[0]
        headers=(folder/'headers.txt').read_text(encoding='utf-8');http={n:re.findall(r'^'+re.escape(n)+r':\s*(.+)$',headers,re.I|re.M) for n in ['Date','Last-Modified','ETag']}
        comparison={'period':period,'original_date_only_url':old_record['url'],'original_raw_ref':old_record['raw_ref'],'alias_url':call['url'],'alias_raw_ref':call['body_ref'],
            'observed_publication_clock':clock,'visible_dates':dates,'PubDate':own_meta,'document_date':document_date,'URL_date_component':re.findall(r'\d{8}',call['url']),
            'HTTP_versions':http,'capture_started_at':call['started_at'],'capture_finished_at':call['finished_at'],'table_occurrences':4,'unique_tables':2,
            'DOM_cells_verified':raw_count,'unique_cells':unique_count,'numeric_rows_equal':49,'numeric_values_equal':sum(1+len(r['numeric_rates']) for r in current),
            'table_text_differences':text_differences,'self_consumption_scope_equal':True,'strict_first_vintage':False}
        comparisons.append(comparison);all_new.extend(current)
        old_record['supplemental_clock_alias']=comparison
    assert len(comparisons)==4 and raw_cells==1448 and unique_cells==724 and len(all_new)==196
    assert [r['observed_publication_clock'] for r in comparisons]==['2022-04-18 10:00','2022-10-24 09:30','2023-01-17 10:00','2024-04-16 10:00']
    clock_registry=[{'period':r['period'],'primary_original':r['raw_ref'],'primary_url':r['url'],'period_basis':r['period_basis'],
        'publication_clock':r['supplemental_clock_alias']['observed_publication_clock'] if r.get('supplemental_clock_alias') else r['observed_publication_clock'],
        'clock_source':r['supplemental_clock_alias']['alias_raw_ref'] if r.get('supplemental_clock_alias') else r['raw_ref'],
        'first_vintage_qualified':False} for r in records if r['period']!='method']
    assert len(clock_registry)==21 and all(r['publication_clock'] for r in clock_registry)
    assert not any(n.startswith('run/accounts/') for n in source_members) and not report['result']['candidate_designed'] and not report['result']['source_ready_for_development']
    proof={'source_ref':report['evidence_ref'],'preparation_ref':report['preparation_ref'],'discovery_ref':report['discovery_ref'],'source161_ref':report['source161_ref'],'review161_ref':report['review161_ref'],
        'NAS_references_verified':len(references),'unique_NAS_objects':len(objects),'NAS_unique_bytes':sum(objects.values()),'GETs':8,'received_originals':8,'verified_catalogs':4,'verified_report_aliases':4,
        'raw_received_bytes':sum(r['bytes'] for r in calls['sources']),'DOM_cells_verified':raw_cells,'unique_cells':unique_cells,'equal_numeric_rows':196,'equal_numeric_values':416,
        'table_text_differences':sum(len(r['table_text_differences']) for r in comparisons),'all21periods_have_observed_publication_clock':True,'2022Q3_actual_publication_time':'09:30',
        'original_date_only_wrappers_preserved':True,'first_vintage_qualified':False,'full_actual_Base_prepare_completed_for_new_source':False,'candidate_designed':False,'new_accounts':0,'candidate_full_return':None,
        'budget_delta':delta,'old_exposures_preserved':len(old['exposures']),'economic_rounds_and_confirmations_unchanged':True,'browser_temporary_tab_closed':True,
        'browser_export_and_search_wording_departure_preserved':read_json(DISCOVERY/'browser-routes.json'),'next_action':NEXT}
    assert sum(r['numeric_values_equal'] for r in comparisons)==416
    write_json(OUT/'catalog-provenance.json',{'catalogs':catalogs});write_json(OUT/'alias-comparison.json',{'comparisons':comparisons});write_json(OUT/'alias-statistics.json',{'rows':all_new})
    write_json(OUT/'publication-clock-registry.json',{'reports':clock_registry,'semantics':'Observed ownpage-clock evidence only; preserve actualcapture/version clock separately before input preparation.'})
    write_json(OUT/'readback.json',proof);write_json(OUT/'lane-before-audit.json',before);write_json(OUT/'NAS-objects.json',{'references':references,'objects':objects})
    assert l.status()==before
    print(json.dumps({k:v for k,v in proof.items() if k not in ['next_action','browser_export_and_search_wording_departure_preserved']},ensure_ascii=False),flush=True)


def publish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=read_json(OUT/'lane-before-audit.json');assert l.status()==before
    proof=read_json(OUT/'readback.json')
    for name in PROJECT:
        data=(ROOT/name).read_bytes();text=data.decode('utf-8-sig');assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'):ast.parse(text)
        p=OUT/'project'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    bundle=s.freeze_tree(OUT)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (OUT/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    body={'category':'administrative_source_review','source_ref':proof['source_ref'],'review_ref':bundle,'readback':proof,'next_action':NEXT}
    revision=s.seed('history_review',KEY,body);assert s.get('history_review',KEY)==(body,revision)
    explanation='Fourcatalog/detailpairs verified;416numericvalues equalSource161 originals andall21periods nowhaveownpublicationclock. 2022Q3is09:30. FullactualBaseinputprepare andfirstvintage remainunqualified;noA215design.'
    reflection=deepcopy(before['state']['trials'][TRIAL]['reflection']);reflection.update(trial_id=TRIAL,pending=False,observed=explanation,explanation=explanation,next_action=NEXT,
        learning_refs=[bundle,proof['source161_ref']],independent_source_readback=ref(OUT/'readback.json'))
    l.reflect(reflection);reflected=l.status();a=deepcopy(before['state']);b=deepcopy(reflected['state'])
    assert b['trials'][TRIAL]['reflections'][:-1]==a['trials'][TRIAL].get('reflections',[]) and b['trials'][TRIAL]['reflections'][-1]==reflection
    for x in [a,b]:
        x['trials'][TRIAL].pop('reflection',None);x['trials'][TRIAL].pop('reflections',None);x.pop('next_action',None);x.pop('next_reason',None)
    assert a==b
    l.decide({'mode':'waiting_data','reason':explanation,'next_action':NEXT,'resume_condition':'Bounded fullactualhousehold field/version/clock and565market inputpreparation beforeA215;reusealloriginalsandclockaliases.',
        'history_review':{'kind':'history_review','key':KEY,'revision':revision},'evidence_refs':[bundle,proof['source_ref']]})
    after=l.status();a=deepcopy(reflected['state']);b=deepcopy(after['state'])
    for x in [a,b]:
        for key in ['mode','next_action','next_reason','resume_condition','notifications']:x.pop(key,None)
    assert a==b
    report={'source_ref':proof['source_ref'],'review_ref':bundle,'discovery_ref':proof['discovery_ref'],'source161_ref':proof['source161_ref'],'central_body':body,
        'history_review_key':KEY,'history_review_revision':revision,'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)}
    write_json(ROOT/REPORT,report);obj=s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256']}),flush=True)


def post():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);report=read_json(ROOT/REPORT)
    assert l.status()['sha256']==report['ledger_sha256'] and s.get('history_review',KEY)==(report['central_body'],report['history_review_revision'])
    assert not git('status','--porcelain') and git('rev-parse','HEAD^')==PARENT
    assert set(git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines())==set(PROJECT+[REPORT])
    members=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==members['project/'+name]['sha256']
    h=l.handoff(compact=True);assert h['next_round']==215 and h['lease'] is None and not h['pending_trials']
    assert not POST.exists();POST.mkdir();obj=s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    proof={'git_head':git('rev-parse','HEAD'),'parent':PARENT,'ledger_sha256':report['ledger_sha256'],'git_clean':True,'project_hashes_match':True,'report_ref':obj,'handoff':h}
    write_json(POST/'validation.json',proof);bundle=s.freeze_tree(POST)
    print(json.dumps({'post_ref':bundle,'git_head':proof['git_head'],'ledger_sha256':report['ledger_sha256']}),flush=True)


if __name__=='__main__':{'audit':audit,'publish':publish,'post':post}[sys.argv[1]]()
