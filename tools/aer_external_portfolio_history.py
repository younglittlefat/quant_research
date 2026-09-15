"""Recall exact external-flow and balance-sheet mechanisms after Source158."""
from datetime import datetime, timezone
from pathlib import Path
import json, shutil, subprocess, sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
import aer_energy_demand_history as helper

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-history-v64'
PREP = ROOT/'artifacts/aer-history-v64-preparation'
BEFORE = '472a242ac5759999935a17576acae8b8ea16d30c6de32834d399639d7fe0bb50'
PARENT = 'e109a172a04069394bfe624fd8e62390362040c8'
QUERIES = ['证券投资', '债务证券', '直接投资', '净对外资产', '外债', '储备充足',
           '资本流动', '外部融资', '经常账户', 'portfolio flow', 'external balance sheet', 'sudden stop']


def ref(p): return {'path': str(p), 'sha256': file_hash(p)}


def collect():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and h['mode'] == 'broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT
    report = read_json(ROOT/'reports/aer-external-input-review.json'); assert report['ledger_sha256'] == BEFORE
    post_manifest = read_json(s.resolve('5e143b63a89a2a8e98bf43e79e1d1ad45fe5409805e82a2c99fc09e0fc7bc261'))['files']
    post = read_json(s.resolve(post_manifest['post-commit.json']['sha256']))
    assert post['git_head'] == PARENT and post['ledger_sha256'] == BEFORE and post['git_clean']
    trial = before['state']['trials']['AER-EXTERNAL-INPUT-SOURCE-158']; source = trial['outcome']
    assert trial['status'] == 'completed' and source['finding']['source_ready_for_development'] and not source['finding']['strict_historical_PIT_qualified']
    assert not OUT.exists() and not PREP.exists(); PREP.mkdir(); OUT.mkdir()
    write_json(PREP/'plan.json', {'queries': QUERIES, 'limit_per_query': 50, 'max_exact_documents': 100,
        'max_exact_raw_bytes': 64*1024**2, 'before_sha256': BEFORE, 'git_parent': PARENT,
        'source158_ref': source['evidence_refs'][0], 'source158_qualification': source['finding'], 'source158_review_ref': report['review_ref'],
        'source158_post': post,
        'purpose': 'Reopen exact external financial transactions, portfolio demand, external funding vulnerability and reserve-buffer mechanisms supported by latest-quarter original BOP/IIP fields before selecting any A214 hypothesis.',
        'limits': 'Latest84 stable-label original USD fields are conditionally computable on the full real Base. Six renamed debt rows, lag/difference/longer history and strict first vintage remain unqualified. Primary income is not investment income; positions are not transactions; gross portfolio liability flows do not identify equity/bond split, currency or domestic sector. No geographic/sign/window retuning of R08/A203, no economic formula/targets/returns at recall.',
        'previous_goal_turn': 'Progress: Source158 actual44carrier/1222day full input preparation,1890 originalUSD/109980 daily raw values and102648 stable-label-scope values passed;1477NASrefs and fresh-process post accepted, Gite109a17. Both audit engineering failures archived. No live process; no qualified replacement.',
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
