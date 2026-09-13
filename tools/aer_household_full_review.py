"""Independent NAS, raw table, report-period and publication audit for Source161."""
from copy import deepcopy
from decimal import Decimal
from html import unescape
from pathlib import Path
import ast, json, re, subprocess, sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_household_full_source import ROOT, OUT as SOURCE, PREP, DISCOVERY, TRIAL, PARENT, CAP, SECONDS, EXTRA_STORAGE, ref
from aer_household_full_recovery import RECOVERY, AFTER_REVISE

OUT=ROOT/'artifacts/aer-household-full-review-v1';POST=ROOT/'artifacts/aer-household-full-post-v1'
REPORT='reports/aer-household-full-review.json';KEY='adaptive_etf_rotation/household-full-source-161'
PROJECT=['tools/aer_household_full_discovery.py','tools/aer_household_full_source.py','tools/aer_household_full_recovery.py','tools/aer_household_full_review.py',
    'docs/adaptive-etf-household-full-source.md','reports/aer-household-full-source.json','reports/aer-household-full-review.md','docs/agent-handoff.md','docs/development-plan.md']
NEXT=('Source161 completed18normalTLSGETs andSource160fouroriginalreuse;all21householdreportperiods2021Q1-2026Q1plusmethodpagearepresent. '
    'Independentrawtableaudit preservesannualself-consumption scope, surveyweights, roundingandduplicate/footer tables. '
    'Fourdisclosure originals(2022Q1,2022Q3,2022annual,2024Q1)contain only成文日期 andnoPubDate/visiblehour; thisisdocumentdate,notcertifiedreleaseclock. '
    'Beforeanyinputadmission, useboundedexactofficialsame-reportaliasdiscovery andcaptureforthese four actualclockgaps; do not repeatall18successfulGETs orimpute10:00. '
    'OtherpageclockdifferencesincludingmigratedURLs,2023H1URLJuly15vsownJuly17,2023annualURLJan16vsownJan17andmethodURLJan21vsownJan22remainrecorded. '
    'Afterclockproof andfields arecomplete, freezeactualinput contract andrestoreall565marketmembers,44carriers/1222formationdates/53768Basecellswith9verifiedpermissions<=8000beforeA215design. '
    'Q4identifiermeansannualwithselfconsumption,otherperiodsareYTDwithoutit; noannualminusQ3derivedquarter, householdMPC,retailorETFprofit substitution. Currentoriginals donotproveimmutablefirstvintage. '
    'Retain160/161preparatoryfailures,H65externalgaps,H60closedmechanisms,A200/A213/A214failures andall161plan/160attemptcharges,137engineering/24researchallocation,oldexposuresandmax2futureconfirmations each>=252unoccurredtradingdays. '
    'NoA215formula/accounts/returns/power yet; noqualifiedreplacement. Samegloballedgeronly.')


