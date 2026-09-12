"""Fresh NAS audit of source125 cell evidence and preserved research boundaries."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import argparse,csv,io,json,subprocess
from aer_influenza_cell_extraction import ROOT,OUT as SOURCE,PREP,PREFLIGHT,SOURCE124,CODE,TRIAL,CAP,SECONDS,VISUAL,strict_cell,ref
from aer_influenza_period_originals_review import Readback
from aer_fed_balance_review import project_check
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT=ROOT/'artifacts/aer-influenza-cell-extraction-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-influenza-cell-extraction.md',
 'tools/aer_influenza_cell_extraction.py','tools/aer_influenza_cell_ocr_worker.py','tools/aer_influenza_cell_extraction_review.py',
 'reports/aer-influenza-cell-extraction.json','reports/aer-influenza-cell-extraction-review.md']


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];old=read_json(PREP/'lane-before.json')['state']
    report=read_json(ROOT/'reports/aer-influenza-cell-extraction.json');trial=state['trials'][TRIAL];h=l.handoff(compact=True)
    assert report['handoff']['ledger_sha256']==before['sha256'] and trial['status']=='completed' and not OUT.exists()
    assert state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and len(old['trials'])==124
    for k,v in old['trials'].items():assert state['trials'][k]==v
    for k,v in old['directions'].items():assert state['directions'][k]==v
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL and state['versions'][:-1]==old['versions']
    prior=l.mandate(old);actual=l.mandate(state);restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']:restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':105,'research':20}
    delta={'trials':1,'attempts':1,'data_calls':0,'seconds':0,'storage_bytes':0}
    for k,v in delta.items():assert actual['budget'][k]-prior['budget'][k]==v
    for k in ['trials','attempts']:assert state['used'][k]-old['used'][k]==1
    for k in ['seconds','data_calls','storage_bytes']:assert abs(state['used'][k]-old['used'][k]-report['usage'][k])<1e-6
    assert len(trial['attempts'])==1
    rb=Readback(s);bundles=[]
    for root in [SOURCE,PREP,PREFLIGHT]:
        manifest=rb.manifest(root)
        for name,obj in manifest.items():rb.verify(root/name,obj)
        bundles.append({'bundle':ref(root/'artifact_bundle.json'),'members':len(manifest)})
    fm=rb.manifest(SOURCE);assert ref(SOURCE/'artifact_bundle.json')['sha256']==report['evidence_ref']['sha256']==trial['outcome']['evidence_refs'][0]['sha256']
    def raw(name):return (SOURCE/name).read_bytes()  # Every source member independently verified against NAS above.
    def frozen(name):return json.loads(raw(name))
    pf=frozen('provenance/preparation/preflight.json');contract=trial['source_contract'];inventory=frozen('cell-inventory.json');diagnostics=frozen('cell-diagnostics.json')
    for root,prefix in [(PREP,'provenance/preparation/'),(PREFLIGHT,'provenance/OCR-preflight/')]:
        for name,obj in rb.manifest(root).items():assert fm[prefix+name]['sha256']==obj['sha256']
    for item in pf['actual_NAS_references']+frozen('NAS-readback.json')['references']+frozen('visual-extra/receipt.json')['NAS_references']:rb.verify(Path(item['path']),item)
    for key in ['market_ref','target_ref','history_ref','source124_audit_ref']:s.resolve(pf[key]['sha256'])
    assert pf['market']['carriers']==44 and pf['market']['tushare_points_ceiling']==8000 and len(pf['formation_dates'])==1222
    dependency=rb.member(ROOT/'artifacts/aer-influenza-period-originals-review-v1','project/tools/aer_influenza_period_originals_review.py')
    assert file_hash(dependency)==file_hash(ROOT/'tools/aer_influenza_period_originals_review.py')
    for obj in pf['runtime_refs'].values():assert file_hash(obj['path'])==obj['sha256']
    binding=frozen('provenance/OCR-preflight/final-worker-binding.json');validation=frozen('provenance/OCR-preflight/final-validation.json')
    assert validation['binding']==binding and binding['worker_ref']['sha256']==contract['code_refs']['aer_influenza_cell_ocr_worker.py']['sha256']
    assert binding['known_image_directory']=='known-two-modes' and binding['known_text_directory']=='known-text-bound'
    assert pf['known_checks']==validation['known_checks']==[{'sample':'image','matched_count_cells':29,'missing_primary_cells':1},{'sample':'text','matched_count_cells':30,'missing_primary_cells':0}]
    for item in validation['source_refs']+binding['verified_references']:rb.verify(Path(item['path']),item)
    error=frozen('provenance/OCR-preflight/known-text-final-input-error.json')
    assert error['correct_PDF_ref']==binding['text_PDF_ref'] and error['earlier_PDF_sha256']!=binding['text_PDF_ref']['sha256']
    rb.verify(Path(error['earlier_PDF_argument']),{'sha256':error['earlier_PDF_sha256']})
    for name in ['known-image','known-image-gray']:assert frozen('provenance/OCR-preflight/'+name+'/geometry.json')['status']=='ambiguous_grid'
    for name in ['initial-ocr-worker.py','gray-ocr-worker.py','psm7-worker.py','known-text-final/result.json']:assert 'provenance/OCR-preflight/'+name in fm
    previous=read_json(rb.member(SOURCE124,'field-diagnostics.json'));inputs=contract['inputs']
    assert inputs==pf['inputs'] and [x['period'] for x in inputs]==[x['period'] for x in previous['table_extraction_gaps']]==[x['period'] for x in inventory['records']]
    assert len(inputs)==96 and len(previous['arithmetic_anomalies'])==29 and inventory['complete'] and contract['network_calls']==0
    metrics={'tables':96,'network_calls':0,'grid_status':{},'worker_failures':0,'cells':0,'primary_parsed':0,'fallback_parsed':0,'geometric_text_parsed':0,'OCR_text_equal':0,'reused_preflight_tables':0}
    grids=Counter();additional=Counter();allcells=[];unparsed=[];paired=[];labels=Counter();results={};grid_failures=[]
    for item,row in zip(inputs,inventory['records']):
        period=row['period'];base=f'periods/{period}/cells';oldrow=read_json(rb.member(SOURCE124,f'periods/{period}.json'));original=row['original']
        assert original==item['original']==oldrow['original'] and item['source124_period_ref']['sha256']==rb.manifest(SOURCE124)[f'periods/{period}.json']['sha256']
        pdf=rb.member(Path(original['source_root']),original['file']);assert file_hash(pdf)==original['sha256'] and pdf.stat().st_size==original['bytes']
        assert row==frozen(f'periods/{period}/receipt.json') and row['status']=='read' and row['worker_returncode']==0 and not row['candidate_designed'] and not row['source_ready_for_development']
        assert fm[f'periods/{period}/page4.png']['sha256']==row['page_ref']['sha256'] and fm[base+'/result.json']['sha256']==row['result_ref']['sha256']
        if row['reused_preflight']:
            assert period=='2021-W27';metrics['reused_preflight_tables']+=1
            assert raw(f'periods/{period}/page4.png')==raw('provenance/OCR-preflight/2021-W27-page4.png')
            for n in rb.manifest(PREFLIGHT):
                if n.startswith('known-two-modes/'):assert raw(base+'/'+n.split('/',1)[1])==raw('provenance/OCR-preflight/'+n)
        else:
            assert row['render_returncode']==0 and row['worker_command']==[pf['runtime_refs']['python']['path'],'-B',str(CODE[1]),str(SOURCE/f'periods/{period}/page4.png'),str(SOURCE/base),'--pdf',str(pdf)]
        result=frozen(base+'/result.json');results[period]=result;geometry=result['geometry'];cells=result['cells'];assert geometry==frozen(base+'/geometry.json') and not result['source_ready_for_development']
        grids[geometry['status']]+=1;assert row['grid_status']==geometry['status'];metrics['cells']+=len(cells)
        if geometry['status']=='ambiguous_grid':assert not cells;grid_failures.append(period);continue
        xs=geometry['vertical_lines'];ys=geometry['horizontal_lines'];assert len(xs)==5 and len(ys)==13 and len(cells)==30 and max(geometry['image_size'])==2100
        assert xs==sorted(set(xs)) and ys==sorted(set(ys)) and [(c['row'],c['column']) for c in cells]==[(r,c) for r in range(10) for c in range(3)]
        rowlabels=result['row_labels'];assert len(rowlabels)==10;labels.update(x['pdfplumber_text'] for x in rowlabels if x['pdfplumber_text'])
        if not any(c.get('pdfplumber_text') for c in cells):additional['image_only_grids']+=1
        primary_complete=all(c['parsed'] is not None for c in cells);geometric_complete=all(strict_cell(c.get('pdfplumber_text')) is not None for c in cells)
        additional['primary_complete_tables']+=primary_complete;additional['geometric_text_complete_tables']+=geometric_complete
        additional['all_primary_geometric_agree_tables']+=all(c['parsed'] is not None and c['parsed']==strict_cell(c.get('pdfplumber_text')) for c in cells)
        assert result['all_cells_syntactically_parsed']==primary_complete
        local=Counter()
        for c in cells:
            r,col=c['row'],c['column'];name=f'r{r:02}-c{col}';assert c['box']==[xs[col+1]+4,ys[r+2]+4,xs[col+2]-3,ys[r+3]-3]
            assert rowlabels[r]['box']==[xs[0]+3,ys[r+2]+3,xs[1]-2,ys[r+3]-2] and c['crop_file']==name+'.png' and base+'/'+c['crop_file'] in fm
            assert raw(base+'/'+name+'.txt').decode('utf-8').replace('\r\n','\n')==c['raw_text'] and c['returncode']==0 and not c['source_ready_for_development']
            primary=c['parsed'];text=strict_cell(c.get('pdfplumber_text'));fallback=c.get('fallback_psm13');assert primary==strict_cell(c['raw_text'])
            if fallback:
                assert primary is None and fallback['returncode']==0 and fallback['raw_text']==raw(base+'/'+name+'-psm13.txt').decode('utf-8').replace('\r\n','\n')
                assert fallback['parsed']==strict_cell(fallback['raw_text']);local['fallback_parsed']+=fallback['parsed'] is not None
            else:assert primary is not None
            local['primary_parsed']+=primary is not None;local['geometric_text_parsed']+=text is not None;local['OCR_text_equal']+=primary is not None and primary==text
            if primary is None:unparsed.append({'period':period,'row':r,'column':col,'primary_raw':c['raw_text'],'fallback':fallback,'geometric_raw':c.get('pdfplumber_text')})
            if primary is not None and text is not None and primary!=text:paired.append({'period':period,'row':r,'column':col,'primary':primary,'geometric_text':text})
            allcells.append((row,c,rowlabels[r]['pdfplumber_text']))
        for k in ['primary_parsed','geometric_text_parsed','OCR_text_equal','fallback_parsed']:assert local[k]==row[k];metrics[k]+=local[k]
    metrics['grid_status']=dict(grids);assert metrics==inventory['metrics'] and all(diagnostics['metrics'][k]==v for k,v in metrics.items())
    assert grids=={'grid_found':92,'ambiguous_grid':4} and metrics['cells']==2760 and metrics['primary_parsed']==2717 and metrics['fallback_parsed']==3
    assert grid_failures==['2021-W28','2021-W44','2021-W47','2022-W20'] and additional['image_only_grids']==49
    assert unparsed==diagnostics['unparsed_primary_cells'] and paired==diagnostics['paired_disagreements']==[] and dict(labels)==diagnostics['raw_label_counts']
    for k in ['primary_complete_tables','geometric_text_complete_tables','all_primary_geometric_agree_tables']:assert diagnostics['metrics'][k]==additional[k]
    csvrows=list(csv.DictReader(io.StringIO(raw('numeric-cells.csv').decode('utf-8'))));assert len(csvrows)==len(allcells)==2760
    for csvrow,(row,c,label) in zip(csvrows,allcells):
        assert csvrow['period']==row['period'] and int(csvrow['physical_row'])==c['row'] and int(csvrow['physical_column'])==c['column'] and csvrow['source_sha256']==row['original']['sha256']
        assert csvrow['source_ready_for_development']=='False' and csvrow['label_text']==(label or '') and csvrow['OCR_primary_text']==c['raw_text'] and csvrow['geometric_text']==(c.get('pdfplumber_text') or '')
        for prefix,value in [('OCR_primary',c['parsed']),('geometric',strict_cell(c.get('pdfplumber_text'))),('fallback',(c.get('fallback_psm13') or {}).get('parsed'))]:
            assert csvrow[prefix+'_count']==(str(value['count']) if value else '') and csvrow[prefix+'_percent']==((value['printed_percent'] or '') if value else '')
        assert csvrow['fallback_text']==((c.get('fallback_psm13') or {}).get('raw_text') or '') and csvrow['primary_geometric_agree']==str(c['parsed'] is not None and c['parsed']==strict_cell(c.get('pdfplumber_text')))
    visual=frozen('visual-review.json');manual=frozen('manual-transcript.json');images=visual['images_actually_viewed'];assert manual['review_complete'] and len(images)==16 and len(manual['counts_in_physical_row_order'])==15
    assert [(x['period'],x['page']) for x in images]==[(p,4) for p in VISUAL+['2023-W10']]+[('2025-W52',5)]
    for img in images:assert img['actually_viewed'] and fm[img['file']]['sha256']==img['sha256']
    result=frozen('provenance/OCR-preflight/known-text-bound/result.json');results['2023-W10']=result;comparison_counts=Counter();comparisons=[]
    for period in VISUAL+['2023-W10']:
        for c in results[period]['cells']:
            expected=manual['counts_in_physical_row_order'][period][c['row']][c['column']];primary=c['parsed'];text=strict_cell(c.get('pdfplumber_text'))
            status='source_malformed' if expected is None else 'OCR_missing' if primary is None else 'count_equal' if primary['count']==expected else 'count_disagreement'
            comparison_counts[status]+=1;comparisons.append({'period':period,'row':c['row'],'column':c['column'],'manual_count':expected,'primary':primary,'geometric':text,'status':status})
    assert comparisons==visual['comparisons'] and dict(comparison_counts)==visual['comparison_counts']=={'count_equal':444,'OCR_missing':4,'source_malformed':2}
    for malformed in manual['malformed_cells']:
        c=results[malformed['period']]['cells'][malformed['row']*3+malformed['column']]
        assert c['pdfplumber_text']==malformed['visible_literal'] and c['parsed'] is None and malformed['count'] is None
    assert manual['date_anomaly']['visible_start']=='2025-12-12' and manual['date_anomaly']['source_date_not_corrected'] and manual['date_anomaly']['actually_viewed']
    assert report['result']==trial['outcome']['finding']==frozen('review.json') and not report['result']['candidate_designed'] and not report['result']['source_ready_for_development']
    for path in CODE:assert file_hash(path)==contract['code_refs'][path.name]['sha256']
    assert report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP and report['usage']['seconds']<=SECONDS and report['usage']['data_calls']==0
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    proof={'bundles':bundles,'member_refs_verified':len(rb.references),'unique_NAS_objects_verified':len(rb.verified),'old_trials_preserved':124,'old_directions_preserved':True,
     'science_exposure_confirmations_rounds_preserved':True,'budget_delta':delta,'usage':report['usage'],'source_metrics':metrics,'additional_metrics':dict(additional),'fixed_visual_counts':dict(comparison_counts),
     'readback_policy':'Fresh catalog,NAS length and full content hash for each unique digest. Every125source/preparation/preflight member,96 originalPDF bindings,rawOCR/CSV and exact124gap records verified; no new OCR/network and no additional visual-page claim.',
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
    path=ROOT/'reports/aer-influenza-cell-extraction-review.json';write_json(path,final);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'bundle':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':proof['member_refs_verified']}))


def checks(postcommit=False):
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);report=read_json(ROOT/'reports/aer-influenza-cell-extraction-review.json')
    assert l.status()['sha256']==report['ledger_sha256'];manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks';out=ROOT/'artifacts'/('aer-influenza-cell-extraction-'+kind+'-v1');assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-influenza-cell-extraction-review.json'];checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip();assert parent=='011e645a7be8116e45bf3568621dafc7ef96888b'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines();assert set(changed)==set(files)
        info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info);bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit'])
    {'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
