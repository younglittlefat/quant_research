"""Time one leg on a completed dividend Z batch; select A/B with the checkout on PYTHONPATH."""
import argparse
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile
import json
import sys

import pandas as pd

from ops.backtest_service import publish_dividend_search as admin
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service import dividend_first_round as mixed, dividend_search as search
from quant_research_backtest_service.protocol import plan_filename
from quant_research_backtest_service.worker import RUNNERS
from quant_research_signal_runtime import dividend_features as features
from quant_research_signal_runtime.dividend_frontier_z_features import DividendFrontierZFormations
from quant_research_signal_runtime.dividend_service_results import SESSION, current_delivery, current_signed


def formation(archive, manifest, packet):
    row = manifest['accounts'][0]
    reference = next(r for r in row['evidence'] if r['path'] == 'formation.parquet')
    signed = pd.read_parquet(archive.resolve(reference['sha256']))
    panel_seconds = 0.

    def clock(fn):
        def measured(*args, **kwargs):
            nonlocal panel_seconds
            start = perf_counter()
            try:
                return fn(*args, **kwargs)
            finally:
                panel_seconds += perf_counter() - start
        return measured

    with ExitStack() as stack:
        if hasattr(features, 'PaidPanelIndex'):
            for name in ('__init__', 'panel'):
                stack.enter_context(patch.object(features.PaidPanelIndex, name, clock(getattr(features.PaidPanelIndex, name))))
        else:
            stack.enter_context(patch.object(features, 'paid_panel', clock(features.paid_panel)))
        start = perf_counter()
        targets, _ = mixed._signals(packet, DividendFrontierZFormations)
        elapsed = perf_counter() - start
    pd.testing.assert_frame_equal(targets, signed, check_exact=True)
    return dict(seconds=elapsed, panel_seconds=panel_seconds, target_rows=len(targets))


def service(archive, approved, manifest, scratch):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from test_backtest_service import QueueFixture, make_worker, plan, submit, validate

    matrix = approved['accounts']
    with TemporaryDirectory(dir=scratch) as tmp, patch.dict(
        RUNNERS, historical=lambda _, build: search.runner(archive, build, approved)
    ):
        worker, api = make_worker(Path(tmp), plan(execution=approved['execution'], accounts=matrix), QueueFixture())
        start = perf_counter()
        submit(api)
        job = worker.step()
        assert job['state'] == 'succeeded', job['failure']
        checked = validate(worker, job['attestation'], accounts=matrix)
        elapsed = perf_counter() - start
        assert checked['accounts'] == manifest['accounts']
        for field in ('stress_reference', 'qualification', 'accounts', 'scope'):
            assert checked['evaluation'][field] == manifest['evaluation'][field], field
    return dict(seconds=elapsed, accounts=len(matrix), accounts_sha256=canonical_hash(checked['accounts']),
                stress_sha256=canonical_hash(checked['evaluation']['stress_reference']))


def closeout(args, central, source_root, manifest):
    state, revision = central.get('research_session', args.session)
    start = perf_counter()
    if hasattr(admin, 'collect'):
        # Recalculate the first report even if a previous benchmark retained the identical receipt.
        args.apply = True
        first = admin.collect(args, central, state, revision, refresh=True)
        assert first['review'] == 'recalculated'
    else:
        envelope = admin.parse_json((args.folder / 'envelope.json').read_bytes())
        report = admin.review(envelope, args.release_sha256, manifest['trial_id'], manifest['definition_sha256'],
                              manifest['run_id'], current_signed(source_root), source_root)
        assert (json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + '\n').encode() == (
            args.folder / 'review.json').read_bytes()
        assert admin.markdown(report).encode() == (args.folder / 'review.md').read_bytes()
    mid = perf_counter()
    args.apply = False
    result = admin.publish(args, central, state, revision)
    assert result['index_sha256'] == admin.sha256((args.folder / 'signed-historical-deliveries.json').read_bytes()).hexdigest()
    assert not hasattr(admin, 'collect') or result['review'] == 'reused'
    end = perf_counter()
    return dict(seconds=end-start, first_review_seconds=mid-start, publication_check_seconds=end-mid,
                index_sha256=result['index_sha256'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('formation', 'service', 'closeout'))
    parser.add_argument('--release-sha256', required=True)
    parser.add_argument('--packet', type=Path, help='Extracted frozen R3 input for formation')
    parser.add_argument('--scratch', type=Path, help='Local disposable worker output parent')
    options = parser.parse_args()
    central = admin.CentralStore()
    folder = central.archive_root / 'quant_research/research/dividend-frontier-20261202/round-z'
    source_root = folder.parent.parent / 'dividend-income-20261201'
    _, base = current_delivery(source_root)
    archive = admin.CentralStore(**base['engineering_storage'])
    manifest = admin.parse_json((folder / 'envelope.json').read_bytes())['manifest']
    with ZipFile(archive.resolve(options.release_sha256)) as bundle:
        approved = admin.parse_json(bundle.read('plans/' + plan_filename(manifest['trial_id'], manifest['definition_sha256'])))
    if options.phase == 'formation':
        assert options.packet is not None
        result = formation(archive, manifest, options.packet)
    elif options.phase == 'service':
        result = service(archive, approved, manifest, options.scratch)
    else:
        args = SimpleNamespace(folder=folder, analysis=folder/'analysis.json', session=SESSION, instance='reserves',
                               release_sha256=options.release_sha256, workspace=admin.WORKSPACE)
        result = closeout(args, central, source_root, manifest)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
