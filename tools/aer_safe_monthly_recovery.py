"""Resume source153 after successful revise invalidated the old active direction."""
from copy import deepcopy
from pathlib import Path
import json
import shutil

import aer_safe_monthly_source as base
from aer_safe_monthly_source import ROOT, OUT, PREP, TRIAL, CODE, MEMBERS, MONTHS, QUERIES, CAP, SECONDS, now, ref, ledger
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash

RECOVERY = ROOT/'artifacts/aer-safe-monthly-start-recovery-v1'
NEW_DIRECTION = 'safe-bank-conversion-cross-border-monthly-originals'
AFTER_REVISE = '0aa159c98fcdc05dc1e0dd3d43dacca386e9770f49a0c6fa5c33fa0cfff63b2d'


def recover():
    s = CentralStore(); l = ledger(); current = l.status(); state = current['state']; old = read_json(PREP/'lane-before.json')['state']
    pf = read_json(PREP/'preflight.json'); prior = read_json(ROOT/'reports/aer-safe-conversion-review.json')
    assert current['sha256'] == AFTER_REVISE and not OUT.exists() and not RECOVERY.exists()
    assert l.mandate(state) == read_json(PREP/'mandate.json') and state['versions'][:-1] == old['versions']
    for key in ['used','trials','exposures','rounds','confirmations']:assert state[key] == old[key]
    expected = deepcopy(old['directions']);expected[base.DIRECTION]['status'] = 'prior_mandate'
    assert state['directions'] == expected and state['lease'] is None and TRIAL not in state['trials']
    assert state['mode'] == 'broad_search'
    RECOVERY.mkdir(); write_json(RECOVERY/'lane-after-revise.json',current)
    for name in CODE:
        assert file_hash(ROOT/name) == pf['code_refs'][name]['sha256']
        p = RECOVERY/'original'/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,p)
    shutil.copyfile(__file__,RECOVERY/'recovery-driver.py')
    write_json(RECOVERY/'failure.json',{'tool_chunk':'b4c75d','error':'AssertionError in start after successful revise, before direction decision/plan/claim/requests',
        'cause':'Existing ledger.revise sets active/proposed/converged_positive directions to prior_mandate and mode broad_search. Direct same-ID focus is no longer supported after budget revision.',
        'code_ref':ref(ROOT/CODE[0]),'budget_revisions':1,'new_trials_before_recovery':0,'new_attempts_before_recovery':0,'provider_calls_before_recovery':0,
        'resolution':'Use the existing explicit reopening mechanism under a new administrative direction ID, identical economic mechanism and source-only scope. Keep old direction and all old evidence. No second revise, budget refund, kernel change or new economic hypothesis.',
        'contract_correction':'The original source153 specification expected same-ID continuation. Current-version reopening replaces that administrative assumption only; nineteen months, 43 request cap, 900 seconds, 96MiB, comparisons and scientific limits remain unchanged.'})
    recovery = s.freeze_tree(RECOVERY); prep = ref(PREP/'artifact_bundle.json')
    original = old['directions'][base.DIRECTION]
    payload = {k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','first_falsifier','memory_query']}
    payload.update(direction_id=NEW_DIRECTION,difference='Explicit source-only reopening of the identical SAFE conversion/cross-border mechanism after mandate revision; acquire originals for the frozen 19 months, not a new economic hypothesis.',
        priority_reason='Source152 current-vintage historical clock gap requires original monthly reports.',memory_application=pf['memory_application'],
        history_refs=[pf['history61_ref'],pf['source152_ref'],prior['review_ref'],prep,recovery],
        reopening={'reason':'The completed source152 current-vintage inventory lacks monthly release/version evidence; the already applied bounded budget revision moved its direction to prior_mandate. Reopen the identical source mechanism with original monthly acquisition, preserving all old results and charges.',
            'evidence_refs':[pf['source152_ref'],prior['review_ref'],prep,recovery]})
    l.direction(payload)
    plan = {'trial_id':TRIAL,'direction_id':NEW_DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},'resources':{'seconds':SECONDS,'data_calls':43,'storage_bytes':CAP},
        'expected':'Original monthly release pages may establish directly published fields and own historical release timestamps, distinct from updated all-history wrappers.',
        'falsifier':'Missing original reports, wrong periods/units, unexplained version differences or ambiguous clocks prevent complete historical input admission.',
        'diagnostic_question':'Which actual monthly fields and publication/version facts are supported for the frozen 19 months, and how do they compare with source152 current-vintage values?',
        'diagnostic_code_ref':ref(ROOT/CODE[0]),'memory_application':pf['memory_application'],'data_refs':[prep,pf['source152_ref'],pf['history61_ref'],recovery],
        'source_contract':{'months':MONTHS,'queries':QUERIES,'max_searches':19,'max_GETs':24,'domains':['safe.gov.cn'],
            'max_response_bytes':8*1024**2,'timeout_seconds':30,'automatic_retries':0,'automatic_redirects':False,
            'follow':'Only actual search result URLs or linked monthly originals/appendices relevant to the frozen periods. Never refetch source152 successful URLs.',
            'candidate_designed':False,'new_accounts':0,'complete_input_qualification':False},'administrative_reopening_ref':recovery}
    l.decide({'mode':'focused','direction_id':NEW_DIRECTION,'reason':plan['expected'],'next_action':'Acquire the frozen 19 monthly originals with own clocks and compare published fields to current vintage before any design.'})
    l.plan(plan); token = l.claim(TRIAL,owner='primary-agent-safe-monthly',lease_seconds=1800)['token']
    OUT.mkdir();write_json(OUT/'execution.json',{'token':token,'started_at':now()});write_json(OUT/'plan.json',plan)
    write_json(OUT/'preparation-ref.json',prep);write_json(OUT/'recovery-ref.json',recovery);write_json(OUT/'network-calls.json',{'calls':[]})
    for name,obj in pf['source152_selection'].items():
        target = OUT/'inputs/source152'/name;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(s.resolve(obj['sha256']),target);assert file_hash(target) == obj['sha256']
    print(json.dumps({'trial':TRIAL,'direction':NEW_DIRECTION,'recovery_ref':recovery,'search_counts':pf['search_counts']},ensure_ascii=False))


if __name__ == '__main__':recover()
