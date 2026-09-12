"""Read back source121 from NAS and verify preserved science and actual resource use."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import argparse
import json
import re
import subprocess

from aer_fed_balance_review import project_check
from aer_influenza_period_originals import ROOT,OUT as SOURCE,PREP,CODE,TRIAL,CAP,SECONDS,MAX_CALLS,SENTINELS,complete_transfer,notice_attachment
from aer_influenza_period_originals_inspect import compact,TABLES
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT=ROOT/'artifacts/aer-influenza-period-originals-review-v1'
RECOVERY=ROOT/'artifacts/aer-influenza-period-originals-audit-recovery-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-influenza-period-originals.md',
    'tools/aer_influenza_period_originals.py','tools/aer_influenza_period_originals_read.py','tools/aer_influenza_period_originals_inspect.py',
    'tools/aer_influenza_period_originals_review.py','tests/test_influenza_period_originals.py',
    'reports/aer-influenza-period-originals.json','reports/aer-influenza-period-originals-review.md']


class Readback:
    """One fresh catalog/NAS content-hash check per unique digest in this audit only."""
    def __init__(self,store):self.store=store;self.verified={};self.references=[];self.manifests={}

    def verify(self,path,obj):
        digest=obj['sha256']
        if digest not in self.verified:
            nas=self.store.resolve(digest)  # Checks fresh MySQL registration, length and full NAS file hash.
            self.verified[digest]={'byte_size':nas.stat().st_size,'fresh_catalog_and_NAS_hash_verified':True}
        assert path.is_file() and file_hash(path)==digest and path.stat().st_size==self.verified[digest]['byte_size']
        self.references.append({'path':str(path),'sha256':digest})
        if len(self.references)%100==0:print(json.dumps({'readback_references':len(self.references),'unique_NAS_objects':len(self.verified)}),flush=True)
        return path

    def manifest(self,root):
        key=str(root)
        if key not in self.manifests:
            path=root/'artifact_bundle.json';self.verify(path,ref(path));self.manifests[key]=read_json(path)['files']
        return self.manifests[key]

    def member(self,root,name):return self.verify(root/name,self.manifest(root)[name])


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];old=read_json(PREP/'lane-before.json')['state']
    report=read_json(ROOT/'reports/aer-influenza-period-originals.json');trial=state['trials'][TRIAL]
    assert report['handoff']['ledger_sha256']==before['sha256'] and not OUT.exists() and trial['status']=='completed'
    h=l.handoff(compact=True);assert state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and len(old['trials'])==120
    for k,v in old['trials'].items():assert state['trials'][k]==v
    for k,v in old['directions'].items():assert state['directions'][k]==v
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL and state['versions'][:-1]==old['versions']
    prior=l.mandate(old);actual=l.mandate(state);restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']:restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':101,'research':20}
    delta={'trials':1,'attempts':1,'seconds':SECONDS,'data_calls':MAX_CALLS,'storage_bytes':CAP}
    for k,v in delta.items():assert actual['budget'][k]-prior['budget'][k]==v
    for k in ['trials','attempts']:assert state['used'][k]-old['used'][k]==1
    for k in ['seconds','data_calls','storage_bytes']:assert abs(state['used'][k]-old['used'][k]-report['usage'][k])<1e-6
    assert len(trial['attempts'])==1
    rb=Readback(s);bundles=[]
    for root in [SOURCE,PREP,RECOVERY]:
        manifest=rb.manifest(root)
        for name,obj in manifest.items():rb.verify(root/name,obj)
        bundles.append({'bundle':ref(root/'artifact_bundle.json'),'members':len(manifest),'all_members_verified':True})
    fm=rb.manifest(SOURCE)
    assert ref(SOURCE/'artifact_bundle.json')['sha256']==report['evidence_ref']['sha256']==trial['outcome']['evidence_refs'][0]['sha256']
    assert report['evidence_ref']==trial['outcome']['evidence_refs'][0]
    def raw(name):return (SOURCE/name).read_bytes()  # Explicitly derived from every-member verified copies above.
    def frozen(name):return json.loads(raw(name))
    capture=frozen('capture.json');reader=frozen('pdf-read.json');content=frozen('period-content-review.json');inventory=frozen('attachment-inventory.json');sample=frozen('sentinel-review.json')
    assert capture['complete'] and capture['calls']==len(capture['sources'])==263 and capture['sentinel_gate_passed'] and not capture['unrequested_PDFs']
    assert reader['complete'] and reader['companion_sha256']==fm['stream-read-completed.py']['sha256'] and reader['worker_sha256']==file_hash(CODE[1])
    plan=frozen('plan.json');contract=plan['source_contract'];sources=capture['sources'];pdfs=[r for r in sources if r['kind']=='pdf'];notices=frozen('notice-read.json')['records']
    assert [r['url'] for r in sources[:2]]==[r['url'] for r in contract['notice_seeds']]
    assert [r['period'] for r in sources[2:6]]==SENTINELS and all(r['status']=='received' for r in sources[:6])
    extra=[]
    for notice in notices:
        source=notice['source'];link,parsed=notice_attachment(source['url'],raw(source['file']),source['period'])
        assert link==notice['attachment'] and parsed==notice['parsed'];extra.append(link['url'])
    assert {r['url'] for r in pdfs}=={r['url'] for r in contract['pdf_seeds']}|set(extra) and len({r['url'] for r in sources})==263
    assert not {r['PDF_URL'] for r in contract['complete_originals']}&{r['url'] for r in pdfs}
    for row in pdfs:
        parent=row['parent'];path=rb.member(Path(parent['source_root']),parent['file']);assert file_hash(path)==parent['sha256']
        link,_=notice_attachment(parent['url'],path.read_bytes(),row['period']);assert link and link['url']==row['url']
    for i,row in enumerate(sources):
        assert row['ordinal']==i and row['request_performed'];metrics=frozen(f'raw/{i:03}/curl-stdout.json')
        assert metrics['exitcode']==row['returncode'] and metrics['http_code']==row['http_status'] and metrics['num_redirects']==row['redirects']==0 and metrics['ssl_verify_result']==0
        if row['status']=='received':
            body=raw(row['file']);assert len(body)==row['bytes'] and fm[row['file']]['sha256']==row['sha256'] and row['returncode']==0 and row['http_status']==200
            if row['kind']=='pdf':assert complete_transfer(body,row['headers'])
            assert raw(f'raw/{i:03}/curl-stderr.txt')==b''
        elif row['returncode']==63:
            assert row['http_status']==200 and int(row['headers']['fields']['content-length'][0])>contract['PDF_cap'] and metrics['size_download']==0
            assert f'raw/{i:03}/response.body' not in fm
        elif row['returncode']==56:
            assert row['http_status']==0 and metrics['size_download']==0 and raw(f'raw/{i:03}/headers.txt')==b''
            assert 'missing close_notify' in raw(f'raw/{i:03}/curl-stderr.txt').decode('utf-8') and f'raw/{i:03}/response.body' not in fm
        else:
            assert row['period']=='2021-W50' and row['returncode']==0 and row['http_status']==404 and row['bytes']==146
            assert b'404 Not Found' in raw(row['file'])
        headers=raw(f'raw/{i:03}/headers.txt')
        if headers:
            blocks=[x for x in re.split(rb'\r?\n\r?\n',headers) if x.startswith(b'HTTP/')];lines=blocks[-1].decode('iso-8859-1').splitlines();fields={}
            for line in lines[1:]:
                k,v=line.split(':',1);fields.setdefault(k.strip().lower(),[]).append(v.strip())
            assert int(lines[0].split()[1])==row['http_status'] and fields==row['headers']['fields']
    assert capture['received_bytes']==sum(r.get('bytes',0) for r in sources)==838178649
    assert Counter((r['returncode'],r['http_status']) for r in sources if r['status']!='received')==Counter({(63,200):38,(56,0):7,(0,404):1})
    assert len(reader['PDFs'])==215 and sum(r['result']['pages'] for r in reader['PDFs'])==4551
    for row in reader['PDFs']:
        result=frozen(row['result_file']);assert result==row['result'] and result['source_sha256']==row['source']['sha256'] and result['status']=='read' and not result['page_errors']
        assert result['pages']==result['pdfplumber_pages']
        for engine,key in [('pypdf','pypdf_page_characters'),('pdfminer','pdfminer_page_characters')]:
            name=(Path(row['result_file']).parent/(engine+'.txt')).as_posix();pages=re.split(r'\r?\n\f\r?\n',raw(name).decode('utf-8').replace('\r\n','\n'))
            assert list(map(len,pages))==result[key]
            if row['period'] in TABLES and row['period']!='2021-W27':
                for values in TABLES[row['period']].values():assert ''.join(values) in compact(pages[3])
    assert sample['numeric_cells']==120 and sample['regional_checks']+sample['type_checks']+sample['percent_checks']==143 and sample['all_rendered_pages_visually_checked']==20
    assert sample['new_source_conflicts'][2]['printed_sensitive_percent_consistent'] is False
    assert content['additional_identity_review']['pages_visually_checked']==3 and content['metrics']['both_engines_blank_cover_PDFs']==162
    for img in sample['visual_page_refs']+content['additional_identity_review']['page_refs']:assert fm[img['file']]['sha256']==img['sha256'] and img['returncode']==0
    assert len(inventory['records'])==265 and sum(r['complete_original'] is not None for r in inventory['records'])==219
    for entry in contract['complete_originals']:
        oldpdf=entry['complete_original'];path=rb.member(Path(oldpdf['source_root']),oldpdf['file']);assert file_hash(path)==oldpdf['sha256'] and path.stat().st_size==oldpdf['bytes']
    preflight=frozen('provenance/preparation/preflight.json')
    for key in ['market_ref','target_ref']:
        obj=preflight[key];nas=s.resolve(obj['sha256']);assert nas.is_file()
    assert preflight['market']['carriers']==44 and preflight['market']['tushare_points_ceiling']==8000 and len(preflight['formation_dates'])==1222
    assert report['result']==trial['outcome']['finding']==frozen('review.json') and not report['result']['candidate_designed']
    for path in CODE:assert file_hash(path)==contract['code_refs'][path.name]['sha256']
    assert file_hash(ROOT/'tools/aer_influenza_period_originals_inspect.py')==fm['aer_influenza_period_originals_inspect.py']['sha256']
    assert report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP
    assert report['usage']['seconds']<=SECONDS and report['usage']['data_calls']==263
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    proof={'bundles':bundles,'member_refs_verified':len(rb.references),'unique_NAS_objects_verified':len(rb.verified),
        'readback_policy':'Fresh MySQL registration and full NAS content hashes once per unique digest in this audit; each local member hash/size checked. Subsequent parsing uses those verified local copies. No anonymous shared cache or offline authority.',
        'old_trials_preserved':120,'old_directions_preserved':True,'science_exposure_confirmations_rounds_preserved':True,'budget_delta':delta,'usage':report['usage'],
        'source_metrics':content['metrics'],'old_complete_originals_rechecked':4,'frozen_worker_unchanged':True,'archived_companions_verified':True,
        'initial_audit_reference_shape_error_preserved':ref(RECOVERY/'artifact_bundle.json'),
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
    path=ROOT/'reports/aer-influenza-period-originals-review.json';write_json(path,final);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'bundle':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':proof['member_refs_verified']},ensure_ascii=False))


def checks(postcommit=False):
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);report=read_json(ROOT/'reports/aer-influenza-period-originals-review.json')
    assert l.status()['sha256']==report['ledger_sha256'];manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks';out=ROOT/'artifacts'/('aer-influenza-period-originals-'+kind+'-v1');assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-influenza-period-originals-review.json'];checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip();assert parent=='ef8ef3a7f211b118bcefcab44a0a2fd044489ccf'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines();assert set(changed)==set(files)
        info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info);bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit'])
    {'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
