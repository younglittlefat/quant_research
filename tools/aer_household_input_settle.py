"""Settle the failed Source163 attempt without rerunning or changing frozen bytes."""
from pathlib import Path
import json
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_household_input_source import ROOT, OUT as SOURCE, PREP, TRIAL, ref

OUT=ROOT/'artifacts/aer-household-input-settlement-v1'


def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];trial=state['trials'][TRIAL]
    assert before['sha256']=='01cf12e1a17c5096b5dfed5c82ecb8d1c75d2ccf18adc0bb65301161de5401df' and trial['status']=='running' and len(trial['attempts'])==1 and not OUT.exists()
    frozen=ref(SOURCE/'artifact_bundle.json');manifest=read_json(s.resolve(frozen['sha256']))['files']
    for n,obj in manifest.items():assert file_hash(SOURCE/n)==obj['sha256']
    failure=read_json(SOURCE/'execution-failure.json');assert failure['error_type']=='AssertionError' and 'own_clock' in failure['traceback'] and failure['error']==''
    assert not (SOURCE/'market-validation.json').exists() and not (SOURCE/'original-report-input.parquet').exists()
    capture=read_json(SOURCE/'tail-capture.json');assert capture['complete'] and capture['calls']==1 and capture['sources'][0]['http_status']==200
    original=SOURCE/'inputs/source161/raw/015';projection=read_json(original/'inspection.json')
    assert projection['visible_date_strings']==['2025-07-15\u00a010:00'] and not any(m.get('name','').lower()=='pubdate' for m in projection['metadata'])
    decoded=(original/'decoded.html').read_bytes().decode('utf-8');assert '发布时间：2025-07-15&nbsp;10:00' in decoded
    OUT.mkdir();write_json(OUT/'lane-before.json',before);write_json(OUT/'execution-failure.json',failure)
    write_json(OUT/'settlement-rejection.json',{'process_session':21502,'exit_code':1,'stage':'l.finish reflection validation, before any central mutation',
        'error_type':'EvidenceError','error':"continuity: missing field; {'field': 'explanation'}",'cause':'str(AssertionError()) was empty; frozen failure review has empty explanation.','source_ref':frozen})
    diagnosis={'period':'2025Q2','original_ref':ref(original/'response.body'),'own_publication_span':'发布时间：2025-07-15&nbsp;10:00',
        'observed_publication':'2025-07-15 10:00','source162_registry_already_has_clock':True,'actual_missing_source':False,
        'defect':'New own_clock only checked heading/PubDate,omitting existing visibly labelled publication time in non-heading HTML. All21 precheck validated fields but only4aliases clocks,so missed this layout.',
        'repair_scope':'Recognize labelled visible publication timestamp;reuseall754restoredmembers andreceived2026H1. No new GET,no field/clock policy relaxation;actualBaseprepare remains unexecuted.',
        'old_frozen_code_refs':read_json(PREP/'preflight.json')['code_refs']}
    write_json(OUT/'diagnosis.json',diagnosis)
    usage={'seconds':float(trial['resources']['seconds']),'data_calls':1,'storage_bytes':sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())}
    write_json(OUT/'usage-receipt.json',{'usage':usage,'time_policy':'Full900second reservation retained conservatively because failed driver didnot persist its perf_counter receipt. No time refund inferred from file timestamps. GET andbytecounts durable andverified.',
        'source_ref':frozen,'calls_ref':ref(SOURCE/'tail-capture.json'),'source_files':len(manifest)+1})
    explanation='Source163 restored754members andreceived2026H1,then failedat2025Q2 clock parser: visiblelabel exists but heading/PubDate-only parser omitted it. Finish wasrejectedbeforemutation because emptyAssertionError text gaveemptyexplanation. Preservefailure;noactualBaseprepare orinputqualification.'
    review=read_json(SOURCE/'review.json');review.update(explanation=explanation,observed=explanation,
        failure_boundary='Implementation failure,notmissingofficialdata ornegativeeconomicresult. PreservefrozenSource163bytes,oneattempt/GET,full900seconds andalloldcharges;noaccounts,returnsorA215design.',
        reopen_condition='Bounded same-ledger implementation recovery foractual labelled2025Q2 clock,all22rawinputs andfull1222dayBase;noHTTPrefetch oroldsourceedit.',
        next_action='Register bounded Source164 usingexactSource163NAS originals;correctvisiblelabel parserandnonemptyfailure reporting, thenexecuteactualfullinput andindependentNAS audit beforeA215design.')
    write_json(OUT/'review.json',review);(OUT/'settlement-code.py').write_bytes(Path(__file__).read_bytes());bundle=s.freeze_tree(OUT)
    assert l.status()==before
    l.finish(read_json(SOURCE/'execution.json')['token'],outcome={'finding':review,'evidence_refs':[frozen,bundle]},usage=usage,
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.decide({'mode':'waiting_data','reason':explanation,'next_action':review['next_action'],'resume_condition':review['reopen_condition'],'evidence_refs':[frozen,bundle]})
    report={'result':review,'evidence_ref':frozen,'settlement_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)}
    p=ROOT/'reports/aer-household-input-source.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'source_ref':frozen,'settlement_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256'],'mode':report['handoff']['mode']}),flush=True)


if __name__=='__main__':run()
