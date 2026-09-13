"""Fresh mechanism recall after source148 actual market/power preparation."""
from datetime import datetime, timezone
from pathlib import Path
import json
import shutil
import subprocess
import sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_power_market_preflight import ROOT, PARENT, TRIAL, ref
import aer_energy_demand_history as exact_helper

OUT = ROOT/'artifacts/aer-history-v56'
PREP = ROOT/'artifacts/aer-history-v56-preparation'
QUERIES = ['水火替代', '水电', '火电', '来水', '降水', '水库', '干旱', 'hydropower',
           'hydro thermal', 'rainfall', 'reservoir', 'drought', '煤电', 'thermal generation']


def collect():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True)
    report = read_json(ROOT/'reports/aer-power-market-preflight.json')
    assert before['sha256'] == report['handoff']['ledger_sha256'] and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 212
    assert before['state']['trials'][TRIAL]['outcome']['finding']['actual_provider_prepare_completed']
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT
    assert not OUT.exists() and not PREP.exists()
    assert read_json(s.resolve(report['evidence_ref']['sha256']))['files']
    PREP.mkdir(); OUT.mkdir()
    write_json(PREP/'plan.json', {'queries': QUERIES, 'limit_per_query': 50, 'max_exact_documents': 100,
        'max_exact_raw_bytes': 64*1024**2, 'before_sha256': before['sha256'], 'git_parent': PARENT,
        'source148_ref': report['evidence_ref'], 'source147_ref': read_json(ROOT/'reports/aer-power-products-source.json')['evidence_ref'],
        'history55_ref': ref(ROOT/'artifacts/aer-history-v55/artifact_bundle.json'),
        'purpose': 'Fresh exact hydro/thermal generation substitution and weather/water alias recall after all565market/1222actual provider inputs are prepared; no economic formula or returns.',
        'limits': 'Lexical absence is not global novelty; actual thermal generation is not pure coal burn and hydropower comparable growth is not measured inflow or causal weather. Preserve425current-version gaps, prior source failures, I167/I158/I194/A200/A211 exact exclusions and exposed history.',
        'driver_ref': ref(__file__), 'exact_helper_ref': ref(exact_helper.__file__)})
    for p in [Path(__file__), Path(exact_helper.__file__), ROOT/'tools/aer_dividend_history.py']:
        shutil.copyfile(p, PREP/p.name)
    write_json(OUT/'preparation-ref.json', s.freeze_tree(PREP))
    write_json(OUT/'lane-before.json', before); write_json(OUT/'handoff-before.json', h)
    summary = []
    for i, query in enumerate(QUERIES):
        assert l.status() == before
        cmd = [sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane', 'adaptive_etf_rotation', '--query', query, '--limit', '50']
        started = datetime.now(timezone.utc).isoformat()
        result = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=120)
        (OUT/f'{i:02}-stdout.txt').write_bytes(result.stdout); (OUT/f'{i:02}-stderr.txt').write_bytes(result.stderr)
        write_json(OUT/f'{i:02}-process.json', {'query': query, 'command': cmd, 'started_at': started,
            'finished_at': datetime.now(timezone.utc).isoformat(), 'returncode': result.returncode})
        assert result.returncode == 0
        data = json.loads(result.stdout.decode('utf-8-sig')); assert data['continuous']['ledger_sha256'] == before['sha256']
        write_json(OUT/f'{i:02}-search.json', {'query': query, 'result': data})
        row = {'query': query, 'legacy_matches': len(data['legacy']['matches']), 'continuous_matches': len(data['continuous']['matches']),
               'truncated': data['legacy']['results_truncated'], 'external_scan': data['legacy']['external_scan']}
        summary.append(row); print(json.dumps({k: v for k, v in row.items() if k != 'external_scan'}, ensure_ascii=False), flush=True)
    assert l.status() == before
    write_json(OUT/'search-summary.json', {'queries': summary, 'central_unchanged': True, 'candidate_designed': False})


def exact():
    exact_helper.OUT = OUT; exact_helper.PREP = PREP
    exact_helper.BEFORE = read_json(OUT/'lane-before.json')['sha256']; exact_helper.PARENT = PARENT
    exact_helper.QUERIES = QUERIES
    exact_helper.exact()
    write_json(OUT/'exact-driver.json', {'driver_ref': ref(__file__), 'helper_ref': ref(exact_helper.__file__),
        'recorded_overrides': {'OUT': str(OUT), 'PREP': str(PREP), 'BEFORE': exact_helper.BEFORE, 'PARENT': PARENT, 'QUERIES': QUERIES}})


if __name__ == '__main__':
    {'collect': collect, 'exact': exact}[sys.argv[1]]()
