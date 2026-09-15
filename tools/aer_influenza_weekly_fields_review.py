"""Independent NAS readback of source124 and its unchanged scientific boundaries."""
from copy import deepcopy
from pathlib import Path
import argparse,json,re,subprocess
from aer_influenza_weekly_fields import ROOT,OUT as SOURCE,PREP,TEST,SOURCE123,CODE,TRIAL,CAP,SECONDS,MAX_CALLS,input_paths,ref
from aer_influenza_weekly_fields_parse import parse_engine,compare_engines
from aer_influenza_period_originals_review import Readback
from aer_fed_balance_review import project_check
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT=ROOT/'artifacts/aer-influenza-weekly-fields-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-influenza-weekly-fields.md',
    'tests/test_influenza_weekly_fields.py','tools/aer_influenza_weekly_fields.py','tools/aer_influenza_weekly_fields_inspect.py','tools/aer_influenza_weekly_fields_parse.py',
    'tools/aer_influenza_weekly_fields_review.py','reports/aer-influenza-weekly-fields.json','reports/aer-influenza-weekly-fields-review.md']


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];old=read_json(PREP/'lane-before.json')['state']
    report=read_json(ROOT/'reports/aer-influenza-weekly-fields.json');trial=state['trials'][TRIAL];h=l.handoff(compact=True)
    assert report['handoff']['ledger_sha256']==before['sha256'] and trial['status']=='completed' and not OUT.exists()
    assert state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and len(old['trials'])==123
    for k,v in old['trials'].items():assert state['trials'][k]==v
    for k,v in old['directions'].items():assert state['directions'][k]==v
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL and state['versions'][:-1]==old['versions']
    prior=l.mandate(old);actual=l.mandate(state);restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']:restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':104,'research':20}
    delta={'trials':1,'attempts':1,'data_calls':0,'seconds':0,'storage_bytes':0}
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
    pf=frozen('provenance/preparation/preflight.json');contract=trial['source_contract'];inventory=frozen('field-inventory.json');diagnostics=frozen('field-diagnostics.json')
    provenance=frozen('NAS-readback.json')
    for item in pf['actual_NAS_references']+provenance['references']:rb.verify(Path(item['path']),item)
    for key in ['market_ref','target_ref','history_ref','source123_audit_ref']:s.resolve(pf[key]['sha256'])
    assert pf['market']['carriers']==44 and pf['market']['tushare_points_ceiling']==8000 and len(pf['formation_dates'])==1222
    dependency=rb.member(ROOT/'artifacts/aer-influenza-period-originals-review-v1','project/tools/aer_influenza_period_originals_review.py')
    assert file_hash(dependency)==file_hash(ROOT/'tools/aer_influenza_period_originals_review.py')
    tests=frozen('provenance/preparation/tests/receipt.json');assert tests==pf['tests'] and tests['passed']==4 and tests['returncode']==0
    for name,digest in tests['code_hashes'].items():assert file_hash(ROOT/name)==digest
    assert read_json(TEST/'receipt.json')==tests
    prior_inventory=read_json(rb.member(SOURCE123,'attachment-inventory.json'))['records'];assert len(prior_inventory)==len(inventory['records'])==265
    metrics={'periods':265,'originals':0,'missing_originals':0,'network_calls':0,'pages_in_originals':0}
    keys=['complete_tables_both_engines','table_values_equal','table_arithmetic_pass','ILI_equal_and_bound','numeric_field_extraction_agrees']
    metrics.update({k:0 for k in keys});readers={};total_checks=0;failed_checks=0;failure_periods=[]
    for original,item in zip(prior_inventory,inventory['records']):
        assert item['period']==original['period']
        if original['complete_original'] is None:
            assert item['status']=='missing_original' and item['period']=='2021-W50';metrics['missing_originals']+=1;continue
        metrics['originals']+=1;row=frozen(item['file']);assert fm[item['file']]['sha256']==item['sha256'] and row['original']==original['complete_original']
        root,readername,texts=input_paths(original);pdf=rb.member(root,original['complete_original']['file']);assert file_hash(pdf)==row['original']['sha256'] and pdf.stat().st_size==row['original']['bytes']
        key=(str(root),readername)
        if key not in readers:readers[key]=read_json(rb.member(root,readername))['PDFs']
        matches=[r for r in readers[key] if r.get('source_sha256',r.get('source',{}).get('sha256'))==row['original']['sha256']];assert len(matches)==1
        meta=matches[0].get('result',matches[0]);assert row['metadata']==meta['metadata'];metrics['pages_in_originals']+=meta['pages']
        assert row['reader_ref']['sha256']==rb.manifest(root)[readername]['sha256']
        for engine,name in texts.items():
            path=rb.member(root,name);assert row['text_refs'][engine]['sha256']==file_hash(path)
            parsed=parse_engine(path.read_text(encoding='utf-8'),row['period']);assert parsed==row['engines'][engine] and parsed['pages']==meta['pages']
        assert compare_engines(row['engines'])==row['comparison']==item['comparison']
        for k in keys:metrics[k]+=bool(item['comparison'][k])
        parent=rb.member(Path(original['notice_source_root']),original['notice_file']);assert file_hash(parent)==row['notice_ref']['sha256']==original['notice_sha256']
        if item['comparison']['table_values_equal']:
            checks=row['engines']['pdfminer']['tables'][0]['checks'];total_checks+=len(checks);bad=[c for c in checks if not c['pass']];failed_checks+=len(bad)
            if bad:failure_periods.append({'period':row['period'],'failures':bad})
        assert not row['source_ready_for_development'] and not row['comparison']['weekly_fields_qualified'] and not row['comparison']['first_vintage_qualified']
    assert metrics==inventory['metrics']==diagnostics['metrics'] and metrics['originals']==264 and metrics['ILI_equal_and_bound']==264 and metrics['table_values_equal']==168 and metrics['table_arithmetic_pass']==139
    assert len(failure_periods)==29 and failed_checks==58 and len(diagnostics['table_extraction_gaps'])==96
    assert [{'period':r['period'],'failures':r['failures']} for r in diagnostics['arithmetic_anomalies']]==failure_periods
    failure=frozen('compatibility-recovery/failure.json');initial=raw('compatibility-recovery/initial-controller.py').decode('utf-8').replace('\r\n','\n')
    assert fm['compatibility-recovery/initial-controller.py']['sha256']==contract['code_refs']['aer_influenza_weekly_fields.py']['sha256']==failure['original_controller_sha256']
    compatible=initial
    for oldtext,newtext in failure['replacements']:assert compatible.count(oldtext)==1;compatible=compatible.replace(oldtext,newtext)
    compatible=compatible.replace('CODE=[Path(__file__),',"CODE=[ROOT/'tools/aer_influenza_weekly_fields.py',",1)
    assert raw('compatibility-recovery/run-compatible.py').decode('utf-8').replace('\r\n','\n')==compatible
    assert fm['compatibility-recovery/run-compatible.py']['sha256']==failure['companion_sha256'] and failure['exitcode']==1 and failure['written_periods']==13
    preserved=[n for n in fm if n.startswith('compatibility-recovery/initial-periods/')];assert len(preserved)==13
    for n in preserved:assert raw(n)==raw('periods/'+Path(n).name)
    visual=frozen('visual-review.json');images=frozen('render-receipts.json')['images'];assert images==visual['images_actually_viewed'] and len(images)==12
    assert [(r['period'],r['page']) for r in images[:6]]==[(p,n) for p in contract['fixed_visual_periods'] for n in contract['fixed_pages']]
    assert [r['period'] for r in images[6:]]==[r['period'] for r in failure_periods[:6]]
    for img in images:assert fm[img['file']]['sha256']==img['sha256'] and img['returncode']==0
    assert visual['count_cells_visually_checked']==270 and len(visual['manually_transcribed_count_tables'])==9 and len(visual['new_visible_findings'])==6
    for period,counts in visual['manually_transcribed_count_tables'].items():
        row=frozen(f'periods/{period}.json')
        for engine in ['pypdf','pdfminer']:
            for label,values in zip(visual['table_labels'],counts):
                parsed=row['engines'][engine]['tables'][0]['rows']
                if label in parsed:assert [x['count'] for x in parsed[label]]==values
    import csv,io
    csvrows=list(csv.DictReader(io.StringIO(raw('weekly-fields.csv').decode('utf-8'))));assert len(csvrows)==264
    for row in csvrows:
        item=frozen(f"periods/{row['period']}.json");c=item['comparison']
        assert row['source_sha256']==item['original']['sha256'] and row['weekly_fields_qualified']==row['first_vintage_qualified']=='False'
        assert row['ILI_south_percent']==c['ILI_percent']['south'] and row['ILI_north_percent']==c['ILI_percent']['north']
        for label in ['tested','positive','A','H1','H3','A_untyped','B','B_untyped','Victoria','Yamagata']:
            for i,region in enumerate(['south','north','total']):
                value=c['table_rows'][label][i] if c['table_rows'] else None
                assert row[label+'_'+region+'_count']==(str(value['count']) if value else '')
                assert row[label+'_'+region+'_printed_percent']==(value['printed_percent'] or '' if value else '')
    assert report['result']==trial['outcome']['finding']==frozen('review.json') and not report['result']['candidate_designed'] and not report['result']['source_ready_for_development']
    for path in CODE:assert file_hash(path)==contract['code_refs'][path.name]['sha256']
    assert file_hash(ROOT/'tools/aer_influenza_weekly_fields_inspect.py')==fm['aer_influenza_weekly_fields_inspect.py']['sha256']
    assert report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP and report['usage']['seconds']<=SECONDS and report['usage']['data_calls']==0
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    proof={'bundles':bundles,'member_refs_verified':len(rb.references),'unique_NAS_objects_verified':len(rb.verified),'old_trials_preserved':123,'old_directions_preserved':True,
        'science_exposure_confirmations_rounds_preserved':True,'budget_delta':delta,'usage':report['usage'],'source_metrics':metrics,'complete_table_checks':total_checks,'failed_checks':failed_checks,
        'readback_policy':'Actual fresh NAS hash/length per unique object, with explicit verified-local reuse; all264 originalPDFs,528 texts and264 parent notices verified; no new HTTP capture.',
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
    path=ROOT/'reports/aer-influenza-weekly-fields-review.json';write_json(path,final);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'bundle':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':proof['member_refs_verified']}))


def checks(postcommit=False):
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);report=read_json(ROOT/'reports/aer-influenza-weekly-fields-review.json')
    assert l.status()['sha256']==report['ledger_sha256'];manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks';out=ROOT/'artifacts'/('aer-influenza-weekly-fields-'+kind+'-v1');assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-influenza-weekly-fields-review.json'];checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip();assert parent=='482e8015f4a2032de102dce126a993d4bb4db966'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines();assert set(changed)==set(files)
        info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info);bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit'])
    {'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
