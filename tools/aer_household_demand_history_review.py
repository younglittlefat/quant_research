"""NAS and live-MySQL acceptance of H65; no research trial or budget reset."""
from copy import deepcopy
from pathlib import Path
import ast, json, subprocess, sys
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import EvidenceError
from aer_dividend_history import occurrences
from aer_household_demand_history import ROOT, OUT as HISTORY, PREP, BEFORE, PARENT
from aer_household_demand_history_application import NEXT, URLS

OUT = ROOT/'artifacts/aer-household-demand-review-v1'
POST = ROOT/'artifacts/aer-household-demand-post-v1'
KEY = 'adaptive_etf_rotation/household-demand-history-v65'
REPORT = 'reports/aer-household-demand-review.json'
PROJECT = ['tools/aer_household_demand_history.py', 'tools/aer_household_demand_history_supplement.py',
    'tools/aer_household_demand_history_application.py', 'tools/aer_household_demand_history_review.py',
    'reports/aer-household-demand-review.md', 'docs/agent-handoff.md', 'docs/development-plan.md']


def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(HISTORY/'lane-before.json'); assert before['sha256'] == BEFORE and l.status() == before and git('rev-parse', 'HEAD') == PARENT
    assert not OUT.exists(); verified = {}; references = []
    def check(path, obj):
        assert file_hash(path) == obj['sha256']
        if 'byte_size' in obj: assert path.stat().st_size == obj['byte_size']
        if obj['sha256'] not in verified:
            assert s.resolve(obj['sha256']).read_bytes() == path.read_bytes(); verified[obj['sha256']] = path.stat().st_size
        references.append(obj['sha256'])
    def bundle(obj, folder):
        files = read_json(s.resolve(obj['sha256']))['files']
        for name, member in files.items(): check(folder/name, member)
        return files
    history_ref = {'path': str(HISTORY/'artifact_bundle.json'), 'sha256': file_hash(HISTORY/'artifact_bundle.json')}
    members = bundle(history_ref, HISTORY)
    for name in ['preparation-ref.json', 'supplement-preparation-ref.json']:
        obj = read_json(HISTORY/name); bundle(obj, Path(obj['path']).parent)
    assert file_hash(ROOT/'tools/aer_household_demand_history.py') == read_json(PREP/'plan.json')['driver_ref']['sha256']
    assert file_hash(ROOT/'tools/aer_household_demand_history_supplement.py') == read_json(ROOT/'artifacts/aer-history-v65-supplement-preparation/plan.json')['driver_ref']['sha256']
    assert file_hash(ROOT/'tools/aer_household_demand_history_application.py') == file_hash(HISTORY/'application-driver.py')
    app = read_json(HISTORY/'history-application.json'); assert app['ledger_sha256_before'] == BEFORE and app['next_action'] == NEXT
    assert not app['source_ready_for_development'] and not app['A215_selected'] and not app['candidate_designed']
    assert app['new_plans'] == app['new_attempts'] == app['new_formal_source_GETs'] == app['new_accounts'] == 0
    trials = set(); pair_count = 0
    for i in range(12):
        data = read_json(HISTORY/f'{i:02}-search.json'); r = data['result']; process = read_json(HISTORY/f'{i:02}-process.json')
        assert process['returncode'] == 0 and data['query'] == process['query']
        assert json.loads((HISTORY/f'{i:02}-stdout.txt').read_text(encoding='utf-8-sig')) == r
        assert r['continuous']['ledger_sha256'] == BEFORE and not r['legacy']['results_truncated'] and len(r['legacy']['external_scan']['skipped_documents']) == 10
        for hit in r['continuous']['matches']:
            assert before['state']['trials'][hit['trial_id']]['plan_hash'] == hit['plan_hash']; trials.add(hit['trial_id']); pair_count += 1
    assert len(trials) == app['continuous_trials'] == 36 and pair_count == app['continuous_trial_query_matches'] == 56
    exact = read_json(HISTORY/'exact-review.json'); assert exact['exact_documents'] == 3 and exact['raw_verified'] == 0
    hashes = set()
    with s.connection() as connection, connection.cursor() as cursor:
        for item in exact['documents']:
            metadata = read_json(HISTORY/f"exact-{item['index']:03}-metadata.json")
            cursor.execute('SELECT content_json,content_text,object_uri,sha256 FROM research_artifact_document WHERE run_id=%s AND logical_name=%s', (item['run_id'], item['logical_name']))
            row = cursor.fetchone(); assert row and row[3] == item['sha256'] == metadata['sha256'] and row[2] == metadata['object_uri']
            assert (json.loads(row[0]) if row[0] else row[1]) == metadata['body']
            assert item['raw_gap'] and item['body_available']; hashes.add(item['sha256'])
        connection.rollback()
    assert len(hashes) == 2
    for sha in hashes:
        try: s.resolve(sha)
        except EvidenceError as exc: assert 'object is not registered' in str(exc)
        else: raise AssertionError('Old original registration changed; history needs updated gap assessment')
    context = read_json(HISTORY/'full-trial-occurrence-review.json')['rows']; classified = read_json(HISTORY/'continuous-classification.json')['rows']; recomputed = []
    for record in context:
        trial = before['state']['trials'][record['trial_id']]; direction = before['state']['directions'][trial['direction_id']]
        for query, old_hits in record['hits'].items():
            hits = occurrences({'trial': trial, 'direction': direction}, query); assert hits == old_hits and all(h['path'].endswith('.memory_application') for h in hits)
            recomputed.append({'trial_id': record['trial_id'], 'query': query, 'occurrences': len(hits), 'classification': 'historical_memory_application_only'})
    assert classified == recomputed
    copy = read_json(HISTORY/'source-recall/copy-receipt.json'); assert copy['members'] == app['source_recall_members'] == 17
    for row in copy['rows']:
        parent = read_json(s.resolve(row['source_bundle']['sha256']))['files']; assert parent[row['member']] == row['ref']
        check(HISTORY/row['destination'], row['ref'])
    assert sum(row['ref']['byte_size'] for row in copy['rows']) == copy['bytes'] == app['source_recall_bytes'] == 464259
    for key, inventory in read_json(HISTORY/'source-recall/panel-inventory.json')['panels'].items():
        frame = pd.read_parquet(HISTORY/'source-recall'/key/inventory['member'])
        assert frame.columns.tolist() == inventory['columns'] and len(frame) == inventory['rows']
    old = read_json(HISTORY/'legacy-classification.json'); assert old['H02'] == read_json(HISTORY/'exact-000-metadata.json')['body']['items'][1]
    assert not old['retail_is_household_demand_strategy'] and old['retail_item'] == 'P0-03-GAP'
    a200 = read_json(HISTORY/'source-recall/A200/result.json'); a213 = read_json(HISTORY/'source-recall/A213/result.json'); a214 = read_json(HISTORY/'source-recall/A214/result.json')
    assert a200['development_accounts'] == 0 and a200['target_activity']['deployed']['interventions'] == 4 and a200['target_activity']['raw_delivery']['interventions'] == 2
    assert a213['development_accounts'] == 6 and len(a213['gates']) == 4 and all(not g['checks']['development_power'] for g in a213['gates'].values())
    assert a214['development_accounts'] == 0 and not a214['gates'] and a214['candidate_full_return'] is None and a214['target_activity']['fixed_bank']['interventions'] == 10
    for key, trialid in [('A200','AER-SUPPLIER-DELIVERY-DEVELOPMENT-46'), ('A213','AER-HOUSEHOLD-MIX-DEVELOPMENT-151'), ('A214','AER-EXTERNAL-BUFFER-DEVELOPMENT-159')]:
        if key == 'A200': experiment = read_json(HISTORY/'source-recall/A200/design.json')['plan']['experiment']
        else: experiment = read_json(HISTORY/'source-recall'/key/'experiment.json')
        assert experiment == before['state']['trials'][trialid]['experiment']
    web = read_json(HISTORY/'web-discovery.json'); assert web['observed_urls_for_source_only_followup'] == URLS and len(web['search_queries']) == 4
    searchtext = (HISTORY/'web-discovery-output.txt').read_text(encoding='utf-8')+(HISTORY/'web-discovery-tail-output.txt').read_text(encoding='utf-8')
    for row in URLS: assert row['url'] in searchtext
    assert '季度收支数据中未包括居民自产自用部分' in searchtext and not web['source_ready_for_development']
    assert read_json(HISTORY/'connection-revalidation.json')['ledger_sha256'] == BEFORE and read_json(HISTORY/'connection-revalidation.json')['live_mysql_reconnected']
    assert read_json(HISTORY/'exact-connection-failure.json')['process_state'] == 'terminal_exit_1'
    for failure, code in [('source-schema-inspection-failure.json','application-before-source-schema-fix.py'),
            ('continuous-classification-inspection-failure.json','application-before-hit-classification-fix.py')]:
        assert read_json(HISTORY/failure)['code_sha256'] == file_hash(HISTORY/code)
    assert read_json(HISTORY/'manual-inspection-failure.json')['returncode'] == 1 and len(app['failures_preserved']) == 4
    for name in PROJECT:
        text = (ROOT/name).read_bytes().decode('utf-8-sig'); assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'): ast.parse(text)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    OUT.mkdir()
    for name in PROJECT:
        path = OUT/'project'/name; path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes((ROOT/name).read_bytes())
    body = {**app, 'category':'administrative_history_review','git_parent':PARENT,'history_ref':history_ref,
        'history_members':len(members),'readback_references':len(references),'readback_unique_objects':len(verified),'readback_bytes':sum(verified.values())}
    write_json(OUT/'review.json',body); review_ref=s.freeze_tree(OUT); bundle(review_ref,OUT); body['review_bundle']=review_ref
    assert l.status()==before
    revision=s.seed('history_review',KEY,body); assert s.get('history_review',KEY)==(body,revision)
    l.decide({'mode':'broad_search','reason':body['finding'],'next_action':NEXT,
        'history_review':{'kind':'history_review','key':KEY,'revision':revision},'evidence_refs':[review_ref,history_ref]})
    after=l.status(); a,b=deepcopy(before['state']),deepcopy(after['state'])
    for key in ['mode','next_reason','next_action','resume_condition','notifications']: a.pop(key,None); b.pop(key,None)
    assert a==b
    h=l.handoff(compact=True); assert h['next_round']==215 and h['lease'] is None and not h['pending_trials'] and h['new_trials']==159
    assert h['plan_allocation']=={'engineering':135,'research':24}
    report={'schema':1,'central_body':body,'history_review_revision':revision,'ledger_sha256':after['sha256'],
        'prior_trials_budgets_exposures_confirmations_unchanged':True,'budget_remaining':h['budget_remaining']}
    write_json(ROOT/REPORT,report); obj=s.stage_object(ROOT/REPORT); obj['sources']=['quant-research:'+REPORT]; s.register_objects([obj]); assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'history_ref':history_ref,'review_ref':review_ref,'ledger_sha256':after['sha256'],
        'readback_references':body['readback_references'],'readback_unique_objects':body['readback_unique_objects'],'readback_bytes':body['readback_bytes'],'budget_remaining':h['budget_remaining']}),flush=True)


