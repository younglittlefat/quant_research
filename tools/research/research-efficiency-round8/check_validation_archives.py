"""Preserve exact representative receipts after Round8 worktree retirement."""
from pathlib import Path
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.session import reference
from quant_research.core.experiment import EvidenceError

ROOT = Path(__file__).resolve().parents[3]
LANES = [('aer', 'adaptive_etf_rotation'), ('trend', 'trend_following'),
         ('fire', 'bank_fire_cashflow'), ('emn', 'equity_market_neutral'),
         ('fsta', 'financial_sector_tactical_allocation')]
store = CentralStore()
rows = []

for short, lane in LANES:
    body, revision = store.latest_completed_session(lane)
    original = Path('D:/git/quant-research-r8-'+short)
    preserved = Path('D:/quant-research-cleanup/20260921/round8')/original.name
    checks = []
    def exact(ref):
        repaired = False
        try:
            source = store.resolve(ref['sha256'])
        except EvidenceError as exc:
            source = Path(ref['path'])
            if not source.is_file():
                assert source.is_relative_to(original), 'unknown missing source; do not invent bytes'
                source = preserved/source.relative_to(original)
            assert file_hash(source) == ref['sha256']
            store.archive_evidence([reference(source)], ROOT)
            source = store.resolve(ref['sha256'])
            repaired = True
        assert file_hash(source) == ref['sha256']
        checks.append({'ref': ref, 'missing_CAS_before': repaired, 'exact_original_NAS_readback': True})
        return source
    representative = read_json(exact(body['validation_ref']))
    for step in representative['steps'].values():
        for ref in step['evidence_refs']:
            exact(ref)
    rows.append({'lane': lane, 'run_id': body['run_id'], 'checks': checks,
                 'historical_flow_preserved': True, 'economic_accounts_rerun': 0})
receipt = ROOT/'reports/research-efficiency-round8/receipts/representative-archive-audit.json'
assert not receipt.exists()
write_json(receipt, {'lanes': rows, 'status': 'passed',
                     'scope': 'Original representative receipt and all seven step references; exact byte recovery only.'})
store.archive_evidence([reference(receipt)], ROOT)
print([(r['lane'], len(r['checks']), sum(c['missing_CAS_before'] for c in r['checks'])) for r in rows])
