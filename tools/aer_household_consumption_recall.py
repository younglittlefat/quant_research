"""Read all current lane trials after the CLI's 50-match cap was reached."""
import json
from pathlib import Path
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_dividend_history import occurrences
from aer_household_consumption_history import ROOT,OUT,BEFORE,QUERIES,ref


def run():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();assert before==read_json(OUT/'lane-before.json') and before['sha256']==BEFORE
    state=before['state'];assert len(state['trials'])==164 and not (OUT/'full-continuous-recall.json').exists()
    write_json(OUT/'full-continuous-scan-plan-v2.json',{'before_sha256':BEFORE,'queries':QUERIES,'max_trials':164,'all_current_state_only':True,
        'reason':'consumption search returned50matches;storage_cli internallycaps50 withnoexplicitcontinuous truncation flag. Reopen everycurrenttrial usingidenticalsearchfields andrecordalllexicaloccurrences;noAPIbehavior change ornewformula.',
        'driver_ref':ref(__file__),'search_implementation_ref':ref(ROOT/'src/quant_research/adapters/storage_cli.py')})
    rows=[];summaries=[]
    for query in QUERIES:
        found=[]
        for tid,trial in reversed(list(state['trials'].items())):
            direction=state['directions'].get(trial['direction_id'],{})
            fields={k:trial.get(k) for k in ['experiment','expected','falsifier','memory_application','outcome']}
            fields.update(trial_id=tid,direction=direction,reflection=trial.get('reflection') or {},reflections=trial.get('reflections',[]))
            if query.casefold() not in json.dumps(fields,ensure_ascii=False).casefold():continue
            hits=occurrences(fields,query);assert hits
            rows.append({'query':query,'trial_id':tid,'kind':trial['kind'],'stage':trial.get('stage'),'plan_hash':trial['plan_hash'],'mechanism':direction['mechanism'],'occurrences':hits})
            found.append(tid)
        i=QUERIES.index(query);old=read_json(OUT/f'{i:02}-search.json')['result']['continuous']['matches']
        assert [x['trial_id'] for x in old]==found[:50]
        summaries.append({'query':query,'CLI_matches':len(old),'all_current_trial_matches':len(found),'additional_beyond_CLI':max(0,len(found)-50)})
    write_json(OUT/'full-continuous-recall.json',{'rows':rows,'queries':summaries,'all_trials_scanned':164,'exact_current_ledger':BEFORE,'global_history_complete':False})
    (OUT/'full-recall-driver.py').write_bytes(Path(__file__).read_bytes())
    write_json(OUT/'manual-inspection-notes.json',{'Windows_rg_glob_errors':3,
        'cause':'Wildcard path arguments were passed literally in PowerShell, causing rg os error123 on three read-only inspections. No source orresearch execution affected.',
        'correction':'Use rg directory roots with -g filename filters; corrected reads completed. Large metadata terminal output wastruncated; exactmetadata files retain fullbodies andapplicationreads selectedsemanticfields.'})
    assert l.status()==before
    print(json.dumps({'queries':summaries,'unique_trials':len({r['trial_id'] for r in rows}),'matches':len(rows)},ensure_ascii=False),flush=True)


if __name__=='__main__':run()
