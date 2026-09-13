"""Independent raw-table, period/clock and ledger audit for Source160."""
from copy import deepcopy
from decimal import Decimal
from html import unescape
from pathlib import Path
import ast, json, re, subprocess, sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_household_survey_source import ROOT, OUT as SOURCE, PREP, HISTORY, TRIAL, PARENT, CAP, SECONDS, ref

OUT=ROOT/'artifacts/aer-household-survey-review-v1'; POST=ROOT/'artifacts/aer-household-survey-post-v1'
REPORT='reports/aer-household-survey-review.json'; KEY='adaptive_etf_rotation/household-survey-source-160'
PROJECT=['tools/aer_household_survey_source.py','tools/aer_household_survey_review.py','docs/adaptive-etf-household-survey-source.md',
    'reports/aer-household-survey-source.json','reports/aer-household-survey-review.md','docs/agent-handoff.md','docs/development-plan.md']
NEXT=('Source160 capturedallfourfixedNBSoriginals with913DOMtablecells andduplicatepagecopies preserved. Use theseactualbytes to freeze a complete2021Q1-2026Q1 originalreport source continuation, '
    'retainingnational/urban/ruralincome/expenditure, income sources, spending categories, nominal/real growth andoriginalYTD/annualbasis separately. '
    'Three of21period originals arecaptured (2021Q1,2021annual,2026Q1);18periods remain. H65observed2021H1/Q3links canbeused; obtainotherexactofficialroutes throughboundeddiscoverybeforeGET. Reuseallfour160originals, includingmethodpage. '
    'Allthree reports explicitlyexclude self-produced/self-consumed items fromquarterlydata andinclude them inannualdata; do not deriveQ4 byannualminusYTD orsilently treatannualandquarterlylevelsascomparable. '
    'Ownpageclocks differfrom migratedURLdates;2026Q1wrapperexposesPubDatewithout visibledate,methodpage ispublished2025-01-22despiteURL2025-01-21. Keepmetadata,visible,URL,HTTP/captureclocks separate; nofirstvintageclaim. '
    'Surveyweights, householdsample scope, urbanmigration androundinglimitinterpretation; meansdonotidentify marginalpropensity orETFconstituentprofit. '
    'Do not designA215 untilallrequiredfields,periods,versions andthecomplete565market/44carrier1222dateactualBase prepare pass. '
    'KeepA200/A213/A214,H60andH65failures,gaps,160plan/159attemptcharges,136engineering/24researchallocation, allhistoricalexposure andmax2futureconfirmations each>=252unoccurredtradingdays. '
    'Samegloballedgeronly,boundednewsourceplan,no sourcequota countedaseconomicresearch,noretuningolddefinitions. Noqualifiedreplacement.')


