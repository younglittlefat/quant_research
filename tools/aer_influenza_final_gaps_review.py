"""Independent NAS readback of source123 and its unchanged scientific boundaries."""
from copy import deepcopy
from pathlib import Path
import argparse,json,re,subprocess
from aer_influenza_final_gaps import ROOT,OUT as SOURCE,PREP,TEST,SOURCE122,CODE,TRIAL,CAP,SECONDS,MAX_CALLS,complete_transfer,ref
from aer_influenza_large_originals import notice_attachment
from aer_influenza_period_originals_review import Readback
from aer_fed_balance_review import project_check
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT=ROOT/'artifacts/aer-influenza-final-gaps-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-influenza-final-gaps.md',
    'tests/test_influenza_final_gaps.py','tools/aer_influenza_final_gaps.py','tools/aer_influenza_final_gaps_inspect.py',
    'tools/aer_influenza_final_gaps_review.py','reports/aer-influenza-final-gaps.json','reports/aer-influenza-final-gaps-review.md']


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];old=read_json(PREP/'lane-before.json')['state']
    report=read_json(ROOT/'reports/aer-influenza-final-gaps.json');trial=state['trials'][TRIAL];h=l.handoff(compact=True)
    assert report['handoff']['ledger_sha256']==before['sha256'] and trial['status']=='completed' and not OUT.exists()
    assert state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and len(old['trials'])==122
    for k,v in old['trials'].items():assert state['trials'][k]==v
    for k,v in old['directions'].items():assert state['directions'][k]==v
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL and state['versions'][:-1]==old['versions']
    prior=l.mandate(old);actual=l.mandate(state);restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']:restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':103,'research':20}
    delta={'trials':1,'attempts':1,'data_calls':4,'seconds':0,'storage_bytes':0}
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
    def raw(name):return (SOURCE/name).read_bytes()  # All source members have fresh NAS hash/length checks above.
    def frozen(name):return json.loads(raw(name))
    pf=frozen('provenance/preparation/preflight.json');contract=trial['source_contract'];capture=frozen('capture.json');reader=frozen('pdf-read.json')
    for item in pf['actual_NAS_member_refs']:
        root=Path(item['root']);assert rb.manifest(root)[item['file']]['sha256']==item['object_ref']['sha256'];rb.verify(root/item['file'],item['object_ref'])
    dependency=rb.member(ROOT/'artifacts/aer-influenza-period-originals-review-v1','project/tools/aer_influenza_period_originals_review.py')
    assert file_hash(dependency)==file_hash(ROOT/'tools/aer_influenza_period_originals_review.py')
    for key in ['market_ref','target_ref','history_ref','source122_audit_ref']:s.resolve(pf[key]['sha256'])
    assert pf['inherited_complete_originals']==263 and pf['market']['carriers']==44 and pf['market']['tushare_points_ceiling']==8000 and len(pf['formation_dates'])==1222
    tests=frozen('provenance/preparation/tests/receipt.json');assert tests==pf['tests'] and tests['passed']==4 and tests['returncode']==0
    for name,digest in tests['code_hashes'].items():assert file_hash(ROOT/name)==digest
    assert read_json(TEST/'receipt.json')==tests
    rows=capture['sources'];assert capture['complete'] and reader['complete'] and capture['calls']==len(rows)==3<=MAX_CALLS
    assert [r['url'] for r in rows]==[r['url'] for r in contract['seeds']] and len({r['url'] for r in rows})==3
    assert contract['excluded_known404_URL'] not in [r['url'] for r in rows]
    parent=rows[0]['parent'];path=rb.member(Path(parent['source_root']),parent['file']);assert file_hash(path)==parent['sha256']
    link,_=notice_attachment(parent['url'],path.read_bytes(),'2023-W48');assert link['url']==rows[0]['url'] and link['issue_numbers']==[781]
    for i,row in enumerate(rows):
        assert row['ordinal']==i and row['request_performed'];metrics=frozen(f'raw/{i:03}/curl-stdout.json')
        assert metrics['exitcode']==row['returncode'] and metrics['http_code']==row['http_status'] and metrics['num_redirects']==row['redirects']==0 and metrics['ssl_verify_result']==0
        if i==0:
            body=raw(row['file']);assert row['status']=='received' and row['returncode']==0 and row['http_status']==200
            assert len(body)==row['bytes']==metrics['size_download']==9044284 and fm[row['file']]['sha256']==row['sha256']
            assert complete_transfer(body,row['headers']) and len(body)<=contract['PDF_cap'] and raw('raw/000/curl-stderr.txt')==b''
        else:
            assert row['status']=='unavailable' and row['returncode']==6 and row['http_status']==metrics['size_download']==0
            assert row['route_hypothesis'] and row['curl_error']=='Could not resolve host: www.chinaivdc.cn'
            assert b'Could not resolve host: www.chinaivdc.cn' in raw(f'raw/{i:03}/curl-stderr.txt') and raw(f'raw/{i:03}/headers.txt')==b''
            assert f'raw/{i:03}/response.body' not in fm
    notice=frozen('notice-read.json');assert notice['followed_PDF_URLs']==[] and len(notice['records'])==2 and all(r['parsed'] is None for r in notice['records'])
    assert capture['received_bytes']==9044284 and len(reader['PDFs'])==1 and not frozen('execution-completion.json')['streaming_companion_used']
    row=reader['PDFs'][0];result=frozen(row['result_file']);assert result==row['result'] and result['source_sha256']==rows[0]['sha256']
    assert result['status']=='read' and result['pages']==result['pdfplumber_pages']==24 and not result['page_errors']
    for engine,key in [('pypdf','pypdf_page_characters'),('pdfminer','pdfminer_page_characters')]:
        pages=raw(f'text/000/{engine}.txt').decode('utf-8').replace('\r\n','\n').split('\n\f\n');assert list(map(len,pages))==result[key] and len(pages[0])==len(pages[-1])==0
    assert result['metadata']['/CreationDate']=="D:20231207094309+01'43'" and result['metadata']['/ModDate']=="D:20231207100016+08'00'"
    inventory=frozen('attachment-inventory.json');prior_inventory=read_json(rb.member(SOURCE122,'attachment-inventory.json'))
    expected=deepcopy(prior_inventory)
    for entry in expected['records']:
        if entry['period']=='2023-W48':entry['complete_original']={'source_root':str(SOURCE),'file':rows[0]['file'],'sha256':rows[0]['sha256'],'bytes':9044284,'pages':24,'read_status':'read'}
        if entry['period']=='2021-W50':entry['source123_route_failures']=[{k:r.get(k) for k in ['url','returncode','http_status','curl_error','bytes','sha256']} for r in rows[1:]]
    assert inventory==expected and len(inventory['records'])==265 and sum(r['complete_original'] is not None for r in inventory['records'])==264
    assert [r['period'] for r in inventory['records'] if r['complete_original'] is None]==['2021-W50']
    samples=frozen('sample-review.json');images=frozen('render-receipts.json')['images'];assert samples['images_actually_viewed']==images and [r['page'] for r in images]==[1,3,4,24]
    for img in images:assert fm[img['file']]['sha256']==img['sha256'] and img['returncode']==0
    assert samples['numeric_cells']==30 and len(samples['counts'])==10 and len(samples['relations'])==40 and all(r['pass'] for r in samples['relations']+samples['text_matches'])
    counts=samples['counts'];assert all(a+b==total for a,b,total in counts)
    for col in range(3):
        assert counts[1][col]==counts[2][col]+counts[6][col]
        assert counts[2][col]==sum(counts[i][col] for i in [3,4,5]) and counts[6][col]==sum(counts[i][col] for i in [7,8,9])
    for idx,den in [(1,0),(2,1),(3,2),(4,2),(6,1),(7,6),(8,6)]:
        for col in range(3):assert abs(100*counts[idx][col]/counts[den][col]-float(samples['printed_percentages'][idx][col]))<=0.05000001
    assert samples['visible_issue']==781 and samples['visible_imprint_date']=='2023-12-07'
    assert report['result']==trial['outcome']['finding']==frozen('review.json') and not report['result']['candidate_designed'] and not report['result']['source_ready_for_development']
    for path in CODE:assert file_hash(path)==contract['code_refs'][path.name]['sha256']
    assert file_hash(ROOT/'tools/aer_influenza_final_gaps_inspect.py')==fm['aer_influenza_final_gaps_inspect.py']['sha256']
    assert report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP and report['usage']['seconds']<=SECONDS
    assert report['usage']['data_calls']==3 and file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    proof={'bundles':bundles,'member_refs_verified':len(rb.references),'unique_NAS_objects_verified':len(rb.verified),'old_trials_preserved':122,'old_directions_preserved':True,
        'science_exposure_confirmations_rounds_preserved':True,'budget_delta':delta,'usage':report['usage'],'source_metrics':report['result']['metrics'],
        'readback_policy':'Fresh catalog and complete NAS hash/length once per unique digest; subsequent analysis uses explicitly verified local copies. Inherited263 originals use the prior audited references; no claim of rereading them all.',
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
    path=ROOT/'reports/aer-influenza-final-gaps-review.json';write_json(path,final);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'bundle':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':proof['member_refs_verified']}))


def checks(postcommit=False):
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);report=read_json(ROOT/'reports/aer-influenza-final-gaps-review.json')
    assert l.status()['sha256']==report['ledger_sha256'];manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks';out=ROOT/'artifacts'/('aer-influenza-final-gaps-'+kind+'-v1');assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-influenza-final-gaps-review.json'];checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip();assert parent=='f1a50e01bed82bdd29c5ba6c81501e6c4e7b8204'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines();assert set(changed)==set(files)
        info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info);bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit'])
    {'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
