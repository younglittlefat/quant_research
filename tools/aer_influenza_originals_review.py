"""NAS/ledger and full-original audit for source118."""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import argparse
import json
import re
import subprocess

from aer_fed_balance_review import project_check
from aer_influenza_originals import CODE, OUT as SOURCE, PREP, SOURCE116, SOURCE117, TRIAL, CAP
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-influenza-originals-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-influenza-originals.md',
    'tools/aer_influenza_originals.py','tools/aer_influenza_originals_inspect.py','tests/test_influenza_originals.py',
    'tools/aer_influenza_originals_review.py','reports/aer-influenza-originals.json','reports/aer-influenza-originals-review.md']


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state']
    old=read_json(PREP/'lane-before.json')['state'];report=read_json(ROOT/'reports/aer-influenza-originals.json');trial=state['trials'][TRIAL]
    assert report['handoff']['ledger_sha256']==before['sha256'] and not OUT.exists()
    assert trial['status']=='completed' and state['lease'] is None and not l.handoff(compact=True)['pending_trials']
    assert len(old['trials'])==117
    for k,v in old['trials'].items():assert state['trials'][k]==v
    for k,v in old['directions'].items():assert state['directions'][k]==v
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL
    assert state['versions'][:-1]==old['versions']
    prior=l.mandate(old);actual=l.mandate(state);restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']:restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':98,'research':20}
    for k in ['trials','attempts']:assert actual['budget'][k]-prior['budget'][k]==state['used'][k]-old['used'][k]==1
    for k in ['seconds','data_calls','storage_bytes']:
        assert actual['budget'][k]==prior['budget'][k]
        assert abs(state['used'][k]-old['used'][k]-report['usage'][k])<1e-6
    verified=[];manifests={}
    for parent in [SOURCE116,SOURCE117,PREP,SOURCE]:
        bundle=ref(parent/'artifact_bundle.json');manifest=read_json(s.resolve(bundle['sha256']))['files'];manifests[parent.name]=manifest
        for name,obj in manifest.items():assert (parent/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
        verified.append({'bundle':bundle,'members':len(manifest),'actual_NAS_bytes_equal':True})
    fm=manifests[SOURCE.name]
    def raw(name):return s.resolve(fm[name]['sha256']).read_bytes()
    def frozen(name):return json.loads(raw(name))
    capture=frozen('capture.json');pdf=frozen('pdf-read.json');content=frozen('content-review.json')
    assert capture['calls']==4 and capture['complete'] and len(capture['sources'])==4
    assert sum(r.get('bytes',0) for r in capture['sources'])==capture['received_bytes']
    accepted=[]
    for i,r in enumerate(capture['sources']):
        seed=trial['source_contract']['seeds'][i];assert seed['url']==r['url']
        if r.get('file'):assert len(raw(r['file']))==r['bytes'] and fm[r['file']]['sha256']==r['sha256']
        metrics=frozen(f'raw/{i:03}/curl-stdout.json');assert metrics['exitcode']==r['returncode'] and metrics['http_code']==r['http_status']
        if r['status']!='received':continue
        full=raw(r['file']);prefix=s.resolve(manifests[SOURCE116.name][seed['file']]['sha256']).read_bytes()
        assert len(full)==seed['total'] and full[:len(prefix)]==prefix and len(prefix)==2048000
        assert full.startswith(b'%PDF-') and b'%%EOF' in full[-2048:] and r['returncode']==0 and r['http_status']==200 and r['redirects']==0
        text=raw(f'raw/{i:03}/headers.txt').decode('iso-8859-1');block=[b for b in re.split(r'\r?\n\r?\n',text) if b.startswith('HTTP/')][-1]
        lines=block.splitlines();fields={}
        for line in lines[1:]:
            k,v=line.split(':',1);fields.setdefault(k.strip().lower(),[]).append(v.strip())
        assert int(lines[0].split()[1])==200 and fields==r['headers']['fields']
        assert fields['content-length']==[str(len(full))] and fields['content-type']==['application/pdf']
        assert fields.get('content-encoding',['identity'])==['identity']
        for k in ['etag','last-modified']:assert len(fields.get(k,[]))<=1
        accepted.append({'url':r['url'],'sha256':r['sha256'],'bytes':len(full),'prefix_equal':len(prefix)})
    for p in pdf['PDFs']:
        if p['status']!='read':continue
        for name in ['pypdf_text_file','pdfminer_text_file']:
            pages=re.split(r'\r?\n\f\r?\n',raw(p[name]).decode('utf-8'));assert len(pages)==p['pages']
        for page in p['rendered_pages']:assert page['file'] in fm
    for table in content['tables']:
        values=table['counts']
        for row in values.values():assert row[0]+row[1]==row[2]
        for check in table['type_checks']:
            i=check['region'];assert values[check['parent']][i]==sum(values[k][i] for k in check['children'])
        for check in table['percent_checks']:
            assert check['numerator']==values[check['row']][check['region']]
            assert check['denominator']==values[check['denominator_row']][check['region']]
            actual=Decimal(check['numerator'])*100/Decimal(check['denominator'])
            assert actual==Decimal(check['calculated']) and abs(actual-Decimal(check['printed']))<=Decimal(check['tolerance'])
    assert len(content['tables'])==3 and content['pages_read_both_engines']==60 and content['all_rendered_pages_visually_checked']==21
    for image in content['visual_page_refs']:assert fm[image['file']]['sha256']==image['sha256']
    for i,table in enumerate(content['tables']):
        assert table['PDF_sha256']==capture['sources'][i]['sha256'] and table['render_sha256']==fm[f'pages/{i:03}-04.png']['sha256']
        assert {r[0]:[int(re.match(r'\d+',v).group()) for v in r[1:]] for r in table['raw_rows']}==table['counts']
        for engine in ['pypdf','pdfminer']:
            pages=re.split(r'\r?\n\f\r?\n',raw(f'text/{i:03}/{engine}.txt').decode('utf-8'));compact=re.sub(r'\s+','',pages[3])
            if i<2:
                for row in table['raw_rows']:assert re.sub(r'\s+','', ''.join(row)) in compact
            else:assert '4615' not in compact and '检测数461520186633' not in compact
    assert sum(t['regional_checks']+len(t['type_checks'])+len(t['percent_checks']) for t in content['tables'])==102
    last=capture['sources'][3];metrics=frozen('raw/003/curl-stdout.json')
    assert last['returncode']==56 and last['http_status']==0 and last['error_type']=='IndexError'
    assert metrics['size_download']==0 and raw('raw/003/headers.txt')==b'' and 'raw/003/response.body' not in fm
    prior_conflict=json.loads(s.resolve(manifests[SOURCE117.name]['supplemental/content-review.json']['sha256']).read_bytes())['source_internal_conflict']
    assert content['source117_conflict_retained']==prior_conflict
    assert report['result']==trial['outcome']['finding']==frozen('review.json')
    for p in CODE:assert file_hash(p)==trial['source_contract']['code_refs'][p.name]['sha256']
    assert set(p.relative_to(ROOT).as_posix() for p in CODE[:4])<=set(PROJECT)
    assert report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    proof={'bundles':verified,'member_refs_verified':sum(r['members'] for r in verified),'new_originals':accepted,
        'old_trials_preserved':117,'old_directions_preserved':True,'science_exposure_confirmations_rounds_preserved':True,
        'budget_delta':{'trials':1,'attempts':1},'resource_ceilings_unchanged':True,'usage':report['usage'],
        'read_PDFs':sum(r['status']=='read' for r in pdf['PDFs']),'pages':sum(r.get('pages',0) for r in pdf['PDFs']),
        'rendered_pages':sum(len(r.get('rendered_pages',[])) for r in pdf['PDFs']),
        'content_review_ref':fm['content-review.json'],'table_cells':sum(t['numeric_cells'] for t in content['tables']),
        'candidate_designed':False,'source_ready_for_development':False,'full_candidate_return':None,'deployment_allowed':False,
        'cleanup':'No disposable helper process or fixture directory; all captured originals, failures and inspections retained as formal NAS evidence.'}
    OUT.mkdir();write_json(OUT/'lane-before-audit.json',before);write_json(OUT/'readback.json',proof)
    write_json(OUT/'project-checks.json',project_check(OUT/'project',PROJECT))
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    assert not subprocess.check_output(['git','diff','--','src','tools/aer_development_evaluation.py'],cwd=ROOT).strip()
    assert l.status()==before;bundle=s.freeze_tree(OUT)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (OUT/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    reflection=deepcopy(trial['reflection']);reflection.update(trial_id=TRIAL,learning_refs=[bundle],independent_source_readback=ref(OUT/'readback.json'))
    l.reflect(reflection);after=l.status()
    for k in state:
        if k!='trials':assert after['state'][k]==state[k]
    for k,v in state['trials'].items():
        if k!=TRIAL:assert after['state']['trials'][k]==v
        else:
            a=deepcopy(v);b=deepcopy(after['state']['trials'][k])
            for x in [a,b]:x.pop('reflection',None);x.pop('reflections',None)
            assert a==b
    report={'review_ref':bundle,'source_ref':report['evidence_ref'],'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)}
    path=ROOT/'reports/aer-influenza-originals-review.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':proof['member_refs_verified']},ensure_ascii=False))


def checks(postcommit=False):
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    report=read_json(ROOT/'reports/aer-influenza-originals-review.json');assert l.status()['sha256']==report['ledger_sha256']
    manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks';out=ROOT/'artifacts'/('aer-influenza-originals-'+kind+'-v1');assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-influenza-originals-review.json'];checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip();assert parent=='d4ad99968176448ed62296aa95e6162a2378e963'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines()
        assert set(changed)==set(files);info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info);bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit'])
    {'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
