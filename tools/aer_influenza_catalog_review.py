"""Independently read source119 NAS evidence, ledger deltas and project coverage."""
from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
from html import unescape
from pathlib import Path
from urllib.parse import urljoin
import argparse
import json
import re
import subprocess

from aer_fed_balance_review import project_check
from aer_influenza_catalog import CODE, OUT as SOURCE, PREP, SOURCE116, TRIAL, CAP
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-influenza-catalog-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-influenza-catalog.md',
    'tools/aer_influenza_catalog.py','tools/aer_influenza_catalog_inspect.py','tests/test_influenza_catalog.py',
    'tools/aer_influenza_catalog_review.py','reports/aer-influenza-catalog.json','reports/aer-influenza-catalog-review.md']


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state']
    old=read_json(PREP/'lane-before.json')['state'];report=read_json(ROOT/'reports/aer-influenza-catalog.json');trial=state['trials'][TRIAL]
    assert report['handoff']['ledger_sha256']==before['sha256'] and not OUT.exists()
    assert trial['status']=='completed' and state['lease'] is None and not l.handoff(compact=True)['pending_trials']
    assert len(old['trials'])==118
    for k,v in old['trials'].items():assert state['trials'][k]==v
    for k,v in old['directions'].items():assert state['directions'][k]==v
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL
    assert state['versions'][:-1]==old['versions']
    prior=l.mandate(old);actual=l.mandate(state);restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']:restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':99,'research':20}
    for k in ['trials','attempts']:assert actual['budget'][k]-prior['budget'][k]==state['used'][k]-old['used'][k]==1
    for k in ['seconds','data_calls','storage_bytes']:
        assert actual['budget'][k]==prior['budget'][k]
        assert abs(state['used'][k]-old['used'][k]-report['usage'][k])<1e-6
    verified=[];manifests={}
    parents=[SOURCE116,ROOT/'artifacts/aer-influenza-transport-v1',ROOT/'artifacts/aer-influenza-originals-v1',PREP,SOURCE]
    for parent in parents:
        bundle=ref(parent/'artifact_bundle.json');manifest=read_json(s.resolve(bundle['sha256']))['files'];manifests[parent.name]=manifest
        for name,obj in manifest.items():assert (parent/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
        verified.append({'bundle':bundle,'members':len(manifest),'actual_NAS_bytes_equal':True})
        print(json.dumps({'verified':parent.name,'members':len(manifest)}),flush=True)
    fm=manifests[SOURCE.name]
    def raw(name):return s.resolve(fm[name]['sha256']).read_bytes()
    def frozen(name):return json.loads(raw(name))
    capture=frozen('capture.json');catalogs=frozen('catalogs.json');check=frozen('inventory-check.json');inventory=frozen('report-inventory.json');boundaries=frozen('boundaries.json')['boundaries']
    assert capture['complete'] and capture['calls']==len(capture['sources'])==13
    assert sum(r['bytes'] for r in capture['sources'])==capture['received_bytes']==139600
    assert [r['url'] for r in capture['sources'][:12]]==[r['url'] for r in trial['source_contract']['seeds']]
    assert capture['sources'][12]['url']==boundaries[0]['candidates'][0]['url']
    for i,r in enumerate(capture['sources']):
        body=raw(r['file']);metrics=frozen(f'raw/{i:03}/curl-stdout.json')
        assert len(body)==r['bytes'] and fm[r['file']]['sha256']==r['sha256']
        assert r['status']=='received' and r['returncode']==metrics['exitcode']==0 and r['http_status']==metrics['http_code']==200
        assert r['redirects']==metrics['num_redirects']==0 and metrics['ssl_verify_result']==0 and metrics['scheme'].lower()=='https'
        text=raw(f'raw/{i:03}/headers.txt').decode('iso-8859-1');block=[b for b in re.split(r'\r?\n\r?\n',text) if b.startswith('HTTP/')][-1]
        lines=block.splitlines();fields={}
        for line in lines[1:]:
            k,v=line.split(':',1);fields.setdefault(k.strip().lower(),[]).append(v.strip())
        assert int(lines[0].split()[1])==200 and fields==r['headers']['fields']
        assert fields['content-length']==[str(len(body))] and fields.get('content-encoding',['identity'])==['identity']
        assert 'text/html' in fields['content-type'][0] and raw(f'raw/{i:03}/curl-stderr.txt')==b''
    independent=[]
    for c in catalogs['catalogs']:
        r=c['source'];manifest=manifests[SOURCE116.name] if c['reused'] else fm
        text=s.resolve(manifest[r['file']]['sha256']).read_bytes().decode('utf-8-sig')
        assert manifest[r['file']]['sha256']==r['sha256']
        page=int(re.search(r'var\s+currentPage\s*=\s*(\d+)',text)[1]);assert page==c['parsed']['currentPage']
        assert int(re.search(r'var\s+countPage\s*=\s*(\d+)',text)[1])==30
        rows=[]
        for item in re.findall(r'<li\b[^>]*>(.*?)</li\s*>',text,re.S|re.I):
            for href,label in re.findall(r'<a\s+[^>]*href="([^"]+)"[^>]*>(.*?)</a>',item,re.S|re.I):
                label=unescape(re.sub(r'<[^>]+>','',label)).strip()
                m=re.fullmatch(r'(20\d{2})\s*年?\s*第\s*(\d{1,2})\s*周',label)
                if not m:continue
                year,week=map(int,m.groups());dates=re.findall(r'\((\d{4}-\d{2}-\d{2})\)',item);assert len(dates)==1
                rows.append({'period':f'{year}-W{week:02}','week_end':date.fromisocalendar(year,week,7).isoformat(),'catalog_date':dates[0],'url':urljoin(r['url'],href)})
        assert len(rows)==20 and not c['parsed']['unparsed']
        for a,b in zip(rows,c['parsed']['entries']):assert all(a[k]==b[k] for k in a)
        independent.extend(rows)
    es=sorted(independent,key=lambda x:x['week_end']);assert len(es)==300 and len({x['url'] for x in es})==len({x['period'] for x in es})==300
    assert all(date.fromisoformat(b['week_end'])-date.fromisoformat(a['week_end'])==timedelta(days=7) and b['catalog_date']>a['catalog_date'] for a,b in zip(es,es[1:]))
    assert es[0]['period']=='2020-W50' and es[-1]['period']=='2026-W36'
    differences=[]
    for e in es:
        m=re.search(r'/t(\d{4})(\d{2})(\d{2})_',e['url']);pd='-'.join(m.groups())
        if pd!=e['catalog_date']:differences.append({'period':e['period'],'url':e['url'],'catalog_date':e['catalog_date'],'path_date':pd,'delta_days':(date.fromisoformat(pd)-date.fromisoformat(e['catalog_date'])).days})
    assert differences==check['catalog_vs_path_differences'] and len(differences)==83
    assert sum('2021-W24'<=x['period']<='2026-W28' for x in differences)==78
    formation=frozen('provenance/preparation/preflight.json')['formation_dates'];assert len(formation)==1222
    for i,b in enumerate(boundaries):
        cutoff=formation[0 if i==0 else -1];assert cutoff==b['cutoff']
        selected=max((x for x in es if x['catalog_date']<=cutoff),key=lambda x:(x['catalog_date'],x['period']))
        assert selected['url']==b['candidates'][0]['url'] and b['reused']==bool(i)
        br=check['boundary_reports'][i];assert br['HTML_publication_date']==selected['catalog_date'] and not br['first_vintage_qualified']
        manifest=manifests[SOURCE116.name] if i else fm;body=s.resolve(manifest[b['source']['file']]['sha256']).read_bytes().decode('utf-8-sig')
        assert f"发布时间：{selected['catalog_date']}" in body and br['url']==selected['url'] and br['sha256']==b['source']['sha256']
        observed_links=[urljoin(br['url'],href) for href in re.findall(r'href="([^"]+)"',body)]
        for pdf in br['pdf_links']:assert pdf['url'] in observed_links
    study=[x for x in es if '2021-W24'<=x['period']<='2026-W28'];assert len(study)==265
    assert [x['url'] for x in study]==[x['url'] for x in inventory['reports']]
    assert sum(x['parent_missing'] for x in inventory['reports'])==260 and sum(x['PDF_missing'] for x in inventory['reports'])==261
    for e in inventory['reports']:
        if not e['parent_missing']:
            item=e['parent_HTML'];manifest=manifests[Path(item['source_root']).name];assert manifest[item['source']['file']]['sha256']==item['source']['sha256']
        for original in e['complete_originals']:
            manifest=manifests[Path(original['source_root']).name];obj=manifest[original['file']];body=s.resolve(obj['sha256']).read_bytes()
            assert obj['sha256']==original['sha256'] and len(body)==original['bytes'] and body.startswith(b'%PDF-') and b'%%EOF' in body[-2048:]
        assert not e['public_clock_qualified'] and not e['daily_input_qualified']
    assert report['result']==trial['outcome']['finding']==frozen('review.json')
    for p in CODE:assert file_hash(p)==trial['source_contract']['code_refs'][p.name]['sha256']
    assert file_hash(ROOT/'tools/aer_influenza_catalog_inspect.py')==fm['aer_influenza_catalog_inspect.py']['sha256']
    assert set(p.relative_to(ROOT).as_posix() for p in CODE[:3])<=set(PROJECT)
    assert report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    proof={'bundles':verified,'member_refs_verified':sum(r['members'] for r in verified),'old_trials_preserved':118,'old_directions_preserved':True,
        'science_exposure_confirmations_rounds_preserved':True,'budget_delta':{'trials':1,'attempts':1},'resource_ceilings_unchanged':True,'usage':report['usage'],
        'independently_read_catalog_rows':300,'consecutive_unique_week_labels':300,'study_report_identities':265,
        'missing_parent_HTML':260,'missing_complete_PDF':261,'all_date_mismatches':83,'study_date_mismatches':78,
        'inventory_ref':fm['report-inventory.json'],'new_requests':13,'new_PDFs':0,'new_accounts':0,
        'candidate_designed':False,'source_ready_for_development':False,'full_candidate_return':None,'deployment_allowed':False,
        'cleanup':'No disposable helper process or fixture directory; all source failures and inspections retained as formal NAS evidence.'}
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
    path=ROOT/'reports/aer-influenza-catalog-review.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':proof['member_refs_verified']},ensure_ascii=False))


def checks(postcommit=False):
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    report=read_json(ROOT/'reports/aer-influenza-catalog-review.json');assert l.status()['sha256']==report['ledger_sha256']
    manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks';out=ROOT/'artifacts'/('aer-influenza-catalog-'+kind+'-v1');assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-influenza-catalog-review.json'];checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip();assert parent=='ef31bf8063e381ecf5585ad3312b7d1f27377174'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines()
        assert set(changed)==set(files);info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info);bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit'])
    {'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