def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()
def textcell(markup):return re.sub(r'\s+','',unescape(re.sub(r'<[^>]*>','',markup)))


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status(); report=read_json(ROOT/'reports/aer-household-survey-source.json')
    assert before['sha256']==report['handoff']['ledger_sha256'] and before['state']['lease'] is None and not l.handoff(compact=True)['pending_trials']
    assert git('rev-parse','HEAD')==PARENT
    assert {p.name for p in OUT.iterdir()}=={'audit-before-round-registration-fix.py','registration-inspection-failure.json'}
    failed=read_json(OUT/'registration-inspection-failure.json')
    assert file_hash(OUT/'audit-before-round-registration-fix.py')==failed['code_sha256'] and before['sha256']==failed['ledger_sha256']
    objects={};references=[]
    def check(folder,obj):
        path=s.resolve(obj['sha256']);assert file_hash(path)==obj['sha256']
        if 'byte_size' in obj:assert path.stat().st_size==obj['byte_size']
        assert folder.read_bytes()==path.read_bytes();references.append(obj);objects[obj['sha256']]=path.stat().st_size
    def bundle(folder,obj):
        manifest=read_json(s.resolve(obj['sha256']))['files']
        for name,member in manifest.items():check(folder/name,member)
        return manifest
    source_members=bundle(SOURCE,report['evidence_ref']);bundle(PREP,report['preparation_ref']);bundle(HISTORY,report['history_ref'])
    pf=read_json(PREP/'preflight.json')
    for name,obj in pf['code_refs'].items():assert file_hash(ROOT/name)==obj['sha256']
    for name,digest in pf['tracked_source_hashes'].items():assert file_hash(ROOT/name)==digest
    old=read_json(PREP/'lane-before.json')['state'];state=before['state'];trial=state['trials'][TRIAL]
    assert trial['status']=='completed' and trial['outcome']['finding']==report['result'] and trial['outcome']['evidence_refs']==[report['evidence_ref']]
    for key,value in old['trials'].items():assert state['trials'][key]==value
    for key,value in old['directions'].items():assert state['directions'][key]==value
    assert len(state['trials'])==len(old['trials'])+1 and state['rounds']==old['rounds'] and state['confirmations']==old['confirmations']
    assert state['exposures']==old['exposures']+[{**trial['window'],'reason':'planned diagnostic','trial_id':TRIAL}]
    expected=deepcopy(l.mandate(old));expected['budget']['trials']+=1;expected['budget']['attempts']+=1;expected['plan_allocation']['engineering']+=1;expected['requirements_ref']=read_json(PREP/'mandate.json')['requirements_ref']
    assert l.mandate(state)==expected and state['versions'][:-1]==old['versions']
    delta={k:state['used'][k]-old['used'][k] for k in old['used']}
    assert delta['trials']==delta['attempts']==1 and delta['data_calls']==4 and 0<delta['seconds']<=SECONDS
    assert delta['seconds']==report['usage']['seconds'] and delta['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())==report['usage']['storage_bytes']<=CAP
    calls=read_json(SOURCE/'capture.json');assert calls['complete'] and calls['calls']==4 and len(calls['sources'])==4
    records=[];statistics=[];equations=[];raw_cells=0;unique_cells=0;numeric_tokens=0
    income=['工资性收入','经营净收入','财产净收入','转移净收入']
    consumption=['食品烟酒','衣着','居住','生活用品及服务','交通通信','教育文化娱乐','医疗保健','其他用品及服务']
    for i,(call,page) in enumerate(zip(calls['sources'],pf['pages'])):
        folder=SOURCE/'raw'/f'{i:03}';raw=(folder/'response.body').read_bytes();decoded=(folder/'decoded.html').read_bytes().decode('utf-8');inspection=read_json(folder/'inspection.json')
        assert call['url']==page['url'] and call['status']=='received' and call['http_status']==200 and call['returncode']==0 and call['redirects']==0
        assert file_hash(folder/'response.body')==call['body_ref']['sha256'] and len(raw)==call['bytes']
        assert decoded==raw.decode(inspection['encoding'])
        curl=read_json(folder/'curl-stdout.json');assert curl['http_code']==200 and curl['num_redirects']==0 and curl['ssl_verify_result']==0
        meta={m['name']:m.get('content','') for m in inspection['metadata'] if 'name' in m}
        titles=[h['text'] for h in inspection['headings'] if h['tag']=='h1']+[meta.get('ArticleTitle','')]
        assert page['title'] in titles
        # Independent text-cell extraction from original decoded bytes; no provider/table helper is called.
        tables=[]
        for table in re.findall(r'<table\b[^>]*>(.*?)</table\s*>',decoded,re.I|re.S):
            rows=[]
            for row in re.findall(r'<tr\b[^>]*>(.*?)</tr\s*>',table,re.I|re.S):
                values=[textcell(cell) for cell in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]\s*>',row,re.I|re.S)]
                if values:rows.append(values)
            if rows:tables.append(rows)
        assert tables==inspection['regex_tables']==[[[c['text'] for c in row] for row in t] for t in inspection['tables']]
        assert inspection['two_table_parsers_equal'] and inspection['nested_tables']==0
        distinct=[];copies=[]
        for j,t in enumerate(tables):
            if t not in distinct:distinct.append(t)
            copies.append({'original_index':j,'unique_index':distinct.index(t)})
        raw_count=sum(len(row) for t in tables for row in t);unique_count=sum(len(row) for t in distinct for row in t)
        assert raw_count==inspection['cell_count'];raw_cells+=raw_count;unique_cells+=unique_count
        groups={};current=None
        for ti,t in enumerate(distinct):
            for ri,row in enumerate(t):
                if len(row)!=3 or not re.fullmatch(r'[+-]?\d+(?:\.\d+)?',row[1]):continue
                assert re.fullmatch(r'[+-]?\d+(?:\.\d+)?(?:[（(][+-]?\d+(?:\.\d+)?[）)])?',row[2])
                value=Decimal(row[1]);rates=[Decimal(v) for v in re.findall(r'[+-]?\d+(?:\.\d+)?',row[2])]
                numeric_tokens+=1+len(rates);assert all(v.is_finite() for v in [value]+rates)
                statistics.append({'source_index':i,'unique_table':ti,'row':ri,'label':row[0],'yuan':str(value),'growth_text':row[2],'numeric_rates':[str(v) for v in rates]})
                label=re.sub(r'^[（(][一二三四五六七八九十]+[）)]','',row[0])
                for population in ['全国','城镇','农村']:
                    for measure in ['可支配收入','消费支出']:
                        if label==population+'居民人均'+measure:
                            current=population+':'+measure;groups[current]={'total':value,'components':{}}
                if current and label in (income if current.endswith('可支配收入') else consumption):groups[current]['components'][label]=value
        if i<3:
            assert len(distinct)==2 and len(groups)==6
            for group,data in groups.items():
                required=income if group.endswith('可支配收入') else consumption
                assert set(data['components'])==set(required)
                residual=sum(data['components'].values())-data['total'];bound=Decimal(len(required)+1)/2
                assert abs(residual)<=bound
                equations.append({'source_index':i,'population_measure':group,'reported_yuan':str(data['total']),
                    'sum_components_yuan':str(sum(data['components'].values())),'residual_yuan':str(residual),'rounding_bound_yuan':str(bound),'within_rounding':True})
        notes=list(dict.fromkeys(inspection['source_notes']['自产自用']))
        if i<3:assert notes==['季度收支数据中未包括居民自产自用部分的收入和消费，年度收支数据包括。']
        own_visible=inspection['visible_date_strings'];own_meta=meta.get('PubDate')
        if own_meta and own_visible:assert own_meta in own_visible
        assert own_visible or own_meta
        headers=(folder/'headers.txt').read_text(encoding='utf-8')
        http={name:re.findall(r'^'+re.escape(name)+r':\s*(.+)$',headers,re.I|re.M) for name in ['Date','Last-Modified','ETag']}
        records.append({'source_index':i,'role':page['role'],'url':page['url'],'title':page['title'],'raw_bytes':len(raw),
            'table_occurrences':len(tables),'unique_tables':len(distinct),'raw_cells':raw_count,'unique_cells':unique_count,'table_copies':copies,
            'unique_table_text':distinct,'visible_dates':own_visible,'PubDate':own_meta,'URL_date_component':re.findall(r'\d{8}',page['url']),
            'HTTP_versions':http,'capture_started_at':call['started_at'],'capture_finished_at':call['finished_at'],
            'self_consumption_scope_paragraphs':notes,'sample_paragraphs':list(dict.fromkeys(inspection['source_notes']['抽样'])),
            'income_definition':list(dict.fromkeys(inspection['source_notes']['实物'])),'strict_first_vintage':False})
    assert raw_cells==913 and unique_cells==547 and len(equations)==18
    assert records[0]['visible_dates']==['2021/04/16 10:00'] and records[1]['visible_dates']==['2022/01/17 10:00']
    assert records[2]['visible_dates']==[] and records[2]['PubDate']=='2026/04/16 10:00'
    assert records[3]['visible_dates']==['2025/01/22 10:00'] and records[3]['PubDate']=='2025/01/22 10:00'
    assert '20250121' in records[3]['URL_date_component']
    method=read_json(SOURCE/'raw/003/inspection.json')
    assert any('5年' in p and '轮换' in p for p in method['source_notes']['抽样'])
    assert any('95％' in p and '1％' in p for p in method['source_notes']['抽样'])
    assert any('1800' in p for p in records[0]['sample_paragraphs']) and any('近2000' in p for p in records[2]['sample_paragraphs'])
    assert report['result']['received_originals']==4 and not report['result']['source_ready_for_development'] and not report['result']['candidate_designed']
    assert not any(name.startswith('run/accounts/') for name in source_members)
    proof={'source_ref':report['evidence_ref'],'preparation_ref':report['preparation_ref'],'history_ref':report['history_ref'],
        'NAS_references_verified':len(references),'unique_NAS_objects':len(objects),'NAS_unique_bytes':sum(objects.values()),
        'requested_originals':4,'received_originals':4,'raw_received_bytes':sum(c['bytes'] for c in calls['sources']),
        'DOM_table_occurrences':10,'unique_tables_within_pages':6,'DOM_cells_verified':raw_cells,'unique_cells_within_pages':unique_cells,
        'numeric_rows':len(statistics),'numeric_values':numeric_tokens,'component_equations':len(equations),
        'nonzero_rounding_residuals':sum(Decimal(e['residual_yuan'])!=0 for e in equations),'maximum_abs_rounding_residual_yuan':str(max(abs(Decimal(e['residual_yuan'])) for e in equations)),
        'quarter_annual_self_consumption_boundary_verified_in_three_originals':True,'report_periods_received':['2021Q1','2021Y','2026Q1'],
        'required2021Q1_2026Q1_periods':21,'remaining_periods':18,'methods_page_URL_date_differs_from_publication':True,
        'source2026Q1_clock_is_metadata_only':True,'first_vintage_qualified':False,'full_actual_Base_prepare_completed_for_new_source':False,
        'new_accounts':0,'candidate_designed':False,'candidate_full_return':None,'budget_delta':delta,'old_trials_preserved':len(old['trials']),
        'dependency_probe_preserved':pf['dependency_probe'],'registration_assertion_failure_preserved':True,
        'original_exposures_preserved':len(old['exposures']),'source_planned_exposure_added':state['exposures'][-1],
        'economic_rounds_and_confirmations_unchanged':True,'temporary_test_directory_created':False,'next_action':NEXT}
    write_json(OUT/'original-review.json',{'sources':records});write_json(OUT/'original-statistics.json',{'rows':statistics});write_json(OUT/'component-equations.json',{'rows':equations})
    write_json(OUT/'readback.json',proof);write_json(OUT/'lane-before-audit.json',before);write_json(OUT/'NAS-objects.json',{'references':references,'objects':objects})
    assert l.status()==before
    print(json.dumps({k:v for k,v in proof.items() if k not in ['next_action','dependency_probe_preserved']},ensure_ascii=False),flush=True)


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
    explanation='All4NBSoriginals verified;913DOMcells/547unique-pagecells and18component equationschecked. Quarterly/annualself-consumption scope differs; only3of21reports,metadata/URLclockdifferencesandno fullactualinputprepare. Source remainsunqualified forA215.'
    reflection=deepcopy(before['state']['trials'][TRIAL]['reflection'])
    reflection.update(trial_id=TRIAL,pending=False,observed=explanation,explanation=explanation,next_action=NEXT,
        learning_refs=[bundle,proof['history_ref']],independent_source_readback=ref(OUT/'readback.json'))
    l.reflect(reflection);reflected=l.status();a=deepcopy(before['state']);b=deepcopy(reflected['state'])
    assert b['trials'][TRIAL]['reflections'][:-1]==a['trials'][TRIAL].get('reflections',[]) and b['trials'][TRIAL]['reflections'][-1]==reflection
    for x in [a,b]:
        x['trials'][TRIAL].pop('reflection',None);x['trials'][TRIAL].pop('reflections',None);x.pop('next_action',None);x.pop('next_reason',None)
    assert a==b
    l.decide({'mode':'waiting_data','reason':explanation,'next_action':NEXT,
        'resume_condition':'Bounded same-ledger full-period household-source continuation with actual original field/clock proof; no reuse of incompatible quarterly/annual quantities.',
        'history_review':{'kind':'history_review','key':KEY,'revision':revision},'evidence_refs':[bundle,proof['source_ref']]})
    after=l.status();a=deepcopy(reflected['state']);b=deepcopy(after['state'])
    for x in [a,b]:
        for key in ['mode','next_action','next_reason','resume_condition','notifications']:x.pop(key,None)
    assert a==b
    report={'source_ref':proof['source_ref'],'review_ref':bundle,'history_ref':proof['history_ref'],'central_body':body,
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
