"""Close bounded income, retail, confidence and savings alias gaps."""
from datetime import datetime, timezone
from pathlib import Path
import json, shutil, subprocess, sys
from aer_household_demand_history import ROOT, OUT, BEFORE, QUERIES as PRIMARY, ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

QUERIES = ['可支配收入', '零售', '消费者信心', '居民储蓄']
PREP = ROOT/'artifacts/aer-history-v65-supplement-preparation'


def main():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(OUT/'lane-before.json'); assert l.status() == before and before['sha256'] == BEFORE
    primary = read_json(OUT/'search-summary.json')['queries']; assert [r['query'] for r in primary] == PRIMARY
    assert all(r['legacy_matches'] == r['continuous_matches'] == 0 for r in primary[:4])
    assert not PREP.exists() and not (OUT/'exact-review.json').exists(); PREP.mkdir()
    write_json(PREP/'plan.json', {'queries': QUERIES, 'limit_per_query': 50, 'max_total_exact_documents': 100,
        'before_sha256': BEFORE, 'driver_ref': ref(__file__), 'new_provider_requests': 0,
        'reason': 'First four bounded household demand phrases have no hits. Check disposable-income, retail, consumer-confidence and household-saving aliases before judging economic history or requesting a new source. Existing H60 PPI/industrial-profit failures remain relevant to other primary hits.',
        'limits': 'Add bounded aliases only; no candidate formula/targets/returns or global absence inference. Retail sales, household survey consumption, household credit and saving are different observations. Preserve truncation and raw-original gaps.'})
    shutil.copyfile(__file__, PREP/Path(__file__).name); write_json(OUT/'supplement-preparation-ref.json', s.freeze_tree(PREP))
    rows = []
    for i, query in enumerate(QUERIES, start=len(PRIMARY)):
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
    write_json(OUT/'supplement-search-summary.json', {'queries': rows, 'central_unchanged': True, 'candidate_designed': False}); assert l.status() == before


if __name__ == '__main__': main()
