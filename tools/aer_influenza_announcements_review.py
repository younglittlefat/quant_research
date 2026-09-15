"""NAS readback, unchanged science and same-plan startup recovery for source120."""
from collections import Counter
from copy import deepcopy
from datetime import date
from html import unescape
from pathlib import Path
from urllib.parse import urljoin
import argparse
import json
import re
import subprocess

from aer_fed_balance_review import project_check
from aer_influenza_announcements import CODE, OUT as SOURCE, PREP, SOURCE116, SOURCE119, TRIAL, CAP
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-influenza-announcements-review-v1'
RECOVERY=ROOT/'artifacts/aer-influenza-announcements-startup-recovery-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-influenza-announcements.md',
    'tools/aer_influenza_announcements.py','tools/aer_influenza_announcements_resume.py','tools/aer_influenza_announcements_inspect.py',
    'tests/test_influenza_announcements.py','tools/aer_influenza_announcements_review.py','reports/aer-influenza-announcements.json','reports/aer-influenza-announcements-review.md']


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];old=read_json(PREP/'lane-before.json')['state']
    report=read_json(ROOT/'reports/aer-influenza-announcements.json');trial=state['trials'][TRIAL]
    assert report['handoff']['ledger_sha256']==before['sha256'] and not OUT.exists() and trial['status']=='completed'
    assert state['lease'] is None and not l.handoff(compact=True)['pending_trials'] and len(old['trials'])==119
    for k,v in old['trials'].items():assert state['trials'][k]==v
    for k,v in old['directions'].items():assert state['directions'][k]==v
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL and state['versions'][:-1]==old['versions']
    prior=l.mandate(old);actual=l.mandate(state);restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']:restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':100,'research':20}
    delta={'trials':1,'attempts':1,'seconds':0,'data_calls':246,'storage_bytes':CAP}
    for k,v in delta.items():assert actual['budget'][k]-prior['budget'][k]==v
    for k in ['trials','attempts']:assert state['used'][k]-old['used'][k]==1
    for k in ['seconds','data_calls','storage_bytes']:assert abs(state['used'][k]-old['used'][k]-report['usage'][k])<1e-6
    verified=[];manifests={}
    for parent in [SOURCE116,SOURCE119,PREP,RECOVERY,SOURCE]:
        bundle=ref(parent/'artifact_bundle.json');manifest=read_json(s.resolve(bundle['sha256']))['files'];manifests[parent.name]=manifest
        for name,obj in manifest.items():assert (parent/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
        verified.append({'bundle':bundle,'members':len(manifest),'actual_NAS_bytes_equal':True});print(json.dumps({'verified':parent.name,'members':len(manifest)}),flush=True)
    fm=manifests[SOURCE.name]
    def raw(name):return s.resolve(fm[name]['sha256']).read_bytes()
    def frozen(name):return json.loads(raw(name))
    capture=frozen('capture.json');announcements=frozen('announcements.json');content=frozen('content-review.json');inventory=frozen('attachment-inventory.json')
    assert capture['complete'] and capture['calls']==len(capture['sources'])==260
    assert sum(r.get('bytes',0) for r in capture['sources'])==capture['received_bytes']==3286014
    assert [r['url'] for r in capture['sources']]==[r['url'] for r in trial['source_contract']['seeds']]
    for i,r in enumerate(capture['sources']):
        assert i==r['ordinal'];metrics=frozen(f'raw/{i:03}/curl-stdout.json')
        assert metrics['exitcode']==r['returncode'] and metrics['http_code']==r['http_status'] and metrics['num_redirects']==r['redirects']==0
        assert metrics['ssl_verify_result']==0
        if r['status']!='received':
            assert r['period'] in ['2022-W49','2025-W27'] and r['returncode']==56 and r['http_status']==0 and metrics['size_download']==0
            assert raw(f'raw/{i:03}/headers.txt')==b'' and f'raw/{i:03}/response.body' not in fm
            assert 'missing close_notify' in raw(f'raw/{i:03}/curl-stderr.txt').decode('utf-8');continue
        body=raw(r['file']);assert len(body)==r['bytes'] and fm[r['file']]['sha256']==r['sha256'] and r['returncode']==0 and r['http_status']==200
        assert metrics['scheme'].lower()=='https' and raw(f'raw/{i:03}/curl-stderr.txt')==b''
        block=[b for b in re.split(r'\r?\n\r?\n',raw(f'raw/{i:03}/headers.txt').decode('iso-8859-1')) if b.startswith('HTTP/')][-1];lines=block.splitlines();fields={}
        for line in lines[1:]:
            k,v=line.split(':',1);fields.setdefault(k.strip().lower(),[]).append(v.strip())
        assert int(lines[0].split()[1])==200 and fields==r['headers']['fields'] and fields['content-length']==[str(len(body))]
        assert fields.get('content-encoding',['identity'])==['identity'] and 'text/html' in fields['content-type'][0]
    rows=announcements['records'];checks={r['period']:r for r in content['independent_header_attachment_checks']};clocks={r['period']:r for r in content['clock_rows']}
    assert len(rows)==len(inventory['records'])==265 and sum(r['parse_status']=='parsed' for r in rows)==263
    old_entries=json.loads(s.resolve(manifests[SOURCE119.name]['report-inventory.json']['sha256']).read_bytes())['reports']
    assert [r['period'] for r in rows]==[r['period'] for r in old_entries]
    cutoff_mismatches=[];PDFs=[];complete=[]
    for i,(r,attachment) in enumerate(zip(rows,inventory['records'])):
        assert r['period']==attachment['period'] and r['source']['url']==attachment['notice_url']
        if r['parse_status']!='parsed':assert attachment['PDF_URL'] is None and attachment['complete_original'] is None;continue
        root=Path(r['source_root']);m=manifests[root.name];obj=m[r['source']['file']];text=s.resolve(obj['sha256']).read_bytes().decode('utf-8-sig')
        assert obj['sha256']==r['source']['sha256']==attachment['notice_sha256']
        clean=lambda t:unescape(re.sub(r'<[^>]*>','',t)).strip()
        titles=[clean(x) for x in re.findall(r'<h3\b[^>]*>(.*?)</h3>',text,re.S|re.I)];headers=[clean(x) for x in re.findall(r'<h5\b[^>]*>(.*?)</h5>',text,re.S|re.I)]
        assert titles==[x['text'] for x in r['parsed']['title_records']] and headers==r['parsed']['publication_header']
        pub=re.findall(r'发布时间\s*[：:]\s*(\d{4}-\d{2}-\d{2})','\n'.join(headers));assert pub==[r['catalog_date']]
        title=re.fullmatch(r'(20\d{2})\s*年?\s*第\s*(\d+)\s*周',titles[0]);assert f'{int(title[1])}-W{int(title[2]):02}'==r['period']
        pdf=[(urljoin(r['source']['url'],href),clean(label)) for href,label in re.findall(r'<a\b[^>]*href="([^"]+\.pdf)"[^>]*>(.*?)</a>',text,re.S|re.I)]
        assert pdf==[(attachment['PDF_URL'],attachment['PDF_anchor'])] and len(pdf)==1
        assert re.findall(r'第\s*(\d+)\s*期',pdf[0][1])==[str(653+i)] and attachment['expected_issue']==653+i
        plain=clean(re.sub(r'<(?:script|style)\b[^>]*>.*?</(?:script|style)>','',text,flags=re.S|re.I))
        cutoffs=[date(int(y),int(m),int(d)).isoformat() for y,m,d in re.findall(r'截至\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日',plain)]
        expected=date.fromisocalendar(int(title[1]),int(title[2]),7).isoformat();assert cutoffs==checks[r['period']]['overview_cutoff_dates'] and expected==checks[r['period']]['expected_ISO_week_end_label']
        if cutoffs[0]!=expected:cutoff_mismatches.append(r['period'])
        assert (SOURCE/r['visible_text_file']).read_bytes()==raw(r['visible_text_file'])
        token='-'.join(re.search(r'/P0(\d{4})(\d{2})(\d{2})',pdf[0][0]).groups());clock=clocks[r['period']]
        assert clock['PDF_URL_date_token']==token and clock['HTML_date']==pub[0] and clock['PDF_token_minus_HTML_days']==(date.fromisoformat(token)-date.fromisoformat(pub[0])).days
        PDFs.append(pdf[0][0])
        original=attachment['complete_original']
        if original:
            root=Path(original['source_root']);m=read_json(s.resolve(ref(root/'artifact_bundle.json')['sha256']))['files'];obj=m[original['file']];body=s.resolve(obj['sha256']).read_bytes()
            assert obj['sha256']==original['sha256'] and body==(root/original['file']).read_bytes() and len(body)==original['bytes'] and body.startswith(b'%PDF-') and b'%%EOF' in body[-2048:]
            complete.append({'period':r['period'],'PDF_url':pdf[0][0],'object_ref':obj,'actual_NAS_bytes_equal':True})
    assert len(set(PDFs))==263 and len(complete)==4 and cutoff_mismatches==['2021-W27','2025-W21']
    assert sum(x['complete_original'] is None for x in inventory['records'])==261
    assert sum(x['PDF_URL'] is not None and x['complete_original'] is None for x in inventory['records'])==259
    assert sum(r['PDF_URL_date_token']=='2026-01-23' for r in clocks.values())==106
    assert sum(r['PDF_token_minus_HTML_days']>30 for r in clocks.values())==105 and max(r['PDF_token_minus_HTML_days'] for r in clocks.values())==743
    recovery=frozen('provenance/startup-recovery/before-resume.json');execution=frozen('execution.json')
    assert recovery['used']['attempts']==old['used']['attempts']==118 and recovery['used']['trials']==120 and recovery['lease'] is None
    assert recovery['registered_trial']['attempts']==[] and recovery['registered_trial']['status']=='planned' and len(trial['attempts'])==1
    assert execution['registered_plan_reused'] and execution['lease_seconds']==3600 and 'lease_seconds=7200' in raw('provenance/preparation/aer_influenza_announcements.py').decode('utf-8')
    assert report['result']==trial['outcome']['finding']==frozen('review.json')
    for p in CODE:assert file_hash(p)==trial['source_contract']['code_refs'][p.name]['sha256']
    for name,key in [('aer_influenza_announcements_inspect.py','aer_influenza_announcements_inspect.py'),('aer_influenza_announcements_resume.py','provenance/startup-recovery/aer_influenza_announcements_resume.py')]:assert file_hash(ROOT/'tools'/name)==fm[key]['sha256']
    assert set(p.relative_to(ROOT).as_posix() for p in CODE[:3])<=set(PROJECT)
    assert report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    proof={'bundles':verified,'member_refs_verified':sum(r['members'] for r in verified)+len(complete),'prior_complete_original_refs':complete,
        'old_trials_preserved':119,'old_directions_preserved':True,'science_exposure_confirmations_rounds_preserved':True,
        'budget_delta':delta,'time_ceiling_unchanged':True,'usage':report['usage'],'startup_same_plan_recovery_verified':True,
        'independent_announcements_checked':263,'overview_cutoff_discrepancies':cutoff_mismatches,'PDF_links':263,'missing_originals':261,
        'known_missing_PDF_links':259,'failed_notice_URLs':2,'new_PDFs':0,'new_accounts':0,'candidate_designed':False,
        'source_ready_for_development':False,'full_candidate_return':None,'deployment_allowed':False,
        'cleanup':'All4boundedcurlworker handles ended; nofixture/helper directories. Rawfailures andstartuprecovery retained as formal evidence.'}
    OUT.mkdir();write_json(OUT/'lane-before-audit.json',before);write_json(OUT/'readback.json',proof);write_json(OUT/'project-checks.json',project_check(OUT/'project',PROJECT))
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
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
    report={'review_ref':bundle,'source_ref':report['evidence_ref'],'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)}
    path=ROOT/'reports/aer-influenza-announcements-review.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':proof['member_refs_verified']},ensure_ascii=False))


def checks(postcommit=False):
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);report=read_json(ROOT/'reports/aer-influenza-announcements-review.json')
    assert l.status()['sha256']==report['ledger_sha256'];manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks';out=ROOT/'artifacts'/('aer-influenza-announcements-'+kind+'-v1');assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-influenza-announcements-review.json'];checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip();assert parent=='82953edcc828ab021d3f979445a1c475c8e03645'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines();assert set(changed)==set(files)
        info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info);bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit'])
    {'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
