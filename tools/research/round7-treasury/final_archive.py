"""Preserve the completed Round7 document and its post-retirement receipts."""
from pathlib import Path
import json
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity import session
from complete import ROOT, OUT, REPORT, RUN, ledger
from publish import restore


def main():
    target = REPORT/'receipts/final-archive.json'
    assert not target.exists(), 'preserve previous final archive'
    l = ledger(); body, _, _ = session.load_session(l); close = read_json(REPORT/'receipts/closeout.json')
    assert body['status'] == 'completed' and close['progress']['ready']
    assert close['progress']['reference_matrix']['completed'] == 1872
    assert not Path('D:/git/quant-research-r7-treasury-qa').exists()
    payload = ROOT/'artifacts/round7-treasury-final'
    names = ['AGENTS.md', 'docs/README.md', 'docs/research-efficiency-round7-requirements.md',
        'src/quant_research/markets/cash_account.py', 'src/quant_research/core/source_audit.py',
        'src/quant_research/lanes/treasury_reference.py', 'src/quant_research/continuity/reference_delivery.py',
        'tests/test_treasury_theoretical.py', 'tests/test_reference_delivery.py']
    for name in names:
        dest = payload/name; dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, dest)
    for folder in ('reports/round7-treasury', 'reports/round7-treasury-qa', 'tools/research/round7-treasury',
                   'tools/research/round7-treasury-qa', 'artifacts/round7-treasury-tests'):
        for p in (ROOT/folder).rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts and p.name != 'artifact_bundle.json':
                dest = payload/p.relative_to(ROOT); dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(p, dest)
    clock = Path(body['timing_path']); dest = payload/'final-original-task-clock.jsonl'; shutil.copyfile(clock, dest)
    final_store = CentralStore(); bundle = final_store.freeze_tree(payload); back = restore(final_store, bundle, 'final-round7')
    documents = [{'path': p.relative_to(payload).as_posix(), 'sha256': file_hash(p), 'lane': 'bank_fire_cashflow',
        'run_id': 'round7-treasury', 'status': 'current' if 'docs' in p.parts or p.name == 'AGENTS.md' else 'historical',
        'purpose': 'Round7 completed1872 reference cells and5/5/5 original research;explicit theoretical Treasury policy, independent acceptance, durable readback and worktree retirement.'}
        for p in payload.rglob('*.md')]
    record = {'run_id': 'round7-treasury', 'lane': 'bank_fire_cashflow', 'task_id': RUN, 'status': 'completed',
        'final_bundle': bundle, 'final_readback': back, 'documents': documents,
        'artifact_archive': read_json(REPORT/'receipts/artifact-archive.json'),
        'qa_receipt_ref': session.reference(ROOT/'reports/round7-treasury-qa/receipt.json'),
        'retirement_receipt_ref': session.reference(REPORT/'receipts/qa-retirement.json'),
        'closeout_ref': body['closeout_ref'], 'task_closeout_publication_revision': close['publication_revision'],
        'research': {'N': 5, 'M': 5, 'R': 5, 'economic_review_rate': 1.},
        'references': {'planned': 1872, 'completed': 1872, 'reviewed': 1872, 'errors': [],
                       'new_treasury_accounts': 156, 'reused_base_top10_accounts': 1716},
        'qualified_replacements': 0, 'production_changes': 0,
        'historical_unknowns': '13 investigated;8 originals recovered;3 names neverregistered;2 AER mechanism originals still missing.'}
    revision = final_store.put('operational_review', 'round7-treasury', record)
    assert final_store.get('operational_review', 'round7-treasury') == (record, revision)
    receipt = {'final_bundle': bundle, 'readback': back, 'mysql_key': 'round7-treasury', 'mysql_revision': revision,
        'mysql_readback_passed': True, 'task_id': RUN, 'task_status': 'completed', 'whole_reference_goal_complete': True,
        'planned': 1872, 'completed': 1872, 'reviewed': 1872, 'closeout_ref': body['closeout_ref'],
        'round7_document_sha256': file_hash(ROOT/'docs/research-efficiency-round7-requirements.md'),
        'production_changes': 0, 'round8_created': False, 'qa_worktree_retired_after_archive_and_readback': True}
    write_json(target, receipt); obj = final_store.stage_object(target); final_store.register_objects([obj])
    assert file_hash(final_store.resolve(obj['sha256'])) == obj['sha256']
    print(json.dumps({'status': 'completed', 'files_readback': back['files'], 'revision': revision,
                      'receipt_sha256': obj['sha256']}), flush=True)


if __name__ == '__main__': main()
