"""Publish source-qualified dividend history boundaries without consuming a trial."""
from copy import deepcopy
from pathlib import Path
import csv,io,json,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_dividend_history import ROOT,OUT as HISTORY,PREP,BEFORE,PARENT
from aer_fund_div_query_review import project,git

OUT=ROOT/'artifacts/aer-dividend-history-review-v1';KEY='adaptive_etf_rotation/dividend-mechanisms-v52';REPORT='reports/aer-dividend-history-review.json'
PROJECT=['tools/aer_dividend_history.py','tools/aer_dividend_history_review.py','reports/aer-dividend-history-review.md','docs/agent-handoff.md','docs/development-plan.md']
NEXT=('Perform fresh targeted history searches for income-clientele, declared dividend yield, pre-record demand and scheduled-payment reinvestment aliases, then reopen exact matching definitions. '
 'These are mechanism questions, not certified new hypotheses. I84-B05/C05 and I112-B05/C05 already define clean-return ranking and dividend/illiquidity blackout; do not reuse them, retune windows or count a unit correction as new research. '
 'Current implementation defects do not prove old numerical input identity; preserve I112 external outcome/source gaps and the old failed I84 rows. '
 'Any distinct hypothesis must use only alreadyqualified142retainedschedule fields and declared conditional clocks with complete actual market inputs; actual investor-credit, exhaustive events or first-vintage claims remain blocked. '
 'Freeze mechanism and proper controls before A211 targets and retain original power, risk, cost and future-confirmation gates. No trial143 or A211 is selected yet.')

