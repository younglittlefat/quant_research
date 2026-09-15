"""H67: bounded fresh capacity-utilization recall after frozen A215 failure."""
from datetime import datetime, timezone
from pathlib import Path
import json
import shutil
import subprocess
import sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_dividend_history import occurrences
import aer_energy_demand_history as helper

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-history-v67'; PREP = ROOT/'artifacts/aer-history-v67-preparation'
BEFORE = '8fa67e69a1240b254baab5a14674e8bae57c6aa6c999637eef982bf92325991f'
PARENT = 'fe3459463725f2371519fb7b229959adc7042b40'
QUERIES = ['产能利用率', '产能过剩', '闲置产能', 'capacity utilization', 'capacity utilisation', '工业设备', 'capacity slack', 'pricing power']


def ref(p): return {'path': str(Path(p).resolve()), 'sha256': file_hash(p)}


def collect():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status(); h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and h['mode'] == 'broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 216
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT and not OUT.exists() and not PREP.exists()
    accepted = read_json(ROOT/'reports/aer-household-budget-review.json'); assert accepted['ledger_sha256'] == BEFORE
    assert s.get('history_review', accepted['history_review_key']) == (accepted['central_body'], accepted['history_review_revision'])
    post = read_json(s.resolve('0b1fcbefd8785b3702ef190e97d53e53fd65c08dab694972cf07e715da5fbdef'))['files']
    post = read_json(s.resolve(post['validation.json']['sha256'])); assert post['git_head'] == PARENT and post['ledger_sha256'] == BEFORE and post['git_clean']
    PREP.mkdir(); OUT.mkdir()
    write_json(PREP/'plan.json', {'queries': QUERIES, 'limit_per_query': 50, 'max_exact_documents': 100, 'max_exact_raw_bytes': 64*1024**2,
        'all_current_trials': 165, 'continuous_CLI_cap': 50, 'before_sha256': BEFORE, 'git_parent': PARENT, 'post': post,
        'previous_goal_turn': 'Progress: A215 six native accounts and 42 tables, all four power failures preserved; independent 885 NAS references, Git commit and fresh-process post accepted.',
        'prior_A215_review_ref': accepted['review_ref'], 'prior_feasibility_projection': ref(ROOT/'reports/aer-evidence-feasibility-review.md'),
        'purpose': 'Recall original capacity-utilization, idle-capacity and price-setting mechanisms before selecting any successor. Distinguish output growth, stock capacity, operating rate, pricing power and inherited memory. Option source34 already records incomplete risk-neutral surfaces and old closed definitions; no specific new option evidence supports a rerun.',
        'limits': 'No new formula, targets, accounts, provider requests or research registration. No novelty proof from absence. A215 exact sign/ratio/control/window is not reopened. Any new source needs actual complete fields, definitions, publication/version clocks and full Base dependencies before strategy design.',
        'driver_ref': ref(__file__), 'helper_ref': ref(helper.__file__), 'new_provider_requests': 0, 'new_plans': 0, 'candidate_designed': False})
    for p in [Path(__file__), Path(helper.__file__), ROOT/'tools/aer_dividend_history.py']:
        shutil.copyfile(p, PREP/p.name)
    write_json(OUT/'preparation-ref.json', s.freeze_tree(PREP)); write_json(OUT/'lane-before.json', before); write_json(OUT/'handoff-before.json', h)
    summary = []
    for i, query in enumerate(QUERIES):
        assert l.status() == before
        cmd = [sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane', 'adaptive_etf_rotation', '--query', query, '--limit', '50']
        started = datetime.now(timezone.utc).isoformat(); p = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=120)
        (OUT/f'{i:02}-stdout.txt').write_bytes(p.stdout); (OUT/f'{i:02}-stderr.txt').write_bytes(p.stderr)
        write_json(OUT/f'{i:02}-process.json', {'query': query, 'command': cmd, 'started_at': started, 'finished_at': datetime.now(timezone.utc).isoformat(), 'returncode': p.returncode})
        assert p.returncode == 0; body = json.loads(p.stdout.decode('utf-8-sig')); assert body['continuous']['ledger_sha256'] == BEFORE
        write_json(OUT/f'{i:02}-search.json', {'query': query, 'result': body})
        row = {'query': query, 'legacy_matches': len(body['legacy']['matches']), 'continuous_matches': len(body['continuous']['matches']),
            'truncated': body['legacy']['results_truncated'], 'external_scan': body['legacy']['external_scan']}
        summary.append(row); print(json.dumps({k: v for k, v in row.items() if k != 'external_scan'}, ensure_ascii=False), flush=True)
    write_json(OUT/'search-summary.json', {'queries': summary, 'central_unchanged': True, 'candidate_designed': False}); assert l.status() == before


def exact():
    helper.OUT = OUT; helper.PREP = PREP; helper.BEFORE = BEFORE; helper.PARENT = PARENT; helper.QUERIES = QUERIES
    helper.exact()
    write_json(OUT/'exact-driver.json', {'driver_ref': ref(__file__), 'helper_ref': ref(helper.__file__),
        'recorded_overrides': {'OUT': str(OUT), 'PREP': str(PREP), 'BEFORE': BEFORE, 'PARENT': PARENT, 'QUERIES': QUERIES}})


def full():
    l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status()
    assert before == read_json(OUT/'lane-before.json') and before['sha256'] == BEFORE and len(before['state']['trials']) == 165
    assert not (OUT/'full-continuous-recall.json').exists(); rows = []; summaries = []
    for query in QUERIES:
        found = []
        for tid, trial in reversed(list(before['state']['trials'].items())):
            direction = before['state']['directions'].get(trial['direction_id'], {})
            fields = {k: trial.get(k) for k in ['experiment', 'expected', 'falsifier', 'memory_application', 'outcome']}
            fields.update(trial_id=tid, direction=direction, reflection=trial.get('reflection') or {}, reflections=trial.get('reflections', []))
            if query.casefold() not in json.dumps(fields, ensure_ascii=False).casefold(): continue
            hits = occurrences(fields, query); assert hits
            rows.append({'query': query, 'trial_id': tid, 'kind': trial['kind'], 'stage': trial.get('stage'),
                'plan_hash': trial['plan_hash'], 'mechanism': direction['mechanism'], 'occurrences': hits}); found.append(tid)
        old = read_json(OUT/f'{QUERIES.index(query):02}-search.json')['result']['continuous']['matches']
        assert [x['trial_id'] for x in old] == found[:50]
        summaries.append({'query': query, 'CLI_matches': len(old), 'all_current_trial_matches': len(found), 'additional_beyond_CLI': max(0, len(found)-50)})
    write_json(OUT/'full-continuous-recall.json', {'rows': rows, 'queries': summaries, 'all_trials_scanned': 165,
        'exact_current_ledger': BEFORE, 'global_history_complete': False, 'driver_ref': ref(__file__),
        'search_implementation_ref': ref(ROOT/'src/quant_research/adapters/storage_cli.py')})
    assert l.status() == before; print(json.dumps({'queries': summaries, 'unique_trials': len({r['trial_id'] for r in rows})}, ensure_ascii=False), flush=True)


if __name__ == '__main__': {'collect': collect, 'exact': exact, 'full': full}[sys.argv[1]]()