def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()
def textcell(markup):return re.sub(r'\s+','',unescape(re.sub(r'<[^>]*>','',markup)))


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();report=read_json(ROOT/'reports/aer-household-full-source.json')
    assert before['sha256']==report['handoff']['ledger_sha256'] and before['state']['lease'] is None and not l.handoff(compact=True)['pending_trials']
    assert git('rev-parse','HEAD')==PARENT and not OUT.exists();OUT.mkdir()
    objects={};references=[]
    def bundle(folder,obj):
        manifest=read_json(s.resolve(obj['sha256']))['files']
        for name,item in manifest.items():
            p=s.resolve(item['sha256']);assert file_hash(p)==item['sha256'] and (folder/name).read_bytes()==p.read_bytes()
            if 'byte_size' in item:assert p.stat().st_size==item['byte_size']
            references.append(item);objects[item['sha256']]=p.stat().st_size
        return manifest
    source_members=bundle(SOURCE,report['evidence_ref']);bundle(PREP,report['preparation_ref']);bundle(RECOVERY,report['recovery_ref']);bundle(DISCOVERY,report['discovery_ref'])
    old_members=bundle(ROOT/'artifacts/aer-household-survey-source-v1',report['source160_ref'])
    pf=read_json(PREP/'preflight.json')
    for name,obj in pf['code_refs'].items():assert file_hash(ROOT/name)==obj['sha256']
    for name,digest in pf['tracked_source_hashes'].items():assert file_hash(ROOT/name)==digest
    assert file_hash(ROOT/'tools/aer_household_full_recovery.py')==file_hash(RECOVERY/'aer_household_full_recovery.py')
    old=read_json(PREP/'lane-before.json')['state'];state=before['state'];trial=state['trials'][TRIAL]
    assert trial['status']=='completed' and trial['outcome']['finding']==report['result'] and trial['outcome']['evidence_refs']==[report['evidence_ref']]
    for key,value in old['trials'].items():assert state['trials'][key]==value
    expected_directions=deepcopy(old['directions'])
    for d in expected_directions.values():
        if d['status'] in ['active','proposed','converged_positive']:d['status']='prior_mandate'
    for key,value in expected_directions.items():assert state['directions'][key]==value
    assert len(state['trials'])==len(old['trials'])+1 and len(state['directions'])==len(old['directions'])+1
    assert state['rounds']==old['rounds'] and state['confirmations']==old['confirmations']
    assert state['exposures']==old['exposures']+[{**trial['window'],'reason':'planned diagnostic','trial_id':TRIAL}]
    expected=deepcopy(l.mandate(old));expected['budget']['trials']+=1;expected['budget']['attempts']+=1;expected['plan_allocation']['engineering']+=1;expected['budget']['storage_bytes']+=EXTRA_STORAGE;expected['requirements_ref']=read_json(PREP/'mandate.json')['requirements_ref']
    assert l.mandate(state)==expected and state['versions'][:-1]==old['versions']
    delta={k:state['used'][k]-old['used'][k] for k in old['used']}
    assert delta['trials']==delta['attempts']==1 and delta['data_calls']==18 and 0<delta['seconds']<=SECONDS
    assert delta['seconds']==report['usage']['seconds'] and delta['storage_bytes']==report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP
    failure=read_json(RECOVERY/'failure-and-recovery.json');assert failure['ledger_after_sole_revision']==AFTER_REVISE and failure['no_new_trial_attempt_or_GET_before_recovery']
    assert failure['failed_code_ref']['sha256']==file_hash(PREP/'code/tools/aer_household_full_source.py')
    recovery_state=read_json(RECOVERY/'lane-after-revise.json');assert recovery_state['sha256']==AFTER_REVISE and TRIAL not in recovery_state['state']['trials']
    assert recovery_state['state']['used']==old['used'] and state['versions']==recovery_state['state']['versions']
    for member in read_json(SOURCE/'reused/provenance.json')['members']:
        assert member['original_ref']==old_members[member['name']] and file_hash(SOURCE/'reused/source160'/member['name'])==member['original_ref']['sha256']
    calls=read_json(SOURCE/'capture.json');assert calls['complete'] and calls['calls']==18 and len(calls['sources'])==18
    originals=read_json(SOURCE/'reused/source160/capture.json')['sources'];assert len(originals)==4
    pages=[(SOURCE/'raw'/f'{i:03}',r,r['period']) for i,r in enumerate(calls['sources'])]
    pages += [(SOURCE/'reused/source160/raw'/f'{i:03}',r,['2021Q1','2021Q4','2026Q1','method'][i]) for i,r in enumerate(originals)]
    assert sorted(p for _,_,p in pages if p!='method')==[f'{y}Q{q}' for y in range(2021,2027) for q in range(1,5) if y<2026 or q==1]
    records=[];statistics=[];equations=[];raw_cells=0;unique_cells=0;numeric_tokens=0
    income=['工资性收入','经营净收入','财产净收入','转移净收入'];consumption=['食品烟酒','衣着','居住','生活用品及服务','交通通信','教育文化娱乐','医疗保健','其他用品及服务']
    for folder,call,period in pages:
        raw=(folder/'response.body').read_bytes();decoded=(folder/'decoded.html').read_bytes().decode('utf-8');inspection=read_json(folder/'inspection.json')
        assert call['status']=='received' and call['http_status']==200 and call['returncode']==0 and call['redirects']==0
        assert file_hash(folder/'response.body')==call['body_ref']['sha256'] and len(raw)==call['bytes'] and decoded==raw.decode(inspection['encoding'])
        curl=read_json(folder/'curl-stdout.json');assert curl['http_code']==200 and curl['num_redirects']==0 and curl['ssl_verify_result']==0
        meta={m['name']:m.get('content','') for m in inspection['metadata'] if 'name' in m}
        assert call['title'] in [h['text'].strip() for h in inspection['headings']]+[meta.get('ArticleTitle','')]
        tables=[]
        for table in re.findall(r'<table\b[^>]*>(.*?)</table\s*>',decoded,re.I|re.S):
            rows=[]
            for row in re.findall(r'<tr\b[^>]*>(.*?)</tr\s*>',table,re.I|re.S):
                cells=[textcell(c) for c in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]\s*>',row,re.I|re.S)]
                if cells:rows.append(cells)
            if rows:tables.append(rows)
        assert tables==inspection['regex_tables']==[[[c['text'] for c in row] for row in t] for t in inspection['tables']]
        assert inspection['two_table_parsers_equal'] and inspection['nested_tables']==0
        distinct=[];copies=[]
        for j,t in enumerate(tables):
            if t not in distinct:distinct.append(t)
            copies.append({'original_index':j,'unique_index':distinct.index(t)})
        raw_count=sum(len(r) for t in tables for r in t);unique_count=sum(len(r) for t in distinct for r in t)
        assert raw_count==inspection['cell_count'];raw_cells+=raw_count;unique_cells+=unique_count
        groups={};current=None;numeric_rows=0;statistical_tables=[];nonstatistical_tables=[]
        for ti,t in enumerate(distinct):
            count=0
            for ri,row in enumerate(t):
                if len(row)!=3 or not re.fullmatch(r'[+-]?\d+(?:\.\d+)?',row[1]):continue
                assert re.fullmatch(r'[+-]?\d+(?:\.\d+)?(?:[（(][+-]?\d+(?:\.\d+)?[）)])?',row[2]),(period,row)
                value=Decimal(row[1]);rates=[Decimal(v) for v in re.findall(r'[+-]?\d+(?:\.\d+)?',row[2])]
                numeric_tokens+=1+len(rates);numeric_rows+=1;count+=1;assert all(v.is_finite() for v in [value]+rates)
                statistics.append({'period':period,'unique_table':ti,'row':ri,'label':row[0],'yuan':str(value),'growth_text':row[2],'numeric_rates':[str(v) for v in rates]})
                label=re.sub(r'^[（(][一二三四五六七八九十]+[）)]','',row[0])
                for population in ['全国','城镇','农村']:
                    for measure in ['可支配收入','消费支出']:
                        if label==population+'居民人均'+measure:
                            current=population+':'+measure;assert current not in groups;groups[current]={'total':value,'components':{}}
                if current and label in (income if current.endswith('可支配收入') else consumption):
                    assert label not in groups[current]['components'];groups[current]['components'][label]=value
            (statistical_tables if count else nonstatistical_tables).append(ti)
        if period!='method':
            assert numeric_rows==49 and len(statistical_tables)==2 and len(groups)==6,(period,numeric_rows,statistical_tables)
            assert len(nonstatistical_tables)==(1 if period=='2025Q2' else 0)
            if nonstatistical_tables:assert '版权所有：国家统计局' in str(distinct[nonstatistical_tables[0]])
            for group,data in groups.items():
                required=income if group.endswith('可支配收入') else consumption;assert set(data['components'])==set(required)
                residual=sum(data['components'].values())-data['total'];bound=Decimal(len(required)+1)/2;assert abs(residual)<=bound,(period,group,residual)
                equations.append({'period':period,'population_measure':group,'reported_yuan':str(data['total']),'sum_components_yuan':str(sum(data['components'].values())),
                    'residual_yuan':str(residual),'rounding_bound_yuan':str(bound),'within_rounding':True})
        notes=list(dict.fromkeys(inspection['source_notes']['自产自用']))
        if period!='method':assert notes==['季度收支数据中未包括居民自产自用部分的收入和消费，年度收支数据包括。']
        visible=inspection['visible_date_strings'];publication=meta.get('PubDate')
        composition=re.findall(r'成文日期\s*(20\d{2}年\d{2}月\d{2}日)',inspection['visible_text'])
        normalized=[re.sub(r'\s+',' ',x).replace('/','-') for x in visible];normalized_meta=publication.replace('/','-') if publication else None
        if normalized_meta and normalized:assert normalized_meta in normalized
        clock=(normalized_meta or (normalized[0] if len(normalized)==1 else None))
        if period!='method':assert clock or len(composition)==1
        if clock:assert re.fullmatch(r'20\d{2}-\d{2}-\d{2} \d{2}:\d{2}(?::\d{2})?',clock)
        headers=(folder/'headers.txt').read_text(encoding='utf-8')
        http={n:re.findall(r'^'+re.escape(n)+r':\s*(.+)$',headers,re.I|re.M) for n in ['Date','Last-Modified','ETag']}
        records.append({'period':period,'url':call['url'],'title':call['title'],'raw_ref':call['body_ref'],'raw_bytes':len(raw),
            'table_occurrences':len(tables),'unique_tables':len(distinct),'statistical_table_indices':statistical_tables,'nonstatistical_table_indices':nonstatistical_tables,
            'raw_cells':raw_count,'unique_cells':unique_count,'table_copies':copies,'unique_table_text':distinct,'numeric_rows':numeric_rows,
            'visible_dates':visible,'PubDate':publication,'document_composition_date':composition,'observed_publication_clock':clock,
            'publication_clock_gap':clock is None,'date_only_is_not_release_timestamp':clock is None,'URL_date_component':re.findall(r'\d{8}',call['url']),
            'HTTP_versions':http,'capture_started_at':call['started_at'],'capture_finished_at':call['finished_at'],
            'period_basis':'method' if period=='method' else ('annual_with_self_consumption' if period[-1]=='4' else 'YTD_without_self_consumption'),
            'self_consumption_scope_paragraphs':notes,'sample_paragraphs':list(dict.fromkeys(inspection['source_notes']['抽样'])),
            'income_definition':list(dict.fromkeys(inspection['source_notes']['实物'])),'strict_first_vintage':False})
    records.sort(key=lambda x:x['period']);gaps=[r['period'] for r in records if r['publication_clock_gap']]
    assert gaps==['2022Q1','2022Q3','2022Q4','2024Q1'] and len(statistics)==1029 and numeric_tokens==2184 and len(equations)==126
    assert sum(r['numeric_rows']>0 for r in records)==21 and report['result']['report_periods_captured']==21
    assert not any(n.startswith('run/accounts/') for n in source_members) and not report['result']['source_ready_for_development'] and not report['result']['candidate_designed']
    proof={'source_ref':report['evidence_ref'],'preparation_ref':report['preparation_ref'],'recovery_ref':report['recovery_ref'],'discovery_ref':report['discovery_ref'],'source160_ref':report['source160_ref'],
        'NAS_references_verified':len(references),'unique_NAS_objects':len(objects),'NAS_unique_bytes':sum(objects.values()),'new_GETs':18,'new_originals':18,'reused_originals':4,
        'report_periods_received':21,'method_pages':1,'raw_original_bytes':sum(r['raw_bytes'] for r in records),'raw_new_bytes':sum(r['bytes'] for r in calls['sources']),
        'DOM_table_occurrences':sum(r['table_occurrences'] for r in records),'unique_tables_within_pages':sum(r['unique_tables'] for r in records),
        'statistical_tables':sum(len(r['statistical_table_indices']) for r in records),'nonstatistical_tables':sum(len(r['nonstatistical_table_indices']) for r in records),
        'DOM_cells_verified':raw_cells,'unique_cells_within_pages':unique_cells,'numeric_rows':len(statistics),'numeric_values':numeric_tokens,'component_equations':len(equations),
        'nonzero_rounding_residuals':sum(Decimal(e['residual_yuan'])!=0 for e in equations),'maximum_abs_rounding_residual_yuan':str(max(abs(Decimal(e['residual_yuan'])) for e in equations)),
        'quarter_annual_self_consumption_boundary_verified_in_reports':21,'exact_publication_clock_report_periods':17,'document_date_only_periods':gaps,
        'first_vintage_qualified':False,'full_actual_Base_prepare_completed_for_new_source':False,'new_accounts':0,'candidate_designed':False,'candidate_full_return':None,
        'budget_delta':delta,'one_mandate_revision_only':True,'administrative_recovery_preserved':failure,'original_exposures_preserved':len(old['exposures']),
        'source_planned_exposure_added':state['exposures'][-1],'economic_rounds_and_confirmations_unchanged':True,'temporary_test_directory_created':False,'next_action':NEXT}
    write_json(OUT/'original-review.json',{'sources':records});write_json(OUT/'original-statistics.json',{'rows':statistics});write_json(OUT/'component-equations.json',{'rows':equations})
    write_json(OUT/'readback.json',proof);write_json(OUT/'lane-before-audit.json',before);write_json(OUT/'NAS-objects.json',{'references':references,'objects':objects})
    assert l.status()==before
    print(json.dumps({k:v for k,v in proof.items() if k not in ['next_action','administrative_recovery_preserved']},ensure_ascii=False),flush=True)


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
    explanation='All21periodoriginals+methodpage verified;1029numericrows/2184values/126roundingchecks. Fouroriginals haveonlydocumentcompositiondateandnoreleaseclock. FullactualBaseinputprepare andfirstvintage remain unqualified;noA215design.'
    reflection=deepcopy(before['state']['trials'][TRIAL]['reflection']);reflection.update(trial_id=TRIAL,pending=False,observed=explanation,explanation=explanation,next_action=NEXT,
        learning_refs=[bundle,proof['source160_ref']],independent_source_readback=ref(OUT/'readback.json'))
    l.reflect(reflection);reflected=l.status();a=deepcopy(before['state']);b=deepcopy(reflected['state'])
    assert b['trials'][TRIAL]['reflections'][:-1]==a['trials'][TRIAL].get('reflections',[]) and b['trials'][TRIAL]['reflections'][-1]==reflection
    for x in [a,b]:
        x['trials'][TRIAL].pop('reflection',None);x['trials'][TRIAL].pop('reflections',None);x.pop('next_action',None);x.pop('next_reason',None)
    assert a==b
    l.decide({'mode':'waiting_data','reason':explanation,'next_action':NEXT,'resume_condition':'Bounded exactsame-report officialalias discovery forfourdocument-date-only originals;then actualcompleteinput preparation beforeA215.',
        'history_review':{'kind':'history_review','key':KEY,'revision':revision},'evidence_refs':[bundle,proof['source_ref']]})
    after=l.status();a=deepcopy(reflected['state']);b=deepcopy(after['state'])
    for x in [a,b]:
        for key in ['mode','next_action','next_reason','resume_condition','notifications']:x.pop(key,None)
    assert a==b
    report={'source_ref':proof['source_ref'],'review_ref':bundle,'discovery_ref':proof['discovery_ref'],'source160_ref':proof['source160_ref'],'central_body':body,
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
