"""Read back source117 bytes and ledger invariants independently of acquisition."""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import argparse
import json
import re
import shutil
import subprocess

from aer_fed_balance_review import project_check
from aer_influenza_transport import CODE, OUT as SOURCE, PREP, OLD, TRIAL, CAP, OVERLAP
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'artifacts/aer-influenza-transport-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-influenza-transport.md',
    'tools/aer_influenza_transport.py','tests/test_influenza_transport.py','tools/aer_influenza_transport_review.py',
    'reports/aer-influenza-transport.json','reports/aer-influenza-transport-review.md']


def audit():
    s=CentralStore(); l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=l.status(); state=before['state']; old=read_json(PREP/'lane-before.json')['state']
    source=read_json(ROOT/'reports/aer-influenza-transport.json'); trial=state['trials'][TRIAL]
    assert source['handoff']['ledger_sha256']==before['sha256'] and not OUT.exists()
    assert trial['status']=='completed' and state['lease'] is None and not l.handoff(compact=True)['pending_trials']
    assert len(old['trials'])==116
    for k,v in old['trials'].items(): assert state['trials'][k]==v
    for k,v in old['directions'].items(): assert state['directions'][k]==v
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']: assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL
    assert state['versions'][:-1]==old['versions']
    prior=l.mandate(old); actual=l.mandate(state); restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']: restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':97,'research':20}
    for k in ['trials','attempts']: assert actual['budget'][k]-prior['budget'][k]==state['used'][k]-old['used'][k]==1
    for k in ['seconds','data_calls','storage_bytes']:
        assert actual['budget'][k]==prior['budget'][k]
        assert abs(state['used'][k]-old['used'][k]-source['usage'][k])<1e-6
    verified=[]; manifests={}
    for parent in [OLD,PREP,SOURCE]:
        bundle=ref(parent/'artifact_bundle.json'); manifest=read_json(s.resolve(bundle['sha256']))['files']; manifests[parent.name]=manifest
        for name,obj in manifest.items(): assert (parent/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
        verified.append({'bundle':bundle,'members':len(manifest),'actual_NAS_bytes_equal':True})
    fm=manifests[SOURCE.name]
    def raw(name): return s.resolve(fm[name]['sha256']).read_bytes()
    def frozen(name): return json.loads(raw(name))
    capture=frozen('capture.json'); requestlog=frozen('requests.json'); results=[]
    assert capture['requests']==requestlog['requests'] and len(capture['requests'])==capture['calls']==source['usage']['data_calls']<=24
    assert sum(r['bytes'] for r in capture['requests'])==capture['received_bytes']==requestlog['received_bytes']<=24*1024**2
    for r in capture['requests']:
        if r.get('file'): assert len(raw(r['file']))==r['bytes'] and fm[r['file']]['sha256']==r['sha256']
        if r.get('metrics_file'):
            metrics=frozen(r['metrics_file']); assert metrics['exitcode']==r['returncode'] and metrics['http_code']==r['http_status']
    for item in capture['sources']:
        if item['status']!='received':
            results.append({'url':item['url'],'complete':False,'actual_requests':len(item['segments'])+('full_control_request' in item)});continue
        full=raw(item['file']); seed=next(r for r in trial['source_contract']['seeds'] if r['url']==item['url'])
        prefix=s.resolve(manifests[OLD.name][seed['file']]['sha256']).read_bytes()
        assert len(full)==seed['total'] and full.startswith(b'%PDF-') and b'%%EOF' in full[-2048:] and full[:len(prefix)]==prefix
        if item['method']=='validated_overlapping_ranges':
            assembled=b''; identities=[]
            for i in item['segments']:
                r=capture['requests'][i]; data=raw(r['file']); start,end=r['range']; h=r['headers']
                assert r['returncode']==0 and r['http_status']==206 and r['redirects']==0
                match=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',h['content-range']); assert match
                assert tuple(map(int,match.groups()))==(start,end,len(full))
                assert int(h['content-length'])==len(data)==end-start+1 and h.get('content-encoding','identity')=='identity'
                assert h['etag'].startswith('"') and not h['etag'].startswith('W/')
                identities.append((h['etag'],h.get('last-modified')))
                if assembled:
                    assert start==len(assembled)-OVERLAP and data[:OVERLAP]==assembled[-OVERLAP:]
                    assert r['if_range']=={'etag':h['etag'],'last-modified':h.get('last-modified')}
                    assembled+=data[OVERLAP:]
                else: assert start==0;assembled=data
            assert len(set(identities))==1 and assembled==full
        else:
            r=capture['requests'][item['full_control_request']]
            assert r['returncode']==0 and r['http_status']==200 and r['range'] is None and raw(r['file'])==full
        results.append({'url':item['url'],'complete':True,'sha256':item['sha256'],'bytes':len(full),'prefix_bytes_equal':len(prefix),'method':item['method']})
    pdf=frozen('pdf-read.json'); assert len(pdf['PDFs'])==sum(r['complete'] for r in results)
    supplemental=frozen('supplemental/transport-inspection.json'); content=frozen('supplemental/content-review.json')
    assert capture['calls']==2 and not capture['complete'] and len(capture['unattempted_urls'])==4
    assert capture['sources'][0]['status']=='unavailable' and pdf['PDFs']==[]
    full=raw('raw/001/response.body'); segment=raw('raw/000/response.body')
    oldseed=trial['source_contract']['seeds'][0]; prefix=s.resolve(manifests[OLD.name][oldseed['file']]['sha256']).read_bytes()
    assert len(full)==2072477 and len(segment)==1048576 and len(prefix)==2048000
    assert full[:len(prefix)]==prefix and full[:len(segment)]==segment and full==raw('supplemental/complete/001/response.pdf')
    assert full.startswith(b'%PDF-') and b'%%EOF' in full[-2048:]
    identities=[]
    for i in range(2):
        lines=raw(f'raw/{i:03}/headers.txt').decode('iso-8859-1').splitlines(); h={}
        assert lines[0].startswith('HTTP/1.1 '+['206','200'][i])
        for line in lines[1:]:
            if not line: continue
            key,value=line.split(':',1);h.setdefault(key.lower().strip(),[]).append(value.strip())
        assert {k for k,v in h.items() if len(v)>1}=={'x-xss-protection','set-cookie'}
        assert h==supplemental['requests'][i]['fields']
        assert h['content-length']==[str([len(segment),len(full)][i])]
        assert len(h['etag'])==len(h['last-modified'])==1
        identities.append((h['etag'][0],h['last-modified'][0]))
        m=frozen(f'raw/{i:03}/curl-stdout.json');assert m['exitcode']==0 and m['http_code']==[206,200][i]
        assert m['time_total']==supplemental['metrics'][i]['time_total']
        if i==0: assert h['content-range']==['bytes 0-1048575/2072477']
    assert identities[0]==identities[1] and identities[0][0]=='"61a09305-1f9f9d"'
    cells=content['table']; assert cells['numeric_content_cells']==30
    counts={r[0]:[int(re.match(r'\d+',v).group()) for v in r[1:]] for r in cells['raw_cells']}
    for values in counts.values(): assert values[0]+values[1]==values[2]
    assert counts['A型'][0]==1 and counts['B型'][0]==757 and counts['阳性数(%)'][0]==758
    for c in cells['type_checks']: assert counts[c['parent']][c['region']]==sum(counts[k][c['region']] for k in c['children'])
    for c in cells['percent_checks']:
        value=Decimal(counts[c['row']][c['region']])*100/Decimal(counts[c['denominator_row']][c['region']])
        assert value==Decimal(c['calculated_percent']) and abs(value-Decimal(c['printed_percent']))<=Decimal(c['tolerance'])
    assert len(cells['regional_checks'])==10 and len(cells['type_checks'])==9 and len(cells['percent_checks'])==16
    spdf=frozen('supplemental/pdf-read.json')['PDFs']; assert len(spdf)==1 and spdf[0]['pages']==21
    for name in ['pypdf_text_file','pdfminer_text_file']:
        text=re.split(r'\r?\n\f\r?\n',raw('supplemental/'+spdf[0][name]).decode('utf-8'))
        assert len(text)==21 and '4747' not in text[3] and '4832' not in text[3]
        assert all('均为B型流感' in re.sub(r'\s+','',text[n]) for n in [2,5])
    assert [r['page'] for r in content['visual_pages']]==[1,3,4,6,21]
    for p in content['visual_pages']: assert fm[p['image']['path']]['sha256']==p['image']['sha256']
    for p in CODE: assert file_hash(p)==trial['source_contract']['code_refs'][p.name]['sha256']
    assert set(p.relative_to(ROOT).as_posix() for p in CODE[:3])<=set(PROJECT)
    assert source['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP
    assert trial['outcome']['finding']==frozen('review.json')==source['result']
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    proof={'bundles':verified,'member_refs_verified':sum(r['members'] for r in verified),'files':results,
        'old_trials_preserved':116,'old_directions_preserved':True,'old_science_exposure_confirmation_rounds_preserved':True,
        'budget_delta':{'trials':1,'attempts':1},'resource_ceilings_unchanged':True,'usage':source['usage'],
        'PDFs':len(pdf['PDFs']),'pages':sum(r['pages'] for r in pdf['PDFs']),
        'rendered_pages':sum(len(r['rendered_pages']) for r in pdf['PDFs']),
        'supplemental_originals':{'complete_PDFs':1,'pages':21,'visual_pages':5,'numeric_cells':30,'arithmetic_checks':35,
            'full_sha256':fm['raw/001/response.body']['sha256'],'frozen_duplicate_header_failure_preserved':True,
            'source_internal_conflict':'south proseallB758 versus tableA1+B757, unresolved','remaining_unattempted_PDFs':4},
        'candidate_designed':False,'source_ready_for_development':False,'full_candidate_return':None,'deployment_allowed':False,
        'cleanup':'No disposable helper or fixture created; raw partials, ranges, recovered originals and analysis retained as formal NAS evidence.'}
    OUT.mkdir();write_json(OUT/'lane-before-audit.json',before);write_json(OUT/'readback.json',proof)
    shutil.copytree(ROOT/'artifacts/aer-influenza-transport-audit-preparation-v1',OUT/'initial-audit-failure')
    write_json(OUT/'project-checks.json',project_check(OUT/'project',PROJECT))
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    assert not subprocess.check_output(['git','diff','--','src','tools/aer_development_evaluation.py'],cwd=ROOT).strip()
    assert l.status()==before
    bundle=s.freeze_tree(OUT)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items(): assert (OUT/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    reflection=deepcopy(trial['reflection']);reflection.update(trial_id=TRIAL,learning_refs=[bundle],independent_source_readback=ref(OUT/'readback.json'))
    l.reflect(reflection); after=l.status()
    for k in state:
        if k!='trials': assert after['state'][k]==state[k]
    for k,v in state['trials'].items():
        if k!=TRIAL: assert after['state']['trials'][k]==v
        else:
            a=deepcopy(v);b=deepcopy(after['state']['trials'][k])
            for x in [a,b]: x.pop('reflection',None);x.pop('reflections',None)
            assert a==b
    report={'review_ref':bundle,'source_ref':source['evidence_ref'],'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)}
    path=ROOT/'reports/aer-influenza-transport-review.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':proof['member_refs_verified']},ensure_ascii=False))


def checks(postcommit=False):
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    report=read_json(ROOT/'reports/aer-influenza-transport-review.json');assert l.status()['sha256']==report['ledger_sha256']
    manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks';out=ROOT/'artifacts'/('aer-influenza-transport-'+kind+'-v1');assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-influenza-transport-review.json'];checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip();assert parent=='176c58169791c7487059062a3d56a47f5a0a701d'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines()
        assert set(changed)==set(files);info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info);bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items(): assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit'])
    {'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
