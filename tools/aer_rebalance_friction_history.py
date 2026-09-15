"""Fresh transaction-cost/no-trade-region recall, without a new trading rule."""
from datetime import datetime, timezone
from pathlib import Path
import json
import shutil
import subprocess
import sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
import aer_energy_demand_history as helper

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-history-v59'
PREP = ROOT/'artifacts/aer-history-v59-preparation'
BEFORE = '03d4f884404e50902512ea3cf6c8bcf33aef928a8bd0b12e478fbee2593e22db'
PARENT = 'd661bd639c05e6524569342734b25daccc1e6a57'
QUERIES = ['最低佣金', '无交易区间', 'no-trade', 'no trade', '再平衡带', '交易成本', '换手缓冲', 'rebalance band']


def ref(p): return {'path': str(p), 'sha256': file_hash(p)}


def collect():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT
    assert not OUT.exists() and not PREP.exists()
    prior = read_json(ROOT/'reports/aer-household-mix-review.json'); assert prior['ledger_sha256'] == BEFORE
    PREP.mkdir(); OUT.mkdir()
    write_json(PREP/'plan.json', {'queries': QUERIES, 'limit_per_query': 50, 'max_exact_documents': 100,
        'max_exact_raw_bytes': 64*1024**2, 'before_sha256': BEFORE, 'git_parent': PARENT,
        'prior_A213_ref': prior['source_ref'], 'prior_A213_review_ref': prior['review_ref'],
        'market_source150_ref': before['state']['trials']['AER-CREDIT-TAIL-SOURCE-150']['outcome']['evidence_refs'][0],
        'purpose': 'Determine exact prior friction,commission,rebalance buffer and no-trade-region mechanisms before considering a different economic proposition. No A214 formula, targets, candidate accounts or source requests.',
        'limits': 'Existing dailyquotes/actualBase accounts do not automatically qualify any additional forecast,spreads,minute prices or shadow execution state. Prior I85liquidityskip and all execution/calendars must be recalled before novelty claims; no transaction-cost assumption changes.',
        'previous_goal_turn': 'Progress: A213sixaccounts/42tables andallfourpowerfailures completed,history58/807NASreadbacks,Gitd661bd6 andfreshprocesspost accepted. No live execution.',
        'driver_ref': ref(__file__), 'helper_ref': ref(helper.__file__)})
    for p in [Path(__file__), Path(helper.__file__), ROOT/'tools/aer_dividend_history.py']: shutil.copyfile(p, PREP/p.name)
    write_json(OUT/'preparation-ref.json', s.freeze_tree(PREP)); write_json(OUT/'lane-before.json', before); write_json(OUT/'handoff-before.json', h)
    rows = []
    for i, query in enumerate(QUERIES):
        assert l.status() == before
        cmd = [sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane', 'adaptive_etf_rotation', '--query', query, '--limit', '50']
        start = datetime.now(timezone.utc).isoformat(); p = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=120)
        (OUT/f'{i:02}-stdout.txt').write_bytes(p.stdout); (OUT/f'{i:02}-stderr.txt').write_bytes(p.stderr)
        write_json(OUT/f'{i:02}-process.json', {'query': query, 'command': cmd, 'started_at': start,
            'finished_at': datetime.now(timezone.utc).isoformat(), 'returncode': p.returncode})
        assert p.returncode == 0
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
