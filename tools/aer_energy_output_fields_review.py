"""Independent source130 full-original and numeric-version readback."""
from collections import Counter
from copy import deepcopy
from datetime import datetime,date
from decimal import Decimal
from html import unescape
from pathlib import Path
import argparse,calendar,csv,io,json,re,subprocess
from aer_energy_output_field_source import ROOT,OUT as SOURCE,PREP,SOURCE129,CODE,TRIAL,CAP,SECONDS,CURL,MAX_CALLS,ref,inspect,allowed,previous
import sys
import aer_energy_output_fields as fields_v1
import aer_energy_output_fields_v2 as fields_v2
import aer_energy_output_fields_v3 as fields_v3
from aer_influenza_period_originals_review import Readback
from aer_fed_balance_review import project_check
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import EvidenceError

OUT=ROOT/'artifacts/aer-energy-output-fields-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-energy-output-fields.md',
 'tools/aer_energy_output_field_source.py','tools/aer_energy_output_fields.py','tools/aer_energy_output_fields_v2.py','tools/aer_energy_output_fields_v3.py','tools/aer_energy_output_fields_review.py','reports/aer-energy-output-fields.json','reports/aer-energy-output-fields-review.md']


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];old=read_json(PREP/'lane-before.json')['state']
    report=read_json(ROOT/'reports/aer-energy-output-fields.json');trial=state['trials'][TRIAL];h=l.handoff(compact=True)
    assert report['handoff']['ledger_sha256']==before['sha256'] and trial['status']=='completed' and not OUT.exists()
    assert state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and len(old['trials'])==129
    for k,v in old['trials'].items():assert state['trials'][k]==v
    for k,v in old['directions'].items():assert state['directions'][k]==v
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL and state['versions'][:-1]==old['versions']
    prior=l.mandate(old);actual=l.mandate(state);restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']:restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':110,'research':20}
    delta={'trials':1,'attempts':1,'data_calls':1,'seconds':0,'storage_bytes':0}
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
    def frozen(name):return read_json(SOURCE/name)
    pf=frozen('provenance/preparation/preflight.json');contract=trial['source_contract'];oldmanifest=rb.manifest(SOURCE129)
    assert oldmanifest==pf['source129_manifest'] and ref(SOURCE129/'artifact_bundle.json')['sha256']==pf['source129_ref']['sha256']==contract['source129_ref']['sha256']
    for name,obj in rb.manifest(PREP).items():assert fm['provenance/preparation/'+name]['sha256']==obj['sha256']
    for name,obj in pf['source129_selected'].items():assert read_json(rb.member(SOURCE129,name))==obj
    assert trial['memory_application']==old['trials'][previous.TRIAL]['memory_application']
    audit129=read_json(s.resolve(pf['source129_audit_ref']['sha256']))['files'];proof129=read_json(s.resolve(audit129['readback.json']['sha256']));assert proof129['source_metrics']==pf['source129_selected']['original-period-inventory.json']['metrics']
    dependency=rb.member(ROOT/'artifacts/aer-influenza-period-originals-review-v1','project/tools/aer_influenza_period_originals_review.py');assert file_hash(dependency)==file_hash(ROOT/'tools/aer_influenza_period_originals_review.py')
    market=read_json(s.resolve(pf['market_ref']['sha256']));assert market==pf['market']==proof129['market'] and pf['no_new_market_prepare_or_accounts']
    assert market['carriers']==44 and market['formation_dates']==1222 and market['base_target_cells_equal']==market['component_mask_cells_equal']==53768
    assert market['snapshot_identity']=='07a42536d62a31c680994b91c6858b21e3eb229844f607ee8142a729e2f7cedb' and market['source_preflight']['execution_inputs_ready']
    assert len(market['permission_receipts'])==9 and all(x['points']<=8000 and x['status']=='verified' for x in market['permission_receipts'])
    history=ROOT/'artifacts/aer-history-v46';assert ref(history/'artifact_bundle.json')['sha256']==pf['history_ref']['sha256'];rb.manifest(history)
    capture=frozen('capture.json');oldrows=pf['source129_selected']['capture.json']['sources'];inventory=frozen('corrected-original-inventory.json');expected=[f'{y}-{m:02}' for y in range(2020,2027) for m in range(2,13) if '2020-05'<=f'{y}-{m:02}'<='2026-06']
    assert [r['period'] for r in capture['records']]==expected==[r['period'] for r in contract['expected_periods']] and len(expected)==68
    assert capture['complete'] and capture['new_requests']==1 and len(capture['copied_NAS_members'])==335 and inventory['actual_original_periods']==68 and not inventory['missing_original_periods']
    assert contract['connect_seconds']==30 and contract['request_seconds']==60 and contract['python_timeout_seconds']==75 and contract['no_automatic_retries']
    bytecount=0;newbytes=0;reused=0;title_failures=[]
    for row,qualified in zip(capture['records'],inventory['records']):
        period=row['period'];directory=SOURCE/'raw'/period;raw=(directory/'response.body').read_bytes();parsed=read_json(directory/'inspection.json');metrics=read_json(directory/'curl-stdout.json')
        assert row['body_ref']==ref(directory/'response.body') and row['headers_ref']==ref(directory/'headers.txt') and row['inspection_ref']==ref(directory/'inspection.json')
        assert inspect(raw,row['url'])==parsed and allowed(row['url']) and len(raw)==row['received_bytes']==metrics['size_download']<=contract['response_bytes']
        assert metrics['exitcode']==row['returncode']==0 and metrics['http_code']==row['http_status']==200 and metrics['ssl_verify_result']==0 and metrics['num_redirects']==0 and metrics['url_effective']==row['url']
        bytecount+=len(raw);oldrow=row['source129_record'];assert oldrow in oldrows and qualified['source_ref']==row['body_ref'] and qualified['period']==period and qualified['actual_original_received']
        assert oldrow['title']==qualified['actual_title'] and qualified['actual_title'] in row['titles'] and qualified['initial_title']==row['title'] and qualified['initial_status']==row['status']
        if row['request_performed']:
            assert period=='2021-04' and oldrow['status']=='unavailable' and oldrow['returncode']==28 and row['status']=='received' and len(raw)==139320;newbytes+=len(raw)
            assert row['url']==contract['missing_URL'] and parsed['visible_datetime_strings']==['2021/05/17 10:00']
            assert not re.search(r'(?im)^Last-Modified:',(directory/'headers.txt').read_text(encoding='latin-1'))
        else:
            assert oldrow['status']=='received' and file_hash(directory/'response.body')==oldrow['sha256'];reused+=1
            parent=Path(oldrow['file']).parent;members={n:o for n,o in oldmanifest.items() if Path(n).parent==parent};assert len(members)==5
            for name,obj in members.items():
                original=rb.verify(SOURCE129/name,obj);copied=directory/Path(name).name;assert original.read_bytes()==copied.read_bytes()
                assert {'original_member':name,'sha256':obj['sha256'],'copied_member':copied.relative_to(SOURCE).as_posix()} in capture['copied_NAS_members']
        if not row['expected_title_present']:
            assert period=='2023-06' and row['status']=='unavailable' and row['exception_type']=='AssertionError' and qualified['title_correction']
            assert row['title']=='2023年6月份能源生产情况' and qualified['actual_title']=='2023年上半年能源生产情况' and row['body_ref']['sha256']=='373db4b3dda8eaf3a10de4a4cc1c6d1cf1f3a87ad1d07576cb25f740c2f780db';title_failures.append(period)
        else:assert row['status']=='received' and not qualified['title_correction']
    assert bytecount==7069961 and newbytes==139320 and reused==67 and title_failures==['2023-06']
    for p in CODE:assert file_hash(p)==contract['code_refs'][p.name]['sha256']
    assert file_hash(CURL)==contract['curl_ref']['sha256']==pf['curl_ref']['sha256']
    firstfreeze=frozen('initial-output-freeze.json');assert firstfreeze['first_outputs_never_overwritten']
    for name,obj in firstfreeze['refs'].items():assert file_hash(SOURCE/name)==obj['sha256'] and s.resolve(obj['sha256']).read_bytes()==(SOURCE/name).read_bytes()
    revision_checks=[]
    for version,mod,filename,summaryname,planname in [
        (1,fields_v1,'initial-fields.json','initial-field-summary.json',None),
        (2,fields_v2,'fields-v2.json','field-summary-v2.json','correction-plan.json'),
        (3,fields_v3,'fields-v3.json','field-summary-v3.json','correction-plan-v3.json')]:
        saved=frozen(filename);records=[]
        assert saved['code_ref']['sha256']==file_hash(Path(mod.__file__))
        if planname:
            plan=frozen(planname);assert plan['registered_before_reextraction'] and plan['same_source_budget_no_network'] and plan['new_code_ref']['sha256']==saved['code_ref']['sha256']
            assert s.resolve(plan['new_code_ref']['sha256']).read_bytes()==Path(mod.__file__).read_bytes()==(SOURCE/'correction-code'/Path(mod.__file__).name).read_bytes()
        for row in capture['records']:
            if version==1 and row['status']!='received':continue
            records.append({**mod.extract(read_json(row['inspection_ref']['path']),row['period']),'source_ref':row['body_ref'],'inspection_ref':row['inspection_ref'],'url':row['url']})
        assert records==saved['records'];summary=mod.summarize(records)
        if version==1:summary.update(expected_original_periods=68,received_original_periods=67,missing_original_periods=['2023-06'])
        assert summary==frozen(summaryname)
        revision_checks.append({'version':version,'code_ref':ref(Path(mod.__file__)),'periods':len(records),'metrics':summary['metrics'],'exact_reproduction':True})
    assert [x['metrics']['core_complete_periods'] for x in revision_checks]==[31,67,68]
    semantics=frozen('numeric-semantic-review.json');assert semantics['core_numeric_semantics_verified'] and semantics['all68_originals_available'] and semantics['counts']=={'periods':68,'quantity_growth_pairs':650,'daily_means':321,'power_growth':335,'numeric_readings':1956}
    assert semantics['prior128_numeric_checks']==80 and len(semantics['coordinated_yoy_continuations'])==11 and len(semantics['combined_power_contexts'])==10 and len(semantics['daily_prose_gaps'])==19 and len(semantics['monthly_power_gaps'])==5
    process=subprocess.run([sys.executable,'-B',str(SOURCE/'verify-fields.py'),'--check'],cwd=ROOT,capture_output=True,text=True)
    assert process.returncode==0,(process.stdout,process.stderr)
    assert file_hash(SOURCE/'numeric-semantic-review.json')==fm['numeric-semantic-review.json']['sha256']
    assert report['result']==trial['outcome']['finding']==frozen('review.json') and not any(report['result'][k] for k in ['candidate_designed','source_ready_for_development','daily_input_ready','first_vintage_qualified'])
    actual_metrics=revision_checks[-1]['metrics'];assert actual_metrics==report['result']['observed']['metrics'] and actual_metrics['current_products_unique']==340 and actual_metrics['separate_ytd_products_unique']==310
    assert report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP and report['usage']['seconds']<=SECONDS and report['usage']['data_calls']==1
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    proof={'bundles':bundles,'member_refs_verified':len(rb.references),'unique_NAS_objects_verified':len(rb.verified),'old_trials_preserved':129,'old_directions_preserved':True,'science_exposure_confirmations_rounds_preserved':True,
     'budget_delta':delta,'usage':report['usage'],'source_metrics':actual_metrics,'original_periods':68,'original_bytes':bytecount,'NAS_reused_members':335,'revision_reproductions':revision_checks,
     'readback_policy':'Fresh NAS catalog,length andfullhash for130source/preparation and335source129originalmembers. Verify all68completeoriginals andretainedtitleerror; exactlyreproduce allthreefrozen fieldversions; independently rerun rawparagraph/numeric/scope proof incheck-onlymode. Prior129market receipt explicitlybound; no newmarketprepare.',
     'semantic_check_process':{'exitcode':process.returncode,'stdout':process.stdout,'stderr':process.stderr,'writes_source_outputs':False},'market':market,'core_numeric_semantics_verified':True,
     'initial_classification_and_extraction_failures_preserved':True,'new_accounts':0,'candidate_designed':False,'source_ready_for_development':False,'full_candidate_return':None,'deployment_allowed':False,'cleanup':frozen('execution-completion.json')}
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
    path=ROOT/'reports/aer-energy-output-fields-review.json';write_json(path,final);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'bundle':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':proof['member_refs_verified']}))


def checks(postcommit=False):
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);report=read_json(ROOT/'reports/aer-energy-output-fields-review.json')
    assert l.status()['sha256']==report['ledger_sha256'];manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks';out=ROOT/'artifacts'/('aer-energy-output-fields-'+kind+'-v1');assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-energy-output-fields-review.json'];checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip();info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip();assert parent=='3190d4336b714072504d080a95938cb5555127bc'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines();assert set(changed)==set(files)
        info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info);bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit']);{'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
