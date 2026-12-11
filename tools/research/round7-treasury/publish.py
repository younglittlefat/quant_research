"""Use the existing durable delivery and closeout tail for Round7 completion."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.continuity import session
from quant_research.continuity.documents import git_documents
from complete import ROOT, OUT, REPORT, RUN, ledger


def restore(store, bundle, label):
    dest = Path('D:/bt_shared_data/quant_research/round7-treasury-readback')/(label+'-'+bundle['sha256'][:16])
    if not dest.exists(): store.restore_tree(bundle['sha256'], dest)
    manifest = read_json(store.resolve(bundle['sha256']))
    for name, entry in manifest['files'].items(): assert file_hash(dest/name) == entry['sha256']
    return {'path': str(dest), 'files': len(manifest['files']), 'manifest_sha256': bundle['sha256']}


def archive():
    assert not (REPORT/'receipts/artifact-archive.json').exists(), 'preserve frozen archive receipt'
    rows = read_json(OUT/'results.json'); assert len(rows) == 156
    store = CentralStore()
    for folder in (ROOT/'src/quant_research', ROOT/'tools/research/round7-treasury'):
        for p in folder.rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts and p.suffix in ('.py', '.json'):
                dest = OUT/'frozen-runtime'/p.relative_to(ROOT)
                dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(p, dest)
    for p in (ROOT/'artifacts/round7-treasury-tests').glob('*.xml'):
        dest = OUT/'engineering-tests'/p.name; dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(p, dest)
    for name in ('tests/test_treasury_theoretical.py', 'tests/test_reference_delivery.py'):
        dest = OUT/'frozen-runtime'/name; dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, dest)
    bundle = store.freeze_tree(OUT); back = restore(store, bundle, 'artifacts')
    loaded = RunStore(back['path'])
    for row in rows: loaded.load_account(row['account_id'], required=True)
    receipt = {'artifact_bundle': bundle, 'readback': back, 'distinct_new_accounts_readback': 156,
        'same_identity_reused_accounts': 1716, 'new_treasury_reviews': 156, 'all_reference_reviews': 1872,
        'plan_ref': session.reference(OUT/'reference-matrix/plan.json'),
        'result_ref': session.reference(OUT/'reference-matrix/result.json'),
        'observed_at_utc': datetime.now(timezone.utc).isoformat()}
    write_json(REPORT/'receipts/artifact-archive.json', receipt)
    store.register_objects([store.stage_object(p) for p in REPORT.rglob('*') if p.is_file()])
    reports = store.freeze_tree(REPORT); report_back = restore(store, reports, 'pre-close-reports')
    body = {'run_id': 'round7-treasury', 'lane': 'bank_fire_cashflow', 'task_id': RUN,
        'status': 'all_reference_accounts_reviewed_waiting_independent_acceptance_and_closeout',
        **receipt, 'report_bundle': reports, 'report_readback': report_back,
        'documents': [{'path': p.relative_to(ROOT).as_posix(), 'sha256': file_hash(p),
            'lane': 'bank_fire_cashflow', 'run_id': 'round7-treasury', 'status': 'historical',
            'purpose': 'User-selected theoretical Treasury reference with all1872 same-cohort comparisons.'}
            for p in REPORT.rglob('*.md')]}
    revision = store.put('operational_review', 'round7-treasury', body)
    assert store.get('operational_review', 'round7-treasury') == (body, revision)
    write_json(REPORT/'receipts/archive-publication.json', {'revision': revision,
        'report_bundle': reports, 'report_readback': report_back, 'mysql_readback_passed': True})
    print(json.dumps({'new_accounts': 156, 'readback_files': back['files'], 'revision': revision}), flush=True)


def publish():
    l = ledger()
    session.record_delivery(l, item_id='reference-matrix:round7-user-selected-theoretical-treasury',
        classification='variant', status='completed', result_ref=session.reference(OUT/'reference-matrix/result.json'))
    # The closeout below executes the full actual gate. Avoid doing its 1872
    # complete file and NAS checks twice merely to print a progress counter.
    print('Registered1872-cell result. Overall ready is decided by the actual closeout gate.', flush=True)


CONCLUSION = 'Round7完成：原研究5个不同候选、经济复盘100%；百万每日Base156、固定历史Top10共1560、用户选择的理论期初国债156，共1872参考格完整并复盘。理论国债只用于机会成本比较，真实策略容量不变；旧96成功/60失败保留，独立验收和NAS回读通过，零合格替代，生产不变。历史13项调查完成，8旧SHA恢复、3请求名未登记、2原件仍缺。'


def close():
    l = ledger(); body, _, _ = session.load_session(l)
    qa = ROOT/'reports/round7-treasury-qa/receipt.json'
    assert qa.exists(), 'independent real-account/review acceptance receipt required'
    result = read_json(OUT/'reference-matrix/result.json'); assert len(result['cells']) == 1872
    metadata = {name: {'status': 'current', 'purpose': 'Repository research workflow rules and actual Round7 completion evidence.',
        'retention_reason': 'Retain current workflow, past failures and durable linked conclusions.'}
        for name in git_documents(ROOT, body['document_baseline']['head'])['files']}
    entry = read_json(REPORT/'receipts/entry.json')
    session.stage_session(l, span_id=entry['span']['span_id'])
    with session.session_scope(l):
        receipt = session.close_session(l, evidence_refs=[session.reference(qa),
            session.reference(REPORT/'receipts/artifact-archive.json'),
            session.reference(REPORT/'receipts/reviews.json'),
            session.reference(OUT/'representative.json'),
            session.reference(OUT/'reference-matrix/result.json')], conclusion=CONCLUSION,
            report_dirs=['reports/round7-treasury', 'reports/round7-treasury-qa'], document_metadata=metadata)
    final_body, _, _ = session.load_session(l)
    frozen = read_json(l.store.resolve(receipt['result_ref']['sha256']))
    progress = frozen['delivery_progress']
    assert final_body['status'] == 'completed' and progress['ready'] and progress['reference_matrix_ready']
    assert progress['N'] == progress['M'] == progress['R'] == 5
    assert progress['reference_matrix']['completed'] == progress['reference_matrix']['reviewed'] == 1872
    assert not progress['reference_matrix']['errors'] and not progress['reference_matrix']['missing_cells']
    assert final_body['started_at'] == entry['started_at'] and final_body['timing_path'] == entry['timing_path']
    l.decide({'mode': 'broad_search', 'reason': CONCLUSION,
        'next_action': '本轮已完成并保留每日Base；若用户另开研究轮，按最新合同新建task并检索本轮长期对照，不重启旧任务或重置历史。'})
    summary = {'run_id': RUN, 'status': final_body['status'], 'started_at': final_body['started_at'],
        'timing_path': final_body['timing_path'], 'closeout_ref': final_body['closeout_ref'],
        'closeout_result_ref': receipt['result_ref'], 'publication_revision': receipt['publication_revision'],
        'progress': progress, 'final_timing': receipt['final_timing'],
        'production_scheduler_sha256': file_hash('D:/git/backtesting/config/local/daily_signal_scheduler.yaml')}
    assert summary['production_scheduler_sha256'] == entry['production_scheduler_sha256']
    write_json(REPORT/'receipts/closeout.json', summary)
    print(json.dumps({'status': 'completed', 'N': 5, 'M': 5, 'R': 5, 'reference_complete': 1872,
        'overall_ready': progress['ready'], 'closeout_ref': final_body['closeout_ref']}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('phase', choices=['archive', 'publish', 'close'])
    globals()[parser.parse_args().phase]()
