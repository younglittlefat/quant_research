"""Seven-step native million-CNY deployed Base representative validation."""
from pathlib import Path
import importlib.util
import json

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, session_scope, record_validation
from quant_research.continuity.representative import validate_delivery

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-92269b354ed24ca9829df26b3a602936'
OUT = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
F55 = ROOT / 'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'


def main():
    spec = importlib.util.spec_from_file_location('fire55_representative_dependency', F55)
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)
    task = json.loads((OUT / 'session.json').read_text(encoding='utf-8'))['record']
    assert task['run_id'] == RUN and task['round_number'] == 60
    a = old.FIRERound6(old.Context(old.SNAPSHOTS, initial_cash=1e6),
                          start='2019-01-02', end='2019-01-31')
    targets, details = a.base_targets()
    reference_root = old.PRIOR / 'study-representative-v3/reference'
    manifest_path = next((reference_root / 'accounts').glob('*/manifest.json'))
    previous = read_json(manifest_path)
    with session_scope(ledger):
        receipt = validate_delivery(
            lambda: {'adapter': a, 'targets': targets, 'details': details},
            root=OUT / 'representative', reference_root=reference_root,
            reference_account={'account_id': manifest_path.parent.name,
                               'identity': previous['identity']},
            cost=1., delay=1, store=ledger.store,
            bindings={'source_identities': a.sources,
                      'scope': 'million-CNY deployed Base January 2019 representative',
                      'reference_manifest': reference(manifest_path),
                      'study_ref': reference(Path(__file__))})
        record_validation(ledger, receipt)
    dest = REPORT / 'receipts/representative.json'
    dest.parent.mkdir(parents=True, exist_ok=True)
    write_json(dest, receipt)
    print(json.dumps({'run_id': RUN, 'receipt': str(dest),
                      'status': receipt.get('status')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
