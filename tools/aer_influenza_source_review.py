"""Independent NAS/ledger and exact project coverage audit for source116."""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import argparse
import json
import re
import subprocess

from aer_fed_balance_review import project_check
from aer_influenza_source import CODE, OUT as SOURCE, PREP, HISTORY, TRIAL
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'artifacts/aer-influenza-source-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-influenza-source.md',
    'tools/aer_influenza_source.py','tools/aer_influenza_inspect.py','tests/test_influenza_source.py',
    'reports/aer-influenza-source.json','reports/aer-influenza-source-review.md','tools/aer_influenza_source_review.py']


def audit():
    s=CentralStore(); l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=l.status(); state=before['state']; old=read_json(PREP/'lane-before.json')['state']
    source=read_json(ROOT/'reports/aer-influenza-source.json'); trial=state['trials'][TRIAL]
    assert source['handoff']['ledger_sha256']==before['sha256'] and not OUT.exists()
    assert trial['status']=='completed' and state['lease'] is None and not l.handoff(compact=True)['pending_trials']
    for key,value in old['trials'].items(): assert state['trials'][key]==value
    assert len(old['trials'])==115
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']: assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL
    assert state['versions'][:-1]==old['versions']
    prior=l.mandate(old); actual=l.mandate(state); restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']: restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':96,'research':20}
    for k,delta in [('trials',1),('attempts',1),('storage_bytes',128*1024**2)]: assert actual['budget'][k]-prior['budget'][k]==delta
    for k in ['seconds','data_calls']: assert actual['budget'][k]==prior['budget'][k]
    for k,delta in [('trials',1),('attempts',1),('data_calls',14)]: assert state['used'][k]-old['used'][k]==delta
    for k in ['seconds','storage_bytes']: assert abs(state['used'][k]-old['used'][k]-source['usage'][k])<1e-6
    verified=[]; manifests={}
    for parent in [HISTORY,PREP,SOURCE]:
        bundle=ref(parent/'artifact_bundle.json'); manifest=read_json(s.resolve(bundle['sha256']))['files']; manifests[parent.name]=manifest
        for name,obj in manifest.items(): assert (parent/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
        verified.append({'bundle':bundle,'members':len(manifest),'actual_NAS_bytes_equal':True})
    fm=manifests[SOURCE.name]
    def frozen(name): return read_json(s.resolve(fm[name]['sha256']))
    receipt=frozen('capture.json'); inspection=frozen('source-inspection.json'); result=frozen('review.json')
    assert trial['outcome']['finding']==result and source['result']==result
    assert receipt['calls']==14 and len({r['url'] for r in receipt['sources']})==14 and receipt['complete'] and not receipt['queue']
    assert sum(r.get('bytes',0) for r in receipt['sources'])==receipt['received_bytes']==10387934
    assert len([r for r in receipt['sources'] if r['status']=='received' and r['format']=='html'])==8
    partials=[]
    for i,r in enumerate(receipt['sources']):
        metrics=frozen(f'raw/{i:03}/curl-stdout.json')
        assert metrics['exitcode']==r['returncode'] and metrics['http_code']==r['http_status'] and r['redirects']==0
        if r['kind']=='pdf':
            raw=s.resolve(fm[r['file']]['sha256']).read_bytes()
            assert len(raw)==2048000 and raw.startswith(b'%PDF-') and b'%%EOF' not in raw[-2048:]
            assert r['returncode']==28 and r['http_status']==200 and r['status']=='unavailable'
            expected=int(re.search(r'out of (\d+) bytes',metrics['errormsg']).group(1))
            partials.append({'url':r['url'],'received_bytes':len(raw),'declared_total_bytes':expected,'missing_bytes':expected-len(raw),'raw_NAS_verified':True})
        elif r['status']=='unavailable':
            assert i==2 and r['http_status']==0 and r['returncode']==28 and 'file' not in r
    assert len(partials)==5 and frozen('pdf-read.json')['PDFs']==[]
    cells=inspection['one_original_HTML_table']; assert cells['numeric_content_cells']==30
    counts={row[0]:[int(re.match(r'\d+',v).group()) for v in row[1:]] for row in cells['raw_cells']}
    assert counts['检测数']==[5056,4746,9802] and counts['阳性数（%）']==[123,1,124]
    for values in counts.values(): assert values[0]+values[1]==values[2]
    for check in cells['percent_checks']:
        i=['south','north','total'].index(check['region']); numerator=counts[check['row']][i]; denominator=counts[check['denominator_row']][i]
        assert denominator==check['denominator_count'] and Decimal(numerator)*100/Decimal(denominator)==Decimal(check['computed_percent'])
    assert len(cells['percent_checks'])==14 and inspection['complete_PDFs']==inspection['rendered_PDF_pages']==0
    assert len(inspection['catalogs'])==3 and all(r['page_count_in_actual_JS']==30 for r in inspection['catalogs'])
    for path in CODE: assert file_hash(path)==trial['source_contract']['code_refs'][path.name]['sha256']
    assert set(str(p.relative_to(ROOT)).replace('\\','/') for p in CODE[:-1])<=set(PROJECT)
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    assert source['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=160*1024**2
    OUT.mkdir(); write_json(OUT/'lane-before-audit.json',before)
    proof={'bundle_readback':verified,'old_trials_exactly_preserved':115,
        'budget_delta':{'trials':1,'attempts':1,'storage_bytes':128*1024**2},'time_and_request_ceilings_unchanged':True,
        'all_old_science_exposures_confirmations_and_rounds_preserved':True,'usage':source['usage'],
        'calls':14,'complete_HTML':8,'catalog_timeout_without_body':1,'partial_PDFs':partials,
        'complete_PDFs':0,'rendered_PDF_pages':0,'HTML_table_cells':30,'percentage_checks':14,
        'tests':'2 passed in0.37s; fixtureonly link/scope tests, PDF runtime import available but no completePDF parsed',
        'planned_code_and_contract_hashes_equal':True,'evaluator_and_core_unchanged':True,
        'initial_HTML_regex_failure_preserved':True,'new_market_calls_or_accounts':0,'source_ready_for_development':False,
        'cleanup':'No disposable temporary fixture directory or helper process created; all captured partialbytes and analysis are formal NAS evidence.'}
    write_json(OUT/'readback.json',proof); write_json(OUT/'project-checks.json',project_check(OUT/'project',PROJECT))
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    assert not subprocess.check_output(['git','diff','--','src','tools/aer_development_evaluation.py'],cwd=ROOT).strip()
    assert l.status()==before
    bundle=s.freeze_tree(OUT)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items(): assert (OUT/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    reflection=deepcopy(trial['reflection']); reflection.update(trial_id=TRIAL,learning_refs=[bundle],independent_source_readback=ref(OUT/'readback.json'))
    l.reflect(reflection); after=l.status()
    for k in state:
        if k!='trials': assert after['state'][k]==state[k]
    for key,value in state['trials'].items():
        if key!=TRIAL: assert after['state']['trials'][key]==value
        else:
            a=deepcopy(value); b=deepcopy(after['state']['trials'][key])
            for x in [a,b]: x.pop('reflection',None); x.pop('reflections',None)
            assert a==b
    report={'review_ref':bundle,'source_ref':source['evidence_ref'],'ledger_sha256':after['sha256'],'readback':proof,
        'handoff':l.handoff(compact=True),'full_candidate_return':None,'deployment_allowed':False}
    path=ROOT/'reports/aer-influenza-source-review.json'; write_json(path,report); obj=s.stage_object(path)
    s.register_objects([obj]); assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':sum(r['members'] for r in verified)},ensure_ascii=False))


def checks(postcommit=False):
    s=CentralStore(); l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    report=read_json(ROOT/'reports/aer-influenza-source-review.json'); assert l.status()['sha256']==report['ledger_sha256']
    manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks'; out=ROOT/'artifacts'/('aer-influenza-source-'+kind+'-v1'); assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-influenza-source-review.json']; checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip(); assert parent=='cb23348c72fdc3b5c7fbe3c082ed43e6bb007b60'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines()
        assert set(changed)==set(files); info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info); bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items(): assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit'])
    {'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
