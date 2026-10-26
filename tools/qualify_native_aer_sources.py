"""Replay Root's frozen Source classification against its src entry, NAS only."""
import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path
import time

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import pinned, nas_output
from quant_research.continuity.stage_context import StageContext
from round13_batch_admission import exact


def original_root_classification(q):
    """Root's existing row projection; compare to its saved original as well."""
    read = lambda ref: read_json(pinned(ref))
    catalog, queue, index = (read(q[k]) for k in ('catalog_ref', 'queue_ref', 'source_results_ref'))
    providers = {}
    for group in index['source_batches']:
        result = read(group['result_ref'])
        assert result['financial_calls'] == result['production_writes'] == 0
        assert result['cohort'] == q['cohort'] and result['window'] == q['window']
        for pid, row in result['providers'].items():
            assert pid not in providers
            providers[pid] = dict(row, source_generation_result_ref=group['result_ref'])
    rows = []
    for cell in queue['cells']:
        item = cell['item']
        definition = catalog['items'][item]
        selected = definition['providers']
        statuses = {role: providers[pid]['status'] for role, pid in selected.items()}
        for pid in selected.values():
            source = providers[pid]
            if source['status'] == 'prepared':
                for key in ('target_ref', 'receipt_ref', 'details_ref', 'warnings_ref'):
                    pinned(source[key])
            else:
                assert source['status'] == 'source_or_definition_gap' and source['traceback']
        rows.append(dict(item=item, cohort=q['cohort'], candidate_id=definition['candidate_id'],
            status='original_source_prepared_pending_full_admission' if all(v == 'prepared' for v in statuses.values()) else 'original_source_preparation_STOP',
            provider_statuses=statuses,
            provider_refs={role: providers[pid]['source_generation_result_ref'] for role, pid in selected.items()},
            errors={role: dict(error_type=providers[pid].get('error_type'), error=providers[pid].get('error'))
                for role, pid in selected.items() if providers[pid]['status'] != 'prepared'}))
    return dict(status='source_only_not_financial_admission', rows=rows,
        counts=dict(Counter(row['status'] for row in rows)), financial_calls=0, new_closed=0, Source_adopted=False)


def main(path):
    # This candidate was never adopted. Restore its recorded exact Src bytes
    # before explicitly reproducing this engineering fixture.
    from quant_research.continuity.models import period_aer_source_readiness as candidate
    q = read_json(path)
    root = nas_output(q['output_root'])
    assert not root.exists()
    root.mkdir(parents=True)
    (root/'executed-qualifier.py').write_bytes(Path(__file__).read_bytes())
    write_json(root/'input-ref.json', reference(path))
    tick = time.perf_counter()
    a = original_root_classification(q)
    (root/'A').mkdir()
    write_json(root/'A/classification.json', a)
    seconds_a = time.perf_counter() - tick
    original = read_json(pinned(q['saved_Root_classification_ref']))
    counts = exact(original, a)
    request = {k: q[k] for k in ('author', 'catalog_ref', 'queue_ref', 'source_results_ref', 'cohort', 'window')}
    request.update(financial_calls_authorized=False, production_writes_authorized=False, output_root=str(root/'B'))
    write_json(root/'request-B.json', request)
    spec = deepcopy(read_json(pinned(q['spec_template_ref'])))
    stage = spec['cells'][0]['stages'][0]
    stage.update(module_ref=reference(candidate.__file__), request_ref=reference(root/'request-B.json'),
        function_ref=dict(module=candidate.__name__, function='classify_original_sources', stage_version=candidate.STAGE_VERSION))
    write_json(root/'spec-B.json', spec)
    ctx = StageContext(spec, spec['cells'][0], stage)
    tick = time.perf_counter()
    b = ctx.callable()(ctx, request)
    seconds_b = time.perf_counter() - tick
    exact(a, b)
    assert (root/'A/classification.json').read_bytes() == (root/'B/classification.json').read_bytes()
    passed = seconds_b / seconds_a <= 1.10
    write_json(root/'result.json', dict(status='passed' if passed else 'timing_regression_requires_three_pairs',
        original_saved_Root_fields_exact=True, all_fields_exact=True, typed_comparison=counts,
        A_seconds=seconds_a, B_seconds=seconds_b, B_over_A=seconds_b/seconds_a,
        one_pair_regression_passed=passed, purpose='pure classification migration; no speedup claim',
        A_entry_ref=reference(__file__), B_entry_ref=reference(candidate.__file__),
        A_ref=reference(root/'A/classification.json'), B_ref=reference(root/'B/classification.json'),
        ready_queue_ref=reference(root/'B/ready-queue.json'), production_writes=0, financial_calls=0, new_closed=0))
    print(read_json(root/'result.json'), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    main(parser.parse_args().input)
