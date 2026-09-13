"""Recover terminal source152 closeout, audit originals and publish a frozen projection."""
from copy import deepcopy
from pathlib import Path
from decimal import Decimal
import argparse
import ast
import json
import subprocess

from aer_safe_conversion_source import ROOT, OUT as SOURCE, PREP, HISTORY, TRIAL, DIRECTION, CODE, CAP, SECONDS
from aer_external_balance_history import PARENT
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

RECOVERY = ROOT/'artifacts/aer-safe-conversion-closeout-v1'
AUDIT = ROOT/'artifacts/aer-safe-conversion-review-v1'
POST = ROOT/'artifacts/aer-safe-conversion-post-v1'
REPORT = 'reports/aer-safe-conversion-review.json'
PROJECT = ['tools/aer_external_balance_history.py','tools/aer_external_balance_inventory.py','tools/aer_safe_conversion_source.py',
           'tools/aer_safe_conversion_decode.py','tools/aer_safe_conversion_inspect.py','tools/aer_safe_conversion_review.py',
           'docs/adaptive-etf-safe-conversion-source.md','docs/agent-handoff.md','docs/development-plan.md',
           'reports/aer-safe-conversion-source.json','reports/aer-safe-conversion-review.md']


def git(*args): return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()


def recover():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before = l.status(); t = before['state']['trials'][TRIAL]
    assert t['status'] == 'completed' and before['state']['lease'] is None and len(t['attempts']) == 1
    assert t['attempts'][0]['status'] == 'completed' and not RECOVERY.exists()
    result = t['outcome']['finding']; bundle = t['outcome']['evidence_refs'][0]
    manifest = read_json(s.resolve(bundle['sha256']))['files']
    assert read_json(s.resolve(manifest['review.json']['sha256'])) == read_json(SOURCE/'review.json') == result
    assert result['status'] == 'source_inventory_complete_monthly_clock_unqualified'
    RECOVERY.mkdir(); write_json(RECOVERY/'lane-before.json',before)
    write_json(RECOVERY/'failure.json',{'tool_chunk':'759a86','source_bundle':bundle,
        'operation':'converge(inconclusive) after successful terminal source finish',
        'error':'continuity: inconclusive convergence needs an explicit evidence insufficiency',
        'cause':'The stored descriptive source status is outside the existing converge allowlist. Source finish and settled usage already succeeded.',
        'source_result_and_budgets_unchanged':True,
        'resolution':'Use supported waiting_data decision with exact source resume condition. Keep the current source direction active for bounded original-publication acquisition. Do not rewrite old finding, replay, allocate another attempt or weaken convergence validation.'})
    (RECOVERY/'recovery-driver.py').write_bytes(Path(__file__).read_bytes())
    evidence = s.freeze_tree(RECOVERY)
    l.decide({'mode':'waiting_data','reason':result['explanation'],'next_action':result['next_action'],
        'resume_condition':result['reopen_condition'],'evidence_refs':[bundle,evidence]})
    after = l.status(); a,b = deepcopy(before['state']),deepcopy(after['state'])
    for k in ['mode','next_reason','next_action','resume_condition','notifications']: a.pop(k,None);b.pop(k,None)
    assert a == b
    usage = t['attempts'][0]['settled_usage']
    report = {'result':result,'evidence_ref':bundle,'preparation_ref':{'path':str(PREP/'artifact_bundle.json'),'sha256':file_hash(PREP/'artifact_bundle.json')},
        'history_ref':read_json(PREP/'preflight.json')['history_ref'],'usage':usage,'closeout_recovery_ref':evidence,'handoff':l.handoff(compact=True)}
    p = ROOT/'reports/aer-safe-conversion-source.json'; write_json(p,report); obj = s.stage_object(p); s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'recovery_ref':evidence,'ledger_sha256':after['sha256'],'mode':report['handoff']['mode'],'usage':usage}))


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before = l.status(); state = before['state']; old = read_json(PREP/'lane-before.json')['state']
    report = read_json(ROOT/'reports/aer-safe-conversion-source.json'); t = state['trials'][TRIAL]
    h = l.handoff(compact=True); assert h['mode'] == 'waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    assert before['sha256'] == report['handoff']['ledger_sha256'] and git('rev-parse','HEAD') == PARENT and not AUDIT.exists()
    assert t['status'] == 'completed' and t['outcome']['finding'] == report['result'] and t['outcome']['evidence_refs'][0] == report['evidence_ref']
    for k,v in old['trials'].items(): assert state['trials'][k] == v
    for k,v in old['directions'].items(): assert state['directions'][k] == v
    for k in ['rounds','last_round','confirmations','external_trials','legacy_decisions','history_complete','history_note']: assert state[k] == old[k]
    assert len(state['trials']) == len(old['trials'])+1 and len(t['attempts']) == 1
    assert state['exposures'][:-1] == old['exposures'] and state['exposures'][-1]['trial_id'] == TRIAL
    assert state['versions'][:-1] == old['versions']
    m0 = l.mandate(old); m1 = l.mandate(state); restored = deepcopy(m1)
    for k in ['budget','plan_allocation','requirements_ref']: restored[k] = m0[k]
    assert restored == m0 and m1['plan_allocation'] == {'engineering':129,'research':23}
    delta = {'trials':1,'attempts':1,'data_calls':8,'seconds':0,'storage_bytes':0}
    for k,v in delta.items(): assert m1['budget'][k]-m0['budget'][k] == v
    assert state['used']['trials']-old['used']['trials'] == state['used']['attempts']-old['used']['attempts'] == 1
    for k in ['seconds','data_calls','storage_bytes']: assert abs(state['used'][k]-old['used'][k]-report['usage'][k]) < 1e-6
    assert report['usage'] == t['attempts'][0]['settled_usage'] and report['usage']['seconds'] <= SECONDS and report['usage']['storage_bytes'] <= CAP
    AUDIT.mkdir(); write_json(AUDIT/'lane-before.json',before)
    verified = {}; refs = []; manifests = {}
    def verify(p,obj):
        assert file_hash(p) == obj['sha256']
        if 'byte_size' in obj: assert p.stat().st_size == obj['byte_size']
        if obj['sha256'] not in verified:
            assert s.resolve(obj['sha256']).read_bytes() == p.read_bytes(); verified[obj['sha256']] = p.stat().st_size
        refs.append(obj['sha256'])
    for folder in [SOURCE,PREP,HISTORY,RECOVERY,HISTORY.parent/'aer-history-v61-preparation']:
        obj = {'sha256':file_hash(folder/'artifact_bundle.json')}; manifest = read_json(s.resolve(obj['sha256']))['files']; manifests[str(folder)] = manifest
        for name,item in manifest.items(): verify(folder/name,item)
    sm = manifests[str(SOURCE)]
    for name in CODE: assert file_hash(ROOT/name) == read_json(PREP/'preflight.json')['code_refs'][name]['sha256']
    calls = read_json(SOURCE/'network-calls.json')['calls']; assert len(calls) == 8 and len({r['url'] for r in calls}) == 8
    assert all(r['status'] == 200 and r['url'] == r['final_url'] for r in calls)
    for call in calls:
        verify(Path(call['body_ref']['path']),call['body_ref']); verify(Path(call['headers_ref']['path']),call['headers_ref'])
        if call['parent']:
            parent = next(r for r in calls if r['url'] == call['parent'])
            assert call['url'] in {r['url'] for r in read_json(SOURCE/parent['html_projection'])['links']}
    assert sum(r['byte_size'] for r in calls) == report['result']['received_bytes'] == 1105280
    # Verify decoded originals and the exact pre-existing decoder dependency identity.
    decoded = read_json(SOURCE/'workbook-readback.json'); assert len(decoded['books']) == 4
    wheel = read_json(SOURCE/'decoder-dependency/provenance.json'); verify(Path(wheel['destination']),wheel['object_ref'])
    old69 = read_json(s.resolve(wheel['source69_ref']['sha256']))['files']
    assert old69[wheel['member']] == wheel['object_ref'] and file_hash(ROOT/'tools/aer_gold_workbook_decode.py') == old69['aer_gold_workbook_decode.py']['sha256']
    assert decoded['xlrd_wheel_sha256'] == wheel['object_ref']['sha256']
    c = {}; total_cells = 0
    for book in decoded['books']:
        verify(SOURCE/book['source']['file'],book['source']['body_ref'])
        for sheet in book['sheets']:
            c[(book['source']['sha256'],sheet['name'])] = {(x['row'],x['column']):x for x in sheet['cells']}; total_cells += len(sheet['cells'])
    inv = read_json(SOURCE/'current-monthly-inventory.json'); assert len(inv['panels']) == 4
    numeric_cells = 0; cached_cells = 0
    for panel in inv['panels']:
        cells = c[(panel['original_ref']['sha256'],panel['sheet'])]
        assert len(panel['rows']) == 199 and panel['start'] == '2010-01' and panel['end'] == '2026-07'
        for row in panel['rows']:
            for nr,v in row['fields'].items():
                cell = cells[(int(nr),row['source_column'])]
                expected = cell.get('cached_value') if cell['type'] == 'f' else cell['value']
                assert v['value'] == expected and v['original_formula'] == (cell['value'] if cell['type'] == 'f' else None)
                assert row['monthly_available_at'] is None and not row['first_vintage_certified']
                numeric_cells += 1; cached_cells += int(cell['type'] == 'f')
    identities = read_json(SOURCE/'accounting-identities.json'); regional = read_json(SOURCE/'regional-reconciliation.json')
    assert len(identities['checks']) == 5572 and len(identities['failures']) == 26
    assert len(regional['checks']) == 504 and len(regional['failures']) == 43 and len(regional['scope_gaps']) == 3
    for row in identities['checks']+regional['checks']:
        assert row['passed'] == (abs(Decimal(row['residual'])) <= Decimal(row['tolerance']))
    assert all(r['table'] == 'conversion' for r in regional['failures'])
    original_partial = read_json(SOURCE/'inspection-recovery/note-row-failure.json')
    assert all(file_hash(SOURCE/n) == digest for n,digest in original_partial['outputs_before_fix'].items())
    failure = read_json(SOURCE/'inspection-recovery/failure.json')
    assert file_hash(SOURCE/'inspection-recovery/inspect-before-value-type-fix.py') == failure['code_sha256']
    assert file_hash(SOURCE/'inspection-recovery/inspect-before-note-row-fix.py') == original_partial['code_sha256']
    assert not report['result']['source_ready_for_new_design'] and not report['result']['candidate_designed']
    for name in PROJECT:
        raw = (ROOT/name).read_bytes(); text = raw.decode('utf-8-sig'); assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'): ast.parse(text)
        target = AUDIT/'project'/name; target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    proof = {'source_ref':report['evidence_ref'],'history_ref':report['history_ref'],'closeout_recovery_ref':report['closeout_recovery_ref'],
        'member_refs_verified':len(refs),'unique_objects':len(verified),'verified_bytes':sum(verified.values()),
        'decoded_cells':total_cells,'selected_monthly_cells_verified':numeric_cells,'selected_cached_formula_cells':cached_cells,
        'all_original_trials_preserved':True,'one_plan_attempt_eight_requests_added':True,'all_criteria_exposure_history_preserved':True,
        'accounting_differences_retained':26,'regional_differences_retained':43,'regional_note_gaps_retained':3,
        'source_ready_for_new_design':False,'new_accounts':0,'temporary_cleanup':'No temporary/test directory created; all source, failure and recovery records are formal evidence.'}
    write_json(AUDIT/'readback.json',proof); bundle = s.freeze_tree(AUDIT)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items(): verify(AUDIT/name,obj)
    assert l.status() == before
    # The source already contains a complete economic-scope reflection; append only this audit reference.
    l.reflect({'trial_id':TRIAL,'observed':'Source 152 independent readback complete; 8 successful originals, 4 books / 33 sheets, 5572 accounting and 504 regional checks with 26 / 43 retained differences; no historical monthly clock admitted.',
        'explanation':report['result']['explanation'],'memory_application':report['result']['memory_application'],
        'failure_boundary':report['result']['failure_boundary'],'next_action':report['result']['next_action'],'learning_refs':[bundle,report['closeout_recovery_ref']]})
    after = l.status(); a,b = deepcopy(before['state']),deepcopy(after['state'])
    for k in ['next_reason','next_action']:a.pop(k,None);b.pop(k,None)
    for body in [a,b]:
        body['trials'][TRIAL].pop('reflection',None);body['trials'][TRIAL].pop('reflections',None)
    assert a == b
    final = {'review_ref':bundle,'source_ref':report['evidence_ref'],'history_ref':report['history_ref'],
        'closeout_recovery_ref':report['closeout_recovery_ref'],'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)}
    write_json(ROOT/REPORT,final);obj = s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256'])) == final
    print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256'],'readback':proof},ensure_ascii=False))


def post():
    s = CentralStore();l = MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);r = read_json(ROOT/REPORT)
    assert l.status()['sha256'] == r['ledger_sha256'] and not git('status','--porcelain') and git('rev-parse','HEAD^') == PARENT
    changed = git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines();assert set(changed) == set(PROJECT+[REPORT])
    m = read_json(s.resolve(r['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name) == m['project/'+name]['sha256']
    assert not POST.exists();POST.mkdir();obj = s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256'])) == r
    proof = {'git_head':git('rev-parse','HEAD'),'git_parent':PARENT,'changed_files':changed,'ledger_sha256':r['ledger_sha256'],
        'report_ref':obj,'git_clean':True,'project_hashes_match':True,'handoff':l.handoff(compact=True)}
    assert proof['handoff']['lease'] is None and not proof['handoff']['pending_trials'] and proof['handoff']['next_round'] == 214
    write_json(POST/'post-commit.json',proof);bundle = s.freeze_tree(POST)
    assert read_json(s.resolve(read_json(s.resolve(bundle['sha256']))['files']['post-commit.json']['sha256'])) == proof
    print(json.dumps({'git_head':proof['git_head'],'post_ref':bundle,'ledger_sha256':r['ledger_sha256']}))


if __name__ == '__main__':
    p = argparse.ArgumentParser();p.add_argument('action',choices=['recover','audit','post']);{'recover':recover,'audit':audit,'post':post}[p.parse_args().action]()
