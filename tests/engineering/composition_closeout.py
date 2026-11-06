"""Archive actual engineering evidence, not ordinary Git documentation."""
import argparse
import json
from pathlib import Path
import shutil

from quant_research.adapters.storage import file_hash
from quant_research_signal_runtime import adapter
from composition_inventory import OUT, ROOT, freeze_json
from composition_release import archive_readback, verify_core


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--version', default='closeout-owned')
    parser.add_argument('--summary', default='summary-owned.json')
    args = parser.parse_args()
    assert args.version.startswith('closeout') and args.version.replace('-', '').isalnum()
    assert args.summary in ('summary.json', 'summary-owned.json')
    verify_core()
    summary = json.loads((OUT/args.summary).read_bytes())
    assert summary['code_files'] == adapter.source_identity(shared_preparation=True)
    stage = OUT/args.version/'source'
    stage.mkdir(parents=True, exist_ok=False)
    directories = {'discovery', 'inputs', 'verticals', 'native', 'macro', 'benchmark', 'accounts', 'cost',
                   'previous-native-regression', 'verification-startup-failures'}
    evidence = [p for p in OUT.iterdir() if p.is_file() and p.suffix in ('.json', '.log', '.xml')]
    for name in sorted(directories):
        evidence += [p for p in (OUT/name).rglob('*') if p.is_file()]
    copied = []
    for source in evidence:
        target = stage/'evidence'/source.relative_to(OUT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        assert file_hash(source) == file_hash(target)
        copied.append(str(source.relative_to(OUT)))
    tests = ['test_signal_contracts.py', 'test_signal_no_tools.py', 'test_signal_preparation.py',
             'test_composition_isolation.py', 'test_composition_batches.py', 'test_composition_cost.py', 'test_stateful_policy.py',
             'test_fsta_monthly_implementation.py', 'test_pre_calendar_signal.py', 'test_fire_two_prior_signal.py', 'conftest.py']
    sources = list((ROOT/'tests/engineering').glob('composition_*.py'))
    sources += [ROOT/'tests'/name for name in tests]
    # These existing helpers were actually called by the differential checks.
    sources += [ROOT/'tests/engineering'/name for name in ('signal_p1.py', 'signal_native.py', 'signal_audit.py')]
    for source in sources:
        target = stage/'verification-source'/source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    receipt = archive_readback(stage, OUT/args.version/'readback')
    freeze_json(OUT/(args.version+'.json'), {**receipt, 'evidence_files': copied,
        'source_release': json.loads((OUT/'release-batched.json').read_bytes())['bundle'],
        'code_files': summary['code_files'], 'summary_sha256': file_hash(OUT/args.summary), 'summary_file': args.summary,
        'ordinary_documents_archived': False,
        'scope': 'Actual frozen inputs, source bindings, executions, failures, measurements, audits and logs; restore SHA/bytes verified for every member.'})
    print('closeout', receipt['bundle']['sha256'], receipt['bytes'], 'bytes; all members restored and verified', flush=True)


if __name__ == '__main__':
    main()
