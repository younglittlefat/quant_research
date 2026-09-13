"""Read back Source156; preserve frozen findings, budgets and extraction omissions."""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import argparse, ast, json, re, subprocess, zipfile
import xml.etree.ElementTree as ET
from aer_external_income_source import ROOT, OUT as SOURCE, PREP, TRIAL, CODE, SECONDS, CAP, ledger
from aer_external_income_history import OUT as HISTORY, PREP as HPREP, PARENT, BEFORE
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash

AUDIT = ROOT/'artifacts/aer-external-income-review-v1'
POST = ROOT/'artifacts/aer-external-income-post-v1'
REPORT = 'reports/aer-external-income-review.json'
PROJECT = ['tools/aer_external_income_history.py','tools/aer_external_income_history_application.py',
    'tools/aer_external_income_source.py','tools/aer_external_income_decode.py','tools/aer_external_income_inspect.py',
    'tools/aer_external_income_review.py','docs/adaptive-etf-external-income-source.md',
    'reports/aer-external-income-source.json','reports/aer-external-income-review.md','docs/agent-handoff.md','docs/development-plan.md']
NEXT = ('同方向另登有界来源续接，复用156号十三份原件，沿实际官方栏目定位季度BOP／IIP原公告及附件，'
        '检验投资收益总额／证券头寸历史版本和刊载时点。直接／非直接收益当前仅2026Q1，历史不能由总额拆分；'
        '单独证券投资收益未识别。具体字段、时钟及完整真实Base依赖通过前不设计A214；不调R08／A203。')

def git(*args): return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()

