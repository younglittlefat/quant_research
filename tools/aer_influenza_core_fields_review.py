"""Independent NAS readback and accounting audit of source126 basic fields."""
from collections import Counter
from copy import deepcopy
from decimal import Decimal,ROUND_HALF_UP
from pathlib import Path
import argparse,csv,io,json,subprocess
from aer_influenza_core_fields import ROOT,OUT as SOURCE,PREP,SOURCE125,SOURCE124,CODE,TRIAL,CAP,SECONDS,strict_cell,ref
from aer_influenza_period_originals_review import Readback
from aer_fed_balance_review import project_check
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT=ROOT/'artifacts/aer-influenza-core-fields-review-v1';EXT=ROOT/'artifacts/aer-influenza-core-fields-verification-extension-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-influenza-core-fields.md',
 'tools/aer_influenza_core_fields.py','tools/aer_influenza_core_fields_review.py','reports/aer-influenza-core-fields.json','reports/aer-influenza-core-fields-review.md']


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];old=read_json(PREP/'lane-before.json')['state']
    report=read_json(ROOT/'reports/aer-influenza-core-fields.json');trial=state['trials'][TRIAL];h=l.handoff(compact=True)
    assert report['handoff']['ledger_sha256']==before['sha256'] and trial['status']=='completed' and not OUT.exists()
    assert state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and len(old['trials'])==125
    for k,v in old['trials'].items():assert state['trials'][k]==v
    for k,v in old['directions'].items():assert state['directions'][k]==v
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL and state['versions'][:-1]==old['versions']
    prior=l.mandate(old);actual=l.mandate(state);restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']:restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':106,'research':20}
    delta={'trials':1,'attempts':1,'data_calls':0,'seconds':0,'storage_bytes':0}
    for k,v in delta.items():assert actual['budget'][k]-prior['budget'][k]==v
    for k in ['trials','attempts']:assert state['used'][k]-old['used'][k]==1
    for k in ['seconds','data_calls','storage_bytes']:assert abs(state['used'][k]-old['used'][k]-report['usage'][k])<1e-6
    assert len(trial['attempts'])==1
    rb=Readback(s);bundles=[]
    for root in [SOURCE,PREP,EXT]:
        manifest=rb.manifest(root)
        for name,obj in manifest.items():rb.verify(root/name,obj)
        bundles.append({'bundle':ref(root/'artifact_bundle.json'),'members':len(manifest)})
    fm=rb.manifest(SOURCE);assert ref(SOURCE/'artifact_bundle.json')['sha256']==report['evidence_ref']['sha256']==trial['outcome']['evidence_refs'][0]['sha256']
    def raw(name):return (SOURCE/name).read_bytes()  # Every member has fresh NAS/local hash and length verification above.
    def frozen(name):return json.loads(raw(name))
    pf=frozen('provenance/preparation/preflight.json');contract=trial['source_contract'];originals=frozen('raw-inventory.json');inventory=frozen('core-inventory.json');diagnostics=frozen('core-diagnostics.json')
    for name,obj in rb.manifest(PREP).items():assert fm['provenance/preparation/'+name]['sha256']==obj['sha256']
    for item in pf['actual_NAS_references']+frozen('NAS-readback.json')['references']:rb.verify(Path(item['path']),item)
    for key in ['market_ref','target_ref','history_ref','source125_audit_ref']:s.resolve(pf[key]['sha256'])
    assert pf['market']['carriers']==44 and pf['market']['tushare_points_ceiling']==8000 and len(pf['formation_dates'])==1222
    dependency=rb.member(ROOT/'artifacts/aer-influenza-period-originals-review-v1','project/tools/aer_influenza_period_originals_review.py')
    assert file_hash(dependency)==file_hash(ROOT/'tools/aer_influenza_period_originals_review.py')
    prior_inventory=read_json(rb.member(SOURCE124,'field-inventory.json'));prior_manual=read_json(rb.member(SOURCE125,'manual-transcript.json'))
    assert prior_inventory==pf['source124_inventory'] and len(originals['records'])==len(inventory['records'])==265 and originals['complete'] and inventory['complete']
    assert originals['network_calls']==originals['new_OCR_calls']==0 and contract['new_OCR_calls']==contract['network_calls']==0
    manual_list=[json.loads(line) for line in raw('manual-counts.jsonl').decode('utf-8').splitlines()];manual={x['period']:x for x in manual_list}
    assert [x['period'] for x in manual_list]==contract['new_visual_periods']==pf['new_visual_periods'] and len(manual)==48
    assert contract['image_periods']==pf['image_periods'] and len(contract['image_periods'])==53
    assert contract['reused_manual_counts']==pf['reused_manual_counts'] and len(contract['reused_manual_counts'])==5
    for period,values in contract['reused_manual_counts'].items():assert values==prior_manual['counts_in_physical_row_order'][period][:2]
    image_inventory=frozen('image-inventory.json');visual=frozen('visual-review.json');image_map={x['period']:x for x in image_inventory['images']};view_map={x['period']:x for x in visual['images']}
    assert list(image_map)==list(view_map)==contract['image_periods'] and visual['new_pages_actually_viewed']==48 and visual['prior125_tables_reused']==5
    metrics=Counter();modes=Counter();counts_failed=[];percent_failed=[];ocr_comparisons=[];csvrows=list(csv.DictReader(io.StringIO(raw('core-fields.csv').decode('utf-8'))))
    assert len(csvrows)==265
    def count_pairs(rows):return {k:[v['count'] for v in rows[k]] for k in ['tested','positive']} if set(rows)=={'tested','positive'} and all(len(v)==3 for v in rows.values()) else None
    for olditem,source,row,csvrow in zip(prior_inventory['records'],originals['records'],inventory['records'],csvrows):
        period=source['period'];assert period==olditem['period']==row['period']==csvrow['period'];metrics['periods']+=1
        if olditem['status']=='missing_original':
            assert source==olditem and period=='2021-W50' and row['core_counts'] is None and csvrow['status']=='missing_original';metrics['missing_originals']+=1
            assert all(csvrow.get(k,'')=='' for k in ['tested_south_count','positive_north_count','ILI_south_percent','source_sha256']);continue
        metrics['originals']+=1;priorrow=read_json(rb.member(SOURCE124,olditem['file']));original=source['original'];pdf=rb.member(Path(original['source_root']),original['file'])
        assert original==priorrow['original']==row['original'] and file_hash(pdf)==original['sha256'] and pdf.stat().st_size==original['bytes']
        assert source['source124_period_ref']['sha256']==rb.manifest(SOURCE124)[olditem['file']]['sha256']==row['source124_period_ref']['sha256']
        expected_engines={engine:{k:v for k,v in data['tables'][0]['rows'].items() if k in ['tested','positive']} for engine,data in priorrow['engines'].items()}
        assert source['engines']==expected_engines and source['metadata']==row['metadata']==priorrow['metadata']
        assert source['ILI']==row['ILI_percent']==priorrow['comparison']['ILI_percent'] and source['ILI_equal_and_bound']==priorrow['comparison']['ILI_equal_and_bound']==True
        assert row['source124_whole_table_comparison']==source['source124_whole_table_comparison']==priorrow['comparison'] and row['ILI_denominator_counts'] is None
        cells=[]
        if 'source125_cells' in source:
            path=f'periods/{period}/cells/result.json';saved=read_json(rb.member(SOURCE125,path));assert saved==source['source125_cells'] and source['source125_result_ref']['sha256']==rb.manifest(SOURCE125)[path]['sha256']==row['source125_result_ref']['sha256'];cells=saved['cells'][:6]
        a=count_pairs(source['engines']['pypdf']);b=count_pairs(source['engines']['pdfminer']);expected=None;printed=[None]*3;mode='unresolved'
        if period in image_map:
            img=image_map[period];view=view_map[period];assert img==source['image'] and fm[img['image_file']]['sha256']==img['sha256']==img['source125_image_ref']['sha256'] and img['source_sha256']==original['sha256']
            rb.verify(Path(img['source125_image_ref']['path']),img['source125_image_ref'])
            if period in manual:
                m=manual[period];assert m['visible_week']==int(period[-2:]);expected={k:m[k] for k in ['tested','positive']};printed=m['visible_positive_percent'];mode='new_manual_image';assert view['actually_viewed_this_run']
            else:
                values=contract['reused_manual_counts'][period];expected={'tested':values[0],'positive':values[1]};printed=[(c['parsed'] or {}).get('printed_percent') for c in cells[3:6]];mode='prior125_manual_image';assert not view['actually_viewed_this_run']
            assert view['manual_count_rows']==expected
            for r,label in enumerate(['tested','positive']):
                for col,region in enumerate(contract['regions']):
                    count=expected[label][col];primary=cells[r*3+col]['parsed'] if cells else None
                    status='equal' if primary is not None and primary['count']==count else 'prior_OCR_unparsed' if cells and primary is None else 'prior_grid_failed' if not cells else 'disagreement'
                    ocr_comparisons.append({'period':period,'row':label,'region':region,'manual_count':count,'prior_primary':primary,'status':status})
        elif a is not None and a==b:expected=b;printed=[v['printed_percent'] for v in source['engines']['pdfminer']['positive']];mode='source124_two_text_engines'
        elif len(cells)==6 and all(c['parsed'] is not None and c['parsed']==strict_cell(c.get('pdfplumber_text')) for c in cells):
            expected={'tested':[c['parsed']['count'] for c in cells[:3]],'positive':[c['parsed']['count'] for c in cells[3:6]]};printed=[c['parsed']['printed_percent'] for c in cells[3:6]];mode='source125_geometry_OCR_core_agreement'
        assert expected==row['core_counts'] and mode==row['count_extraction_mode'] and row['printed_positive_percent_selected']==printed and expected is not None
        assert row['printed_percent_source_readings']=={engine:[v['printed_percent'] for v in values.get('positive',[])] for engine,values in source['engines'].items()}
        modes[mode]+=1;metrics['core_count_extraction_complete']+=1;metrics['count_cells']+=6;metrics['regional_ILI_pairs_agree']+=1;checks=[];percent_checks=[]
        for label in ['tested','positive']:
            for col,n in enumerate(expected[label]):checks.append({'kind':'nonnegative_integer','row':label,'region':contract['regions'][col],'value':n,'pass':type(n) is int and n>=0})
            total=expected[label][0]+expected[label][1];checks.append({'kind':'regional_sum','row':label,'south_plus_north':total,'total':expected[label][2],'pass':total==expected[label][2]})
        for col,region in enumerate(contract['regions']):
            tested,positive=expected['tested'][col],expected['positive'][col];checks.append({'kind':'positive_not_above_tested','region':region,'tested':tested,'positive':positive,'pass':positive<=tested})
            rate=str(Decimal(positive)*100/Decimal(tested)) if tested>0 else None;assert row['calculated_positive_percent'][col]==rate
            if tested>0 and printed[col] is not None:
                rounded=Decimal(rate).quantize(Decimal(printed[col]),rounding=ROUND_HALF_UP);percent_checks.append({'region':region,'tested':tested,'positive':positive,'printed_percent':printed[col],'calculated_percent_unrounded':rate,'calculated_percent_at_printed_precision':str(rounded),'pass':rounded==Decimal(printed[col])})
            for label in ['tested','positive']:assert csvrow[label+'_'+region+'_count']==str(expected[label][col])
            assert csvrow['positive_'+region+'_printed_percent']==(printed[col] or '') and csvrow['positive_'+region+'_calculated_percent']==(rate or '')
        assert checks==row['core_count_checks'] and percent_checks==row['printed_positive_percent_checks'];metrics['count_checks']+=len(checks);metrics['count_checks_passed']+=sum(c['pass'] for c in checks);metrics['core_count_arithmetic_pass']+=all(c['pass'] for c in checks)
        for c in checks:
            if not c['pass']:counts_failed.append({'period':period,**c})
        for c in percent_checks:
            metrics['printed_percent_checks']+=1;metrics['printed_percent_checks_passed']+=c['pass']
            if not c['pass']:percent_failed.append({'period':period,**c})
        assert not row['source_ready_for_development'] and not row['first_vintage_qualified'] and not row['daily_input_ready'] and not row['candidate_designed']
        assert csvrow['source_sha256']==original['sha256'] and csvrow['count_extraction_mode']==mode and csvrow['core_count_extraction_complete']=='True'
        for region in ['south','north']:assert csvrow['ILI_'+region+'_percent']==row['ILI_percent'][region]
    for c in csvrows:assert c['source_ready_for_development']==c['first_vintage_qualified']==c['daily_input_ready']=='False'
    metrics.update({'new_manual_pages':48,'reused_manual_tables':5,'manual_count_cells':318,'new_manual_count_cells':288,'network_calls':0,'new_OCR_calls':0})
    assert dict(metrics)==inventory['metrics']==diagnostics['metrics'] and dict(modes)==inventory['count_extraction_modes']==diagnostics['count_extraction_modes']
    assert metrics['count_cells']==1584 and metrics['count_checks_passed']==2903 and metrics['count_checks']==2904 and metrics['core_count_arithmetic_pass']==263
    assert counts_failed==diagnostics['count_failures'] and len(counts_failed)==1 and counts_failed[0]['period']=='2025-W33'
    assert percent_failed==diagnostics['printed_percent_failures'] and len(percent_failed)==18 and metrics['printed_percent_checks']==790
    assert ocr_comparisons==visual['OCR_comparisons'] and dict(Counter(c['status'] for c in ocr_comparisons))==visual['comparison_counts']==diagnostics['manual_OCR_comparison_counts']=={'equal':293,'prior_OCR_unparsed':1,'prior_grid_failed':24}
    extension=frozen('verification-extension/visual-review.json');extplan=frozen('verification-extension/plan.json');render=frozen('verification-extension/render-receipt.json')
    assert fm['verification-extension/plan.json']['sha256']==rb.manifest(EXT)['plan.json']['sha256'] and render['plan_bundle']['sha256']==ref(EXT/'artifact_bundle.json')['sha256']==extension['frozen_plan_ref']['sha256']
    assert extplan['period']==extension['period']=='2025-W33' and extplan['page']==extension['physical_page']==4 and extension['actually_viewed'] and extension['source_counts_not_corrected']
    r=next(r for r in inventory['records'] if r['period']=='2025-W33');assert r['core_counts']=={'tested':extension['tested'],'positive':extension['positive']}==extplan['observed_core_counts']
    assert extension['tested']==[10043,2995,13029] and extension['sum_of_visible_regional_tested']==13038 and render['returncode']==0
    assert file_hash(render['image_ref']['path'])==render['image_ref']['sha256']==fm['verification-extension/2025-W33-page4.png']['sha256']==extension['image_ref']['sha256']
    for item in render['NAS_references']:rb.verify(Path(item['path']),item)
    rounding=frozen('rounding-illustration.json');assert len(rounding['items'])==18 and rounding['all_consistent']
    for bad,item in zip(percent_failed,rounding['items']):
        rounded=Decimal(bad['calculated_percent_unrounded']).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP).quantize(Decimal('0.1'),rounding=ROUND_HALF_UP)
        assert item['period']==bad['period'] and item['region']==bad['region'] and item['two_stage_result']==str(rounded) and Decimal(item['printed'])==rounded and item['consistent']
    assert report['result']==trial['outcome']['finding']==frozen('review.json') and not report['result']['candidate_designed'] and not report['result']['source_ready_for_development']
    for path in CODE:assert file_hash(path)==contract['code_refs'][path.name]['sha256']
    assert report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP and report['usage']['seconds']<=SECONDS and report['usage']['data_calls']==0
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    proof={'bundles':bundles,'member_refs_verified':len(rb.references),'unique_NAS_objects_verified':len(rb.verified),'old_trials_preserved':125,'old_directions_preserved':True,
      'science_exposure_confirmations_rounds_preserved':True,'budget_delta':delta,'usage':report['usage'],'source_metrics':dict(metrics),'count_extraction_modes':dict(modes),
      'readback_policy':'Fresh NAS catalog,length and full hash for unique objects; all126members,264originalPDFs,264source124rows,96source125results and53image bindings verified. Fixed48new/5prior sample and1separate frozen failure page disclosed.',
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
    path=ROOT/'reports/aer-influenza-core-fields-review.json';write_json(path,final);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'bundle':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':proof['member_refs_verified']}))


def checks(postcommit=False):
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);report=read_json(ROOT/'reports/aer-influenza-core-fields-review.json')
    assert l.status()['sha256']==report['ledger_sha256'];manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks';out=ROOT/'artifacts'/('aer-influenza-core-fields-'+kind+'-v1');assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-influenza-core-fields-review.json'];checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip();assert parent=='aa441a8e7f4c85c0401d366e73be765f2e434307'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines();assert set(changed)==set(files)
        info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info);bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit'])
    {'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
