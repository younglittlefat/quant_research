"""Fresh household borrowing recall after A212; no new economic formula."""
from datetime import datetime, timezone
from pathlib import Path
import json
import shutil
import subprocess
import sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
import aer_energy_demand_history as exact_helper

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-history-v57'
PREP = ROOT/'artifacts/aer-history-v57-preparation'
BEFORE = '9fad65c2d2447f2f54b1708264383ab5b0dee67bd12a36c61d9971e79fabd019'
PARENT = '6e2dc33c58986a5ced0d3d7cd8f419fd05f9b893'
QUERIES = ['居民信贷', '住户贷款', 'household credit', 'household_total', 'consumer credit',
           '按揭贷款', 'household borrowing', 'mortgage lending', '消费信贷', '住户部门']


def ref(p): return {'path': str(p), 'sha256': file_hash(p)}


def collect():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 213
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT
    assert not OUT.exists() and not PREP.exists()
    oldsource = before['state']['trials']['AER-CREDIT-COMMON-SOURCE-48']
    assert oldsource['outcome']['finding']['source_ready_for_development']
    assert oldsource['outcome']['finding']['source_qualified_fields'] == ['household_total', 'corporate_total', 'corporate_short', 'corporate_long', 'corporate_bills', 'nonbank']
    previous = read_json(ROOT/'reports/aer-hydro-thermal-review.json'); assert previous['ledger_sha256'] == BEFORE
    PREP.mkdir(); OUT.mkdir()
    write_json(PREP/'plan.json', {'queries': QUERIES, 'limit_per_query': 50, 'max_exact_documents': 100,
        'max_exact_raw_bytes': 64*1024**2, 'before_sha256': BEFORE, 'git_parent': PARENT,
        'prior_A212_review_ref': previous['review_ref'], 'source48_ref': oldsource['outcome']['evidence_refs'][0],
        'source48_qualification': oldsource['outcome']['finding'],
        'prior_A201_ref': before['state']['trials']['AER-CREDIT-INVESTMENT-DEVELOPMENT-49']['outcome']['evidence_refs'][0],
        'market148_ref': before['state']['trials']['AER-POWER-MARKET-PREFLIGHT-148']['outcome']['evidence_refs'][0],
        'purpose': 'Determine whether already admitted household-total loan release changes support a materially different economic question after exact old household/consumer/mortgage contract recall. No formula, targets or returns.',
        'limits': 'Source48six common fields only; missing household maturity/purpose remains unqualified, householdtotal is not mortgage or consumption loans.37YTD differences may incorporate release revisions. Full actual1222day input preparation for any selected question remains required before economic design. Keyword absence is not global novelty.',
        'previous_goal_turn': 'Progress: source148 full565market/power qualification and A212 fixed hydro-deleted-control13/6 activity stop completed, NAS/Git/freshprocess accepted. No qualified replacement and no live process.',
        'driver_ref': ref(__file__), 'exact_helper_ref': ref(exact_helper.__file__)})
    for p in [Path(__file__), Path(exact_helper.__file__), ROOT/'tools/aer_dividend_history.py']:
        shutil.copyfile(p, PREP/p.name)
    write_json(OUT/'preparation-ref.json', s.freeze_tree(PREP))
    write_json(OUT/'lane-before.json', before); write_json(OUT/'handoff-before.json', h)
    summary = []
    for i, query in enumerate(QUERIES):
        assert l.status() == before
        cmd = [sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane', 'adaptive_etf_rotation', '--query', query, '--limit', '50']
        start = datetime.now(timezone.utc).isoformat(); result = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=120)
        (OUT/f'{i:02}-stdout.txt').write_bytes(result.stdout); (OUT/f'{i:02}-stderr.txt').write_bytes(result.stderr)
        write_json(OUT/f'{i:02}-process.json', {'query': query, 'command': cmd, 'started_at': start,
            'finished_at': datetime.now(timezone.utc).isoformat(), 'returncode': result.returncode})
        assert result.returncode == 0
        body = json.loads(result.stdout.decode('utf-8-sig')); assert body['continuous']['ledger_sha256'] == BEFORE
        write_json(OUT/f'{i:02}-search.json', {'query': query, 'result': body})
        row = {'query': query, 'legacy_matches': len(body['legacy']['matches']), 'continuous_matches': len(body['continuous']['matches']),
            'truncated': body['legacy']['results_truncated'], 'external_scan': body['legacy']['external_scan']}
        summary.append(row); print(json.dumps({k: v for k, v in row.items() if k != 'external_scan'}, ensure_ascii=False), flush=True)
    assert l.status() == before
    write_json(OUT/'search-summary.json', {'queries': summary, 'central_unchanged': True, 'candidate_designed': False})


def exact():
    exact_helper.OUT = OUT; exact_helper.PREP = PREP; exact_helper.BEFORE = BEFORE; exact_helper.PARENT = PARENT; exact_helper.QUERIES = QUERIES
    exact_helper.exact()
    write_json(OUT/'exact-driver.json', {'driver_ref': ref(__file__), 'helper_ref': ref(exact_helper.__file__),
        'recorded_overrides': {'OUT': str(OUT), 'PREP': str(PREP), 'BEFORE': BEFORE, 'PARENT': PARENT, 'QUERIES': QUERIES}})


def broad():
    global OUT, PREP, QUERIES
    OUT = ROOT/'artifacts/aer-history-v57/broad-aliases'
    PREP = ROOT/'artifacts/aer-household-broad-history-preparation-v1'
    QUERIES = ['household', 'mortgage', '住房', '消费贷款', '信用扩张']
    collect(); exact()
    write_json(OUT/'broad-driver.json', {'driver_ref': ref(__file__), 'purpose': 'Expand exact household phrases to broader aliases before drawing mechanism exclusions.',
        'recorded_overrides': {'OUT': str(OUT), 'PREP': str(PREP), 'BEFORE': BEFORE, 'PARENT': PARENT, 'QUERIES': QUERIES}})


if __name__ == '__main__': {'collect': collect, 'exact': exact, 'broad': broad}[sys.argv[1]]()
