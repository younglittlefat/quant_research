"""Independent source128 originalHTML, field, history and center-accounting readback."""
from collections import Counter
from copy import deepcopy
from datetime import datetime,date
from decimal import Decimal
from html import unescape
from pathlib import Path
import argparse,calendar,csv,io,json,re,subprocess
from aer_energy_output_source import ROOT,OUT as SOURCE,PREP,HISTORY,CODE,TRIAL,CAP,SECONDS,CURL,ref,inspect,allowed
from aer_influenza_period_originals_review import Readback
from aer_fed_balance_review import project_check
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import EvidenceError

OUT=ROOT/'artifacts/aer-energy-output-source-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-energy-output-source.md',
 'tools/aer_energy_output_source.py','tools/aer_energy_output_source_review.py','reports/aer-energy-output-source.json','reports/aer-energy-output-source-review.md']


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];old=read_json(PREP/'lane-before.json')['state']
    report=read_json(ROOT/'reports/aer-energy-output-source.json');trial=state['trials'][TRIAL];h=l.handoff(compact=True)
    assert report['handoff']['ledger_sha256']==before['sha256'] and trial['status']=='completed' and not OUT.exists()
    assert state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and len(old['trials'])==127
    for k,v in old['trials'].items():assert state['trials'][k]==v
    for k,v in old['directions'].items():assert state['directions'][k]==v
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL and state['versions'][:-1]==old['versions']
    prior=l.mandate(old);actual=l.mandate(state);restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']:restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':108,'research':20}
    delta={'trials':1,'attempts':1,'data_calls':1,'seconds':0,'storage_bytes':0}
    for k,v in delta.items():assert actual['budget'][k]-prior['budget'][k]==v
    for k in ['trials','attempts']:assert state['used'][k]-old['used'][k]==1
    for k in ['seconds','data_calls','storage_bytes']:assert abs(state['used'][k]-old['used'][k]-report['usage'][k])<1e-6
    assert len(trial['attempts'])==1
    rb=Readback(s);bundles=[]
    for root in [SOURCE,PREP,HISTORY,ROOT/'artifacts/aer-history-v46-preparation']:
        manifest=rb.manifest(root)
        for name,obj in manifest.items():rb.verify(root/name,obj)
        bundles.append({'bundle':ref(root/'artifact_bundle.json'),'members':len(manifest)})
    fm=rb.manifest(SOURCE);assert ref(SOURCE/'artifact_bundle.json')['sha256']==report['evidence_ref']['sha256']==trial['outcome']['evidence_refs'][0]['sha256']
    def frozen(name):return read_json(SOURCE/name)
    pf=frozen('provenance/preparation/preflight.json');contract=trial['source_contract']
    for root,prefix in [(PREP,'provenance/preparation/'),(HISTORY,'provenance/history/')]:
        for name,obj in rb.manifest(root).items():assert fm[prefix+name]['sha256']==obj['sha256']
    assert ref(HISTORY/'artifact_bundle.json')['sha256']==pf['history_ref']['sha256']==report['history_ref']['sha256']
    dependency=rb.member(ROOT/'artifacts/aer-influenza-period-originals-review-v1','project/tools/aer_influenza_period_originals_review.py');assert file_hash(dependency)==file_hash(ROOT/'tools/aer_influenza_period_originals_review.py')
    m127=read_json(s.resolve(pf['source127_ref']['sha256']))['files'];market=read_json(s.resolve(m127['market-validation.json']['sha256']));assert market==pf['market'] and m127['market-validation.json']==pf['market_ref']
    audit127=read_json(s.resolve(pf['source127_audit_ref']['sha256']))['files'];proof127=read_json(s.resolve(audit127['readback.json']['sha256']));assert proof127['market']==market and proof127['new_accounts']==0
    assert market['carriers']==44 and market['formation_dates']==1222 and market['base_target_cells_equal']==market['component_mask_cells_equal']==53768
    assert market['snapshot_identity']=='07a42536d62a31c680994b91c6858b21e3eb229844f607ee8142a729e2f7cedb' and market['source_preflight']['execution_inputs_ready']
    assert len(market['permission_receipts'])==9 and all(x['points']<=8000 and x['status']=='verified' for x in market['permission_receipts'])
    history_before=frozen('provenance/history/lane-before.json');assert history_before['state']==old and history_before['sha256']=='310b190786024f7e8a1a37c7759b94f7757eab260f8a3b72dc5a9f60731ef0df'
    exact=frozen('provenance/history/exact-review.json');assert exact['unique_hashes']==exact['raw_gaps']==1 and exact['raw_verified']==0 and len(exact['searches'])==12 and len(exact['continuous'])==12
    for i,summary in enumerate(exact['searches']):
        search=frozen(f'provenance/history/{i:02}-search.json');process=frozen(f'provenance/history/{i:02}-process.json')
        assert process['returncode']==0 and process['query']==search['query']==summary['query']
        assert json.loads((SOURCE/f'provenance/history/{i:02}-stdout.txt').read_bytes())==search['result']
        r=search['result'];assert r['source']=='shared_mysql' and r['continuous']['ledger_sha256']==history_before['sha256'] and not r['legacy']['results_truncated']
        assert r['legacy']['external_scan']['searched_documents']==233 and r['legacy']['external_scan']['verified_objects']==209 and len(r['legacy']['external_scan']['skipped_documents'])==10
    doc=exact['documents'][0];old_doc=frozen('provenance/history/'+doc['metadata']);assert s.legacy_document(doc['run_id'],doc['logical_name'])==old_doc
    try:s.resolve(doc['sha256'])
    except EvidenceError as exc:assert 'object is not registered' in str(exc)
    else:raise AssertionError('Previously missing raw historical object now needs an explicit updated qualification.')
    h02=old_doc['body']['items'][1];assert h02==frozen('provenance/history/I194-H02-exact-row.json') and h02['item_id']=='I194-H02' and h02['status']=='source_and_history_pending' and not h02['source_gate_passed']
    metadata=frozen('provenance/history/I194-mechanism-cards-metadata.json');assert s.legacy_document(metadata['run_id'],metadata['logical_name'])==metadata
    raw=s.resolve(metadata['sha256']).read_bytes();assert raw==(SOURCE/'provenance/history/I194-mechanism-cards-original.bin').read_bytes()
    cards=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))));r14=next(x for x in cards if x['item_id']=='R14');assert r14==frozen('provenance/history/I194-R14-exact-row.json') and r14['budget_action']=='close'
    failure=frozen('provenance/history/exact-lookup-failure.json');assert failure['exitcode']==1 and failure['attempted_run']!=metadata['run_id']
    for item in exact['continuous']:
        t=old['trials'][item['trial_id']];assert t['plan_hash']==item['plan_hash'] and item['trial_id'].startswith('AER-INFLUENZA-')
        for q,hits in item['queries'].items():assert q=='用电量' and all(x['path'] in ['.memory_application','.finding.memory_application'] for x in hits)
    capture=frozen('capture.json');field_review=frozen('field-review.json');assert capture['complete'] and capture['calls']==len(capture['sources'])==3 and len(field_review['records'])==3
    assert contract['pages']==frozen('provenance/history/web-discovery.json')['pages'] and contract['max_calls']==3
    numeric=0;precision=[];bodybytes=0;counts=Counter();unitfactor={'亿吨':Decimal(10)**8,'万吨':Decimal(10)**4,'亿立方米':Decimal(10)**8,'亿千瓦时':Decimal(10)**8}
    def interval(v,unit):
        d=Decimal(v);radius=Decimal(10)**d.as_tuple().exponent/2;return [(d-radius)*unitfactor[unit],(d+radius)*unitfactor[unit]]
    def signed(direction,value):return ('-' if direction=='下降' else '')+value
    for i,(page,source,fields) in enumerate(zip(contract['pages'],capture['sources'],field_review['records'])):
        assert all(source[k]==v for k,v in page.items()) and source['status']=='received' and source['normal_TLS_verification'] and source['request_performed'] and allowed(source['url'])
        directory=SOURCE/'raw'/f'{i:03}';raw=(SOURCE/source['file']).read_bytes();bodybytes+=len(raw);assert file_hash(SOURCE/source['file'])==source['sha256']==fields['source_ref']['sha256'] and len(raw)==source['bytes']
        metrics=read_json(directory/'curl-stdout.json');assert metrics['http_code']==200 and metrics['num_redirects']==0 and metrics['exitcode']==0 and metrics['size_download']==len(raw) and metrics['url_effective']==source['url']
        assert metrics['ssl_verify_result']==0 and source['returncode']==0 and len(raw)<=contract['response_bytes']
        headers=(directory/'headers.txt').read_text(encoding='latin-1');assert headers.startswith('HTTP/1.1 200') and not re.search(r'(?im)^Last-Modified:',headers) and file_hash(directory/'headers.txt')==source['headers_ref']['sha256']
        parsed=read_json(directory/'inspection.json');assert inspect(raw,source['url'])==parsed and file_hash(directory/'inspection.json')==source['inspection_ref']['sha256']==fields['source_inspection_ref']['sha256']
        text=raw.decode('utf-8-sig');regex_pars=[unescape(re.sub(r'<[^>]+>','',p)).strip() for p in re.findall(r'<p\b[^>]*>(.*?)</p\s*>',text,re.I|re.S)];pars={x['index']:x['text'] for x in parsed['paragraphs']}
        assert fields['source_url']==source['url'] and fields['period']==source['period'] and fields['kind']==source['kind']
        year=int(source['period'][:4]);days=sum(calendar.monthrange(year,m)[1] for m in [1,2]) if source['kind']=='combined_January_February' else calendar.monthrange(year,int(source['period'][-2:]))[1]
        assert [r['field'] for r in fields['rows']]==['raw_coal','crude_oil','crude_refined','natural_gas','electricity']
        for r in fields['rows']:
            paragraph=pars[r['paragraph_index']];assert paragraph==r['source_paragraph'] and paragraph in regex_pars and r['all_equal_paragraph_indices']==[k for k,v in pars.items() if v==paragraph]
            literal=r['quantity_literal']+r['amount']+r['unit'];assert literal in paragraph
            tail=paragraph.split(literal,1)[1];growth=re.search(r'同比(增长|下降)(\d+(?:\.\d+)?)%',tail);daily=re.search(r'日均(?:产量|加工量|加工|发电)(\d+(?:\.\d+)?)(万吨|亿立方米|亿千瓦时)',tail)
            assert signed(*growth.groups())==r['reported_yoy_percent'] and list(daily.groups())==[r['daily_amount'],r['daily_unit']] and r['period_days']==days
            a=interval(r['amount'],r['unit']);d=[x*days for x in interval(r['daily_amount'],r['daily_unit'])];check=r['rounding_interval_check'];assert check['amount_interval']==[str(x) for x in a] and check['daily_times_days_interval']==[str(x) for x in d]
            overlap=max(a[0],d[0])<min(a[1],d[1]);assert check['intervals_overlap']==overlap;precision.append(overlap);numeric+=3;counts['products']+=1
        power=fields['power_growth'];pp=pars[power['paragraph_index']];assert pp==power['source_paragraph'] and pp in regex_pars and set(power['types'])=={'火电','水电','核电','风电','太阳能发电'} and power['type_level_quantities'] is None
        for kind,value in power['types'].items():
            g=re.search(re.escape(kind)+r'(?:同比)?(增长|下降)(\d+(?:\.\d+)?)%',pp);assert signed(*g.groups())==value;numeric+=1;counts['power_growth']+=1
        assert fields['combined_interval_is_also_YTD']==(source['kind']=='combined_January_February')
        assert len(fields['separate_ytd_rows'])==(0 if fields['combined_interval_is_also_YTD'] else 5)
        for r in fields['separate_ytd_rows']:
            paragraph=pars[r['paragraph_index']];assert paragraph in regex_pars and '1—' in paragraph;literal=r['quantity_literal']+r['amount']+r['unit'];assert literal in paragraph
            g=re.search(r'同比(增长|下降)(\d+(?:\.\d+)?)%',paragraph.split(literal,1)[1]);assert signed(*g.groups())==r['reported_yoy_percent'];numeric+=2;counts['ytd_numeric']+=2
        clocks=fields['recorded_clocks'];stamp=datetime.fromisoformat(clocks['visible_publication']);assert stamp.utcoffset().total_seconds()==28800 and parsed['visible_datetime_strings']==[stamp.strftime('%Y/%m/%d %H:%M')]
        metadata={x.get('name'):x.get('content') for x in parsed['metadata'] if x.get('name')};assert clocks['metadata_publication']==metadata.get('PubDate') and clocks['metadata_title']==metadata.get('ArticleTitle') and clocks['HTTP_last_modified'] is None
        assert clocks['URL_date']==re.search(r'/t(\d{8})_',source['url'])[1]
        expected_scope=[x for x in parsed['source_paragraphs'] if '统计范围为' in x['text'] or '每年发生变化' in x['text'] or '日均产品产量：' in x['text']];assert fields['scope_evidence']==expected_scope
        assert len(set(x['text'] for x in expected_scope))==3 and any('同期数与本期的企业统计范围相一致' in x['text'] for x in expected_scope)
        assert not any(fields[k] for k in ['source_ready_for_development','first_vintage_qualified','daily_input_ready','candidate_designed'])
    actual_metrics={'original_pages':3,'original_body_bytes':bodybytes,'monthly_or_combined_products':counts['products'],'product_numeric_readings':counts['products']*3,'power_type_growth_readings':counts['power_growth'],'separate_YTD_numeric_readings':counts['ytd_numeric'],'numeric_readings_total':numeric,'printed_precision_checks':len(precision),'printed_precision_checks_passed':sum(precision),'original_HTTP_last_modified_missing':3,'full_daily_input_qualified':False,'new_accounts':0}
    assert actual_metrics==field_review['metrics'] and numeric==80 and len(precision)==15 and all(precision) and bodybytes==capture['received_bytes']==323382
    assert report['result']==trial['outcome']['finding']==frozen('review.json') and not report['result']['candidate_designed'] and not report['result']['source_ready_for_development']
    for path in CODE:assert file_hash(path)==contract['code_refs'][path.name]['sha256']
    assert file_hash(CURL)==contract['curl_ref']['sha256']==pf['curl_ref']['sha256']
    assert report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP and report['usage']['seconds']<=SECONDS and report['usage']['data_calls']==3
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    proof={'bundles':bundles,'member_refs_verified':len(rb.references),'unique_NAS_objects_verified':len(rb.verified),'old_trials_preserved':127,'old_directions_preserved':True,'science_exposure_confirmations_rounds_preserved':True,
     'budget_delta':delta,'usage':report['usage'],'source_metrics':actual_metrics,'readback_policy':'Fresh NAS catalog,length and full hash for source/preparation/history46 andsearch-plan members; fresh exact legacyMySQLbody andseparateCSV original;3actualHTTP/body/parser/paragraph/numeric/clock bindings. Prior127market receipt is explicitly bound, not a new market prepare.',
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
    path=ROOT/'reports/aer-energy-output-source-review.json';write_json(path,final);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'bundle':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':proof['member_refs_verified']}))


def checks(postcommit=False):
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);report=read_json(ROOT/'reports/aer-energy-output-source-review.json')
    assert l.status()['sha256']==report['ledger_sha256'];manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks';out=ROOT/'artifacts'/('aer-energy-output-source-'+kind+'-v1');assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-energy-output-source-review.json'];checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip();info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip();assert parent=='66ee6fd064e712a48daeed0182bbb7a9a7dc6912'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines();assert set(changed)==set(files)
        info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info);bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit']);{'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
