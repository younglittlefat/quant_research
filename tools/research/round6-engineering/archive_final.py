"""Freeze Round6 integration and the reviewable Round7 proposal after acceptance."""
from pathlib import Path
from datetime import datetime, timezone
import shutil
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.workflow import reflection_pending
from quant_research.lanes.adapters import REGISTRY


def main():
    root = Path(__file__).resolve().parents[3]
    out = root / 'reports/research-efficiency-round6/receipts/final-archive.json'
    if out.exists():
        raise RuntimeError('Preserve the final archive; do not overwrite frozen evidence.')
    assessment = read_json(out.parent / 'final-assessment.json')
    for name in ('quant-research-r6-emn', 'quant-research-r6-fire', 'quant-research-r6-onboarding'):
        assert not (Path('D:/git') / name).exists(), 'Retire only after evidence preservation.'
        assert (Path('D:/quant-research-cleanup/20260920/round6') / name).is_dir()
    scheduler = Path('D:/git/backtesting/config/local/daily_signal_scheduler.yaml')
    assert file_hash(scheduler) == '61022459c1695938e18a2d6305d6602eedab167a60f074f94b052c7552d2cf71'
    store = CentralStore()
    states = []
    for lane in REGISTRY:
        ledger = MySQLResearchLedger(lane, workspace=root, store=store)
        current = ledger.status()
        state = current['state']
        assert not state['lease']
        assert not any(t['status'] in ('planned', 'running', 'retryable') for t in state['trials'].values())
        assert not any(reflection_pending(t) for t in state['trials'].values())
        states.append({'lane': lane, 'active_version': state['active_version'],
                       'sequence': current['sequence'], 'sha256': current['sha256'],
                       'mode': state['mode'], 'lease': None, 'pending_trials': 0,
                       'pending_reflections': 0, 'confirmations': state['confirmations']})
    names = subprocess.check_output(['git', 'diff', '--name-only', '--diff-filter=ACMR', '154700b', 'HEAD'],
                                    cwd=root, text=True).splitlines()
    payload = root / 'artifacts/research-efficiency-round6/final-publication'
    sources = [root / name for name in names]
    engineering = root / 'artifacts/research-efficiency-round6/engineering'
    sources.extend(p for p in engineering.iterdir() if p.is_file() and p.suffix != '.lock')
    evidence_root = root / 'artifacts/research-efficiency-round6'
    sources.extend(p for p in evidence_root.glob('campaign-repair-*.xml') if p.is_file())
    sources.extend(p for p in evidence_root.glob('top10-*.json') if p.is_file())
    sources.extend(p for p in (evidence_root / 'top10-evidence').rglob('*') if p.is_file())
    for source in sources:
        target = payload / source.relative_to(root)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    active = read_json(engineering / 'active-stage.json')
    timer = ResearchTiming(active['clock'], run_id='research-efficiency-round6-engineering-20260920', lane='cross_lane')
    with timer.stage('final_archive_readback'):
        archive = store.freeze_tree(payload)
        manifest = read_json(store.resolve(archive['sha256']))
        dest = root / 'artifacts/research-efficiency-round6/final-readback'
        restored = store.restore_tree(archive['sha256'], dest)
        assert all(file_hash(dest / name) == row['sha256'] for name, row in manifest['files'].items())
    timer.finish_stage(active['span_id'], status='completed',
                       scope='Round6 implementation and acceptance integration; unresolved requirements retained in assessment.')
    timer.finish_task(status=assessment['status'])
    clock = store.stage_object(active['clock'])
    store.register_objects([clock])
    store.resolve(clock['sha256'])
    documents = []
    run = 'research-efficiency-round6-final-20260920'
    for name in names:
        if not name.endswith('.md'):
            continue
        path = root / name
        documents.append({'title': path.read_text(encoding='utf-8').splitlines()[0].removeprefix('# '),
                          'purpose': 'Round6 actual implementation, acceptance and remaining requirements; Round7 review proposal.',
                          'lane': None, 'run_id': run, 'path': name, 'sha256': file_hash(path),
                          'status': 'proposal' if name == 'docs/research-efficiency-round7-requirements.md' else 'historical',
                          'retention_reason': 'Retain actual results, original failures, corrections and preserved worktree mapping.'})
    body = {'run_id': run, 'lane': 'cross_lane', 'assessment': assessment, 'archive': archive,
            'final_clock': clock, 'files_verified': restored['files'], 'documents': documents,
            'central_final_states': states, 'observed_at_utc': datetime.now(timezone.utc).isoformat(),
            'snapshot_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
            'production_changes': 0, 'scheduler_sha256': file_hash(scheduler), 'round7_started': False}
    key = 'cross_lane/' + run
    revision = store.put('operational_review', key, body)
    assert store.get('operational_review', key, revision) == (body, revision)
    for name in ('docs/research-efficiency-round6-requirements.md', 'docs/research-efficiency-round7-requirements.md'):
        found = store.search_documents(query=Path(name).stem, run_id=run, limit=20)
        assert any(row['sha256'] == file_hash(root / name) for row in found['matches'])
    write_json(out, {'record_key': key, 'revision': revision, 'archive': archive,
                     'files_verified': restored['files'], 'all_sha_equal': True,
                     'document_lookup': 'passed', 'final_clock': clock,
                     'central_final_states': states, 'assessment': assessment,
                     'production_changes': 0, 'round7_started': False})
    obj = store.stage_object(out)
    store.register_objects([obj])
    assert file_hash(store.resolve(obj['sha256'])) == obj['sha256']
    print({'revision': revision, 'archive_sha256': archive['sha256'],
           'receipt_sha256': obj['sha256'], 'files_verified': restored['files']})


if __name__ == '__main__':
    main()
