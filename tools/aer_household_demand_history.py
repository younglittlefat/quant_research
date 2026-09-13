"""Fresh real household-demand and production-cost recall after A214."""
from datetime import datetime, timezone
from pathlib import Path
import json, shutil, subprocess, sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
import aer_energy_demand_history as helper

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-history-v65'
PREP = ROOT/'artifacts/aer-history-v65-preparation'
BEFORE = '2ff57d96112fe1250ec9d2059506a061bbadcecfc172e3e6ae4e36d2dfbde13a'
PARENT = '4470e7b57ac5df6e152b29d7a83bb97f652372cd'
QUERIES = ['居民收入', '消费支出', '消费倾向', '服务消费', '产能利用率', '工业利润', '贸易条件', '进口成本']


def ref(p): return {'path': str(p), 'sha256': file_hash(p)}


def collect():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and h['mode'] == 'broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 215
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT
    report = read_json(ROOT/'reports/aer-external-buffer-review.json'); assert report['ledger_sha256'] == BEFORE
    assert s.get('history_review', report['history_review_key']) == (report['central_body'], report['history_review_revision'])
    post_manifest = read_json(s.resolve('eb9dee2104d80a2668bc350cd58b70778548247ce789138e9f13d27813c636fb'))['files']
    post = read_json(s.resolve(post_manifest['validation.json']['sha256']))
    assert post['git_head'] == PARENT and post['ledger_sha256'] == BEFORE and post['git_clean']
    trial = before['state']['trials']['AER-EXTERNAL-BUFFER-DEVELOPMENT-159']
    assert trial['status'] == 'completed' and trial['outcome']['finding']['stop_stage'] == 'target_activity'
    assert trial['outcome']['finding']['development_accounts'] == 0
    assert not OUT.exists() and not PREP.exists(); PREP.mkdir(); OUT.mkdir()
    write_json(PREP/'plan.json', {'queries': QUERIES, 'limit_per_query': 50, 'max_exact_documents': 100,
        'max_exact_raw_bytes': 64*1024**2, 'before_sha256': BEFORE, 'git_parent': PARENT,
        'A214_ref': trial['outcome']['evidence_refs'][0], 'A214_review_ref': report['review_ref'], 'A214_post': post,
        'purpose': 'Bounded fresh recall of real household income/consumption, capacity/profit and import-cost mechanisms before any A215 direction or formula. Reopen exact old definitions and distinguish economic tests from source inventory and inherited prose; use findings to choose one justified next source inquiry.',
        'limits': 'No assumption that these source fields are currently qualified. Latest external deposit stocks are not household income or industrial cost. Do not retune A214 sign/ratio/control/frequency to force activity, or relabel household loan composition A213 as observed household spending. Search absence cannot prove global novelty. Data, formula, control, vintage, source timing and actual full Base must be qualified before candidate development.',
        'previous_goal_turn': 'Progress: A214 frozen real-data target test stopped at fixed-control10/12activity;0accounts/returns/power. Independent1024NASreferences,53592targetcells and26796Basecells verified, central reflection and4470e7b commit/freshprocess post accepted. No liveprocess or qualified replacement.',
        'driver_ref': ref(__file__), 'helper_ref': ref(helper.__file__), 'new_provider_requests': 0, 'candidate_designed': False})
    for p in [Path(__file__), Path(helper.__file__), ROOT/'tools/aer_dividend_history.py']: shutil.copyfile(p, PREP/p.name)
    write_json(OUT/'preparation-ref.json', s.freeze_tree(PREP)); write_json(OUT/'lane-before.json', before); write_json(OUT/'handoff-before.json', h)
    rows = []
    for i, query in enumerate(QUERIES):
        assert l.status() == before
        cmd = [sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane', 'adaptive_etf_rotation', '--query', query, '--limit', '50']
        start = datetime.now(timezone.utc).isoformat(); p = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=120)
        (OUT/f'{i:02}-stdout.txt').write_bytes(p.stdout); (OUT/f'{i:02}-stderr.txt').write_bytes(p.stderr)
        write_json(OUT/f'{i:02}-process.json', {'query': query, 'command': cmd, 'started_at': start,
            'finished_at': datetime.now(timezone.utc).isoformat(), 'returncode': p.returncode}); assert p.returncode == 0
        body = json.loads(p.stdout.decode('utf-8-sig')); assert body['continuous']['ledger_sha256'] == BEFORE
        write_json(OUT/f'{i:02}-search.json', {'query': query, 'result': body})
        row = {'query': query, 'legacy_matches': len(body['legacy']['matches']), 'continuous_matches': len(body['continuous']['matches']),
            'truncated': body['legacy']['results_truncated'], 'external_scan': body['legacy']['external_scan']}
        rows.append(row); print(json.dumps({k: v for k, v in row.items() if k != 'external_scan'}, ensure_ascii=False), flush=True)
    write_json(OUT/'search-summary.json', {'queries': rows, 'central_unchanged': True, 'candidate_designed': False}); assert l.status() == before


def exact():
    helper.OUT = OUT; helper.PREP = PREP; helper.BEFORE = BEFORE; helper.PARENT = PARENT; helper.QUERIES = QUERIES
    helper.exact()
    write_json(OUT/'exact-driver.json', {'driver_ref': ref(__file__), 'helper_ref': ref(helper.__file__),
        'recorded_overrides': {'OUT': str(OUT), 'PREP': str(PREP), 'BEFORE': BEFORE, 'PARENT': PARENT, 'QUERIES': QUERIES}})


if __name__ == '__main__': {'collect': collect, 'exact': exact}[sys.argv[1]]()