def post():
    s=CentralStore(); l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); report=read_json(ROOT/REPORT); body=report['central_body']
    assert s.get('history_review',KEY)==(body,report['history_review_revision']) and l.status()['sha256']==report['ledger_sha256']
    assert not git('status','--porcelain') and git('rev-parse','HEAD^')==PARENT
    changed=git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines(); assert set(changed)==set(PROJECT+[REPORT])
    manifest=read_json(s.resolve(body['review_bundle']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    h=l.handoff(compact=True); assert h['next_round']==215 and h['lease'] is None and not h['pending_trials'] and not h['deployment_allowed']
    assert not POST.exists(); POST.mkdir(); obj=s.stage_object(ROOT/REPORT); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256']))==report
    proof={'git_head':git('rev-parse','HEAD'),'git_parent':PARENT,'changed_files':changed,'ledger_sha256':report['ledger_sha256'],
        'report_object':obj,'handoff':h,'project_hashes_match':True,'git_clean':True}
    write_json(POST/'post-commit.json',proof); bundle=s.freeze_tree(POST)
    assert read_json(s.resolve(read_json(s.resolve(bundle['sha256']))['files']['post-commit.json']['sha256']))==proof
    print(json.dumps({'git_head':proof['git_head'],'post_ref':bundle,'ledger_sha256':report['ledger_sha256']}))


if __name__=='__main__': {'audit':audit,'post':post}[sys.argv[1]]()
