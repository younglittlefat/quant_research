"""NAS readback and preserved-lane audit for the exact source122 reopening."""
from copy import deepcopy
from pathlib import Path
import argparse,json,re,subprocess
from aer_influenza_large_originals import ROOT,OUT as SOURCE,PREP,RECOVERY,CODE,TRIAL,CAP,SECONDS,MAX_CALLS,complete_transfer,notice_attachment,ref
from aer_influenza_period_originals_review import Readback
from aer_fed_balance_review import project_check
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT=ROOT/'artifacts/aer-influenza-large-originals-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-influenza-large-originals.md',
    'tools/aer_influenza_large_originals.py','tools/aer_influenza_large_originals_inspect.py','tools/aer_influenza_large_originals_review.py',
    'reports/aer-influenza-large-originals.json','reports/aer-influenza-large-originals-review.md']


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];old=read_json(PREP/'lane-before.json')['state']
    report=read_json(ROOT/'reports/aer-influenza-large-originals.json');trial=state['trials'][TRIAL];h=l.handoff(compact=True)
    assert report['handoff']['ledger_sha256']==before['sha256'] and trial['status']=='completed' and not OUT.exists()
    assert state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and len(old['trials'])==121
    for k,v in old['trials'].items():assert state['trials'][k]==v
    for k,v in old['directions'].items():assert state['directions'][k]==v
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL and state['versions'][:-1]==old['versions']
    prior=l.mandate(old);actual=l.mandate(state);restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']:restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':102,'research':20}
    delta={'trials':1,'attempts':1,'data_calls':47,'seconds':0,'storage_bytes':0}
    for k,v in delta.items():assert actual['budget'][k]-prior['budget'][k]==v
    for k in ['trials','attempts']:assert state['used'][k]-old['used'][k]==1
    for k in ['seconds','data_calls','storage_bytes']:assert abs(state['used'][k]-old['used'][k]-report['usage'][k])<1e-6
    assert len(trial['attempts'])==1
    rb=Readback(s);bundles=[]
    for root in [SOURCE,PREP,RECOVERY]:
        manifest=rb.manifest(root)
        for name,obj in manifest.items():rb.verify(root/name,obj)
        bundles.append({'bundle':ref(root/'artifact_bundle.json'),'members':len(manifest)})
    fm=rb.manifest(SOURCE);assert ref(SOURCE/'artifact_bundle.json')['sha256']==report['evidence_ref']['sha256']==trial['outcome']['evidence_refs'][0]['sha256']
    def raw(name):return (SOURCE/name).read_bytes()  # Every member above was independently checked against fresh NAS hash/length.
    def frozen(name):return json.loads(raw(name))
    pf=frozen('provenance/preparation/preflight.json');contract=trial['source_contract'];capture=frozen('capture.json');reader=frozen('pdf-read.json');notice=frozen('notice-read.json')
    for item in pf['actual_NAS_member_refs']:
        root=Path(item['root']);assert rb.manifest(root)[item['file']]==item['object_ref'];rb.verify(root/item['file'],item['object_ref'])
    dependency=rb.member(ROOT/'artifacts/aer-influenza-period-originals-review-v1','project/tools/aer_influenza_period_originals_review.py')
    assert file_hash(dependency)==file_hash(ROOT/'tools/aer_influenza_period_originals_review.py')
    for key in ['market_ref','target_ref']:s.resolve(pf[key]['sha256'])
    assert len(pf['preserved_original_periods'])==219 and pf['market']['carriers']==44 and pf['market']['tushare_points_ceiling']==8000 and len(pf['formation_dates'])==1222
    assert capture['complete'] and reader['complete'];rows=capture['sources'];pdfs=[r for r in rows if r['kind']=='pdf']
    assert capture['calls']==len(rows)<=MAX_CALLS and len({r['url'] for r in rows})==len(rows) and rows[0]['url']==contract['notice_seed']['url']
    expected=[r['url'] for r in contract['pdf_seeds']]
    if notice['source']['status']=='received':
        link,parsed=notice_attachment(rows[0]['url'],raw(rows[0]['file']),rows[0]['period']);assert link==notice['attachment'] and parsed==notice['parsed']
        if notice['followed']:
            assert link['issue_numbers']==[679] and link['url']!=contract['notice_seed']['prior_PDF_URL'];expected.append(link['url'])
        else:assert contract['notice_seed']['prior_PDF_URL'] not in [r['url'] for r in pdfs]
    assert [r['url'] for r in pdfs]==expected and len(expected) in [45,46]
    for row in pdfs:
        parent=row['parent'];path=rb.member(Path(parent['source_root']),parent['file']);assert file_hash(path)==parent['sha256']
        link,_=notice_attachment(parent['url'],path.read_bytes(),row['period']);assert link and link['url']==row['url'] and link['issue_numbers']==[pf['source119_issue_expectations'][row['period']]]
    for i,row in enumerate(rows):
        assert row['ordinal']==i and row['request_performed'];name=f'raw/{i:03}/curl-stdout.json'
        if name not in fm:
            assert row['status']=='unavailable' and row['error_type']=='TimeoutExpired';continue
        metrics=frozen(name);assert metrics['exitcode']==row['returncode'] and metrics['http_code']==row['http_status'] and metrics['num_redirects']==row['redirects']==0 and metrics['ssl_verify_result']==0
        if row['status']=='received':
            body=raw(row['file']);assert row['returncode']==0 and row['http_status']==200 and len(body)==row['bytes']==metrics['size_download'] and fm[row['file']]['sha256']==row['sha256']
            if row['kind']=='pdf':assert complete_transfer(body,row['headers']) and len(body)<=contract['PDF_cap']
            assert raw(f'raw/{i:03}/curl-stderr.txt')==b''
        headername=f'raw/{i:03}/headers.txt'
        if headername in fm and raw(headername):
            lines=[x for x in re.split(rb'\r?\n\r?\n',raw(headername)) if x.startswith(b'HTTP/')][-1].decode('iso-8859-1').splitlines();fields={}
            for line in lines[1:]:
                k,v=line.split(':',1);fields.setdefault(k.strip().lower(),[]).append(v.strip())
            assert fields==row['headers']['fields'] and int(lines[0].split()[1])==row['http_status']
    assert capture['received_bytes']==sum(r.get('bytes',0) for r in rows)
    origin=frozen('stream-reader-origin.json');assert reader['companion_sha256']==fm['stream-read-completed.py']['sha256']==origin['new_companion_sha256']
    old_companion=s.resolve(origin['source121_companion_ref']['sha256']).read_text(encoding='utf-8');assert raw('stream-read-completed.py').decode('utf-8').replace('\r\n','\n')==old_companion.replace('12000','5400')
    assert reader['worker_sha256']==file_hash(ROOT/'tools/aer_influenza_period_originals_read.py')
    assert {r['source']['ordinal'] for r in reader['PDFs']}=={r['ordinal'] for r in pdfs if r['status']=='received'}
    for row in reader['PDFs']:
        result=frozen(row['result_file']);assert result==row['result'] and result['source_sha256']==row['source']['sha256']
        if result['status']!='read':continue
        assert result['pages']==result['pdfplumber_pages'] and not result['page_errors']
        for engine,key in [('pypdf','pypdf_page_characters'),('pdfminer','pdfminer_page_characters')]:
            pages=re.split(r'\r?\n\f\r?\n',raw((Path(row['result_file']).parent/(engine+'.txt')).as_posix()).decode('utf-8').replace('\r\n','\n'));assert list(map(len,pages))==result[key]
    content=frozen('content-review.json');inventory=frozen('attachment-inventory.json');samples=frozen('sample-review.json');transcripts=frozen('sample-transcripts.json')['records']
    assert len(inventory['records'])==265 and sum(r['complete_original'] is not None for r in inventory['records'])==content['metrics']['complete_originals']==219+len(reader['PDFs'])
    prior_root=Path(pf['source121_ref']['path']).parent;prior_inventory=read_json(rb.member(prior_root,'attachment-inventory.json'))['records']
    assert [r['period'] for r in inventory['records']]==[r['period'] for r in prior_inventory]
    assert set(r['period'] for r in inventory['records'])==set(pf['source119_issue_expectations'])
    for current,prior_entry in zip(inventory['records'],prior_inventory):
        if prior_entry['complete_original'] is not None:assert current['complete_original']==prior_entry['complete_original']
        if 'source121_failure' in prior_entry:assert current['source121_failure']==prior_entry['source121_failure']
        if 'public_clock_qualified' in prior_entry:assert current['public_clock_qualified']==prior_entry['public_clock_qualified']==False
        else:assert 'public_clock_qualified' not in current  # Preserve unavailable legacy metadata; do not turn absence into a certified value.
    assert {r['period'] for r in inventory['projection_corrections']}=={'2022-W49','2025-W27'}
    for correction in inventory['projection_corrections']:
        assert correction['period'] in ['2022-W49','2025-W27'];obj=correction['actual_source121_notice_ref'];body=s.resolve(obj['sha256']).read_bytes()
        entry=next(r for r in inventory['records'] if r['period']==correction['period']);link,_=notice_attachment(entry['notice_url'],body,entry['period'])
        assert link['issue_numbers']==[entry['expected_issue']] and entry['notice_status']=='received'
    assert samples['numeric_cells']==30*len(transcripts) and samples['viewed_pages']==sum(len(r['images_actually_viewed']) for r in transcripts)
    for r in transcripts:
        assert r['period'] in contract['fixed_samples']
        for img in r['images_actually_viewed']:assert fm[img['file']]['sha256']==img['sha256'] and img['returncode']==0
    extra=frozen('additional-cover-review.json');assert extra['actually_viewed'] and extra['visible_issue']==734 and extra['period']=='2023-W01'
    assert fm[extra['image_ref']['file']]['sha256']==extra['image_ref']['sha256']
    assert report['result']==trial['outcome']['finding']==frozen('review.json') and not report['result']['candidate_designed']
    for path in CODE:assert file_hash(path)==contract['code_refs'][path.name]['sha256']
    assert file_hash(ROOT/'tools/aer_influenza_large_originals_inspect.py')==fm['aer_influenza_large_originals_inspect.py']['sha256']
    assert report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP and report['usage']['seconds']<=SECONDS
    assert report['usage']['data_calls']==capture['calls'] and file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    proof={'bundles':bundles,'member_refs_verified':len(rb.references),'unique_NAS_objects_verified':len(rb.verified),'old_trials_preserved':121,'old_directions_preserved':True,
        'science_exposure_confirmations_rounds_preserved':True,'budget_delta':delta,'usage':report['usage'],'source_metrics':content['metrics'],'sample_numeric_cells':samples['numeric_cells'],
        'sample_relations':samples['relations'],'sample_failed_relations':samples['failed_relations'],'pages_visually_checked':samples['viewed_pages']+1,
        'readback_policy':'Fresh catalog and complete NAS hash/length once per unique digest; subsequent analysis uses these explicitly verified local copies. No offline authority.',
        'preflight_recovery_preserved':ref(RECOVERY/'artifact_bundle.json'),'new_accounts':0,'candidate_designed':False,'source_ready_for_development':False,
        'full_candidate_return':None,'deployment_allowed':False,'cleanup':frozen('execution-completion.json')}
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
    path=ROOT/'reports/aer-influenza-large-originals-review.json';write_json(path,final);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'bundle':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':proof['member_refs_verified']},ensure_ascii=False))


def checks(postcommit=False):
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);report=read_json(ROOT/'reports/aer-influenza-large-originals-review.json')
    assert l.status()['sha256']==report['ledger_sha256'];manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks';out=ROOT/'artifacts'/('aer-influenza-large-originals-'+kind+'-v1');assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-influenza-large-originals-review.json'];checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip();assert parent=='8bdf1dc6ebcdc951e593a9eec15edbd5d7961384'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines();assert set(changed)==set(files)
        info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info);bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit'])
    {'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