def main():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    if '--post-commit' in sys.argv:
        r=read_json(ROOT/REPORT);assert s.get('history_review',KEY)==(r['central_body'],r['history_review_revision']) and l.status()['sha256']==r['ledger_sha256'] and not git('status','--porcelain') and git('rev-parse','HEAD^')==PARENT
        assert set(git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines())==set(PROJECT+[REPORT]);m=read_json(s.resolve(r['central_body']['review_bundle']['sha256']))['files']
        for name in PROJECT:assert file_hash(ROOT/name)==m['project/'+name]['sha256']
        dest=ROOT/'artifacts/aer-dividend-history-post-v1';assert not dest.exists();dest.mkdir();checks=project(dest/'project',PROJECT+[REPORT]);subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
        write_json(dest/'validation.json',{'git_head':git('rev-parse','HEAD'),'ledger_sha256':r['ledger_sha256'],'project_checks':checks,'git_clean':True});ref=s.freeze_tree(dest)
        for name,item in read_json(s.resolve(ref['sha256']))['files'].items():assert (dest/name).read_bytes()==s.resolve(item['sha256']).read_bytes()
        print(json.dumps({'post_ref':ref,'git_head':git('rev-parse','HEAD')}));return
    before=l.status();assert before==read_json(HISTORY/'lane-before.json') and before['sha256']==BEFORE and before['state']['lease'] is None and not l.handoff(compact=True)['pending_trials'] and not OUT.exists() and git('rev-parse','HEAD')==PARENT
    OUT.mkdir();verified={};refs=[]
    def verify(folder,ref):
        m=read_json(s.resolve(ref['sha256']))['files']
        for name,item in m.items():
            p=s.resolve(item['sha256']);assert (folder/name).read_bytes()==p.read_bytes() and p.stat().st_size==item['byte_size'];verified[item['sha256']]=p.stat().st_size;refs.append(item)
        return m
    prep=read_json(HISTORY/'preparation-ref.json');verify(PREP,prep);assert file_hash(ROOT/'tools/aer_dividend_history.py')==read_json(PREP/'plan.json')['code_ref']['sha256']
    report=read_json(ROOT/'reports/aer-fund-div-schedule-review.json');source=report['source_ref'];m=read_json(s.resolve(source['sha256']))['files'];qualified=read_json(s.resolve(m['input-qualification.json']['sha256']));assert qualified['source_ready_for_development'] and not qualified['event_history_complete'] and not qualified['immutable_first_vintage_certified'];write_json(OUT/'source142-qualification.json',qualified)
    history=read_json(HISTORY/'exact-review.json');assert len(history['searches'])==7 and not any(x['truncated'] for x in history['searches']) and history['unique_hashes']==5 and history['raw_verified']==1
    cards=list(csv.DictReader(io.StringIO((HISTORY/'exact-003-original.bin').read_text(encoding='utf-8-sig'))));selected=[r for r in cards if r['method_id'] in ['I84-B05','I84-C05']];assert len(selected)==2 and all(r['formal_verdict']=='failed_deployment_base_same_risk_gate' and r['base_pass']==r['a01_pass']=='False' for r in selected)
    implementation=read_json(HISTORY/'current-implementation-review.json');assert len(implementation['objects'])==5 and all(not r['source_versions'] and not r['modules_executed'] and not r['historical_run_code_binding_established'] for r in implementation['objects'])
    for item in implementation['objects']:assert file_hash(HISTORY/item['file'])==item['sha256'] and s.resolve(item['sha256']).read_bytes()==(HISTORY/item['file']).read_bytes()
    oldtext=(HISTORY/implementation['objects'][0]['file']).read_text(encoding='utf-8');assert 'frame["div_cash"].div(frame["base_unit"])' in oldtext and 'except Exception:' in oldtext and 'int(pos) - 2' in oldtext and 'int(pos) + 3' in oldtext
    util=(HISTORY/implementation['objects'][2]['file']).read_text(encoding='utf-8');assert 'source_targets, source_audits = i84.build_strategy_targets(ctx)' in util and 'targets[spec.item_id] = source_targets[spec.source_item].copy()' in util
    smoke=read_json(HISTORY/'exact-002-metadata.json')['body'];mapping=smoke['target_audits']['source_item_map'];assert mapping['I112-B05']=='I84-B05' and mapping['I112-C05']=='I84-C05'
    links=read_json(HISTORY/'linked-outcome-review-v2.json')['documents'];assert len(links)==4 and sum(x['body_available'] for x in links)==2 and not any(x['raw_verified'] for x in links)
    restored=read_json(HISTORY/'exact-outcome-restoration.json')['records'];assert len(restored)==2 and all(not x['exists'] for x in restored)
    window=read_json(HISTORY/'window_contract-metadata-v2.json')['body'];assert window['canonical_window_match'] is False and window['promotion_window_eligible'] is False
    history_ref=s.freeze_tree(HISTORY);verify(HISTORY,history_ref);assert l.status()==before
    write_json(OUT/'lane-before.json',before);write_json(OUT/'project-checks.json',project(OUT/'project',PROJECT));subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    body={'schema':1,'lane':'adaptive_etf_rotation','category':'administrative_history_review','prior_ledger_sha256':BEFORE,'git_parent':PARENT,'history_ref':history_ref,'preparation_ref':prep,'source142_ref':source,
     'queries':7,'exact_keyword_documents':5,'original_keyword_documents_verified':1,'supplemental_formal_documents':5,'supplemental_originals_verified':0,'current_legacy_files_archived':5,'historical_code_versions_at_exact_paths':0,
     'I84_original_failed_items':[r['method_id'] for r in selected],'I112_source_mapping':{k:mapping[k] for k in ['I112-B05','I112-C05']},'I112_external_files_absent_at_original_paths':restored,
     'source142_conditional_qualification_retained':True,'historical_code_or_consumed_rows_identity_established':False,'new_plans':0,'new_attempts':0,'new_market_requests':0,'new_accounts':0,'A211_selected':False,'candidate_full_return':None,
     'finding':'Old I84 dividend-clean-return and blackout mechanisms failed same-risk Base/A01 gates; I112 explicitly inherits them. Current code divides cash by base_unit and maps query failures to zero, but historical code/consumed-row identity is unproven. Retain exact I112 external outcome/source gaps; do not make unit corrections or old blackout variants a new mechanism.',
     'limits':['Seven bounded queries are not global semantic novelty; current trial matches include historical memory prose.','Four of five keyword originals and all five supplemental formal originals are unregistered; available relational bodies are labeled as such.','I112 exact two external paths are absent, not empty outcomes. Window registration marks promotion ineligible.','The current code has no resolved historical path versions; no legacy module, SQL market query, source repair or account replay was executed.','CSV-vs-JSON ad hoc read and premature external-object resolution failures were preserved with specific parsing/metadata read followups.'],
     'next_action':NEXT,'NAS_references_verified':len(refs),'unique_NAS_objects_verified':len(verified)}
    write_json(OUT/'review.json',body);bundle=s.freeze_tree(OUT);verify(OUT,bundle);body['review_bundle']=bundle;revision=s.seed('history_review',KEY,body);assert s.get('history_review',KEY)==(body,revision)
    l.decide({'mode':'broad_search','reason':body['finding'],'next_action':NEXT,'history_review':{'kind':'history_review','key':KEY,'revision':revision},'evidence_refs':[bundle,history_ref,source]});after=l.status();a=deepcopy(before['state']);b=deepcopy(after['state'])
    for key in ['mode','next_reason','next_action','resume_condition','notifications']:a.pop(key,None);b.pop(key,None)
    assert a==b;handoff=l.handoff(compact=True);final={'history_review_revision':revision,'ledger_sha256':after['sha256'],'central_body':body,'prior_trials_budgets_exposures_versions_confirmations_unchanged':True,'handoff':handoff};write_json(ROOT/REPORT,final);obj=s.stage_object(ROOT/REPORT);obj['sources']=['quant-research:'+REPORT];s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'review_ref':bundle,'history_ref':history_ref,'history_review_revision':revision,'ledger_sha256':after['sha256'],'new_trials':0,'new_accounts':0},ensure_ascii=False))

if __name__=='__main__':main()