def xml_sheets(path):
    ns = {'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(path) as z:
        strings = [''.join(n.itertext()) for n in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('s:si',ns)] if 'xl/sharedStrings.xml' in z.namelist() else []
        rels = {n.attrib['Id']:n.attrib['Target'] for n in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        out = {}
        for sheet in ET.fromstring(z.read('xl/workbook.xml')).findall('s:sheets/s:sheet',ns):
            target = rels[sheet.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']]
            member = target.lstrip('/') if target.startswith('/') else 'xl/'+target; cells = {}
            for c in ET.fromstring(z.read(member)).findall('.//s:sheetData/s:row/s:c',ns):
                node = c.find('s:v',ns); raw = node.text if node is not None else None; typ = c.attrib.get('t','n')
                if typ == 's': value = strings[int(raw)]
                elif typ == 'inlineStr': value = ''.join(c.find('s:is',ns).itertext())
                elif raw is None: continue
                elif typ == 'n': value = float(raw)
                else: value = raw
                cells[c.attrib['r']] = {'value':value,'raw':raw,'formula':c.find('s:f',ns) is not None}
            out[sheet.attrib['name']] = cells
        return out

def audit():
    s=CentralStore(); l=ledger(); before=l.status(); state=before['state']; old=read_json(PREP/'lane-before.json')['state']
    report=read_json(ROOT/'reports/aer-external-income-source.json'); pf=read_json(PREP/'preflight.json'); h=l.handoff(compact=True)
    assert before['sha256']==report['handoff']['ledger_sha256'] and git('rev-parse','HEAD')==PARENT and not AUDIT.exists()
    assert h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==214
    trial=state['trials'][TRIAL]; assert trial['status']=='completed' and len(trial['attempts'])==1
    assert trial['outcome']['finding']==report['result'] and trial['outcome']['evidence_refs'][0]==report['evidence_ref']
    for k,v in old['trials'].items(): assert state['trials'][k]==v
    for k,v in old['directions'].items():
        a=deepcopy(state['directions'][k]); b=deepcopy(v); a.pop('status',None); b.pop('status',None); assert a==b
        assert state['directions'][k]['status'] in [v['status'],'prior_mandate']
    for k in ['rounds','last_round','confirmations','external_trials','legacy_decisions','history_complete','history_note']: assert state[k]==old[k]
    assert len(state['trials'])==len(old['trials'])+1 and state['versions'][:-1]==old['versions']
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL
    m0=l.mandate(old); m1=l.mandate(state); restored=deepcopy(m1)
    for k in ['budget','plan_allocation','requirements_ref']: restored[k]=m0[k]
    assert restored==m0 and m1['plan_allocation']=={'engineering':133,'research':23}
    for k,delta in {'trials':1,'attempts':1,'seconds':0,'data_calls':0,'storage_bytes':0}.items(): assert m1['budget'][k]-m0['budget'][k]==delta
    assert state['used']['trials']-old['used']['trials']==state['used']['attempts']-old['used']['attempts']==1
    assert report['usage']==trial['attempts'][0]['settled_usage'] and report['usage']['seconds']<=SECONDS and report['usage']['storage_bytes']<=CAP
    for k in ['seconds','data_calls','storage_bytes']: assert abs(state['used'][k]-old['used'][k]-report['usage'][k])<1e-6
    AUDIT.mkdir(); write_json(AUDIT/'lane-before.json',before); verified={}; refs=[]
    def check(path,obj):
        assert file_hash(path)==obj['sha256']
        if 'byte_size' in obj: assert path.stat().st_size==obj['byte_size']
        if obj['sha256'] not in verified:
            assert s.resolve(obj['sha256']).read_bytes()==path.read_bytes(); verified[obj['sha256']]=path.stat().st_size
        refs.append(obj['sha256'])
    for folder in [SOURCE,PREP,HISTORY,HPREP]:
        for name,obj in read_json(s.resolve(file_hash(folder/'artifact_bundle.json')))['files'].items(): check(folder/name,obj)
    for name in CODE: assert file_hash(ROOT/name)==pf['code_refs'][name]['sha256']
    for name,digest in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name)==digest
    for name in ['aer_external_income_decode.py','aer_external_income_inspect.py']: assert file_hash(ROOT/'tools'/name)==file_hash(SOURCE/name)
    app=read_json(HISTORY/'history-application.json'); searches=read_json(HISTORY/'search-summary.json')['queries']; exact=read_json(HISTORY/'exact-review.json')
    assert len(searches)==8 and len(exact['documents'])==1 and exact['raw_verified']==0 and not exact['continuous']
    assert read_json(HISTORY/'lane-before.json')['sha256']==BEFORE
    for row in searches: assert not row['truncated'] and len(row['external_scan']['skipped_documents'])==10
    data=read_json(HISTORY/'exact-000-metadata.json')
    with s.connection() as connection, connection.cursor() as cursor:
        cursor.execute('SELECT content_json,content_text,object_uri,sha256 FROM research_artifact_document WHERE run_id=%s AND logical_name=%s',(data['run_id'],data['logical_name']))
        stored=cursor.fetchone(); connection.rollback()
    assert stored and stored[3]==data['sha256'] and stored[2]==data['object_uri'] and (json.loads(stored[0]) if stored[0] else stored[1])==data['body']
    provenance=read_json(HISTORY/'source-recall-proofs.json'); oldman={k:read_json(s.resolve(obj['sha256']))['files'] for k,obj in provenance['source_refs'].items()}
    for p in provenance['references']:
        assert oldman[p['source']][p['member']]==p['ref']; check(HISTORY/p['destination'],p['ref'])
    calls=read_json(SOURCE/'network-calls.json')['calls']; assert len(calls)==13 and len({c['url'] for c in calls})==13
    for c in calls:
        assert c['status']==200 and c['url']==c['final_url'] and c['url'] not in app['previous_successful_SAFE_urls']
        check(Path(c['body_ref']['path']),c['body_ref']); check(Path(c['headers_ref']['path']),c['headers_ref'])
        selection=read_json(s.resolve(c['selection_ref']['sha256']))
        assert any(r['url']==c['url'] and r['parent']==c['parent'] for r in selection['requests'])
        parent=next((r for r in calls if r['url']==c['parent']),None)
        if parent: assert c['url'] in {r['url'] for r in read_json(SOURCE/parent['html_projection'])['links']}
        else: assert any(r['url']==c['url'] and r['parent']==c['parent'] for r in app['route_proofs'])
    assert sum(c['byte_size'] for c in calls)==2732753
    decoded=read_json(SOURCE/'workbook-readback.json'); panels=read_json(SOURCE/'quarterly-panels.json'); inventory=read_json(SOURCE/'inspection.json')
    assert len(decoded['books'])==2 and len(panels)==5 and len(inventory['sheets'])==10
    selected=0; numeric=0; headers=0; labels=0; coverage=[]
    for book in decoded['books']:
        xml=xml_sheets(SOURCE/book['source']['file'])
        for panel in [p for p in panels if p['file']==book['source']['file']]:
            sheet=next(x for x in book['sheets'] if x['name']==panel['sheet']); cells={(c['row'],c['column']):c for c in sheet['cells']}
            raw=xml[panel['sheet']]; bop='BOP' in panel['sheet']; header=4 if bop else 3
            for r,label in panel['rows'].items():
                c=cells[int(r),1]; assert label==raw[c['coordinate']]['value']; labels+=1
            for row in panel['values']:
                c=cells[header,row['column']]; assert row['raw_header']==str(raw[c['coordinate']]['value']).strip(); headers+=1
                for r,value in row['values'].items():
                    c=cells[int(r),row['column']]; x=raw[c['coordinate']]; assert not x['formula'] and value==x['value']
                    selected+=1; numeric+=isinstance(value,(int,float))
            fields={r:[row['period'] for row in panel['values'] if isinstance(row['values'][r],(int,float))] for r in panel['rows']}
            coverage.append({'file':panel['file'],'sheet':panel['sheet'],'unit_row':panel['unit_row'],'field_numeric_periods':fields})
            if bop:
                for r in map(str,range(63,69)): assert fields[r]==['2026Q1']
                assert all(len(fields[r])==panel['periods'] for r in ['60','61','62'])
            else: assert all(len(v)==panel['periods'] for v in fields.values())
    assert selected==3603 and numeric==2307 and headers==321
    identities=read_json(SOURCE/'accounting-checks.json'); checks=identities['checks']; tol=Decimal(identities['tolerance_stored_units'])
    for c in checks:
        if c['status']!='missing_input': assert c['status']==('pass' if abs(Decimal(c['residual']))<=tol else 'difference')
    assert {k:sum(c['status']==k for c in checks) for k in ['pass','difference','missing_input']}=={'pass':744,'difference':0,'missing_input':1080}
    clocks=[]
    for i in [2,3]:
        text=(SOURCE/f'raw/{i:03}/decoded.html').read_text(encoding='utf-8'); stamp=re.search(r'var\s+RELEASETIME\s*=\s*"([^"]+)"',text)[1]
        pub=re.search(r'<meta name="PubDate" content="([^"]+)"',text)[1]
        assert stamp=='2026-06-26 17:00:00' and pub=='2026-06-26' and inventory['clocks'][i-2]['release_meta']==[]
        clocks.append({'url':calls[i]['url'],'source_ref':calls[i]['body_ref'],'RELEASETIME':stamp,'PubDate':pub,'url_path_date':'2019-06-27',
            'http_last_modified':calls[i]['http_last_modified'],'captured_at':calls[i]['finished_at'],'historical_available_at':None})
    write_json(AUDIT/'clock-extraction-review.json',{'original_sha256':file_hash(SOURCE/'inspection.json'),
        'failure':'Initial regex searched a RELEASETIME meta tag and returned empty; actual value is a JavaScript variable. Extraction omission, not absent publication metadata.',
        'resolution':'Read actual assignment and independent PubDate. Preserve original source, usage and qualification; no GET, original clock backfill or new trial.','clocks':clocks})
    write_json(AUDIT/'raw-cell-readback.json',{'selected_cells':selected,'numeric_cells':numeric,'literal_slashes':selected-numeric,'header_cells':headers,'label_cells':labels,'coverage':coverage})
    pdf=read_json(SOURCE/'pdf-readback/pages.json'); assert [len(p['pages']) for p in pdf]==[9,8]
    for phrase in ['40日','三个月','修订']: assert phrase in pdf[0]['pages'][6]
    for phrase in ['修订','年末']: assert phrase in pdf[0]['pages'][7] and phrase in pdf[1]['pages'][5]
    write_json(AUDIT/'pdf-visual-review.json',{'read_only':True,'reviewed_whole_pages':[
        {'file':'raw/011/response.body','pages':[7,8],'renders':['pdf-readback/bop-7.png','pdf-readback/bop-8.png']},
        {'file':'raw/012/response.body','pages':[6],'renders':['pdf-readback/iip-6.png']}],
        'observed':'Whole pages legible with headings and publication/revision rows intact. BOP distinguishes preliminary/formal/revised; IIP documents quarterly lag and prior-year revisions. Each document version preserved; policy is not historical first-release evidence.'})
    for name in PROJECT:
        raw=(ROOT/name).read_bytes(); text=raw.decode('utf-8-sig'); assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'): ast.parse(text)
        dest=AUDIT/'project'/name; dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(raw)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    proof={'source_ref':report['evidence_ref'],'history_ref':report['history_ref'],'member_refs_verified':len(refs),'unique_objects':len(verified),'verified_bytes':sum(verified.values()),
        'selected_cells_raw_XML_equal':selected,'numeric_cells':numeric,'literal_slashes':selected-numeric,'header_cells':headers,'label_cells':labels,
        'quarterly_panels':5,'direct_nondirect_income_numeric_quarters':['2026Q1'],'account_checks_passed':744,'account_checks_skipped_missing':1080,'account_differences':0,
        'clock_parser_omission_retained_and_corrected':True,'all_old_trials_preserved':True,'one_engineering_plan_attempt_added':True,'budget_seconds_requests_storage_not_added':True,
        'science_exposures_confirmations_preserved':True,'new_accounts':0,'source_ready_for_new_design':False,'next_action':NEXT,
        'temporary_cleanup':'No temporary/test directory created; original, decoder, PDF render, audit and extraction omission records are formal archived evidence.'}
    write_json(AUDIT/'readback.json',proof); bundle=s.freeze_tree(AUDIT)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items(): check(AUDIT/name,obj)
    assert l.status()==before
    l.reflect({'trial_id':TRIAL,'observed':'Raw XML confirms 3603 selected cells including 1296 literal slashes. Direct/non-direct income is numeric only in 2026Q1. 744 account checks pass; 1080 are skipped for absent inputs. Both actual RELEASETIME clocks are 2026-06-26; the meta-only extraction omission is retained.',
        'explanation':report['result']['explanation'],'memory_application':report['result']['memory_application'],
        'failure_boundary':report['result']['failure_boundary']+' Independent selected-cell verification is now complete in this appended audit; original frozen finding remains.',
        'next_action':NEXT,'learning_refs':[bundle]})
    l.decide({'mode':'waiting_data','reason':report['result']['explanation'],'next_action':NEXT,
        'resume_condition':report['result']['reopen_condition'],'evidence_refs':[bundle,report['evidence_ref']]})
    after=l.status(); a,b=deepcopy(before['state']),deepcopy(after['state'])
    for body in [a,b]:
        body['trials'][TRIAL].pop('reflection',None); body['trials'][TRIAL].pop('reflections',None)
        for key in ['next_action','next_reason','resume_condition','notifications']: body.pop(key,None)
    assert a==b
    final={'review_ref':bundle,'source_ref':report['evidence_ref'],'history_ref':report['history_ref'],'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)}
    write_json(ROOT/REPORT,final); obj=s.stage_object(ROOT/REPORT); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256'],'readback':proof,'budget_remaining':final['handoff']['budget_remaining']},ensure_ascii=False),flush=True)

def post():
    s=CentralStore(); l=ledger(); r=read_json(ROOT/REPORT)
    assert l.status()['sha256']==r['ledger_sha256'] and not git('status','--porcelain') and git('rev-parse','HEAD^')==PARENT
    changed=git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines(); assert set(changed)==set(PROJECT+[REPORT])
    manifest=read_json(s.resolve(r['review_ref']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    assert not POST.exists(); POST.mkdir(); obj=s.stage_object(ROOT/REPORT); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256']))==r
    h=l.handoff(compact=True); assert h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==214 and not h['deployment_allowed']
    proof={'git_head':git('rev-parse','HEAD'),'git_parent':PARENT,'changed_files':changed,'ledger_sha256':r['ledger_sha256'],'report_ref':obj,'git_clean':True,'project_hashes_match':True,'handoff':h}
    write_json(POST/'post-commit.json',proof); bundle=s.freeze_tree(POST)
    assert read_json(s.resolve(read_json(s.resolve(bundle['sha256']))['files']['post-commit.json']['sha256']))==proof
    print(json.dumps({'git_head':proof['git_head'],'post_ref':bundle,'ledger_sha256':r['ledger_sha256']}))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['audit','post']); {'audit':audit,'post':post}[p.parse_args().action]()
