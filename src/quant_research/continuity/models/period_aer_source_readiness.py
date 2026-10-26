"""Classify frozen original Source results before another source/account call.

This mechanical preflight preserves the original provider STOP and scientific
admission. A prepared source is not a financial account or a qualified rule.
Dependencies and frozen input identities are supplied by the request/spec.
"""
from collections import Counter

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import nas_output, pinned

STAGE_VERSION = 1


def classify_original_sources(ctx, request):
    assert request == read_json(pinned(ctx.stage['request_ref']))
    assert request['author'] == '/root' and request['financial_calls_authorized'] is False
    assert request['production_writes_authorized'] is False
    read = lambda ref:read_json(pinned(ref))
    catalog, queue = read(request['catalog_ref']), read(request['queue_ref'])
    index = read(request['source_results_ref'])
    providers = {}
    for group in index['source_batches']:
        result = read(group['result_ref'])
        assert result['financial_calls'] == result['production_writes'] == 0
        assert result['cohort'] == request['cohort'] and result['window'] == request['window']
        for pid, row in result['providers'].items():
            assert pid not in providers, 'duplicate original source result'
            providers[pid] = dict(row, source_generation_result_ref=group['result_ref'])
    rows = []
    for cell in queue['cells']:
        item = cell['item']
        definition = catalog['items'][item]
        selected = definition['providers']
        statuses = {role:providers[pid]['status'] for role,pid in selected.items()}
        for pid in selected.values():
            source = providers[pid]
            if source['status'] == 'prepared':
                for field in ('target_ref','receipt_ref','details_ref','warnings_ref'):
                    pinned(source[field])
            else:
                assert source['status'] == 'source_or_definition_gap' and source['traceback']
        rows.append(dict(item=item, cohort=request['cohort'], candidate_id=definition['candidate_id'],
            status='original_source_prepared_pending_full_admission' if all(v=='prepared' for v in statuses.values()) else 'original_source_preparation_STOP',
            provider_statuses=statuses,
            provider_refs={role:providers[pid]['source_generation_result_ref'] for role,pid in selected.items()},
            errors={role:dict(error_type=providers[pid].get('error_type'),error=providers[pid].get('error'))
                for role,pid in selected.items() if providers[pid]['status'] != 'prepared'}))
    out = nas_output(request['output_root'])
    assert not out.exists()
    out.mkdir(parents=True)
    result = dict(status='source_only_not_financial_admission', rows=rows,
        counts=dict(Counter(row['status'] for row in rows)), financial_calls=0, new_closed=0, Source_adopted=False)
    write_json(out/'classification.json', result)
    ready = [row for row in rows if row['status']=='original_source_prepared_pending_full_admission']
    write_json(out/'ready-queue.json', dict(cells=ready, source_classification_ref=reference(out/'classification.json'),
        financial_calls=0, Source_adopted=False))
    return result
