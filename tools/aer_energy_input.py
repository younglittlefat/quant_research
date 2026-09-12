"""Source108 rights/index and complete native44-carrier input gate."""
from copy import deepcopy
from datetime import datetime,timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin,urlsplit
import argparse
import json
import shutil
import sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.source_requests import collect_sources
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref
from aer_petroleum_flow_source import digest

ROOT=Path(__file__).resolve().parents[1]
DISCOVERY=ROOT/'artifacts/aer-energy-completion-discovery-v1'
PREP=ROOT/'artifacts/aer-energy-input-preparation-v1'
OUT=ROOT/'artifacts/aer-energy-input-v1'
TRIAL='AER-ENERGY-INPUT-COMPLETION-108'
DIRECTION='energy159930-complete-native-input'
CAP=335544320
CODE=[Path(__file__),ROOT/'tools/aer_energy_input_market.py',ROOT/'docs/adaptive-etf-energy-input.md',ROOT/'src/quant_research/adapters/source_requests.py']


def copy_members(store,selected):
    for name,obj in selected.items():
        target=OUT/name;assert target.resolve().is_relative_to(OUT) and not target.exists()
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(store.resolve(obj['sha256']),target)
        assert file_hash(target)==obj['sha256']


def start():
    store=CentralStore();ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status();state=before['state'];old=deepcopy(ledger.mandate(state));discovery=read_json(DISCOVERY/'discovery.json')
    assert before['sha256']==discovery['ledger_sha256'] and state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials']==old['budget']['trials']==107 and state['used']['attempts']==old['budget']['attempts']==106
    assert old['budget']['data_calls']==state['used']['data_calls'] and old['plan_allocation']=={'engineering':89,'research':18}
    assert old['budget']['seconds']-state['used']['seconds']>=3600 and len(old['constraints']['assets'])==43
    assert not PREP.exists() and not OUT.exists() and DIRECTION not in state['directions']
    previous=read_json(store.resolve(discovery['prior107_ref']['sha256']))['files']
    source={'source107/'+k:v for k,v in previous.items() if k in discovery['source107_selection'] or k.startswith('runtime-libs/') or k=='runtime-repair.json'}
    market=read_json(DISCOVERY/'market-discovery.json')['selection']
    previous_market=read_json(store.resolve(discovery['market_ref']['sha256']))['files']['market-input-check.json']
    source['prior-market-input-check.json']=previous_market
    assert sum(v['byte_size'] for v in market.values())==197530582 and len(market)==616
    assert sum(v['byte_size'] for v in source.values())<10000000
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'preflight.json',ledger.preflight())
    for path in CODE:shutil.copyfile(path,PREP/path.name)
    write_json(PREP/'reuse-selection.json',{'source':source,'market':market})
    requests=read_json(DISCOVERY/'route-review.json')['original_routes'];assert len(requests)==5
    write_json(PREP/'requests.json',{'requests':requests,'max_calls':6,'max_seconds':150,'max_bytes':16000000,
        'derived_pdf_rule':'The unique actual99fundPDFhref in interim2026-page; freeze exact link before its one request.'})
    bundle=store.freeze_tree(DISCOVERY);contract=ref(CODE[2]);mandate=deepcopy(old)
    increment=max(0,CAP-(old['budget']['storage_bytes']-state['used']['storage_bytes']))
    for key,amount in [('trials',1),('attempts',1),('data_calls',6),('storage_bytes',increment)]:mandate['budget'][key]+=amount
    mandate['plan_allocation']={'engineering':90,'research':18};mandate['requirements_ref']=contract
    restored=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']:restored[key]=old[key]
    assert restored==old
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Complete exact107rights/index and native44input gaps. One engineering plan/attempt,6newpublic document requests,3600seconds and320MiBcap; measured197530582bytes market reuse. Preserve107old plans, old failures and all scientific rules.'})
    after=ledger.status()
    for key in ['used','trials','directions','exposures','rounds','confirmations']:assert after['state'][key]==state[key]
    assert after['state']['versions'][:-1]==state['versions']
    write_json(PREP/'revision-preservation.json',{'revision_sha256':revision['sha256'],'old_research_state_preserved':True,
        'storage_increment':increment,'source_reuse_bytes':sum(v['byte_size'] for v in source.values()),'market_reuse_bytes':197530582,
        'native_account_and_output_allowance':CAP-197530582-sum(v['byte_size'] for v in source.values()),'constraints_unchanged_until_all_gates':True})
    prep=store.freeze_tree(PREP);refs=[bundle,prep,contract,discovery['prior107_ref'],discovery['market_ref']]
    memory=discovery['memory_application']
    ledger.direction({'direction_id':DIRECTION,'mechanism':'159930权益和真实Base完整输入工程核验',
        'difference':'Complete exact107missing input qualifications; no candidate economic formula.',
        'scope':{'assets':old['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Unverified action/index identity, price seams or any changed prior Base financial table.',
        'priority_reason':'Concrete issuer/CSI originals and already complete vendor rows support a bounded full-input test.',
        'memory_query':'159930','memory_application':memory,'history_refs':refs})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Complete rights/identity then actual44carrier input before economic design.',
        'next_action':'Capture5observed documents plus the one observed interimPDF, verify rights and nativeBase6accounts.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'base_reconciliation',
        'window':{'start':'2021-07-01','end':'2026-07-16'},'expected':'Issuer/index evidence and all complete native44inputs pass while Base6accounts remain financially identical.',
        'falsifier':'Any missing source, rights/seam disagreement, old target/table change or incomplete daily input stops admission.',
        'resources':{'seconds':3600.,'data_calls':6,'storage_bytes':CAP},'diagnostic_question':'Does159930complete its missing rights/identity and nativeBase input gates under the same science?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':refs,
        'source_contract':{'requests':requests,'derived_requests':1,'vendor_retries':0,'candidate_designed':False,'old_assets':old['constraints']['assets'],
            'proposed_new_asset':'159930.SZ','code_refs':{p.name:ref(p) for p in CODE},'resource_revision_sha256':revision['sha256']}}
    ledger.plan(plan);token=ledger.claim(TRIAL,owner='primary-agent-energy-input',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    for p in CODE:shutil.copyfile(p,OUT/p.name)
    copy_members(store,source);write_json(OUT/'source-reuse.json',{'source_refs':refs,'members':source,'complete':True,'new_provider_calls':0})
    print(json.dumps({'trial':TRIAL,'reused_source_members':len(source),'storage_increment':increment}),flush=True)


class Links(HTMLParser):
    def __init__(self):super().__init__();self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag.lower()=='a':
            href=dict(attrs).get('href','')
            if urlsplit(href).path.lower().endswith('.pdf'):self.links.append(href)


def capture():
    spec=read_json(PREP/'requests.json');assert not (OUT/'documents').exists()
    result=collect_sources(spec['requests'],OUT/'documents',max_calls=5,max_seconds=120,max_bytes=spec['max_bytes'])
    write_json(OUT/'capture.json',result)
    page=next((r for r in result['requests'] if r['id']=='interim2026-page' and r['status']=='received'),None)
    if page:
        text=(OUT/'documents'/page['file']).read_text(encoding='utf-8');parser=Links();parser.feed(text)
        urls=sorted({urljoin(page['url'],href) for href in parser.links})
        urls=[url for url in urls if urlsplit(url).hostname in ['99fund.com','www.99fund.com']]
        write_json(OUT/'derived-link-review.json',{'unique_pdf_links':urls,'title_present':'中证能源' in text and '2026年中期报告' in text})
        if len(urls)==1 and '中证能源' in text and '2026年中期报告' in text:
            req=[{'id':'interim2026','url':urls[0],'expected':'pdf'}];write_json(OUT/'derived-request.json',{'requests':req,'parent_sha256':page['sha256']})
            store=CentralStore();obj=store.stage_object(OUT/'derived-request.json');store.register_objects([obj]);assert read_json(store.resolve(obj['sha256']))==read_json(OUT/'derived-request.json')
            rest=collect_sources(req,OUT/'interim',max_calls=1,max_seconds=30,max_bytes=spec['max_bytes']-sum(r.get('bytes',0) for r in result['requests']))
            write_json(OUT/'interim-capture.json',rest)
    print(json.dumps({'initial_statuses':[r['status'] for r in result['requests']],'interim_captured':(OUT/'interim-capture.json').exists()}),flush=True)


def extract():
    assert not (OUT/'document-pages.json').exists();sys.path.insert(0,str(OUT/'source107/runtime-libs'))
    import pypdf
    pages={};metadata=[]
    paths=list((OUT/'documents').glob('*.pdf'))+list((OUT/'interim').glob('*.pdf'))+[OUT/'source107/documents/annual2025.pdf']
    for p in paths:
        reader=pypdf.PdfReader(p);values=[r.extract_text() or '' for r in reader.pages]
        pages[p.stem]=[{'page':i+1,'text':value} for i,value in enumerate(values)]
        metadata.append({'id':p.stem,'path':str(p.relative_to(OUT)),'pages':len(values),'sha256':file_hash(p),
            'action_pages':[i+1 for i,v in enumerate(values) if any(k in v for k in ['过去三年基金的利润分配','实收基金','资产负债表日后事项','无利润分配','未进行利润分配','基金拆分'])],
            'index_pages':[i+1 for i,v in enumerate(values) if '000928' in v and '399928' in v]})
    write_json(OUT/'document-pages.json',pages);write_json(OUT/'document-index.json',metadata)
    write_json(OUT/'pdf-runtime.json',{'python':sys.version,'executable':sys.executable,'pypdf_version':pypdf.__version__,'pypdf_module':pypdf.__file__,
        'reused_pure_python_dependency':read_json(OUT/'source107/runtime-repair.json')['isolated_dependency_files']})
    print(json.dumps(metadata,ensure_ascii=False),flush=True)


def finish():
    store=CentralStore();ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json');plan=read_json(OUT/'plan.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    assert not review['candidate_designed'] and review['candidate_returns'] is None
    bundle=store.freeze_tree(OUT);size=sum(p.stat().st_size for d in [OUT,PREP,DISCOVERY] for p in d.rglob('*') if p.is_file())
    calls=read_json(OUT/'capture.json')['calls']+(read_json(OUT/'interim-capture.json')['calls'] if (OUT/'interim-capture.json').exists() else 0)
    seconds=(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds()
    assert size<=CAP and calls<=6 and seconds<=3600
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage={'seconds':seconds,'data_calls':calls,'storage_bytes':size},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    if review['source_ready_for_development']:
        old=deepcopy(ledger.mandate(ledger.status()['state']));mandate=deepcopy(old);new=read_json(OUT/'base-provider.json')
        assert review['native_tables_equal']==42 and review['carriers']==44
        mandate['constraints']['assets']=new['config']['execution_codes']
        mandate['benchmarks']['deployed']=new;mandate['qualification']['config']=deepcopy(new['config'])
        ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
            'reason':'All frozen108rights/index/raw inputs and six actualBaseaccounts/42tables pass. Add159930zeroBasecolumn and frozen44carrier input only; historicalBase strategy identity, science and used resources unchanged.','evidence_refs':[bundle]})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],
        'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'discovery_ref':ref(DISCOVERY/'artifact_bundle.json'),
        'usage':{'seconds':seconds,'data_calls':calls,'storage_bytes':size},'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-energy-input.json';write_json(path,report);obj=store.stage_object(path);store.register_objects([obj]);assert read_json(store.resolve(obj['sha256']))==report
    print(json.dumps({'evidence_ref':bundle,'usage':report['usage'],'handoff':report['handoff']},ensure_ascii=False),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['start','capture','extract','finish'])
    {'start':start,'capture':capture,'extract':extract,'finish':finish}[ap.parse_args().action]()
