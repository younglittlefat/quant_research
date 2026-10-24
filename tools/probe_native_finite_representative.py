"""Find an exact saved account for the actual frozen finite AER engine."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import patch

from quant_research.adapters.storage import read_json, write_json, json_value, RunStore
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.contracts import verify_ref, runtime_identity, environment_identity
from quant_research.continuity.cell_spec import nas_output


def main(input_path):
    from quant_research import runner
    from quant_research.adapters.central import CentralStore, read_evidence_operation
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.period_coverage import supplement_admission, implementation_constraints
    from quant_research.continuity.process_guard import wait_for_original_guard
    from quant_research.continuity.stage_context import StageContext
    q = read_json(input_path)
    read = lambda ref: read_json(verify_ref(ref, Path.cwd()))
    out = nas_output(q['output_root'])
    assert '\\tests\\' in str(out).lower() and not out.exists()
    out.mkdir(parents=True)
    spec = read(q['context_spec_ref'])
    ctx = StageContext(spec, spec['cells'][0], spec['cells'][0]['stages'][0])
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    wait_for_original_guard(guard, out/'external-guard-STOPs')
    u = ctx.module('utility')
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=Path.cwd(), store=CentralStore())
    with ctx.import_paths(ctx.stage.get('python_paths', ())), read_evidence_operation(), \
         patch.object(runner, 'run_campaign', side_effect=AssertionError('read-only probe')), \
         patch.object(runner, 'execute_account', side_effect=AssertionError('read-only probe')):
        status, body, checkpoint = u.point(ledger)
        assert status['state']['active_version'] == 192 and not status['state']['lease'] and not body.get('pending')
        frozen = read(q['batch_preparation_ref'])
        assert body['provider_execution_ref'] == frozen['binding_ref']
        registered = {row['comparison_id'] for row in body['comparisons']}
        assert not registered.intersection(row['comparison_id'] for row in frozen['cells'])
        mandate = ledger.mandate(status['state'])
        provider = mandate['benchmarks'][mandate['target']]
        old = read(q['request_template_ref'])
        rows = []
        for index in q['route_indices']:
            route = provider['config']['finite_routes'][index]
            catalog = read(route['config']['catalog_ref'])
            item, row = next((key, value) for key, value in catalog['items'].items()
                             if value['candidate_id'] == route['candidate_id'])
            experiment = row['experiment']
            request = {**deepcopy(old), 'experiment': experiment, 'window': route['window'],
                'mandate': mandate, 'runtime': runtime_identity(), 'environment': environment_identity(),
                'account_cache': str(u.CACHE), 'execution': mandate['execution'], 'implementation_checks': True,
                'historical_admission': supplement_admission([experiment], body, Path.cwd()),
                'constraints': implementation_constraints(mandate, body, row['candidate_id'], Path.cwd(), experiment=experiment)}
            prepared = prepare(provider, request, Path.cwd(), role='benchmark')
            adapter = prepared['adapter']
            assert type(adapter).__name__ == 'FiniteC889PeriodAER' and adapter.initial_cash == 50000
            ni = json_value(runner.account_identity(adapter, prepared['targets'], prepared['details'],
                                                   cost=1.0, delay=1, withdrawal=False))
            aid = runner.canonical_hash(ni)
            name = str(index)+'-'+item
            write_json(out/(name+'-request.json'), request)
            write_json(out/(name+'-identity.json'), ni)
            prepared['targets'].to_parquet(out/(name+'-targets.parquet'), index=True)
            prepared['details']['receipt'].to_parquet(out/(name+'-receipt.parquet'), index=True)
            hits = []
            for cache_root in [str(u.CACHE), *q.get('additional_account_roots', [])]:
                store = RunStore(cache_root)
                manifest_path = store.root/'accounts'/aid/'manifest.json'
                if manifest_path.exists():
                    books, manifest = store.load_account(aid, ni, required=True)
                    audit = adapter.audit(books, prepared['targets'], 1.0)
                    assert audit['status'] == 'passed' and len(books) == 7
                    hits.append(dict(root=cache_root, manifest_ref=reference(manifest_path), audit=audit,
                                     account_id=aid, full_NI_exact=True, tables=7))
            rows.append(dict(item=item, route_index=index, window=route['window'], engine=type(adapter).__name__,
                identity_ref=reference(out/(name+'-identity.json')), request_ref=reference(out/(name+'-request.json')),
                account_id=aid, saved_account_hits=hits))
        assert u.point(ledger) == (status, body, checkpoint)
        result = dict(schema='Root_finite_representative_readonly_probe_v1', author='/root', rows=rows,
            checkpoint=checkpoint, production_writes=0, financial_calls=0, batch_comparisons_registered=0,
            prior_representative_ref=body['validation_ref'], batch_binding_ref=body['provider_execution_ref'])
        write_json(out/'result.json', result)
        print(json.dumps(dict(result_ref=reference(out/'result.json'),
            cases=[dict(item=row['item'], window=row['window'], account_id=row['account_id'],
                        exact_saved_hits=len(row['saved_account_hits'])) for row in rows]), ensure_ascii=False), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', required=True, type=Path)
    main(p.parse_args().input)
